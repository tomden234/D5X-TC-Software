# DTC: the example printer.cfg only uses options the D5X code knows
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
import configparser
import json
import re

from d5x_testlib import ROOT, geometry_module

SRC = [
    ROOT / "klippy" / "kinematics" / "d5x.py",
    ROOT / "klippy" / "extras" / "d5x_kinematics.py",
]


def known_options():
    names = set(geometry_module().DEFAULTS)
    for path in SRC:
        text = path.read_text(encoding="utf-8")
        names |= set(
            re.findall(
                r'\.get(?:float|int|boolean|choice)?\(\s*"([a-z0-9_]+)"', text
            )
        )
        names |= set(re.findall(r'_floatlist\(cfg, "([a-z0-9_]+)"', text))
    names |= {"tool_offset_t%d" % t for t in range(10)}
    return names


def read_cfg(path):
    cp = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#", ";")
    )
    cp.read(path, encoding="utf-8")
    return cp


def test_example_printer_cfg_options_known():
    cp = read_cfg(ROOT / "config" / "d5x" / "printer.cfg")
    unknown = sorted(set(cp.options("d5x_kinematics")) - known_options())
    assert not unknown, unknown


def _check_matches(cfg_name, D):
    cp = read_cfg(ROOT / "config" / "d5x" / cfg_name)
    sec = dict(cp.items("d5x_kinematics"))
    for key, val in D.items():
        if key not in sec or key.startswith("head_hull"):
            continue
        cfg_vals = [
            float(v)
            for v in sec[key].replace("\n", ",").split(",")
            if v.strip()
        ]
        ref = val if isinstance(val, list) else [val]
        assert len(cfg_vals) == len(ref), key
        assert max(abs(a - b) for a, b in zip(cfg_vals, ref)) < 1e-9, key


def test_example_matches_v12_params():
    """printer.cfg (archived v12 example) = explicit v12 parameters"""
    from v12_params import V12_PARAMS

    _check_matches("printer.cfg", V12_PARAMS)


def test_v15_cfg_matches_defaults():
    """printer_v15.cfg geometry = defaults of d5x_geometry.py (CAD v15)"""
    _check_matches("printer_v15.cfg", geometry_module().DEFAULTS)


def test_v15_cfg():
    cp = read_cfg(ROOT / "config" / "d5x" / "printer_v15.cfg")
    assert not sorted(set(cp.options("d5x_kinematics")) - known_options())
    assert cp.get("d5x_kinematics", "carriage_count") == "3"
    assert cp.get("d5x_kinematics", "head_tilt_enabled") == "False"
    assert cp.get("d5x_kinematics", "bed_kinematics") == "fixed"
    assert float(cp.get("printer", "max_accel")) == 18000
    assert float(cp.get("d5x_kinematics", "effector_cone_limit")) == 57
    names = sorted(x for x in cp.sections() if x.startswith("stepper_"))
    assert names == ["stepper_a", "stepper_b", "stepper_c"]
    for n in names:
        assert float(cp.get(n, "rotation_distance")) == 66
        assert float(cp.get(n, "position_endstop")) <= 1266
    hull = ROOT / "config" / "d5x" / cp.get("d5x_kinematics", "head_hull_file")
    assert hull.exists()


def test_test_config_options_known():
    cp = read_cfg(ROOT / "test" / "klippy" / "d5x.cfg")
    assert not sorted(set(cp.options("d5x_kinematics")) - known_options())


def test_head_hull_file():
    data = json.loads(
        (ROOT / "config" / "d5x" / "head_hull_v12.json").read_text(
            encoding="utf-8"
        )
    )
    pts = data["points"]
    assert 100 < len(pts) <= 1024  # D5X_HULL_MAX in kin_d5x.c
    assert min(p[2] for p in pts) >= 3.0  # nozzle zone left out


def test_delta_fest_cfg():
    """2026-12-03: fixed bed, level head, no bed steppers, I1 1.2 planner limits."""
    cp = read_cfg(ROOT / "config" / "d5x" / "printer_delta_fest.cfg")
    assert not sorted(set(cp.options("d5x_kinematics")) - known_options())
    assert cp.get("d5x_kinematics", "bed_kinematics") == "fixed"
    assert cp.get("d5x_kinematics", "head_tilt_enabled") == "False"
    assert not [s for s in cp.sections() if s.startswith("stepper_bed")]
    assert float(cp.get("printer", "max_velocity")) == 1000
    assert (
        len(
            [
                s
                for s in cp.sections()
                if s.startswith("stepper_") and not s.startswith("stepper_bed")
            ]
        )
        == 6
    )
    assert cp.get("d5x_kinematics", "carriage_count") == "6"
