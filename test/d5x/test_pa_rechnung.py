# SPDX-License-Identifier: GPL-3.0-or-later
"""Pressure advance and highest flow from the force (d5x_pa_rechnung, Issue 147, 17), with a calculated nozzle.

Two kinds of nozzle: one that empties like a leaking spring with one time constant, and one like the real melt (the
force is the spring, the flow grows with a power of it). Whoever finds the advance only for the first has fitted his own
model."""

import importlib

import numpy as np
import pytest

R = importlib.import_module("klippy.extras.d5x_pa_rechnung")
DT = 0.0005
G, B = 59.0, 0.6  # force = G * flow ** B


def sweep(
    advance,
    kind="zeit",
    slow=1.9,
    fast=19.0,
    noise=20.0,
    values=np.arange(0.0, 0.081, 0.01),
    cycles=9,
    smooth=0.04,
    seed=1,
):
    """Force of a whole sweep. The motor pushes v + k dv/dt, smoothed like in Klipper."""
    blocks, forces, times, t0 = [], [], [], 0.0
    rng = np.random.default_rng(seed)
    # spring of the melt model, so that this step needs exactly `advance`
    spring = G * (fast**B - slow**B) / (advance * (fast - slow))
    pressed = advance * slow if kind == "zeit" else G * slow**B / spring
    for k in values:
        cycle = np.r_[
            np.full(int(1.0 / DT), slow), np.full(int(0.25 / DT), fast)
        ]
        v = np.r_[np.tile(cycle, cycles), np.full(int(1.0 / DT), slow)]
        t = t0 + np.arange(len(v)) * DT
        n = int(smooth / 2 / DT)
        window = np.r_[np.arange(1, n + 1), np.arange(n - 1, 0, -1)] / n**2
        padded = np.pad(v, n, mode="edge")
        moved = np.convolve(padded, window, mode="same")
        push = v + k * np.gradient(moved, DT)[n:-n]
        force = np.empty(len(v))
        for i, x in enumerate(push):
            if kind == "zeit":
                out = max(0.0, pressed) / advance
                force[i] = G * out**B
            else:
                force[i] = spring * max(0.0, pressed)
                out = (force[i] / G) ** (1 / B)
            pressed += (x - out) * DT
        up = [t0 + 1.0 + 1.25 * i for i in range(cycles)]
        blocks.append(
            {
                "pa": float(k),
                "up": up[1:],  # the first cycle still has the old value in it
                "down": [x + 0.25 for x in up[1:]],
                "end": t0 + len(v) * DT,
            }
        )
        times.append(t[::4])
        forces.append(force[::4])
        t0 += len(v) * DT
    t, f = np.concatenate(times), np.concatenate(forces)
    drift = 40.0 * np.sin(t / 40.0) + 120.0
    return t, f + drift + rng.normal(0.0, noise, len(t)), blocks


def found(advance, slow=1.9, fast=19.0, exponent=B, **kw):
    t, f, blocks = sweep(advance, slow=slow, fast=fast, **kw)
    done = [R.judge_block(t, f, b, slow, fast, exponent, 0.04) for b in blocks]
    return R.judge_advance(done, 0.08)


@pytest.mark.parametrize("kind", ["zeit", "schmelze"])
@pytest.mark.parametrize("advance", [0.02, 0.035, 0.05, 0.065])
def test_finds_the_advance_of_the_nozzle(advance, kind):
    result = found(advance, kind=kind)
    print(result)
    assert result["problem"] == ""
    assert result["pa"] == pytest.approx(advance, abs=0.003)


def test_small_flow_of_the_fine_nozzle():
    result = found(0.06, slow=0.95, fast=4.7)
    assert result["problem"] == ""
    assert result["pa"] == pytest.approx(0.06, abs=0.004)


def test_wrong_curve_of_the_nozzle_hardly_matters():
    """The right value is where nothing is left over, however the force is turned into a flow."""
    for exponent in (0.5, 0.75):
        assert found(0.04, exponent=exponent)["pa"] == pytest.approx(
            0.04, abs=0.003
        )


def test_advance_outside_of_the_test_is_not_used():
    assert found(0.11)["problem"]


def test_noise_is_not_an_advance():
    t, f, blocks = sweep(0.04)
    f = np.random.default_rng(2).normal(1500.0, 20.0, len(t))
    done = [R.judge_block(t, f, b, 1.9, 19.0, B, 0.04) for b in blocks]
    assert R.judge_advance(done, 0.08)["problem"]


def test_motor_that_ignores_the_advance_is_noticed():
    """Same step answer for every value, as if the advance never reached the motor."""
    t, f, blocks = sweep(0.04, values=np.zeros(9))
    for i, b in enumerate(blocks):
        b["pa"] = 0.01 * i
    done = [R.judge_block(t, f, b, 1.9, 19.0, B, 0.04) for b in blocks]
    assert "folgt" in R.judge_advance(done, 0.08)["problem"]


def levels(break_at=None, kind="kraft", noise=1.0):
    rng = np.random.default_rng(3)
    out = []
    for flow in np.linspace(6.0, 40.0, 14):
        lv = {
            "flow": float(flow),
            "force": G * flow**B + 20.0 + rng.normal(0.0, noise),
            "spread": 15.0,
            "drop": 0.5,
        }
        if break_at is not None and flow > break_at:
            over = flow / break_at - 1.0
            if kind == "kraft":
                lv["force"] *= 1.0 + 2.0 * over
            elif kind == "unruhe":
                lv["spread"] *= 4.0
            elif kind == "kalt":
                lv["drop"] = 5.0
            else:
                lv["force"] *= 0.6
        out.append(lv)
    return out


@pytest.mark.parametrize("kind", ["kraft", "unruhe", "kalt", "rutscht"])
def test_highest_flow_by_every_sign(kind):
    verdict = R.judge_levels(levels(25.0, kind))
    assert verdict["sign"] == kind
    # the first level above, or the second if the first is only a little above
    assert 25.0 < verdict["flow"] < 31.0
    assert verdict["curve"][1] == pytest.approx(B, abs=0.15)


def test_no_limit_within_the_test():
    verdict = R.judge_levels(levels())
    assert verdict["flow"] is None and verdict["sign"] == ""


def test_too_few_levels_give_no_verdict():
    assert R.judge_levels(levels(25.0)[:5])["curve"] is None
