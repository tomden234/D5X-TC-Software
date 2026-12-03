# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inverse dynamics: rest = weight, DT1 statics (bom.leg_forces), Newton for pure z motion, power balance,
reproduction of the CAD study DYNAMIK_v12, motor check. Uses the packaged mass model (no CAD needed)."""
import copy

import numpy as np
import pytest

from d5x_twin import Kinematics, load_machine
from d5x_twin.bom import leg_forces, motor_model
from d5x_twin.dynamics import G, Dynamics, run
from d5x_twin.massprops import Body, MassModel
from d5x_twin.planner import plan
from d5x_twin import study
from d5x_twin.machine import tilt_machine_path

TILT = tilt_machine_path()   # these tests cover the tilting bed and head (archived I1 1.1, before 2026-12-03)


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine(TILT))


@pytest.fixture(scope="module")
def dyn(kin):
    return Dynamics(kin, masses=MassModel.packaged())


def _mass(d, *prefixes):
    return sum(b.mass for k, b in d.mass.bodies.items() if k.startswith(prefixes))


def _no_friction(d):
    d = copy.copy(d)
    d.delta = dict(d.delta, friction=0.0)
    d.bed = dict(d.bed, friction=0.0)
    return d


@pytest.mark.parametrize("pose", [((0, 0, 0), (0, 0, 1), (0, 0)), ((150, -60, 120), (0.3, 0.1, 0.95), (0, 0)),
                                  ((-80, 40, 60), (0, 0, 1), (20, -10)), ((0, 100, 200), (-0.2, 0.0, 0.98), (-15, 25))])
def test_rest_forces_equal_weight(dyn, pose):
    r = dyn.static(*pose)
    assert r["ok"]
    assert r["head"]["belt_force"].sum() == pytest.approx(_mass(dyn, "head", "arm_", "carriage_") * G, rel=1e-9)
    assert r["bed"]["screw_force"].sum() == pytest.approx(_mass(dyn, "bed", "strut_", "slider_") * G, rel=1e-9)


def test_bed_matches_dt1_statics(kin, dyn):
    """Massless struts and sliders, no friction: screw forces == bom.leg_forces (DT1)."""
    bodies = dict(dyn.mass.bodies)
    for X in "ABC":
        bodies[f"strut_{X}"] = Body(f"strut_{X}", 0.0, np.zeros(3), np.zeros((3, 3)))
        bodies[f"slider_{X}"] = Body(f"slider_{X}", 0.0, np.zeros(3), np.zeros((3, 3)))
    d = _no_friction(study.with_masses(dyn, MassModel(bodies, {})))
    bed = d.mass.bodies["bed"]
    for a, b in ((0, 0), (10, 0), (0, -20), (21, 21), (-15, 25)):
        r = d.static((0, 0, 10), bed_angles=(a, b))
        bp = kin.bed.pose(a, b)
        c = bp.p + bp.R @ bed.com
        F = np.array([0, 0, -bed.mass * G])
        f, screw = leg_forces(kin, bp, F, np.cross(c, F))          # moment in N mm about the world origin
        assert r["bed"]["screw_force"] == pytest.approx(screw, rel=1e-6, abs=1e-6)
        assert r["bed"]["strut_force"] == pytest.approx(f, rel=1e-6, abs=1e-6)


def test_vertical_acceleration_newton(dyn):
    d = _no_friction(dyn)
    p = [{"p": [30, -20, 50]}, {"p": [30, -20, 250], "f": 200}]
    pl = plan(p, d.kin, {"max_accel": 4000})
    smp = pl.samples(0.01, both_sides=True)[1]
    assert smp.phase == "accel"
    r = d.at(lambda s: pl.config(0, s), smp.s, smp.sd, smp.sdd, 3)
    a = smp.sdd * 1e-3
    M = _mass(d, "head", "arm_", "carriage_")
    assert r["head"]["belt_force"].sum() == pytest.approx(M * (G + a), rel=1e-7)


def test_power_balance_along_tilting_move(dyn):
    """Sum of drive power == rate of change of kinetic + potential energy (exact Newton-Euler check)."""
    d = _no_friction(dyn)
    pl = plan([{"p": [0, 0, 50], "bed": [0, 0]}, {"p": [120, 60, 80], "bed": [12, -8], "n": [0.2, 0.1, 0.97], "f": 150}], d.kin)
    for smp in pl.samples(0.1, both_sides=True):
        r = d.at(lambda s, k=smp.move: pl.config(k, s), smp.s, smp.sd, smp.sdd, 3)
        h, b = r["head"], r["bed"]
        assert (h["belt_force"] * h["carriage_v"]).sum() == pytest.approx(h["inertial_power"], abs=1e-6)
        assert (b["screw_force"] * b["slider_v"]).sum() == pytest.approx(b["inertial_power"], abs=1e-6)


def test_reproduces_dynamik_v12(dyn):
    """Point-mass head 1.57 kg as in DYNAMIK_v12: arm tension at rest 4.9 N (bed centre) and 11.1 N (max);
    2.1 N per m/s^2, 1.8 N per N at the nozzle (DYNAMIK_v12.md, point 3)."""
    d12, info = study.dyn12_setup(dyn)
    assert info["m_eff"] == pytest.approx(1.571)
    centre = study.arm_load_study(d12, [(0, 0, 0.3)])
    assert centre["rest_max_N"] == pytest.approx(4.9, abs=0.05)
    res = study.arm_load_study(d12, study.grid())
    assert res["rest_max_N"] == pytest.approx(11.1, abs=0.1)
    assert res["per_ms2_N"] == pytest.approx(2.1, abs=0.05)
    assert res["per_N_nozzle"] == pytest.approx(1.8, abs=0.05)


def test_motor_model_matches_dt1(dyn, kin):
    mm = motor_model(kin.m.drives["delta"], "delta")
    assert dyn.delta["T_dyn"] == pytest.approx(mm["T_dyn"])
    assert dyn.delta["n_corner"] == pytest.approx(mm["n_corner"])
    mb = motor_model(kin.m.drives["bed"], "bed")
    assert dyn.bed["n_corner"] == pytest.approx(mb["n_corner"])


def test_run_reports_motor_overload(kin, dyn):
    ok = run(kin, [{"p": [0, 0, 20]}, {"p": [100, 0, 20], "f": 100}], {"dt": 0.02}, dyn)
    assert ok["ok"] and ok["peaks"]["head.utilisation"]["max"] < 1.0
    hard = run(kin, [{"p": [-150, 0, 20]}, {"p": [150, 0, 20], "f": 300}], {"dt": 0.01, "max_accel": 200000}, dyn)
    assert not hard["ok"] and hard["violations"]["motor_delta"] > 0
    assert hard["first_violation_t"]["motor_delta"] >= 0


def test_payload_adds_weight(dyn):
    r0 = dyn.static((0, 0, 10))
    r1 = dyn.at(lambda s: (np.array([0, 0, 10.0]), np.array([0, 0, 1.0]), (0.0, 0.0)), 0, 0, 0, 3,
                payload={"mass": 5.0, "com_bed": [100.0, 0.0, 50.0]})
    assert r1["bed"]["screw_force"].sum() - r0["bed"]["screw_force"].sum() == pytest.approx(5.0 * G, rel=1e-6)
    assert r1["head"]["belt_force"] == pytest.approx(r0["head"]["belt_force"])


def test_mass_model_from_parts(tmp_path, kin):
    """Lumped masses: one shared mass (INDX + tool), one per part (guide carriages), one at a named part."""
    import json

    I = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
    parts = [
        {"name": "Gelenkplatte", "body": "head", "volume": 1000.0, "com": [0, 60, 320], "inertia_unit_density": I, "bbox": [0] * 6},
        {"name": "Schlauchhalter_Kopf", "body": "head", "volume": 10.0, "com": [0, 30, 330], "inertia_unit_density": I, "bbox": [0] * 6},
        {"name": "INDX_Smart_Head", "body": "head", "volume": -1, "bbox": [-20, -20, 150, 20, 20, 250]},
        {"name": "Werkzeug_T4_am_Kopf", "body": "head", "volume": -1, "bbox": [-10, -10, 150, 10, 10, 200]},
        {"name": "Fuehrungswagen_A1", "body": "carriage_A1", "volume": -1, "bbox": [0, 0, 0, 10, 10, 10]},
        {"name": "Fuehrungswagen_Bett_A_-25", "body": "slider_A", "volume": -1, "bbox": [0, 0, 0, 10, 10, 10]},
        {"name": "Fuehrungswagen_Bett_A_25", "body": "slider_A", "volume": -1, "bbox": [0, 0, 0, 10, 10, 10]},
    ]
    p = tmp_path / "parts.json"
    p.write_text(json.dumps(parts), encoding="utf-8")
    mm = MassModel.from_parts(p, kin.m)
    head = mm.bodies["head"]
    expect = 1000 * 1.55e-3 * 1e-3 + 10 * 1.2e-6 + 0.345 + 0.150     # CFK plate, PA-CF holder, INDX+tool, supply share
    assert head.mass == pytest.approx(expect, rel=1e-6)
    assert mm.bodies["carriage_A1"].mass == pytest.approx(0.1)
    assert mm.bodies["slider_A"].mass == pytest.approx(0.2)
