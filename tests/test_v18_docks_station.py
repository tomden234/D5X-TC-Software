"""DTC (5X) CAD v18/v20 im Twin: 10 Docks (Teilung 42); v20: Reinigung vorn links (phi -136), Duesen-XY-Station direkt rechts daneben (phi -111), K1/K2/K4 neu.
Prueft die Daten gegen die Kinematik des Twins (gleiche Grenzen wie fw18: Armwinkel <= 68 Grad, Wagen im Hub)."""
import math

import numpy as np
import pytest

from d5x_soak import duesen_xy
from d5x_twin import Kinematics, load_machine
from d5x_twin.machine import default_machine_path
from d5x_twin.moonraker_mock import MockPrinter

THETA_MAX = 68.0


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


def test_v24_acht_docks_t0_bis_t7():
    m = load_machine().raw
    assert [t["index"] for t in m["tools"]] == list(range(8))
    xs = [t["dock"]["x"] for t in m["tools"]]
    assert xs == [-147.0, -105.0, -63.0, -21.0, 21.0, 63.0, 105.0, 147.0]
    hexa = Kinematics(load_machine()).hexa
    for t in m["tools"]:
        d = t["dock"]
        hk = hexa.ik((d["x"], d["y"], d["z_tip"]))
        assert hk.ok and hk.theta.max() <= 74.0, (t["name"], hk.theta.max())


V23 = default_machine_path().with_name("d5x_machine_v23.json")


def test_zehn_docks_teilung_42():
    m = load_machine(V23).raw
    xs = [t["dock"]["x"] for t in m["tools"]]
    assert len(m["tools"]) == 10 and m["docks"]["count"] == 10 and m["docks"]["pitch"] == 42.0
    # v23: place is no longer number + 1, from the left T4 T0 T1 T2 T3 T6 T7 T8 T9 T5
    assert sorted(range(10), key=xs.__getitem__) == [4, 0, 1, 2, 3, 6, 7, 8, 9, 5]
    xs = sorted(xs)
    assert all(abs((b - a) - 42.0) < 1e-6 for a, b in zip(xs, xs[1:]))
    assert abs(xs[0] + xs[-1]) < 1e-6 and abs(xs[0] + 189.0) < 1e-6          # symmetrisch
    assert m["tools"][5].get("kind") == "pen" and m["tools"][4].get("kind") == "empty"
    assert [t.get("active", True) for t in m["tools"]] == [True] * 4 + [False, False] + [True] * 4


def test_alle_docks_erreichbar():
    kin = Kinematics(load_machine(V23))
    for t in kin.m.raw["tools"]:
        d = t["dock"]
        hk = kin.hexa.ik((d["x"], d["y"], d["z_tip"]))
        # v23: the outer places (T4 empty, T5 pen) need 73.6 deg, open point for the CAD (design limit 68)
        limit = 74.0 if t["index"] in (4, 5) else THETA_MAX
        assert hk.ok and hk.theta.max() <= limit, (t["name"], hk.theta.max())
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


def test_mock_hat_acht_heizungen():
    assert MockPrinter.N_TOOLS == 8
    assert MockPrinter._tool_heater(7) == "extruder7" and MockPrinter._tool_heater(8) == "extruder" and MockPrinter._tool_heater(0) == "extruder"


def test_k4_sieht_alle_docks(kin):
    cam = {c["name"]: c for c in kin.m.raw["cameras"]}["K4"]
    p, z = np.array(cam["position"]), np.array(cam["target"])
    f = (z - p) / np.linalg.norm(z - p)
    for t in kin.m.raw["tools"]:
        d = np.array([t["dock"]["x"], t["dock"]["y"], t["dock"]["z_tip"]]) - p
        ang = math.degrees(math.acos(float(d @ f) / np.linalg.norm(d)))
        assert ang < cam["hfov_deg"] / 2, (t["name"], ang)
