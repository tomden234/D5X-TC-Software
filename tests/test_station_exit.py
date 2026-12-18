# SPDX-License-Identifier: AGPL-3.0-or-later
"""Frage 8 (Hendrik 18.12.): aus der Reinigungsstation (CAD v21 Bau 7, y -149..-190) nur senkrecht heraus, erst dann
seitlich. Die alte Regel pruefte y < -240 (Station von CAD v18) und liess den Kopf schraeg durch Wischer und Lippe."""
import pytest

from d5x_soak import timeline
from d5x_twin import load_machine
from d5x_twin.kinematics import Kinematics


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


@pytest.fixture(scope="module")
def b(kin):
    return timeline.Builder(kin)


def test_station_is_bau7(b):
    assert b.station[-1][2] >= timeline.STATION_CLEAR_Z           # der Wischweg selbst endet schon senkrecht oben
    ys = [p[1] for p in b.station]
    assert b.station and max(ys) < -140 and min(ys) > -200       # Bau 7, nicht mehr y < -240


def test_leave_station_goes_up_first(kin):
    b = timeline.Builder(kin)
    b.tool = 3
    b.pos = b.station[-2]                       # letzter Wischpunkt, Duese noch auf Wischhoehe (z. B. Pause mitten im Wischen)
    assert b.at_station()
    n = len(b.P)
    b.leave_station((0.0, -120.0, 20.0))
    first = b.P[n]
    assert first[0] == pytest.approx(b.station[-2][0]) and first[1] == pytest.approx(b.station[-2][1])
    assert first[2] >= timeline.STATION_CLEAR_Z
    assert b.P[-1][:2] == (0.0, -120.0)


def test_leave_station_elsewhere_unchanged(kin):
    b = timeline.Builder(kin)
    b.pos = (50.0, 20.0, 10.0)
    assert not b.at_station()
    n = len(b.P)
    b.leave_station()
    assert len(b.P) == n                        # nicht an der Station: keine Fahrt
