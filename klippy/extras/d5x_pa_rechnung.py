# DTC: pressure advance and highest flow of a nozzle from the force at the head (Issue 147, 17). Only the arithmetic,
# d5x_druckausgleich.py moves the printer.
#
# Origin: INDX_auto_PA (github.com/oliv2776/INDX_auto_PA, commit 47a925ce16933bcdfedd7c42f0b7a86ed41456c6,
# AGPL-3.0-or-later, Copyright (C) 2026 INDX_auto_PA contributors). Taken from there and adapted:
#   fit_exp_step, median_ci90      klipper_extras/indx_auto_pa/analysis.py
#   fit_power_law, judge_levels    klipper_extras/indx_auto_pa/flow.py
# INDX_auto_PA itself builds on PrusaPATuner of CNC Kitchen (github.com/CNCKitchen/PrusaPATuner, AGPL-3.0: signed areas,
# markers of the highest flow) and on the exponential step response from the Klipper forum (load cell PA thread).
#
# Different here: the force is turned into a flow first, with the curve of the nozzle that the flow test has just
# measured. Then the area under a step is filament, not grams: what still comes out after the motor has slowed down is
# exactly what was squeezed together. The right pressure advance is the one where nothing is left over.
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: AGPL-3.0-or-later
import math

import numpy as np

# time constant of the exponential fit, s
TAU_MIN, TAU_MAX = 0.002, 0.4
EXP_MIN_R2 = 0.6
EXP_MIN_STEP = 0.15  # of the whole step; less says nothing (the right advance leaves no step)
# highest flow: signs that the nozzle does not melt fast enough any more
FIT_LEVELS = 5  # the lowest ones make the curve
FRICTION_MAX = 80.0  # g
N_SIGMA, REL_TOL = 4.0, 0.10  # force above the curve
VAR_FACTOR = 3.0  # force unsteady
COLLAPSE = 0.15  # force falls: the motor grinds
TEMP_DROP = 3.0  # C below the target
DERATE = 0.15  # stay below the first sign by this much


def fit_exp_step(t, y):
    """Least squares y = A + B exp(-t / tau) + D t. Returns (tau, B, r2) or None if no time constant shows."""
    t = np.asarray(t, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(t) < 12:
        return None
    t = t - t[0]
    high = min(TAU_MAX, 2.0 * float(t[-1]))
    if high <= TAU_MIN:
        return None

    def solve(tau):
        x = np.column_stack((np.ones_like(t), np.exp(-t / tau), t))
        coef = np.linalg.lstsq(x, y, rcond=None)[0]
        return float(np.sum((x @ coef - y) ** 2)), float(coef[1])

    taus = np.geomspace(TAU_MIN, high, 40)
    sse = np.array([solve(tau)[0] for tau in taus])
    i = int(np.argmin(sse))
    if i in (0, len(taus) - 1):
        return None
    a, b, _ = np.polyfit(np.log(taus[i - 1 : i + 2]), sse[i - 1 : i + 2], 2)
    tau = float(taus[i])
    if a > 0:
        tau = math.exp(
            min(
                max(-b / (2.0 * a), math.log(taus[i - 1])),
                math.log(taus[i + 1]),
            )
        )
    rest, step = solve(tau)
    total = float(np.sum((y - np.mean(y)) ** 2))
    return tau, step, 1.0 - rest / total if total > 0 else 0.0


def median_ci90(values):
    """(median, low, high): 90 % interval of the median from the ranks, without assuming a distribution."""
    v = np.sort(np.asarray(values, dtype=float))
    n = len(v)
    if not n:
        return None
    half = 1.645 * math.sqrt(n) / 2.0
    low = max(0, int(math.floor(n / 2.0 - half)))
    high = min(n - 1, int(math.ceil(n / 2.0 + half)) - 1)
    return float(np.median(v)), float(v[low]), float(v[max(low, high)])


def fit_power_law(q, f):
    """F = a Q^b + c, returns (a, b, c, spread of the residuals). c is the friction of the filament: with a zero before
    every level it is small and never negative, left free it takes over the job of b."""
    q = np.asarray(q, dtype=float)
    f = np.asarray(f, dtype=float)
    best = None
    for b in np.linspace(0.2, 1.5, 131):
        x = np.column_stack((q**b, np.ones_like(q)))
        coef = np.linalg.lstsq(x, f, rcond=None)[0]
        if not 0.0 <= coef[1] <= FRICTION_MAX:
            c = min(max(coef[1], 0.0), FRICTION_MAX)
            coef = np.array(
                [np.dot(x[:, 0], f - c) / np.dot(x[:, 0], x[:, 0]), c]
            )
        sse = float(np.sum((x @ coef - f) ** 2))
        if coef[0] > 0 and (best is None or sse < best[0]):
            best = (sse, float(coef[0]), float(b), float(coef[1]))
    if best is None:
        return None
    sse, a, b, c = best
    return a, b, c, math.sqrt(sse / max(1, len(q) - 3))


def judge_levels(levels):
    """levels: dicts with flow (mm3/s, rising), force (g, positive), spread (g) and drop (C below the target).

    Returns {"flow": first flow that is too much or None, "sign": why, "curve": (a, b, c)}. "curve" is None as long as
    there are too few levels. Works during the test too: call it after every level."""
    result = {"flow": None, "sign": "", "curve": None}
    if len(levels) <= FIT_LEVELS:
        return result
    q = np.array([lv["flow"] for lv in levels])
    force = np.array([lv["force"] for lv in levels])
    low = slice(0, FIT_LEVELS)
    fit = fit_power_law(q[low], force[low])
    signs = []
    if fit is not None:
        a, b, c, spread = fit
        result["curve"] = (a, b, c)
        curve = a * q**b + c
        above = force - curve > np.maximum(N_SIGMA * spread, REL_TOL * curve)
        for i in range(FIT_LEVELS, len(levels) - 1):
            if above[i] and above[i + 1]:
                signs.append((float(q[i]), "kraft"))
                break
    quiet = float(np.median([lv["spread"] for lv in levels[low]]))
    for lv in levels[FIT_LEVELS:]:
        if lv["spread"] > VAR_FACTOR * quiet:
            signs.append((lv["flow"], "unruhe"))
            break
    for lv in levels:
        if lv["drop"] >= TEMP_DROP:
            signs.append((lv["flow"], "kalt"))
            break
    peak = int(np.argmax(force))
    for i in range(peak + 1, len(levels)):
        if force[i] < (1.0 - COLLAPSE) * force[peak]:
            signs.append((float(q[i]), "rutscht"))
            break
    if signs:
        result["flow"], result["sign"] = min(signs)
    return result


def _area(t, y):
    return float(np.sum((y[1:] + y[:-1]) * np.diff(t)) / 2.0)


def _between(t, start, end):
    return slice(*np.searchsorted(t, (start, end)))


def judge_block(t, force, block, slow, fast, exponent, smooth):
    """One pressure advance value: block = {"pa": k, "up": [times], "down": [times], "end": time}, force positive.

    The force becomes a flow with F = a Q^exponent + c; a and c come from the two plateaus of this block, so a slow drift
    of the load cell does not matter. Returns {"pa", "rest": [s of advance still missing, per cycle], "tau": [...]}"""
    out = {"pa": block["pa"], "rest": [], "tau": []}
    half = smooth / 2.0 + 0.002
    ups, downs = block["up"], block["down"]
    ends = list(ups[1:]) + [block["end"]]
    low = [
        force[_between(t, up - 0.4 * (up - down), up - half)]
        for up, down in zip(ends, downs)
    ]
    high = [
        force[_between(t, down - 0.4 * (down - up), down - half)]
        for up, down in zip(ups, downs)
    ]
    if any(len(part) < 4 for part in low + high):
        return out
    f_low = float(np.mean(np.concatenate(low)))
    f_high = float(np.mean(np.concatenate(high)))
    if f_high - f_low < 20.0:
        return out
    a = (f_high - f_low) / (fast**exponent - slow**exponent)
    c = f_low - a * slow**exponent
    flow = np.maximum((force - c) / a, 0.0) ** (1.0 / exponent)
    step = fast - slow
    for up, down, end in zip(ups, downs, ends):
        # what comes out after the motor went slow, against the flow at the end of the slow part
        part = _between(t, down - half, end - half)
        settled = _between(t, end - 0.4 * (end - down), end - half)
        base = float(np.mean(flow[settled]))
        x = t[part]
        ideal = fast * (down - x[0]) + base * (x[-1] - down)
        out["rest"].append((_area(x, flow[part]) - ideal) / step)
    # all cycles of this value on top of each other: a single one of the 0.25 nozzle is lost in the noise
    for edges, length in (
        (ups, min(np.subtract(downs, ups))),
        (downs, min(0.6, min(np.subtract(ends, downs)))),
    ):
        x = np.arange(half, length - half, 0.002)
        y = np.mean([np.interp(edge + x, t, flow) for edge in edges], axis=0)
        fit = fit_exp_step(x, y)
        if (
            fit is not None
            and abs(fit[1]) >= EXP_MIN_STEP * step
            and fit[2] >= EXP_MIN_R2
        ):
            out["tau"].append(fit[0])
    return out


def judge_advance(blocks, highest):
    """blocks from judge_block with different values. Returns {"pa", "low", "high", "tau", "slope", "problem"}.

    problem = "" if the value can be used."""
    ks, rests = [], []
    for block in blocks:
        for rest in block["rest"]:
            ks.append(block["pa"])
            rests.append(rest)
    result = dict(pa=None, low=None, high=None, tau=None, slope=None)
    if len(set(ks)) < 4 or len(ks) < 12:
        return dict(result, problem="zu wenig Messwerte")
    ks, rests = np.array(ks), np.array(rests)
    k = np.array(sorted(set(ks)))
    m = np.array([np.median(rests[ks == x]) for x in k])
    # only the values around the change of sign: far above it the nozzle gets more filament for a moment than it can melt,
    # and after a step down it runs empty
    cross = int(np.sum(m > 0.0))
    near = slice(max(0, min(cross, len(k) - 2) - 2), max(4, cross + 2))
    k, m = k[near], m[near]
    use = np.isin(ks, k)
    ks, rests = ks[use], rests[use]
    # Theil-Sen on the medians: a cycle with a lump in the filament does not pull the line
    i, j = np.triu_indices(len(k), 1)
    slope = float(np.median((m[j] - m[i]) / (k[j] - k[i])))
    result["slope"] = slope
    # every ms of advance has to take away a ms of filament
    if not -1.5 < slope < -0.6:
        return dict(result, problem="Kraft folgt dem Druckausgleich nicht")
    pa, low, high = median_ci90(ks - rests / slope)
    result.update(pa=pa, low=low, high=high)
    taus = [tau for block in blocks for tau in block["tau"]]
    if len(taus) >= 4:
        result["tau"] = float(np.median(taus))
    if pa > 0.95 * highest:
        return dict(result, problem="ueber dem Messbereich")
    if pa < 0.0:
        return dict(result, problem="unter Null")
    if high - low > max(0.008, 0.3 * pa):
        return dict(result, problem="Messwerte streuen zu stark")
    # second opinion: the time constant of the nozzle is the same number
    if result["tau"] is None or abs(result["tau"] - pa) > max(0.012, 0.35 * pa):
        return dict(result, problem="zweite Rechnung passt nicht dazu")
    return dict(result, problem="")
