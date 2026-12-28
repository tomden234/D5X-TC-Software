"""Issue 147, Punkt 15: Check vor dem Druck, verrutschten Endschalter nennen (klippy/extras/d5x_turmcheck.py)."""

import configparser
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from d5x_testlib import make_geometry_v15

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "klippy/extras"))
import d5x_turmcheck as tc  # noqa: E402

CONFIG = ROOT / "config/d5x"


def geometrie_v23():
    cfg = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#",)
    )
    cfg.read(
        [CONFIG / "printer_v15.cfg", CONFIG / "d5x_cad_v23.cfg"],
        encoding="utf-8",
    )
    kin, werte = cfg["d5x_kinematics"], {}
    for name in """towers_center tower_radius_extra carriage_joint_radius
        arm_length joint_plane_height effector_joints""".split():
        v = [float(x) for x in kin[name].split(",")]
        werte[name] = v[0] if len(v) == 1 else v
    return make_geometry_v15(werte)[1]


def geometrie_v24():
    """Form B, Gelenkmitten aus der Maßtabelle vom 23.12.2026: Wagen A -181,55/-138,94, C 0/216, Kopf A -38,97/2,5, C 0/68,
    halber Kugelabstand 34,5. Die Kugelachsen stehen auf 210/330/90 Grad, darum auch tower_angles."""
    radius = 181.55 / math.cos(math.radians(30))
    mitte_y = -138.94 + radius / 2.0
    kopf = []
    for (x, y), winkel in (
        ((-38.97, 2.5), 210.0),
        ((38.97, 2.5), 330.0),
        ((0.0, 68.0), 90.0),
    ):
        w = math.radians(winkel)
        for s in (-34.5, 34.5):
            kopf += [x - s * math.sin(w), y + s * math.cos(w)]
    return make_geometry_v15(
        {
            "tower_angles": [210.0, 330.0, 90.0],
            "towers_center": [0.0, mitte_y],
            "carriage_joint_radius": radius,
            "tower_radius_extra": [0.0, 0.0, 216.0 - mitte_y - radius],
            "carriage_joint_tangential_offset": 34.5,
            "arm_length": 465.0,
            "joint_plane_height": 164.0,
            "effector_joints": kopf,
        }
    )[1]


GEO = {"v23": geometrie_v23(), "v24": geometrie_v24()}
STELLEN = tc.points([210.0, 330.0, 90.0], 150.0)

# Gegen die Bettmitte bei 0,2 mm am Endschalter. v23: Toms Rechnung in Issue 147. v24 Form B: toleranz_v24.py auf main
# (test/d5x/messung_turmcheck_2312/muster.json). Beide rechnen unabhängig von Klipper.
MUSTER = {
    "v23": [
        [0.119, -0.055, -0.053],
        [-0.055, 0.119, -0.053],
        [-0.065, -0.065, 0.105],
    ],
    "v24": [
        [0.122, -0.062, -0.050],
        [-0.062, 0.122, -0.050],
        [-0.061, -0.061, 0.101],
    ],
}


@pytest.mark.parametrize("stand", MUSTER)
def test_muster_wie_unabhaengig_gerechnet(stand):
    for turm, soll in zip(tc.pattern(GEO[stand], STELLEN), MUSTER[stand]):
        ist = [0.2 * (z - turm[3]) for z in turm[:3]]
        assert ist == pytest.approx(soll, abs=0.002)


@pytest.mark.parametrize("stand", GEO)
@pytest.mark.parametrize("n", [0, 1, 2])
@pytest.mark.parametrize("mm", [0.2, -0.2, 0.45])
def test_jeder_turm_wird_erkannt(stand, n, mm):
    ends = [mm * (k == n) for k in range(3)]
    change = [-tc.nozzle_rise(GEO[stand], x, y, ends) for x, y in STELLEN]
    turm, gefunden, bogen = tc.judge(change, tc.pattern(GEO[stand], STELLEN))
    assert turm == n and gefunden == pytest.approx(mm, abs=0.005)
    assert abs(bogen) < 0.03


def test_alle_tuerme_gleich_ist_kein_fehler():
    turm, mm, bogen = tc.judge([-0.3] * 4, tc.pattern(GEO["v23"], STELLEN))
    assert abs(mm) < 1e-9 and abs(bogen) < 1e-9


def test_seiten():
    assert [tc.side(a) for a in (210, 330, 90)] == [
        "vorn links",
        "vorn rechts",
        "hinten",
    ]


# ------------------------------------------------------------------ Ablauf
class Fehler(Exception):
    pass


class Drucker:
    """Alles, was das Modul von Klipper braucht."""

    error = Fehler
    get_printer = get_reactor = lambda self: self

    def __init__(self, geo=GEO["v23"]):
        self.geo, self.ends, self.homed = geo, [0.0] * 3, [0.0] * 3
        self.kruemel, self.kammer = None, 0.0
        self.befehle, self.meldungen, self.werte = [], [], {}
        self.neu, self.x, self.y, self.zustand = 0, 0.0, 0.0, "printing"
        self.dry_run, self.allVariables, self.zeit = False, {}, 0.0
        rail = SimpleNamespace(
            get_homing_info=lambda: SimpleNamespace(position_endstop=1135.0)
        )
        self.head_rails = [rail] * 3
        self.print_stats = SimpleNamespace(
            get_status=lambda t: {"state": self.zustand}
        )
        self.modul = tc.load_config(self)

    def lookup_object(self, name, default=None):
        return self.print_stats if name == "print_stats" else self

    def get_kinematics(self):
        return self

    def getfloat(self, name, default, **grenzen):
        return self.werte.get(name, default)

    def register_command(self, name, func, desc=None):
        pass

    def monotonic(self):
        return self.zeit

    get_last_move_time = monotonic

    def bett(self):
        """Schiefes, gewölbtes Bett wie in der Simulation."""
        x, y = self.x, self.y
        z = 0.7 + 0.2 * (x * x + y * y) / 180.0**2 + 0.12 * x / 180.0
        z -= self.kammer * (1.0 + 0.2 * (x * x + y * y) / 150.0**2)
        if self.kruemel and math.dist(self.kruemel[:2], (x, y)) < 3.0:
            z += self.kruemel[2]
        return z - tc.nozzle_rise(self.geo, x, y, self.homed)

    def get_status(self, eventtime):
        return {"last_z_result": self.bett()}

    def run_script_from_command(self, script):
        for zeile in script.split("\n"):
            self.befehle.append(zeile)
            name, *rest = zeile.split()
            werte = dict(w.split("=", 1) for w in rest if "=" in w)
            if name == "G28":
                self.homed = list(self.ends)
            elif name == "_DX_TURM_ANTIPPEN":
                self.x, self.y = float(werte["X"]), float(werte["Y"])
                self.zeit += 3.0
            elif name == "SAVE_VARIABLE":
                self.allVariables[werte["VARIABLE"]] = eval(werte["VALUE"])

    # gcmd
    def get_int(self, name, default):
        return self.neu

    def respond_info(self, text):
        self.meldungen.append(text)

    respond_raw = respond_info

    def check(self, neu=0):
        self.neu = neu
        self.befehle.clear()
        self.meldungen.clear()
        self.run_script_from_command("G28")
        self.modul.cmd_CHECK(self)
        return self.modul.get_status(0.0)


@pytest.mark.parametrize("stand", GEO)
@pytest.mark.parametrize("n", [0, 1, 2])
def test_ablauf_nennt_den_turm(stand, n):
    d = Drucker(GEO[stand])
    assert d.check()["ergebnis"] == "neu"
    assert d.check()["ergebnis"] == "gut"
    d.ends[n] = 0.2
    s = d.check()
    assert (s["ergebnis"], s["turm"]) == ("turm", "ABC"[n])
    assert s["endschalter_mm"] == pytest.approx(0.2, abs=0.02)
    text = d.meldungen[-1]
    assert "Turm %s" % "ABC"[n] in text and "0,2 mm nach oben" in text
    assert "Schraube am Endschalter %s prüfen" % "ABC"[n] in text
    assert "Riemen" not in text
    # wieder richtig eingestellt
    d.ends[n] = 0.0
    assert d.check()["ergebnis"] == "gut"


def test_guter_drucker_kein_alarm():
    """Warme Kammer (Düse höher, Bett wirkt gewölbt) und kleine Unterschiede der Schalter."""
    d = Drucker()
    d.check()
    for kammer in (0.0, 0.2, 0.4):
        d.kammer = kammer
        for ends in ([0.03, 0.0, -0.03], [-0.03, 0.03, 0.03]):
            d.ends = ends
            assert d.check()["ergebnis"] == "gut"
            assert d.befehle.count("G28") == 1  # kein zweites Antippen


def test_kruemel_ist_kein_turm():
    d = Drucker()
    d.check()
    d.kruemel = (*STELLEN[0], 0.3)
    assert d.check()["ergebnis"] == "gut"
    assert d.befehle.count("G28") == 2  # nachgesehen, 10 mm daneben
    assert any("Schmutz" in m for m in d.meldungen)


def test_neue_werte_nach_dem_einstellen():
    d = Drucker()
    d.check()
    d.ends = [0.2, 0.0, 0.0]
    assert d.check(neu=1)["ergebnis"] == "neu"
    assert d.check()["ergebnis"] == "gut"


def test_andere_masse_verwerfen_die_alten_hoehen():
    d = Drucker()
    d.check()
    d.geo = GEO["v24"]
    assert d.check()["ergebnis"] == "neu"
    assert any("Maße der Maschine geändert" in m for m in d.meldungen)


def test_grosser_fehler_bricht_ab():
    d = Drucker()
    d.check()
    d.ends = [0.0, 0.0, 0.6]
    with pytest.raises(Fehler, match="Druck abgebrochen: Turm C"):
        d.check()
    assert d.befehle[-1] == "TURN_OFF_HEATERS"


def test_trockenlauf_tippt_nicht():
    d = Drucker()
    d.dry_run = True
    assert d.check()["ergebnis"] == ""
    assert not any("ANTIPPEN" in b for b in d.befehle)


def test_saubere_duese():
    """Im Druckstart ist die Düse schon gewischt, von Hand aufgerufen wird sie es vorher."""
    d = Drucker()
    d.check()
    assert "_DX_PROBE_READY CLEAN=0" in d.befehle
    d.zustand = "standby"
    d.check()
    assert "_DX_PROBE_READY CLEAN=1" in d.befehle


# ------------------------------------------------------------------ PRINT_START
def zeilen(**params):
    from test_warmstart import start

    return start(turmcheck=True, **params)


def test_start_prueft_vor_dem_bettnetz():
    z = zeilen()
    assert z.index("_PRIME_STATION") < z.index("DX_TURM_CHECK")
    assert z.index("DX_TURM_CHECK") < z.index("DX_CAL_CENTER")
    netz = z.index("BED_MESH_PROFILE LOAD=default")
    assert z[netz + 1].startswith("_DX_TURM_NETZ")


def test_start_ohne_check():
    assert not any("DX_TURM" in z for z in zeilen(TURM_CHECK="0"))
    from test_warmstart import start

    assert not any("DX_TURM" in z for z in start())
