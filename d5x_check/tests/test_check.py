# SPDX-License-Identifier: AGPL-3.0-or-later
"""python -m pytest d5x_check/tests"""
import gzip
import json
import math
import re
import time
from pathlib import Path

import numpy as np
import pytest

from d5x_check import grenzen as g
from d5x_check import pruefe
from d5x_check.__main__ import main
from d5x_check.lesen import zerlege

GUT = Path(__file__).parent / "gut"
M = g.Maschine()


def lade(name):
    return gzip.decompress((GUT / f"{name}.gcode.gz").read_bytes()).decode()


def lauf(tmp_path, text, **kw):
    p = tmp_path / "t.gcode"
    p.write_text(text, encoding="utf-8", newline="\n")
    return pruefe(p, maschine=M, **kw)


# ---------------------------------------------------------------------- good files
@pytest.mark.parametrize("name", [p.name[:-9] for p in sorted(GUT.glob("*.gz"))])
def test_gute_datei_ohne_meldung(tmp_path, name):
    assert lauf(tmp_path, lade(name)) == []


def test_stift_ohne_meldung(tmp_path):
    t = ("; DTC Plot 'a' - Stift\nD5X_PLOT_START PRINT_MIN=-50,-50 PRINT_MAX=50,50\nG90\nM204 S1500\n"
         "PEN_UP\nG0 X-40.000 Y-40.000 F9000\nPEN_DOWN\nG1 X40.000 Y-40.000 F3600\nG1 X40.000 Y40.000 F3600\nPEN_UP\nD5X_PLOT_ENDE\n")
    assert lauf(tmp_path, t) == []


# ---------------------------------------------------------------------- broken files: one change in a good file each
def nach(text, muster, neu, n=0):
    """Replace the n-th line that matches; returns the text and the line number."""
    z = text.split("\n")
    i = [k for k, s in enumerate(z) if re.match(muster, s)][n]
    alt = z[i]
    z[i] = neu(alt) if callable(neu) else neu
    return "\n".join(z), i + 1


KAPUTT = {
    "ausserhalb_bauraum": ("zwei_duesen_T0_T2", r"G1 X\S+ Y\S+ E", "G1 X215 Y20 E.5", 200, "grenzen", "außerhalb des Bauraums"),
    "ins_dock": ("zwei_duesen_T0_T2", r"G1 X\S+ Y\S+ F", "G1 X-63 Y-281.5 Z520 F18000", 40, "docks", "geparkten Werkzeuge"),
    "kollision_bett": ("ein_werkzeug_T1", r"G1 Z", "G1 Z-1.5", 5, "kollision", "ins Bett"),
    "duese_zu_heiss": ("zwei_duesen_T0_T2", r"M104 S220 T2", "M104 S350 T2", 3, "temperatur", "350"),
    "bett_zu_heiss": ("ein_werkzeug_T1", r"PRINT_START", lambda s: s.replace("BED=35", "BED=135"), 0, "temperatur", "Bett 135"),
    "kalte_duese": ("ein_werkzeug_T1", r";LAYER_CHANGE", "M104 S0", 4, "temperatur", "kalter Düse"),
    "t8_gewaehlt": ("zwei_duesen_T0_T2", r"T2$", "T8", 3, "werkzeug", "neu slicen"),
    "t9_geheizt": ("ein_werkzeug_T1", r";LAYER_CHANGE", "M104 S215 T9", 3, "werkzeug", "T9"),
    "falsche_duese": ("ein_werkzeug_T1", None, None, 0, "duese", "Linienbreite"),
    "abgeschnitten": ("ein_werkzeug_T1", None, None, 0, "ablauf", "PRINT_END fehlt"),
    "kaputte_zahl": ("ein_werkzeug_T1", r"G1 X\S+ Y\S+ E", "G1 X1.2.3 Y4 E.1", 50, "unlesbar", "unlesbar"),
    "ohne_reinigung": ("zwei_duesen_T0_T2", r"D5X_PRIME_STATION TOOL=2", "; fehlt", 2, "docks", "D5X_PRIME_STATION fehlt"),
}


def kaputt(name):
    """(text, line that must be reported, kind, part of the reason)"""
    datei, muster, neu, n, art, grund = KAPUTT[name]
    t = lade(datei)
    if name == "falsche_duese":                             # 0.55 mm lines, but the 0.25 nozzle on the head
        t = re.sub(r"(?m)^T1$", "T0", t).replace("TOOL=1", "TOOL=0").replace("TOOLS=1", "TOOLS=0")
        z = t.split("\n")
        w = next(k for k, s in enumerate(z) if s.startswith(";WIDTH"))
        zeile = next(k for k in range(w, len(z)) if re.match(r"G1 X\S+ Y\S+ E\.?\d", z[k])) + 1
    elif name == "abgeschnitten":
        t = t[:t.index(";LAYER_CHANGE", len(t) // 3)]
        zeile = t.count("\n")
    else:
        t, zeile = nach(t, muster, neu, n)
        if name in ("kalte_duese", "ohne_reinigung"):       # reported where the nozzle first prints
            z = t.split("\n")
            zeile = next(k for k in range(zeile, len(z)) if re.match(r"G1 .*E\.?\d", z[k])
                         and (name == "kalte_duese" or re.search("X.*E", z[k]))) + 1
    return t, zeile, art, grund


@pytest.mark.parametrize("name", KAPUTT)
def test_kaputte_datei_mit_zeile_und_grund(tmp_path, name):
    t, zeile, art, grund = kaputt(name)
    f = lauf(tmp_path, t)
    assert any(m.zeile == zeile and m.art == art and grund in m.text for m in f), (zeile, [str(m) for m in f])


# ---------------------------------------------------------------------- single rules
KOPF = "PRINT_START BED=60 CHAMBER=0 EXTRUDER=215 TOOL=1 TOOLS=1\nG90\nM83\n"


def turm(x, y, h, dz=0.5, z0=0.0):
    out = []
    for k in range(1, round((h - z0) / dz) + 1):
        z = round(z0 + k * dz, 3)
        out.append(f"G1 Z{z}\nG1 X{x} Y{y} F9000\nG1 X{x + 10} E.5\nG1 Y{y + 10} E.5\nG1 X{x} E.5\nG1 Y{y} E.5\n")
    return "".join(out)


def arten(f):
    return {m.art for m in f}


@pytest.mark.parametrize("zeile,art", [
    ("M190 S130", "temperatur"), ("M141 S60", "temperatur"), ("SET_HEATER_TEMPERATURE HEATER=extruder TARGET=320", "temperatur"),
    ("D5X_PLOT_START\nM104 S200", "temperatur"), ("D5X_PRIME_STATION TOOL=8", "werkzeug"), ("D5X_PRIME_STATION TOOL=9", "werkzeug"),
    ("D5X_PRIME_STATION TOOL=2", "werkzeug"), ("T10", "werkzeug"), ("T-1", "werkzeug"), ("M104 S200 T8", "werkzeug"), ("G92 X0", "grenzen"),
    ("G1 E60", "grenzen"), ("G5 X1", "unlesbar"), ("G1 Xnan", "unlesbar"), ("G1 X--3", "unlesbar"), ("\x00\x01\x02", "unlesbar"), ("D5X_TILT ON", "grenzen"),
    ("G1 X5 A10", "grenzen"), ("G2 X5 Y5 I2 J2", "klipper"), ("G1 Z501", "grenzen"), ("G1X300Y0", "grenzen"), ("g1 x300", "grenzen"),
    ("G1 X10 Y10 Z5\nG1 X12 E3", "grenzen"), ("D5X_PRIME_STATION TOOL=1 MM3=80", "grenzen"), ("D5X_PLOT_START\nG1 X20 E1", "werkzeug"),
])
def test_regel(tmp_path, zeile, art):
    assert art in arten(lauf(tmp_path, KOPF + turm(0, 0, 2) + zeile + "\nPRINT_END\n"))
    assert lauf(tmp_path, KOPF + turm(0, 0, 2) + "PRINT_END\n") == []


def test_start_fehlt_oder_kommt_zu_spaet(tmp_path):
    assert [m.text for m in lauf(tmp_path, "G90\nM83\nG1 X5 Y5 Z5\nPRINT_END\n") if "PRINT_START fehlt" in m.text]
    f = lauf(tmp_path, "G1 X5 Y5 Z5\n" + KOPF + turm(0, 0, 2) + "PRINT_END\n")
    assert [(m.art, m.zeile) for m in f] == [("ablauf", 1)]


def test_nacheinander_kopf_und_duese(tmp_path):
    """Second object next to a finished one: far away fine, close by the head hits it, through it the nozzle does."""
    e = "PRINT_END\n"
    weg = "G1 Z50\nG1 X{} Y{}\n"
    assert lauf(tmp_path, KOPF + turm(0, 0, 40) + weg.format(120, 0) + turm(120, 0, 40) + e) == []
    f = lauf(tmp_path, KOPF + turm(0, 0, 40) + weg.format(25, 0) + turm(25, 0, 40) + e)
    assert [m.art for m in f] == ["kollision"] and "Kopf" in f[0].text
    f = lauf(tmp_path, KOPF + turm(0, 0, 40) + "G1 X40 Y5 Z20\nG1 X-40 Y5\n" + e)
    assert "Düse fährt durch" in " ".join(m.text for m in f)
    # below the top of a finished part the second object is printed twice in the same place
    f = lauf(tmp_path, KOPF + turm(0, 0, 40) + weg.format(120, 0) + turm(120, 0, 10) + turm(120, 0, 10) + e)
    assert "Düse fährt durch" in " ".join(m.text for m in f)


def test_arm_gegen_hohes_teil(tmp_path):
    """A part of 400 mm: with the nozzle low on the other side an arm runs into it."""
    fuss, oben = M.m.B[0], M.m.P[0]                         # arm A1 with the nozzle at X0 Y0
    x, y = (fuss + 0.3 * (oben - fuss))[:2] - 5
    assert fuss[2] + M.m.h + 0.3 * 500 < 400
    f = lauf(tmp_path, KOPF + turm(round(x), round(y), 400, 0.5) + "G1 Z410\nG1 X0 Y0\n" + turm(0, 0, 5) + "PRINT_END\n")
    assert any("Arm" in m.text for m in f), [str(m) for m in f]


def test_e_absolut_und_g91(tmp_path):
    """The same path with M82 and with G91 gives the same result as the relative-E original."""
    from d5x_check.pruefen import _Pruefer
    rel = KOPF + turm(0, 0, 3)
    e, z = 0.0, []
    for s in rel.split("\n"):
        m = re.search(r"E(\S+)", s) if s.startswith("G1") else None
        if m:
            e += float(m[1])
            s = s[:m.start()] + f"E{e:.5f}"
            if len(z) % 7 == 0:
                s, e = s + "\nG92 E0", 0.0
        z.append(s.replace("M83", "M82"))
    mengen = []
    for t in (rel, "\n".join(z)):
        p = _Pruefer(M, None)
        summe = []
        alt = p.material
        p.material = lambda *a: summe.append(alt(*a)) or summe[-1]
        z = t.split("\n")
        for i in range(0, len(z), 25):                     # over block borders, too
            p.block(zerlege(("\n".join(z[i:i + 25]) + "\n").encode(), i + 1))
        d = np.concatenate(summe)
        mengen.append(d[np.abs(d) > 1e-9])
    assert np.allclose(mengen[0], mengen[1], atol=2e-5)
    assert lauf(tmp_path, KOPF + "G1 X200 Y0 Z1\nG91\nG1 X5\nG1 X4\nG90\nG1 X0 E.1\nPRINT_END\n") == []
    assert "grenzen" in arten(lauf(tmp_path, KOPF + "G1 X200 Y0 Z1\nG91\nG1 X5\nG1 X6\nG90\nPRINT_END\n"))


@pytest.mark.parametrize("name", ["zwei_duesen_T0_T2", "nacheinander_T1_T2"])
def test_blockgrenzen_egal(tmp_path, name):
    """Small blocks report the same as one big block."""
    t, _ = nach(lade(name), r"G1 X\S+ Y\S+ E", "G1 X215 Y20 E.5", 300)
    a, b = lauf(tmp_path, t), lauf(tmp_path, t, block=3000)
    assert [(m.art, m.zeile, m.text) for m in a] == [(m.art, m.zeile, m.text) for m in b]


def test_schneller_leser_gleich_einfachem():
    """The numpy reader against a plain one, on random lines."""
    r = np.random.default_rng(1)
    z = []
    for _ in range(4000):
        w = [c + (("%g" % round(r.normal() * 100, 3)).replace("0.", ".", 1) if r.random() < .5 else "%.3f" % (r.normal() * 100)) for c in "XYZEF" if r.random() < .5]
        z.append(("G%d " % r.integers(0, 2) + " ".join(w) if w else "G1 F1200") + (" ; X9 Y9" if r.random() < .1 else "") + ("\r" if r.random() < .1 else ""))
    b = zerlege(("\n".join(z) + "\n").encode(), 1)
    assert b.text == [] and list(b.zeile) == list(range(1, 4001))
    for s, w in zip(z, b.wert):
        soll = {k: float(v) for k, v in re.findall(r"([XYZEF])(\S+)", s.split(";")[0])}
        assert soll == pytest.approx({c: v for c, v in zip("XYZEF", w) if v == v})


def test_ganzer_bauraum_erreichbar():
    """pruefe() skips the kinematics inside the build volume; the twin confirms that this is allowed."""
    for z in (0, 100, 250, 400, 500):
        for r in (0, 70, 140, 210):
            for a in np.radians(range(0, 360, 20 if r else 360)):
                q = M.reach.reachable((r * math.cos(a), r * math.sin(a), z))
                assert q.ok, (z, r, a, q.reasons)


def test_klipper_konfiguration(tmp_path):
    c = tmp_path / "printer.cfg"
    c.write_text("[include mehr.cfg]\n[extruder]\nnozzle_diameter: 0.400\nmax_temp: 300\n[heater_bed]\nmax_temp: 110\n")
    k = g.lies_klipper(c)
    assert k.extruder == {0} and k.querschnitt == pytest.approx(0.64) and not k.boegen
    f = lauf(tmp_path, lade("zwei_duesen_T0_T2"), klipper=k)
    assert [m.art for m in f] == ["klipper"] and "extruder2" in f[0].text
    (tmp_path / "mehr.cfg").write_text("[extruder2]\n[gcode_arcs]\n")
    k = g.lies_klipper(c)
    assert k.boegen and lauf(tmp_path, lade("zwei_duesen_T0_T2"), klipper=k) == []
    assert "0.64" in " ".join(m.text for m in lauf(tmp_path, lade("grob_T7"), klipper=k))


def test_befehl(tmp_path, capsys):
    gut, bad = tmp_path / "gut.gcode", tmp_path / "bad.gcode"
    gut.write_text(lade("ein_werkzeug_T1"), encoding="utf-8")
    bad.write_text(kaputt("t8_gewaehlt")[0], encoding="utf-8")
    assert main([str(gut)]) == 0 and "in Ordnung" in capsys.readouterr().out
    assert main([str(bad)]) == 1 and "T8" in capsys.readouterr().out
    assert main([str(tmp_path / "fehlt.gcode")]) == 2
    capsys.readouterr()
    assert main(["--json", str(bad)]) == 1
    assert json.loads(capsys.readouterr().out)[0]["meldungen"][0]["art"] == "werkzeug"
    leer = tmp_path / "leer.gcode"
    leer.write_text("")
    assert main([str(leer)]) == 1


def test_tempo(tmp_path):
    """20 MB; the 200 MB measurement is d5x_check/tests/messung.py."""
    from d5x_check.tests.messung import grosse_datei
    p = grosse_datei(tmp_path / "gross.gcode", 20)
    t = time.perf_counter()
    assert pruefe(p, maschine=M) == []
    assert time.perf_counter() - t < 12
