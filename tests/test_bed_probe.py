# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bed probing of the phantom printer: only the print area, like Klipper's BED_MESH_CALIBRATE ADAPTIVE=1 on a round bed."""
from __future__ import annotations

import math

import pytest

from d5x_soak import timeline
from d5x_twin import load_machine
from d5x_twin.kinematics import Kinematics


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


def square(cx, cy, size, define=True):
    """A file that prints the outline of one square, with or without the object definition of the slicer."""
    h = size / 2
    c = [(cx - h, cy - h), (cx + h, cy - h), (cx + h, cy + h), (cx - h, cy + h), (cx - h, cy - h)]
    poly = ",".join(f"[{x},{y}]" for x, y in c)
    head = [f"EXCLUDE_OBJECT_DEFINE NAME=cube.stl_id_0_copy_0 CENTER={cx},{cy} POLYGON=[{poly}]"] if define else []
    body = [f"G1 X{c[0][0]} Y{c[0][1]} Z0.2 F6000"] + [f"G1 X{x} Y{y} E1" for x, y in c[1:]]
    return "\n".join(["G90", "M83", *head, "PRINT_START TOOL=0", *body, "PRINT_END"])


def mesh_of(t):
    """The probe points of the bed mesh (the offset calibration and the first touch in the bed centre come before)."""
    labels = [s["label"] for s in t.steps if s["label"].startswith("Bettmessung") and ": Punkt " in s["label"]]
    return [(p[1], p[2]) for p in t.probes[len(t.cal_tools) + 1:]], labels


@pytest.mark.parametrize("define", [True, False])
def test_small_centred_cube_gets_five_points_around_it(kin, define):
    pts, labels = mesh_of(timeline.build(square(0, 0, 20, define), kin))
    assert len(pts) == 5 == len(labels)
    assert labels[1] == "Bettmessung (nur Druckbereich): Punkt 2/5"
    r = math.hypot(30, 30) / 2                                        # half diagonal of the box with 5 mm margin
    assert all(math.hypot(x, y) <= r + 1e-9 for x, y in pts) and (0.0, 0.0) in pts
    assert max(x for x, _ in pts) >= 15 and min(y for _, y in pts) <= -15


def test_larger_part_gets_more_points(kin):
    pts, labels = mesh_of(timeline.build(square(0, 0, 150), kin))
    assert len(pts) == len(labels) == 13                              # 5 x 5 without the corners
    assert all(math.hypot(x, y) <= math.hypot(160, 160) / 2 + 1e-9 for x, y in pts)


@pytest.mark.parametrize("cx, size", [(0, 250), (150, 40)])          # too large, or too close to the rim
def test_full_bed_when_the_adapted_circle_does_not_fit(kin, cx, size):
    pts, labels = mesh_of(timeline.build(square(cx, 0, size), kin))
    assert len(pts) == 29 and labels[-1] == "Bettmessung: Punkt 29/29"
    assert all(math.hypot(x, y) <= 180 + 1e-9 for x, y in pts)
    assert {(-180.0, 0.0), (180.0, 0.0), (0.0, -180.0), (0.0, 180.0)} <= set(pts)


def test_off_centre_part_is_probed_where_it_is(kin):
    pts, _ = mesh_of(timeline.build(square(70, -50, 20), kin))
    assert len(pts) == 5 and (70.0, -50.0) in pts
    assert all(math.hypot(x - 70, y + 50) <= math.hypot(30, 30) / 2 + 1e-9 for x, y in pts)


def test_area_takes_the_polygons_before_the_moves():
    lines = ["EXCLUDE_OBJECT_DEFINE NAME=A POLYGON=[[-10,-10],[10,-10],[10,10],[-10,-10]]",
             "EXCLUDE_OBJECT_DEFINE NAME=B CENTER=40,40 POLYGON=[[30,30],[50,30],[50,50],[30,30]]",
             "PRINT_START", "G1 X100 Y100", "G1 X120 Y100 E1"]
    assert timeline.print_area(lines) == (-10, -10, 50, 50)


def test_area_from_extruding_moves_only():
    lines = ["G1 X-100 Y0", "G1 X-90 Y0 E1",                          # before PRINT_START: not printed
             "PRINT_START", "G90", "M82", "G92 E0", "G1 X10 Y10 F6000", "G1 X20 Y10 E1", "G1 X20 Y30 E2",
             "G1 X150 Y150", "G1 E1.2", "G91", "M83", "G1 X-5 Y0 E0.5"]
    assert timeline.print_area(lines) == (10, 10, 150, 150)
    assert timeline.print_area(lines[:-1]) == (10, 10, 20, 30)        # travel and retract do not count
    assert timeline.print_area(["PRINT_START", "G1 X5 Y5"]) is None
    assert len(timeline.mesh_points(None)[0]) == 29


def test_brim_supports_and_prime_tower_are_probed_too():
    """The slicer gives the first layer as PRINT_MIN/PRINT_MAX; the object polygons alone would miss the tower."""
    lines = ["EXCLUDE_OBJECT_DEFINE NAME=A POLYGON=[[-10,-10],[10,-10],[10,10],[-10,-10]]",
             "PRINT_START TOOL=0 PRINT_MIN=-18.5,-18 PRINT_MAX=75,22.25", "G1 X0 Y0", "G1 X5 Y0 E1"]
    assert timeline.print_area(lines) == (-18.5, -18, 75, 22.25)
