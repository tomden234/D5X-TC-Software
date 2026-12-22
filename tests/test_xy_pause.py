# SPDX-License-Identifier: AGPL-3.0-or-later
"""DTC (5X) 1.5: nozzle XY check at the pin station and pauses in the playback timeline."""
import numpy as np
import pytest

from d5x_soak import timeline
from d5x_twin import Kinematics, load_machine


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


def _file(body):
    return "\n".join(["PRINT_START TOOL=0", "G1 X0 Y0 Z0.4 F6000", "G1 X20 Y0 E1", *body, "G1 X0 Y10 E1", "PRINT_END"])


def _labels(t):
    return [s["label"] for s in t.steps]


def _inside(kin, t, word):
    for i, s in enumerate(t.step[:-1]):
        if word in t.steps[s]["label"]:
            for f in (0.0, 0.5, 1.0):
                r = kin.hexa.ik(t.P[i] + (t.P[i + 1] - t.P[i]) * f)
                assert r.ok and kin.m.zc_min <= r.zc.min() and r.zc.max() <= kin.m.zc_max and r.theta.max() <= kin.m.theta_max


def test_no_check_in_the_middle_of_a_print_by_default():
    """Tom 22.12. (Issue 66, A3): calibrate only before a print."""
    assert timeline.XY_EVERY == 0


def test_auto_check_after_every_tenth_change(kin, monkeypatch):
    monkeypatch.setattr(timeline, "XY_EVERY", 10)
    body = []
    for k in range(1, 22):                                   # 21 changes: checks after the 10th and the 20th
        body += [f"T{k % 4}", f"G1 X{k} Y5 E1"]
    t = timeline.build(_file(body), kin)
    auto = [x for x in _labels(t) if x.startswith("Düsen-XY-Prüfung") and "automatisch nach 10 Wechseln" in x and x.endswith("antasten (Z, +X, −X, +Y, −Y)")]
    assert len(auto) == 2
    assert "T2" in auto[0] and "T0" in auto[1]               # the tool just picked: change 10 -> T2, change 20 -> T0
    _inside(kin, t, "Düsen-XY-Prüfung")
    assert np.all(np.diff(t.t1) >= -1e-9)


def test_check_in_the_file_resets_the_counter(kin):
    body = []
    for k in range(1, 10):
        body += [f"T{k % 3}", f"G1 X{k} Y5 E1"]
    body += ["NOZZLE_XY_CHECK T=cur"]
    for k in range(1, 6):
        body += [f"T{k % 3}", f"G1 X{k} Y6 E1"]
    t = timeline.build(_file(body), kin)
    checks = [x for x in _labels(t) if x.startswith("Düsen-XY-Prüfung") and x.endswith("antasten (Z, +X, −X, +Y, −Y)")]
    assert len(checks) == 1 and "automatisch" not in checks[0]


def test_check_all_and_eddy(kin):
    t = timeline.build(_file(["NOZZLE_XY_CHECK T=all", "D5X_EDDY_CHECK"]), kin)
    pin = [x for x in _labels(t) if x.endswith("Pin antasten (Z, +X, −X, +Y, −Y)")]
    assert [x.split(":")[0] for x in pin] == [f"Düsen-XY-Prüfung T{k}" for k in (0, 1, 2, 3, 6, 7, 8, 9)]   # T4 empty, T5 pen
    assert any("Spule (Wirbelstrom)" in x for x in _labels(t))
    _inside(kin, t, "Düsen-XY-Prüfung")


def test_calibrate_is_not_a_print_step(kin):
    t = timeline.build(_file(["NOZZLE_XY_CHECK CALIBRATE=1"]), kin)
    assert not any(x.startswith("Düsen-XY-Prüfung") for x in _labels(t))


@pytest.mark.parametrize("cmd, word", [("PAUSE", "Pause"), ("M600", "Filamentwechsel (M600)")])
def test_pause_in_the_file_parks_and_returns(kin, cmd, word):
    t = timeline.build(_file([cmd]), kin)
    labels = _labels(t)
    i = labels.index(f"{word}: Kopf anheben und parken")
    assert labels[i + 1].startswith(f"{word}: wartet auf Fortsetzen")
    assert "Zurück zum Druckteil" in labels[i + 2:]
    _inside(kin, t, word)
