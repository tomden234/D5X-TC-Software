"""Issue 147, Punkt 14: vor einem warmen Druck auf Kammer und ruhige Höhe warten (klippy/extras/d5x_warmstart.py)."""

import configparser
import importlib.util
import math
import sys
from pathlib import Path

import jinja2
import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(
        name, ROOT / ("klippy/extras/%s.py" % name)
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ws = load("d5x_warmstart")
sim = load("d5x_sim")


class FehlerImMakro(Exception):
    pass


class Drucker:
    """Alles, was das Modul von Klipper braucht. Die Uhr läuft nur beim Warten und Antippen."""

    command_error = FehlerImMakro

    def __init__(self, hoehe=lambda t: 0.0, kammer=lambda t: 50.0, **werte):
        self.t, self.hoehe, self.kammer, self.werte = 0.0, hoehe, kammer, werte
        self.befehle, self.meldungen, self.teile = [], [], {}
        self.dry_run, self.chamber_max, self.chamber_heater = False, 55.0, self
        self.teile = {"gcode": self, "d5x_kinematics": self, "probe": self}
        self.modul = ws.load_config(self)

    # config, printer, reactor, gcode, heater und probe in einem
    get_printer = get_reactor = lambda self: self
    error = FehlerImMakro

    def lookup_object(self, name, default=None):
        return self.teile.get(name, default)

    def getfloat(self, name, default, **grenzen):
        return self.werte.get(name, default)

    def register_command(self, name, func, desc=None):
        pass

    def monotonic(self):
        return self.t

    def get_temp(self, eventtime):
        return self.kammer(self.t), 50.0

    def get_status(self, eventtime):
        return {"last_z_result": self.hoehe(self.t)}

    def run_script_from_command(self, script):
        self.befehle.append(script)
        if script.startswith("_DX_WARM_ANTIPPEN"):
            self.t += 6.0

    # gcmd
    def get_float(self, name, minval=None):
        return 50.0

    def respond_info(self, text):
        self.meldungen.append(text)

    respond_raw = respond_info

    def wait_while(self, bedingung):
        while bedingung(self.t):
            self.t += 1.0


def rahmen(kammer=50.0, vorher=0.0):
    """Höhe des Betts, wenn die Kammer bei t = 0 schon warm und der Rahmen seit `vorher` Sekunden darin ist."""

    def hoehe(t):
        f = sim.WarmFrame(1.0)
        f.update(kammer, t + vorher)
        return 0.8 - f.rise()

    return hoehe


def test_wartet_bis_die_hoehe_ruhig_ist():
    d = Drucker(rahmen())
    d.modul.cmd_HOEHE(d)
    assert d.modul.result == "ruhig"
    assert 60 * 60 < d.t < 120 * 60
    ende = d.hoehe(d.t)
    assert abs(d.hoehe(d.t + 900) - ende) < 0.02  # die erste Schicht steht
    assert abs(d.hoehe(1e6) - ende) < 0.05
    assert any("Höhe ist ruhig" in m for m in d.meldungen)


def test_umkehrpunkt_ist_keine_ruhe():
    """Nach wenigen Minuten heben sich Arme und Türme auf: Zwei Messungen hintereinander sind dort gleich."""
    h = rahmen()
    proben = [(t, h(t)) for t in range(0, 3600, 180)]
    paare = [abs(a[1] - b[1]) for a, b in zip(proben, proben[1:])]
    assert min(paare[:5]) < 0.02  # so einfach geprüft wäre er sofort fertig
    for n in range(1, 13):
        m = ws.movement(proben[:n], 900.0)
        assert m is None or m > 0.02


def test_schon_warmer_drucker_wartet_nur_ein_fenster():
    d = Drucker(rahmen(vorher=4 * 3600))
    d.modul.cmd_HOEHE(d)
    assert d.modul.result == "ruhig" and d.t < 16 * 60


def test_zeitgrenze_meldet_und_druckt():
    d = Drucker(rahmen(), hoechstens_min=30.0)
    d.modul.cmd_HOEHE(d)
    assert d.modul.result == "zeitgrenze"
    assert 27 * 60 <= d.t <= 31 * 60
    assert d.meldungen[-1].startswith("!! ") and "30 min" in d.meldungen[-1]


@pytest.mark.parametrize("ende, bricht_ab", [(47.0, False), (40.0, True)])
def test_kammer_zeitgrenze(ende, bricht_ab):
    d = Drucker(kammer=lambda t: min(ende, 20 + t / 60))
    if bricht_ab:
        with pytest.raises(FehlerImMakro, match="Kammer ist nach 90 min"):
            d.modul.cmd_KAMMER(d)
        assert "TURN_OFF_HEATERS" in d.befehle
    else:
        d.modul.cmd_KAMMER(d)
        assert "Der Druck geht weiter" in d.meldungen[-1]
    assert 90 * 60 <= d.t < 91 * 60


def test_kammer_warm():
    d = Drucker(kammer=lambda t: 20 + t / 60)
    d.modul.cmd_KAMMER(d)
    assert d.t == pytest.approx(28 * 60, abs=2)


def test_alles_ueberspringen_beendet_das_warten():
    d = Drucker(rahmen())
    d.teile["d5x_instant"] = type("I", (), {"_skip_pos": 12})()
    d.modul.cmd_KAMMER(d)
    d.modul.cmd_HOEHE(d)
    assert d.t < 1.0


def test_nur_vor_dem_druck():
    d = Drucker(rahmen())
    d.modul.cmd_KAMMER(d)
    assert d.befehle[0] == "_DX_NUR_AM_START NAME=DX_WARM_KAMMER"
    d.befehle.clear()
    d.modul.cmd_HOEHE(d)
    assert d.befehle[0] == "_DX_NUR_AM_START NAME=DX_WARM_HOEHE"


def test_bett_unter_null_wird_erklaert():
    d = Drucker(rahmen())

    def lauf(script):
        if "ANTIPPEN" in script:
            raise FehlerImMakro("No trigger on probe after full movement")

    d.run_script_from_command = lauf
    with pytest.raises(FehlerImMakro, match="position_endstop"):
        d.modul.cmd_HOEHE(d)


# ------------------------------------------------------------------ PRINT_START
class Nachsicht(jinja2.ChainableUndefined):
    """Unbekannte Werte des Druckers zählen als 0."""

    def __int__(self):
        return 0

    def __float__(self):
        return 0.0

    def __round__(self, n=0):
        return 0.0


def start(modul=True, turmcheck=False, **params):
    c = configparser.RawConfigParser(strict=False)
    c.read(ROOT / "config/d5x/d5x_macros.cfg", encoding="utf-8")
    text = "\n".join(
        line.split("  #")[0]
        for line in c.get("gcode_macro PRINT_START", "gcode").splitlines()
        if not line.strip().startswith("#")
    )
    printer = {
        "d5x_kinematics": {"chamber_temp_max": 55},
        "save_variables": {
            "variables": {"d5x_cal_day": 1, "d5x_top_ok": 1},
        },
        "gcode_macro _DX_START": {"cal_days": 7},
        "gcode_macro DX_TOLERANCE": {"wait": 5},
        "bed_mesh": {"profiles": {}},
        "configfile": {"settings": {}},
        "heater_bed": {"temperature": 20},
    }
    if modul:
        printer["d5x_warmstart"] = {"kammer_ab": 40.0}
    if turmcheck:  # test_turmcheck.py
        printer.update(d5x_turmcheck={}, probe={})
        printer["bed_mesh"] = {"profiles": {"default": {}}}
        printer["configfile"] = {"settings": {"bed_mesh": {}}}
    env = jinja2.Environment(
        "{%", "%}", "{", "}", extensions=["jinja2.ext.do"], undefined=Nachsicht
    )
    werte = {"BED": "100", "EXTRUDER": "260", "TOOL": "1", **params}
    zeilen = env.from_string(text).render(params=werte, printer=printer)
    return [z.strip() for z in zeilen.splitlines() if z.strip()]


def test_start_asa_wartet_in_der_richtigen_reihenfolge():
    z = start(CHAMBER="50")
    folge = ["M141 S50.0", "DX_WARM_KAMMER S=50.0", "M190 S100.0"]
    folge += ["DX_WARM_HOEHE", "M109 S260.0"]
    stellen = [z.index(f) for f in folge]
    assert stellen == sorted(stellen)


@pytest.mark.parametrize(
    "params",
    [
        {"CHAMBER": "0"},  # PLA, PETG
        {"CHAMBER": "20"},  # Prusament PLA
        {"CHAMBER": "50", "CHAMBER_WAIT": "0"},
        {},
    ],
)
def test_start_ohne_warten(params):
    z = start(**params)
    assert not any("DX_WARM" in zeile or "M191" in zeile for zeile in z)


def test_start_ohne_modul_wie_bisher():
    assert "M191 S50.0" in start(False, CHAMBER="50", CHAMBER_WAIT="1")
    assert not any("M191" in z for z in start(False, CHAMBER="50"))


def test_simulierter_rahmen_wie_gerechnet():
    """Tabelle „Höhe der Düse beim Aufheizen“ (CFK, Kammer 55 °C): 60 min 0,32 mm, 120 min 0,41 mm, Luft 10 min."""
    f, t = sim.WarmFrame(1.0), 0.0
    soll = {30: 0.12, 60: 0.32, 90: 0.39, 120: 0.41, 240: 0.43}
    while t < 240 * 60:
        t += 10.0
        f.update(sim.AMBIENT + 35.0 * (1 - math.exp(-t / 600.0)), 10.0)
        if t % 60 == 0 and t / 60 in soll:
            assert f.rise() == pytest.approx(soll[t / 60], abs=0.02)
