# SPDX-License-Identifier: AGPL-3.0-or-later
"""Uebersprungene Teile werden nicht mehr abgefahren (Hendrik 18.12.2026): nach EXCLUDE_OBJECT faehrt der Kopf im Twin
nicht mehr durch die restlichen Bahnen des Teils, sondern direkt zum naechsten Teil, wie Klipper."""
import numpy as np
import pytest

from d5x_soak import skip, timeline
from d5x_twin import load_machine
from d5x_twin.kinematics import Kinematics


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


def gcode():
    out = ["G90", "M83", "G28", "T1", "EXCLUDE_OBJECT_DEFINE NAME=A CENTER=-40,0 POLYGON=[[-50,-10],[-30,-10],[-30,10],[-50,10]]",
           "EXCLUDE_OBJECT_DEFINE NAME=B CENTER=40,0 POLYGON=[[30,-10],[50,-10],[50,10],[30,10]]"]
    for k in range(1, 21):
        z = 0.2 * k
        out.append(f"G1 Z{z:.2f} F3000")
        for name, x in (("A", -40), ("B", 40)):
            out += [f"EXCLUDE_OBJECT_START NAME={name}", f"G0 X{x - 9} Y-9 F9000"]
            for px, py in ((x + 9, -9), (x + 9, 9), (x - 9, 9), (x - 9, -9)):
                out.append(f"G1 X{px} Y{py} E0.5 F3000")
            out.append(f"EXCLUDE_OBJECT_END NAME={name}")
    return "\n".join(out) + "\n"


@pytest.fixture(scope="module")
def tl(kin):
    return timeline.build(gcode(), kin)


def test_blocks_recorded(tl):
    assert len(tl.obj_segs["A"]) == 20 and len(tl.obj_segs["B"]) == 20
    a, b = tl.obj_segs["B"][0]
    assert b > a


def test_skip_cuts_rest_of_part(kin, tl):
    a10 = tl.obj_segs["B"][10][0]                       # in layer 11, before B is printed
    t = float(tl.t1[a10 - 2])
    new = skip.without(tl, kin, ["B"], t)
    assert new is not None and new.duration < tl.duration - 1.0
    # vorher gleich: bis t dieselben Zeiten und Punkte
    k = int(np.searchsorted(tl.t1, t))
    assert np.allclose(new.t1[:k], tl.t1[:k]) and np.allclose(new.P[:k + 1], tl.P[:k + 1])
    # danach keine Druckbahn mehr im Teil B, Teil A wird weiter gedruckt
    later = new.path[new.path[:, 6] >= k]
    in_b = (later[:, 3] > 29) & (later[:, 3] < 51)
    in_a = (later[:, 3] > -51) & (later[:, 3] < -29)
    assert not in_b.any() and in_a.sum() >= 9 * 4
    assert any(s["label"].startswith("Teil übersprungen") for s in new.steps)
    # Teil A behaelt seine Bloecke, B hat nur noch die schon gedruckten
    assert len(new.obj_segs["A"]) == 20 and len(new.obj_segs["B"]) <= 11


def test_skip_nothing_left(kin, tl):
    assert skip.without(tl, kin, ["B"], tl.duration) is None
    assert skip.without(tl, kin, ["GIBTESNICHT"], 0.0) is None
