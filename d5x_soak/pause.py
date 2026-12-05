"""Pause of a phantom print as the machine does it (Tom, 05.12.2026): the animation does not freeze. The head lifts
off and drives to a park position; on resume it first wipes the nozzle at the station, drives back and goes on.

Both motions are spliced into the timeline of the job, so the printed part stays on screen and the page needs nothing
new: pause = job up to the cut + park; resume = that + wipe and way back + the rest of the job."""
from __future__ import annotations

import numpy as np

from d5x_soak import timeline

PARK_Y = 150.0               # far from docks and station; reachable up to z 480 (checked 05.12.2026). No check at run
                             # time: beside the G-code check it takes minutes and held up the pause
PARK_Z = 150.0               # at least this high
PURGE_MM3 = 15.0             # flushed on resume: the nozzle has oozed while waiting
INTERRUPTIBLE = (timeline.PRINT, timeline.TRAVEL)
STANDBY_C = 150.0            # nozzles above this cool down to it while the print is paused


def _t0(tl, i: int) -> float:
    return float(tl.t1[i - 1]) if i > 0 else 0.0


def _slice(tl, a: int, b: int) -> dict:
    """Segments a..b-1 of a timeline as a piece."""
    n = len(tl.t1)
    ta, tb = _t0(tl, a), _t0(tl, b)
    inside = (lambda t: t >= ta - 1e-9 and (t < tb - 1e-9 or b == n)) if b > a else (lambda t: False)
    rows = tl.path[(tl.path[:, 6] >= a) & (tl.path[:, 6] < b)].copy() if len(tl.path) else tl.path
    if len(rows):
        rows[:, 6] -= a
    return {"P": np.array(tl.P[a:b + 1], float), "dur": np.diff(np.concatenate([[ta], tl.t1[a:b]])),
            "trap": np.array(tl.trap[a:b]), "tool": np.array(tl.tool[a:b]), "kind": np.array(tl.kind[a:b]),
            "lab": [(tl.steps[int(k)]["label"], tl.steps[int(k)]["phase"]) for k in tl.step[a:b]],
            "probes": [[t - ta, x, y] for t, x, y in tl.probes if inside(t)],
            "heat": [(t - ta, line) for t, line in tl.heat if inside(t)], "path": rows}


def _partial(tl, i: int, t: float) -> dict:
    """Segment i from its start to time t, with the same speed profile."""
    s = tl.at(t)
    v0, vc, _, acc = (float(x) for x in tl.trap[i])
    tau = t - _t0(tl, i)
    sd = float(np.linalg.norm(s["v"]))
    if tau < (vc - v0) / acc:                          # still accelerating
        vc = sd
    p = np.array(s["p"], float)
    piece = _slice(tl, i, i + 1)
    piece.update(P=np.array([tl.P[i], p]), dur=np.array([tau]), trap=np.array([[v0, vc, sd, acc]], np.float32),
                 probes=[], heat=[(h, line) for h, line in piece["heat"] if h <= tau])
    if len(piece["path"]):
        piece["path"][:, 3:6] = p
    return piece


def _join(pieces: list[dict], like) -> timeline.Timeline:
    pieces = [x for x in pieces if len(x["dur"])]
    P = np.vstack([pieces[0]["P"][:1]] + [x["P"][1:] for x in pieces])
    t1 = np.cumsum(np.concatenate([x["dur"] for x in pieces]))
    steps, index, probes, heat, rows = [], [], [], [], []
    n, t = 0, 0.0
    for x in pieces:
        for k, (label, phase) in enumerate(x["lab"]):
            if not steps or steps[-1]["label"] != label:
                steps.append({"label": label, "phase": phase, "t": round(float(t1[n + k - 1]) if n + k else 0.0, 3)})
            index.append(len(steps) - 1)
        probes += [[round(p[0] + t, 3), p[1], p[2]] for p in x["probes"]]
        heat += [(h + t, line) for h, line in x["heat"]]
        if len(x["path"]):
            r = x["path"].copy()
            r[:, 6] += n
            rows.append(r)
        n += len(x["dur"])
        t = float(t1[n - 1])
    return timeline.Timeline(P=P, t1=t1, trap=np.concatenate([x["trap"] for x in pieces]).astype(np.float32),
                             tool=np.concatenate([x["tool"] for x in pieces]).astype(np.int8),
                             kind=np.concatenate([x["kind"] for x in pieces]).astype(np.uint8),
                             step=np.array(index, np.uint16), steps=steps, probes=probes, heat=heat,
                             path=np.vstack(rows).astype(np.float32) if rows else np.zeros((0, 8), np.float32),
                             duration=float(t1[-1]), start_end=like.start_end, cal_tools=list(like.cal_tools))


def find_cut(tl, t: float):
    """Where a pause asked for at time t takes effect: (segment, time, split). At once while printing or travelling; a
    tool change, a wipe or the start sequence is finished first, as Klipper finishes the running macro. None: nothing
    of the print is left."""
    s = tl.at(t)
    i = s["seg"]
    if i < 0:
        return None
    # NEVER stop inside a tool change or the wipe that belongs to it, wherever the head is (Tom, 05.12.2026): it is
    # finished as usual, including the way back to the part, then the head parks. Holds for every pause, also one
    # from the fault detection.
    busy = np.array([bool(tl.steps) and tl.steps[int(k)]["phase"] in ("change", "wipe") for k in tl.step], bool)
    changing = bool(busy[i])
    if s["kind"] in INTERRUPTIBLE and not changing and 1e-6 < s["frac"] < 1.0 - 1e-6 and np.linalg.norm(tl.P[i + 1] - tl.P[i]) > 1e-6:
        return i, t, True
    # anywhere else over the bed (waiting, self test, ...) the head parks at once; docks, station, probing and the
    # top of the towers are finished first
    free = not changing and all(p[1] > -150.0 and p[2] <= 470.0 for p in (tl.P[i], tl.P[i + 1]))
    if free and s["kind"] != timeline.PROBE and t < tl.duration - 1.0 and 1e-6 < s["frac"] < 1.0 - 1e-6:
        return i, t, True
    later = np.nonzero(np.isin(tl.kind, INTERRUPTIBLE) & ~busy & (np.concatenate([[0.0], tl.t1[:-1]]) >= t - 1e-6))[0]
    if not len(later):
        return None
    j = int(later[0])
    return j, _t0(tl, j), False


class Parked:
    """One pause: the timeline up to the park position, and what is needed to go on."""

    def __init__(self, tl, kin, t: float):
        cut = find_cut(tl, t)
        if cut is None:
            raise ValueError("nichts mehr zu pausieren")
        self.orig, self.kin = tl, kin
        self.i, self.cut_t, self.split = cut
        i = self.i
        head = [_slice(tl, 0, i)] + ([_partial(tl, i, self.cut_t)] if self.split else [])
        self.p = tuple(float(v) for v in (head[-1]["P"][-1] if self.split else tl.P[i]))
        self.tool = int(tl.tool[i])
        printed = tl.path[tl.path[:, 6] <= i] if len(tl.path) else tl.path
        self.part_top = float(printed[:, 5].max()) if len(printed) else 0.0
        b = self._builder(self.p)
        b.step("Pause: abheben", "wipe")
        z = min(max(b.z_safe, self.p[2] + 20.0, PARK_Z), 480.0)
        b.leave_station()                                    # only moves if the head is at the station
        b.move((b.pos[0], b.pos[1], max(z, b.pos[2])), 60.0)
        park = (0.0, PARK_Y, max(z, b.pos[2]))
        b.step("Pause: zur Parkposition", "wipe")
        b.move(park, 150.0)
        b.step("Pause: geparkt. Beim Fortsetzen wird zuerst die Düse gewischt", "wipe")
        b.dwell(0.2)
        self.park = park
        self.tl = _join(head + [_slice(b.finish(), 0, len(b.P))], tl)

    def _builder(self, start):
        b = timeline.Builder(self.kin)
        b.start = b.pos = start
        b.tool = self.tool
        b.part_top = self.part_top
        return b

    def resumed(self) -> tuple[timeline.Timeline, float]:
        """The whole job with this pause in it, and the time at which the print itself goes on."""
        tl, i = self.orig, self.i
        b = self._builder(self.park)
        b.wipe(PURGE_MM3, "wipe", "Fortsetzen: ")
        b.step("Fortsetzen: zurück zum Druckteil", "wipe")
        b.leave_station()
        b.move((self.p[0], self.p[1], max(self.p[2], b.z_safe)))
        b.move(self.p, 60.0)
        b.dwell(0.2)
        back = len(b.P)
        if self.split:                                       # the rest of the interrupted line
            label = tl.steps[int(tl.step[i])]
            b.step(label["label"], label["phase"])
            end = tuple(float(v) for v in tl.P[i + 1])
            if np.linalg.norm(np.array(end) - self.p) < 1e-6:    # an interrupted wait: what was left of it
                b.dwell(float(tl.t1[i]) - self.cut_t, int(tl.kind[i]))
            else:
                b.move(end, max(float(tl.trap[i][1]), 5.0), int(tl.kind[i]), float(tl.trap[i][3]))
            if len(tl.path) and (tl.path[:, 6] == i).any() and len(b.P) > back:
                b.path.append((*self.p, *end, len(b.P) - 1, max(self.tool, 0)))
        way = b.finish()
        parked = _slice(self.tl, 0, len(self.tl.t1))
        full = _join([parked, _slice(way, 0, len(way.t1)), _slice(tl, i + 1 if self.split else i, len(tl.t1))], tl)
        goes_on = self.tl.duration + (float(way.t1[back - 1]) if back else 0.0)
        return full, goes_on


def job_time(t: float, pauses: list) -> float:
    """Time in the job without the pause motions spliced in. pauses: [start, end] in the current timeline."""
    return t - sum(min(max(t - a, 0.0), b - a) for a, b in pauses)
