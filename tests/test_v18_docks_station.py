"""DTC (5X) CAD v18/v20 im Twin: 10 Docks (Teilung 42); v20: Reinigung vorn links (phi -136), Duesen-XY-Station direkt rechts daneben (phi -111), K1/K2/K4 neu.
Prueft die Daten gegen die Kinematik des Twins (gleiche Grenzen wie fw18: Armwinkel <= 68 Grad, Wagen im Hub)."""
import math

import numpy as np
import pytest

from d5x_soak import duesen_xy
from d5x_twin import Kinematics, load_machine
from d5x_twin.moonraker_mock import MockPrinter

THETA_MAX = 68.0


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


def test_zehn_docks_teilung_42(kin):
    m = kin.m.raw
    xs = [t["dock"]["x"] for t in m["tools"]]
    assert len(m["tools"]) == 10 and m["docks"]["count"] == 10 and m["docks"]["pitch"] == 42.0
    assert xs == sorted(xs) and all(abs((b - a) - 42.0) < 1e-6 for a, b in zip(xs, xs[1:]))
    assert abs(xs[0] + xs[-1]) < 1e-6 and abs(xs[0] + 189.0) < 1e-6          # symmetrisch, T0 bei -189
    assert m["tools"][9].get("kind") == "pen" and m["tools"][8].get("kind") == "empty"   # Tom 10.12.: T0-T7 Duesen, T8 leer, T9 Stift
    assert [t.get("active", True) for t in m["tools"]] == [True] * 8 + [False, False]


def test_alle_docks_erreichbar(kin):
    for t in kin.m.raw["tools"]:
        d = t["dock"]
        hk = kin.hexa.ik((d["x"], d["y"], d["z_tip"]))
        assert hk.ok and hk.theta.max() <= THETA_MAX, (t["name"], hk.theta.max())
        assert hk.zc.max() <= kin.m.zc_max, (t["name"], hk.zc.max())


def test_station_pin_an_v20_lage_und_erreichbar(kin):
    cfg = duesen_xy.load()
    assert cfg["station"]["pin"]["center_top"] == [-97.5, -226.1, 33.0]          # CAD v20: vorn links rechts neben der Reinigung (phi -111)
    kf = duesen_xy.keyframes(cfg, (0.05, -0.04))
    assert kf[0][4] == "ueber Pin" and kf[-1][4] == "fertig"
    for _, x, y, z, _ in kf:
        hk = kin.hexa.ik((x, y, z))
        assert hk.ok and hk.theta.max() <= THETA_MAX and hk.zc.max() <= kin.m.zc_max
        assert math.hypot(x, y) > 220.0 + 5.0          # ausserhalb des Betts (R 220)


def test_station_weit_weg_von_den_docks():
    cfg = duesen_xy.load()
    pin = np.array(cfg["station"]["pin"]["center_top"])
    docks = np.array([[t["dock"]["x"], t["dock"]["y"], t["dock"]["z_tip"]] for t in load_machine().raw["tools"]])
    assert np.linalg.norm(docks - pin, axis=1).min() > 400.0


def test_reinigung_links_und_erreichbar(kin):
    cs = kin.m.raw["cleaning_station"]
    assert cs["center"][0] < -150.0 and len(cs["path"]) >= 6
    for x, y, z in cs["path"]:
        hk = kin.hexa.ik((x, y, z))
        assert hk.ok and hk.theta.max() <= THETA_MAX
        assert math.hypot(x, y) > 220.0                # neben dem Bett


def test_zehn_versaetze_und_anzeige():
    cfg = duesen_xy.load()
    off = duesen_xy.simulated_offsets(cfg, n=10, changes=10)
    assert len(off) == 10
    r = duesen_xy.simulate_check(cfg, (0.2, 0.0), (0.0, 0.0))
    assert r["status"] == "zu_gross" and r["farbe"] == "#c62828"


def test_mock_hat_zehn_heizungen():
    assert MockPrinter.N_TOOLS == 10
    assert MockPrinter._tool_heater(9) == "extruder9" and MockPrinter._tool_heater(0) == "extruder"


def test_k4_sieht_alle_docks(kin):
    cam = {c["name"]: c for c in kin.m.raw["cameras"]}["K4"]
    p, z = np.array(cam["position"]), np.array(cam["target"])
    f = (z - p) / np.linalg.norm(z - p)
    for t in kin.m.raw["tools"]:
        d = np.array([t["dock"]["x"], t["dock"]["y"], t["dock"]["z_tip"]]) - p
        ang = math.degrees(math.acos(float(d @ f) / np.linalg.norm(d)))
        assert ang < cam["hfov_deg"] / 2, (t["name"], ang)
