# SPDX-License-Identifier: AGPL-3.0-or-later
"""d5x_cad_v25.cfg: CAD joint centres, 8 nozzle docks and the pen row S0..S7 are reachable and driven."""

import pytest
import test_cad_v24
from d5x_testlib import make_geometry_v15
from test_cad_v24 import BASE, configparser, macro


def read(*files):
    cfg = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#",)
    )
    cfg.read([BASE / f for f in files], encoding="utf-8")
    return cfg


def floats(text):
    return [float(v) for v in text.replace("\n", " ").strip("[] ").split(",")]


def geometry(**extra):
    kin = read("d5x_cad_v25.cfg")["d5x_kinematics"]
    params = {}
    for n in kin:
        v = floats(kin[n])
        params[n] = v[0] if len(v) == 1 else v
    params.update(extra)
    return make_geometry_v15(params)


def test_v25_joint_centres_like_the_cad():
    mod, geo = geometry()
    xy = mod.carriage_xy(geo.params)
    mid = [
        ((xy[4 * k] + xy[4 * k + 2]) / 2, (xy[4 * k + 1] + xy[4 * k + 3]) / 2)
        for k in range(3)
    ]
    for got, want in zip(
        mid, [(-181.55, -102.44), (181.55, -102.44), (0.0, 216.0)]
    ):
        assert got == pytest.approx(want, abs=0.02)


def test_v25_drive_pulleys_have_18_teeth():
    cfg = read("printer_v15.cfg", "d5x_cad_v25.cfg")
    for t in "abc":
        assert float(cfg["stepper_" + t]["rotation_distance"]) == 54  # 18 * AT3


def test_v25_docks_pen_row_and_station_are_reachable():
    mod, geo = geometry(carriage_cone_limit=45)  # like printer_sim.cfg
    tc = read("d5x_cad_v25.cfg")["gcode_macro _TOOLCHANGE"]
    xs, y = floats(tc["variable_pen_xs"]), float(tc["variable_dock_y"])
    via = float(tc["variable_pen_via_y"])
    bad = []
    for z in (float(tc["variable_dock_z"]), float(tc["variable_pen_z"])):
        for x in xs:
            for yy in (y, via, y + 125.0):
                bits = geo.check_pose(
                    geo.pose7(x, yy, z, 0, 0, 0, 0), mod.CF_AMPLIFICATION
                )[0]
                if bits:
                    bad.append((x, yy, z, mod.violation_codes(bits)))
    for x, yy in ((-198.5, -148.6), (-158.9, -189.6)):  # wipe station at z 5
        bits = geo.check_pose(
            geo.pose7(x, yy, 5.0, 0, 0, 0, 0), mod.CF_AMPLIFICATION
        )[0]
        if bits:
            bad.append((x, yy, 5.0, mod.violation_codes(bits)))
    assert not bad


def v25_macro(name, saved, **kw):
    """macro() of the v24 test, with the v25 config instead of the v24 one."""
    old = test_cad_v24.BASE

    class Base(type(old)):
        def __truediv__(self, other):
            return old / (
                "d5x_cad_v25.cfg" if other == "d5x_cad_v24.cfg" else other
            )

    test_cad_v24.BASE = Base(old)
    try:
        return macro(name, saved, **kw)
    finally:
        test_cad_v24.BASE = old


def test_v25_pen_comes_from_its_own_row():
    out = v25_macro("_TOOLCHANGE", {"d5x_pen_s": 2}, tool=2, T="8")
    assert "G1 X-63.0 Y-271.0 F1200" in out and "G1 Z285.0" in out
    assert "G1 X-63.0 Y-161.0" in out
    # the nozzle with the same number stays usable
    v25_macro("_TOOLCHANGE", {"d5x_pen_s": 2}, tool=0, T="2")


def test_v25_every_pen_can_be_chosen_without_a_nozzle_dock():
    for n in (0, 7):
        assert "_DX_PEN_WAEHLEN S=%d" % n in v25_macro("DX_STIFT", {}, S=str(n))
    out = v25_macro("DX_PEN_SLOT", {}, S="1", SLOT="-1", CONFIRM="1")
    assert "SAVE_VARIABLE" not in out


def test_v25_goes_down_before_it_goes_sideways_from_home_height():
    out = v25_macro(
        "_TOOLCHANGE", {"dx_tool_docked": 1}, tool=4, T="2", at_z=538.0
    )
    lines = [
        line.strip()
        for line in out.splitlines()
        if line.strip().startswith("G1")
    ]
    assert lines[0].startswith("G1 Z505.0")
