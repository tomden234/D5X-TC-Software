"""Weiterdrucken nach Stromausfall (Issue 85, Paket M): Sicherung übersteht zerrissene Blöcke, der Halteort wird auf der
Bahn der Datei gefunden, und was nicht geht, wird gesagt. Offline, ohne Klipper und MCU. Die drei harten Abbrüche in der
Klipper-Simulation stehen in messung_weiterdrucken_2212/."""

import importlib.util
import os
import pathlib
import re
import types
import zlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "d5x_resume_t", ROOT / "klippy/extras/d5x_resume.py"
)
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

GCODE = """G92 E0
G1 X0 Y0 F6000
G1 X100 Y0 E5 F6000
G1 X100 Y2 E0.1
; Kommentar
M106 S128
G1 X0 Y2 E5
G92 E0
G1 E-0.8 F2400
G1 X50 Y50 F9000
G1 E0.8
T3
G1 X0 Y0
"""


def state(**kw):
    st = {
        "pos": [0.0, 0.0, 0.5, 10.0],
        "base": [0.0, 0.0, 0.3, 10.0],
        "abs": True,
        "abse": False,
        "ef": 1.0,
        "r": 0.0,
        "v": 50.0,
        "sf": 1.0 / 60.0,
    }
    st.update(kw)
    return st


def lines(text=GCODE):
    off = 0
    for t in text.splitlines(keepends=True):
        yield off, t.rstrip("\n")
        off += len(t)


def path(max_len=1e9, **kw):
    return list(R.follow(lines(), state(**kw), max_len))


# ---------------------------------------------------------------- Sicherung
def test_zerrissener_block_faellt_auf_den_davor_zurueck(tmp_path):
    f = tmp_path / "stand.bin"
    w = R.JournalWriter(str(f), str(tmp_path / "auftrag.json"))
    for q in range(1, 13):
        w.put({"q": q, "st": "druck"}, {"id": "a", "rev": q})
        assert w.flush()
    w.close()
    assert w.error is None and w.written == 12
    recs = R.read_journal(str(f))
    assert [r["q"] for r in recs] == list(range(5, 13))  # 8 Plätze
    # Strom weg mitten im Schreiben von Nummer 12: halber Block alt, halber neu
    data = bytearray(f.read_bytes())
    at = (12 % R.SLOTS) * R.SLOT_SIZE
    data[at + 20 : at + 40] = b"\0" * 20
    f.write_bytes(data)
    assert R.read_journal(str(f))[-1]["q"] == 11


@pytest.mark.parametrize("inhalt", [b"", b"\0" * 32768, b"D5XR1 zzzz" * 99])
def test_kaputte_datei_ist_kein_absturz(tmp_path, inhalt):
    f = tmp_path / "stand.bin"
    f.write_bytes(inhalt)
    assert R.read_journal(str(f)) == []
    assert R.read_journal(str(tmp_path / "fehlt")) == []


def test_jede_sicherung_wird_auf_die_platte_gezwungen(tmp_path, monkeypatch):
    seen = []
    name = "fdatasync" if hasattr(os, "fdatasync") else "fsync"
    real = getattr(os, name)
    monkeypatch.setattr(os, name, lambda fd: (seen.append(fd), real(fd))[1])
    w = R.JournalWriter(str(tmp_path / "s"), str(tmp_path / "a"))
    for q in range(3):
        w.put({"q": q})
        w.flush()
    w.close()
    assert len(seen) >= 3


def test_atomar_ersetzen_laesst_alt_oder_neu(tmp_path, monkeypatch):
    f = tmp_path / "x.cfg"
    f.write_bytes(b"alt")

    def weg(*a):
        raise OSError("Strom weg")

    monkeypatch.setattr(os, "replace", weg)
    with pytest.raises(OSError):
        R.write_atomic(str(f), b"neu")
    assert f.read_bytes() == b"alt"
    monkeypatch.undo()
    R.write_atomic(str(f), b"neu")
    assert f.read_bytes() == b"neu"


def test_zu_grosser_stand_wird_gemeldet(tmp_path):
    w = R.JournalWriter(str(tmp_path / "s"), str(tmp_path / "a"))
    w.put({"q": 1, "x": "y" * 5000})
    w.flush()
    w.close()
    assert "too large" in w.error


# ------------------------------------------------------------- Bahn der Datei
def test_bahn_folgt_datei_bis_zum_werkzeugwechsel():
    p = path()
    assert [e["end"][:2] for e in p] == [
        [0, 0],
        [100, 0],
        [100, 2],
        [0, 2],
        [0, 2],
        [50, 50],
        [50, 50],
    ]
    # relative Extrusion läuft auf, der Rückzug wird mitgezählt
    assert p[3]["end"][3] == pytest.approx(20.1)
    assert [e["r"] for e in p[-3:]] == pytest.approx([0.0, 0.8, 0.8])
    # Lüfter steht zwischen Sicherung und späterer Stelle: wird nachgeholt
    assert p[2]["side"] == [] and p[3]["side"] == ["M106 S128"]
    assert p[1]["v"] == pytest.approx(100.0)
    assert p[5]["v"] == pytest.approx(150.0)
    # G92 E0 verschiebt den Nullpunkt, nicht die Achse
    assert p[4]["base"][3] == pytest.approx(20.1)
    assert R.way_to(p, p[3]["offset"], 0.5) == pytest.approx(152.0)
    assert R.way_to(p, 10**6, 0.0) is None


def test_absolute_extrusion_und_versatz():
    text = "G92 E0\nG1 X10 Y0 Z0.2 E1\nG1 X20 E2\n"
    p = list(R.follow(lines(text), state(abse=True), 1e9))
    assert p[0]["end"] == pytest.approx([10, 0, 0.5, 11])
    assert p[1]["end"] == pytest.approx([20, 0, 0.5, 12])


def test_halteort_wird_auf_der_bahn_gefunden():
    p = path()
    e, f, gap = R.find_stop(p, 0.0, [40.0, 2.05, 0.52], 1.0)
    assert e["end"][:2] == [0, 2] and f == pytest.approx(0.6)
    assert gap < 0.06
    assert R.find_stop(p, 0.0, [40.0, 20.0, 0.5], 1.0) is None
    assert R.find_stop([], 0.0, [0, 0, 0], 1.0) is None


def test_gleiche_stelle_zweimal_auf_der_bahn():
    text = "G1 X100 Y0\nG1 X0 Y0\n"
    p = list(R.follow(lines(text), state(), 1e9))
    early = R.find_stop(p, 0.0, [30, 0, 0.5], 1.0, expect=0.0)
    late = R.find_stop(p, 0.0, [30, 0, 0.5], 1.0, expect=100.0)
    assert (early[0]["offset"], early[1]) == (0, pytest.approx(0.3))
    assert late[0]["offset"] > 0 and late[1] == pytest.approx(0.7)
    # nichts mehr danach: die letzte Stelle davor
    end = R.find_stop(p, 0.0, [30, 0, 0.5], 1.0, expect=190.0)
    assert end[0]["offset"] > 0


def test_zweiter_ausfall_nur_x_und_y():
    p = path()
    assert R.find_stop(p, 0.0, [40.0, 2.0, 200.0], 1.0) is None
    e, f, _ = R.find_stop(p, 0.0, [40.0, 2.0, 200.0], 1.0, flat=True)
    assert e["end"][:2] == [0, 2] and f == pytest.approx(0.6)


def test_nicht_vor_die_sicherung_zurueck():
    p = path()[1:]
    _, f, _ = R.find_stop(p, 0.5, [50.0, 0.0, 0.5], 1.0)
    assert f == pytest.approx(0.5)
    assert R.fraction([0, 0, 0], [100, 0, 0], [25, 1, 0]) == 0.25
    assert R.fraction([0, 0, 0], [0, 0, 0], [25, 1, 0]) == 0.0


# ------------------------------------------------------------ geht es weiter?
def module(tmp_path, rec=None, job=None, text=GCODE, free=550.0):
    f = tmp_path / "teil.gcode"
    f.write_text(text, newline="\n")
    data = f.read_bytes()
    m = R.D5XResume.__new__(R.D5XResume)
    m.sd = types.SimpleNamespace(sdcard_dirname=str(tmp_path))
    m.clearance, m.interval, m.match = 5.0, 0.25, 1.0
    m.mesh = None
    m.stop_pose, m.stop_flat = None, False
    m.found_job = {
        "id": "a",
        "file": "teil.gcode",
        "size": len(data),
        "head": zlib.crc32(data),
    }
    m.found_job.update(job or {})
    mod = {k: state()[k] for k in ("base", "abs", "abse", "ef", "sf")}
    m.found = {
        "q": 9,
        "st": "druck",
        "id": "a",
        "rev": 1,
        "wall": 100.0,
        "off": 7,
        "f": 0.0,
        "pos": state()["pos"],
        "live": [0, 0, 0.5],
        "v": 50.0,
        "word": "G1",
        "r": 0.0,
        "zmax": 0.5,
        "tool": 1,
        "docked": 0,
        "temps": {"extruder": 215.0, "heater_bed": 60.0},
        "tilt": False,
        "m": dict(mod, lay=[2, 10]),
    }
    m.found.update(rec or {})
    m.records = [m.found]
    m._free_height = lambda xyz: free
    return m


@pytest.mark.parametrize(
    "rec, job, free, grund",
    [
        ({}, {}, 550.0, ""),
        ({"st": "pause"}, {}, 550.0, ""),
        ({"st": "start", "zmax": None}, {}, 550.0, "noch nichts gedruckt"),
        ({"st": "ende"}, {}, 550.0, "schon fertig"),
        ({"tilt": True}, {}, 550.0, "Gekippte"),
        ({}, {"id": "b"}, 550.0, "Auftragsdaten"),
        ({}, {"size": 3}, 550.0, "geändert"),
        ({}, {"head": 1}, 550.0, "geändert"),
        ({}, {"file": "weg.gcode"}, 550.0, "fehlt"),
        ({"zmax": 300.0}, {}, 200.0, "seitlich"),
    ],
)
def test_beurteilung(tmp_path, rec, job, free, grund):
    m = module(tmp_path, rec, job, free=free)
    m._judge()
    assert m.pending["moeglich"] == (grund == "")
    assert grund in m.pending["grund"]
    assert "None" not in m._sentence()


@pytest.mark.parametrize(
    "rec, fragen",
    [
        ({}, False),
        ({"word": "T3"}, True),
        ({"tool": None}, True),
        ({"word": "D5X_PRIME_STATION"}, False),
    ],
)
def test_werkzeug_wird_nur_im_wechsel_gefragt(tmp_path, rec, fragen):
    m = module(tmp_path, rec)
    m._judge()
    assert m.pending["werkzeug_fragen"] is fragen


def test_plan_ohne_messung_nimmt_den_stand_davor(tmp_path):
    """Der Rechner lief länger als die Motoren: lieber doppelt als Lücke."""
    m = module(tmp_path, {"q": 9, "f": 0.9, "off": 22})
    before = dict(m.found, q=8, f=0.6, wall=99.7)
    m.records = [before, m.found]
    plan = m._make_plan()
    assert plan["offset"] == 22 and plan["f"] == 0.6
    assert plan["gemessen"] is None and plan["eigen"] is False


def test_plan_mit_messung_auch_vor_der_letzten_sicherung(tmp_path):
    m = module(tmp_path, {"q": 9, "f": 0.9, "off": 22})
    m.records = [dict(m.found, q=8, f=0.6, wall=99.7), m.found]
    m.stop_pose = [80.0, 0.0, 0.5]
    plan = m._make_plan()
    assert plan["offset"] == 22 and plan["f"] == pytest.approx(0.8)
    assert plan["gemessen"] == pytest.approx(0.0)


def test_halteort_nach_der_letzten_sicherung_bei_schneller_fahrt(tmp_path):
    """Älteste Sicherung 600 mm vor der letzten, der Kopf hielt noch 80 mm
    dahinter: Die Suche darf nicht nach fester Länge ab der ältesten enden."""
    lines = ["G1 X%d Y%d E1" % (n, 100 * (n % 2)) for n in range(1, 21)]
    text = "\n".join(lines) + "\n"
    old = text.index("G1 X1 ")
    m = module(tmp_path, {"q": 9, "f": 0.5, "off": text.index("G1 X7 ")})
    data = text.encode()
    (tmp_path / "teil.gcode").write_bytes(data)
    m.found_job.update(size=len(data), head=zlib.crc32(data))
    m.found["v"] = 200.0
    m.records = [dict(m.found, q=2, f=0.0, off=old, wall=98.0), m.found]
    z = m.found["pos"][2]
    m.stop_pose = [7.7, 30.0, z]
    plan = m._make_plan()
    assert plan["offset"] == text.index("G1 X8 ")
    assert plan["f"] == pytest.approx(0.7, abs=0.01)


def test_werkzeugwechsel_wird_ganz_wiederholt(tmp_path):
    off = GCODE.index("T3")
    m = module(tmp_path, {"off": off, "word": "T3"})
    m.stop_pose = [-63.0, -281.5, 520.0]
    plan = m._make_plan()
    assert plan["eigen"] and plan["offset"] == off


def test_pause_im_druck_ist_keine_eigene_fahrt():
    """PAUSE in der Datei: erst zurück ans Teil, sonst merkt sich PAUSE die
    Parkhöhe als Druckstelle."""
    for word in ("PAUSE", "M600", "G1", "M106", ""):
        assert not R.OWN_MOTION.match(word)
    for word in ("T3", "D5X_PRIME_STATION", "DX_FILAMENT_IN", "PRINT_END"):
        assert R.OWN_MOTION.match(word)


# ---------------------------------------------------------- Umgebung, Makros
def test_nach_ausschalten_aller_heizungen_bleibt_die_drucktemperatur():
    m = R.D5XResume.__new__(R.D5XResume)
    heater = types.SimpleNamespace(target_temp=215.0)
    bed = types.SimpleNamespace(target_temp=60.0)
    m.heaters = types.SimpleNamespace(
        heaters={"extruder": heater, "heater_bed": bed}
    )
    m.printer = types.SimpleNamespace(lookup_object=lambda n, d=None: d)
    m.temps = {}
    assert m._temperatures(False) == {"extruder": 215.0, "heater_bed": 60.0}
    heater.target_temp = bed.target_temp = 0.0  # _DX_STROMAUSFALL
    assert m._temperatures(False) == {"extruder": 215.0, "heater_bed": 60.0}


def test_konfiguration():
    cfg = ROOT / "config/d5x"
    inc = (cfg / "printer_v15.cfg").read_text(encoding="utf-8")
    hits = [
        ln for ln in inc.splitlines() if ln.startswith("[include d5x_resume")
    ]
    assert len(hits) == 1
    text = (cfg / "d5x_resume.cfg").read_text(encoding="utf-8")
    macros = set(re.findall(r"^\[gcode_macro (\w+)\]", text, re.M))
    source = (ROOT / "klippy/extras/d5x_resume.py").read_text(encoding="utf-8")
    known = macros | set(re.findall(r'"(_?DX_\w+)"', source))
    for path_ in cfg.glob("d5x_*.cfg"):
        known |= set(
            re.findall(
                r"^\[gcode_macro (\w+)\]", path_.read_text("utf-8"), re.M
            )
        )
    for name in re.findall(r"^\s+(_?DX_\w+|_TOOLCHANGE)", text, re.M):
        assert name in known, name
    # die Motoren halten, bevor G28 die Bremsen öffnet
    lift = text[text.index("[gcode_macro _DX_WEITER_HEBEN]") :]
    assert lift.index("SET_STEPPER_ENABLE") < lift.index("\n  G28")
    assert lift.index("TEMPERATURE_WAIT") < lift.index("SET_STEPPER_ENABLE")
