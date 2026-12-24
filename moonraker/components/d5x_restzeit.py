# DTC (5X): remaining print time from the measured speed and the measured tool changes
#
# The slicer's time assumes a fixed 14 s per tool change and the machine limits of the profile. This component reads
# the G-code once at the print start and splits it into
#   - moves:   planned with the same rules as Klipper (acceleration, corners) = "plan seconds"
#   - changes: every T<n> that really changes the tool, with everything up to the next extrusion (station, heating, way back)
# While printing it measures both separately: real seconds per plan second, and real seconds per change. The rest is
#   rest = plan seconds left * measured speed + changes left * measured change time + print end
# The values of the last print are kept, so the forecast is good from the start and gets exact while printing.
#
#   GET /server/d5x/restzeit
#
# moonraker.conf:  [d5x_restzeit]
#                  change_time: 42      # s, only used until the first changes were measured
#                  end_time: 30         # s, PRINT_END, only used until one print was finished
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import asyncio
import bisect
import json
import logging
import math
import os
import re
import sys

logger = logging.getLogger(__name__)

NAMESPACE = "d5x_restzeit"
SAMPLE_S = 1.0  # one table entry per plan second is enough
BLOCK_MOVES = 8  # a block ends with the first extrusion, or after this many moves (pen: no extrusion at all)
CHANGE_MOVING = 0.8  # share of a tool change that follows the speed factor M220
JITTER_S = 5.0
FLUSH_MOVES = 2000  # plan at most this many moves at once
INSTANT_CORNER_V = 1.0  # mm/s, extruder default of Klipper
WORD = re.compile(rb"([A-Z])([-+]?[0-9]*\.?[0-9]+)")
PARAM = re.compile(rb"([A-Z_]+)=([^\s]+)")
START_CMDS = (b"PRINT_START", b"DX_PLOT_START")
END_CMDS = (b"PRINT_END", b"DX_PLOT_ENDE")
WAIT_CMDS = (
    b"M109",
    b"M190",
    b"M191",
    b"TEMPERATURE_WAIT",
    b"G28",
    b"M0",
    b"M1",
    b"M25",
    b"M600",
    b"PAUSE",
    b"D5X_PRIME_STATION",
    b"DX_PRIME_STATION",
    b"BED_MESH_CALIBRATE",
)


def plan_moves(moves, scv, ratio):
    """Seconds of each move for a queue that starts and ends at rest, same rules as Klipper's LookAheadQueue.
    scv: square corner velocity, ratio: 1 - minimum_cruise_ratio
    moves: list of (distance, speed, acceleration, (x, y, z, e) per mm, has_xyz)."""
    # forward: highest speed at the start of each move
    n = len(moves)
    start_v2 = [0.0] * n
    smooth_v2 = [0.0] * n
    prev = None
    corner = scv * scv * (math.sqrt(2.0) - 1.0)
    for i, m in enumerate(moves):
        d, v, a, r, xyz = m
        if prev is not None and xyz and prev[4]:
            pd, pv, pa, pr, _ = prev
            cos = -(r[0] * pr[0] + r[1] * pr[1] + r[2] * pr[2])
            sin2 = math.sqrt(max(0.5 * (1.0 - cos), 0.0))
            cos2 = math.sqrt(max(0.5 * (1.0 + cos), 0.0))
            limit = min(v * v, pv * pv, start_v2[i - 1] + 2.0 * pd * pa)
            if r[3] != pr[3]:
                limit = min(limit, (INSTANT_CORNER_V / (r[3] - pr[3])) ** 2)
            if 1.0 - sin2 > 1e-9 and cos2 > 1e-9:
                r_jd = sin2 / (1.0 - sin2)
                q = 0.25 * sin2 / cos2  # tan(theta/2) / 4: centripetal limit
                limit = min(
                    limit, r_jd * corner, d * a * 2.0 * q, pd * pa * 2.0 * q
                )
            start_v2[i] = limit
            smooth_v2[i] = min(limit, smooth_v2[i - 1] + 2.0 * pd * pa * ratio)
        prev = m
    # backward: slow down in time, peak speed limited by accel_to_decel
    times = [0.0] * n
    next_v2 = next_smooth = 0.0
    peak = 0.0
    for i in range(n - 1, -1, -1):
        d, v, a, _, _ = moves[i]
        dv2 = 2.0 * d * a
        reach = next_v2 + dv2
        s_v2 = min(start_v2[i], reach)
        smooth_reach = next_smooth + dv2 * ratio
        sm = min(smooth_v2[i], smooth_reach)
        if sm < smooth_reach:  # this move can accelerate
            peak = min(v * v, 0.5 * (sm + smooth_reach))
        cruise2 = max(min(0.5 * (s_v2 + reach), v * v, peak), s_v2, next_v2)
        vs, vc, ve = math.sqrt(s_v2), math.sqrt(cruise2), math.sqrt(next_v2)
        ramp = max(0.0, d - (2.0 * cruise2 - s_v2 - next_v2) / (2.0 * a))
        times[i] = (
            (vc - vs) / a + (vc - ve) / a + (ramp / vc if vc > 0.0 else 0.0)
        )
        next_v2, next_smooth = s_v2, sm
    return times


def read_gcode(path, limits, factor=1.0):
    """Table of the G-code: plan seconds by file position and the blocks that are no moves. factor: M220"""
    vmax = float(limits.get("max_velocity") or 1000.0)
    amax = accel = float(limits.get("max_accel") or 18000.0)
    scv = float(limits.get("square_corner_velocity") or 8.0)
    ratio = 1.0 - float(limits.get("minimum_cruise_ratio", 0.5))
    pos, plan = [0], [0.0]
    blocks = []  # [start, end, kind, tool, z]
    queue, ends = [], []
    done = last = 0.0
    x = y = z = e = 0.0
    speed, absolute, e_absolute = 25.0 * factor, True, True
    tool, block, block_moves = None, None, 0
    offset = 0

    def flush():
        nonlocal done, last
        if not queue:
            return
        for t, end in zip(plan_moves(queue, scv, ratio), ends):
            done += t
            if done - last >= SAMPLE_S:
                pos.append(end)
                plan.append(done)
                last = done
        queue.clear()
        ends.clear()

    def mark(p):
        nonlocal last
        flush()
        if pos[-1] < p:
            pos.append(p)
            plan.append(done)
            last = done

    def begin(kind, start, t=-1):
        nonlocal block, block_moves
        mark(start)
        if block is not None:
            block[1] = start
        block = [start, start, kind, t, round(z, 2)]
        block_moves = 0
        blocks.append(block)

    with open(path, "rb") as f:
        for raw in f:
            start, offset = offset, offset + len(raw)
            c = raw[0]
            if c == 59 or c == 10 or c == 13:  # ; or empty
                continue
            line = raw.split(b";", 1)[0].strip().upper()
            if not line:
                continue
            cmd = line.split(None, 1)[0]
            if cmd in (b"G1", b"G0", b"G2", b"G3"):
                nx, ny, nz, ne, i, j = x, y, z, e, 0.0, 0.0
                for k, val in WORD.findall(line, len(cmd)):
                    val = float(val)
                    if k == b"X":
                        nx = val if absolute else x + val
                    elif k == b"Y":
                        ny = val if absolute else y + val
                    elif k == b"Z":
                        nz = val if absolute else z + val
                    elif k == b"E":
                        ne = val if e_absolute and absolute else e + val
                    elif k == b"F":
                        speed = val / 60.0 * factor
                    elif k == b"I":
                        i = val
                    elif k == b"J":
                        j = val
                dx, dy, dz, de = nx - x, ny - y, nz - z, ne - e
                d = math.sqrt(dx * dx + dy * dy + dz * dz)
                xyz = d > 1e-9
                if cmd in (b"G2", b"G3") and (i or j):
                    r = math.hypot(i, j)
                    ang = math.atan2(ny - y - j, nx - x - i) - math.atan2(
                        -j, -i
                    )
                    if cmd == b"G2":
                        ang = -ang
                    d = max(d, r * (ang % (2.0 * math.pi) or 2.0 * math.pi))
                x, y, z, e = nx, ny, nz, ne
                if block is not None:
                    # the way back to the part and the unretract belong to the block: their start is not in the file
                    block_moves += 1
                    if (
                        block[2] == "end"
                        or not (de > 0.0 and dx * dx + dy * dy > 1e-9)
                        and block_moves <= BLOCK_MOVES
                    ):
                        continue
                    mark(start)
                    block[1] = start
                    block = None
                if not xyz:
                    d = abs(de)
                    if d < 1e-9:
                        continue
                    queue.append(
                        (
                            d,
                            max(speed, 0.01),
                            accel,
                            (0.0, 0.0, 0.0, 0.0),
                            False,
                        )
                    )
                else:
                    inv = 1.0 / d
                    queue.append(
                        (
                            d,
                            max(min(speed, vmax), 0.01),
                            min(accel, amax),
                            (dx * inv, dy * inv, dz * inv, de * inv),
                            True,
                        )
                    )
                ends.append(offset)
                if len(queue) >= FLUSH_MOVES:
                    flush()
            elif cmd == b"G92":
                for k, val in WORD.findall(line, 3):
                    if k == b"E":
                        e = float(val)
                    elif k == b"X":
                        x = float(val)
                    elif k == b"Y":
                        y = float(val)
                    elif k == b"Z":
                        z = float(val)
            elif cmd == b"M204":
                a = dict(WORD.findall(line, 4))
                if b"S" in a:
                    accel = max(float(a[b"S"]), 1.0)
                elif b"P" in a and b"T" in a:
                    accel = max(min(float(a[b"P"]), float(a[b"T"])), 1.0)
            elif cmd == b"SET_VELOCITY_LIMIT":
                flush()
                try:
                    p = {k: float(v) for k, v in PARAM.findall(line)}
                except ValueError:
                    continue
                vmax = p.get(b"VELOCITY", vmax)
                if b"ACCEL" in p:
                    accel = amax = max(p[b"ACCEL"], 1.0)
                scv = p.get(b"SQUARE_CORNER_VELOCITY", scv)
                if b"MINIMUM_CRUISE_RATIO" in p:
                    ratio = 1.0 - p[b"MINIMUM_CRUISE_RATIO"]
            elif cmd == b"G90":
                absolute = True
            elif cmd == b"G91":
                absolute = False
            elif cmd == b"M82":
                e_absolute = True
            elif cmd == b"M83":
                e_absolute = False
            elif cmd == b"M400":
                flush()
            elif cmd == b"G4":
                flush()
                a = dict(WORD.findall(line, 2))
                done += float(a.get(b"P", 0)) / 1000.0 + float(a.get(b"S", 0))
            elif cmd[:1] == b"T" and cmd[1:].isdigit():
                t = int(cmd[1:])
                if t != tool:
                    if block is None or block[2] in ("start", "wait"):
                        begin("change", start, t)
                    elif block[2] == "change":
                        block[3] = t
                    tool = t
            elif cmd in START_CMDS:
                begin("start", start)
                p = dict(PARAM.findall(line))
                try:
                    tool = int(
                        p.get(
                            b"TOOL", b"5" if cmd == b"DX_PLOT_START" else b"0"
                        )
                    )
                except ValueError:
                    tool = None
            elif cmd in END_CMDS:
                begin("end", start)
            elif cmd in WAIT_CMDS and block is None:
                begin("wait", start)
    flush()
    if block is not None:
        block[1] = offset
    pos.append(max(offset, pos[-1]))
    plan.append(done)
    return {"pos": pos, "plan": plan, "blocks": blocks, "size": offset}


class Estimator:
    """Measures speed and tool changes of the running print. Knows nothing about Moonraker."""

    # the values of the last print count like this much of the new print
    PRIOR_PLAN = 60.0
    PRIOR_CHANGES = 0.5
    PRIOR_SLOPE = 2000.0  # mm2, spread of the heights that is needed before the measured slope counts

    def __init__(self, table, speed=1.0, change=42.0, end=30.0, slope=-0.024):
        self.pos, self.plan = table["pos"], table["plan"]
        self.blocks = table["blocks"]
        self.starts = [b[0] for b in self.blocks]
        self.change_starts = [b[0] for b in self.blocks if b[2] == "change"]
        self.height_left = [
            0.0
        ]  # sum of the print heights of the last n changes
        for b in reversed(self.blocks):
            if b[2] == "change":
                self.height_left.append(self.height_left[-1] + b[4])
        self.finish = max(
            (b[1] for b in self.blocks if b[2] == "end"), default=0
        )
        self.prior_speed, self.prior_change, self.prior_slope, self.end = (
            speed,
            change,
            slope,
            end,
        )
        self.plan_done = self.plan_time = 0.0
        self.changes = []  # measured (print height, seconds)
        self.end_time = 0.0
        self.running = (
            None  # [block index, seconds so far, seen from its start]
        )
        self.last = None
        self.fit = self.change()

    @staticmethod
    def change_factor(factor):
        """M220 also drives the changes faster, but not their waiting and priming (simulation: 130 % -> 43 to 36 s)"""
        return 1.0 - CHANGE_MOVING + CHANGE_MOVING / max(factor, 0.01)

    def plan_at(self, p):
        i = bisect.bisect_right(self.pos, p) - 1
        if i < 0:
            return 0.0
        if i + 1 >= len(self.pos):
            return self.plan[-1]
        a, b = self.pos[i], self.pos[i + 1]
        return self.plan[i] + (self.plan[i + 1] - self.plan[i]) * (p - a) / max(
            b - a, 1
        )

    def block_at(self, p):
        i = bisect.bisect_right(self.starts, p) - 1
        return i if i >= 0 and p < self.blocks[i][1] else None

    @property
    def speed(self):
        """real seconds per plan second"""
        return (self.prior_speed * self.PRIOR_PLAN + self.plan_time) / (
            self.PRIOR_PLAN + self.plan_done
        )

    def change(self):
        """(seconds per change at print height 0, seconds per mm of height). The docks are at the top, the station is
        at the bottom: the way of a change depends on the height, so the time measured low down is not the time later."""
        n, w, slope = len(self.changes), self.PRIOR_CHANGES, self.prior_slope
        if n:
            mz = sum(z for z, _ in self.changes) / n
            mt = sum(t for _, t in self.changes) / n
            szz = sum((z - mz) ** 2 for z, _ in self.changes)
            szt = sum((z - mz) * (t - mt) for z, t in self.changes)
            slope = (slope * self.PRIOR_SLOPE + szt) / (self.PRIOR_SLOPE + szz)
            return (self.prior_change * w + (mt - slope * mz) * n) / (
                w + n
            ), slope
        return self.prior_change, slope

    def update(self, p, t, factor=1.0):
        """p: file position, t: print duration at which everything before p is finished, factor: M220"""
        now = self.block_at(p)
        if self.last is not None:
            p0, t0, before = self.last
            dt = t - t0
            # the two clocks of Klipper are read at slightly different moments: dt can be a little below zero
            if p < p0 or dt < -JITTER_S:
                self.running = None
            elif before is None:
                self.plan_done += self.plan_at(p) - self.plan_at(p0)
                self.plan_time += dt * factor
            else:
                kind = self.blocks[before][2]
                if kind == "end":
                    self.end_time += dt
                elif self.running is not None and self.running[0] == before:
                    self.running[1] += dt / self.change_factor(factor)
            if now != before:
                run = self.running
                if (
                    run is not None
                    and run[2]
                    and self.blocks[run[0]][2] == "change"
                    and p >= p0
                ):
                    self.changes.append((self.blocks[run[0]][4], run[1]))
                    self.fit = self.change()
                self.running = None if now is None else [now, 0.0, True]
        elif (
            now is not None
        ):  # Moonraker started in the middle of a block: this one cannot be measured
            self.running = [now, 0.0, False]
        self.last = (p, t, now)

    def rest(self, p, factor=1.0):
        moves = (self.plan[-1] - self.plan_at(p)) * self.speed
        n = self.changes_left(p)
        base, slope = self.fit
        changes = n * base + slope * self.height_left[n]
        end = self.end if p < self.finish else 0.0
        i = self.block_at(p)
        if i is not None:
            kind, z = self.blocks[i][2], self.blocks[i][4]
            if kind == "change":
                spent = self.running[1] if self.running is not None else 0.0
                changes += max(base + slope * z - spent, 0.0)
            elif kind == "end":
                end = max(end - self.end_time, 0.0)
        return (
            moves / max(factor, 0.01)
            + changes * self.change_factor(factor)
            + end
        )

    def changes_left(self, p):
        """changes that have not begun yet"""
        return len(self.change_starts) - bisect.bisect_right(
            self.change_starts, p
        )


class D5XRestzeit:
    def __init__(self, config):
        self.server = config.get_server()
        self.eventloop = self.server.get_event_loop()
        self.default = {
            "speed": 1.0,
            "change": config.getfloat("change_time", 42.0, above=0.0),
            "end": config.getfloat("end_time", 30.0, minval=0.0),
            "slope": -0.024,  # s per mm print height, simulation 22.12.2026
        }
        self.known = dict(self.default)
        self.db = self.server.lookup_component("database")
        self.state = {}
        self.est = None
        self.file = None
        self.task = None
        self.error = None
        self.kept = 0  # number of measured changes at the last _keep
        from ..common import RequestType

        self.server.register_endpoint(
            "/server/d5x/restzeit", RequestType.GET, self._handle
        )
        self.server.register_event_handler("server:klippy_ready", self._ready)
        self.server.register_event_handler(
            "server:klippy_disconnect", self._reset
        )

    async def component_init(self):
        stored = await self.db.get_item(NAMESPACE, "values", {})
        for k in self.default:
            if isinstance(stored.get(k), (int, float)) and (
                k == "slope" or stored[k] > 0
            ):
                self.known[k] = float(stored[k])

    def _reset(self):
        if self.task is not None:
            self.task.cancel()
        self.est = self.file = self.task = self.error = None
        self.state = {}

    async def _ready(self):
        self._reset()
        api = self.server.lookup_component("klippy_apis")
        sub = {
            "print_stats": ["state", "print_duration", "filename"],
            "virtual_sdcard": ["file_position", "file_path"],
            "toolhead": [
                "print_time",
                "estimated_print_time",
                "max_velocity",
                "max_accel",
                "square_corner_velocity",
                "minimum_cruise_ratio",
            ],
            "gcode_move": ["speed_factor"],
        }
        try:
            state = await api.subscribe_objects(sub, self._status)
        except self.server.error as e:
            logger.info(f"d5x_restzeit: {e}")
            return
        self._status(state, 0.0)

    def _status(self, status, eventtime):
        for name, values in status.items():
            self.state.setdefault(name, {}).update(values)
        ps, sd = (
            self.state.get("print_stats", {}),
            self.state.get("virtual_sdcard", {}),
        )
        state = ps.get("state")
        if state not in ("printing", "paused"):
            if self.file is not None:
                self._keep()
                self._stop()
            return
        path = sd.get("file_path")
        if path and self.file != path:
            self._stop()
            self.file = path
            self.task = self.eventloop.create_task(self._read(path))
        if self.est is not None and state == "printing":
            self.est.update(
                sd.get("file_position") or 0, self._time(), self._factor()
            )
            if len(self.est.changes) >= self.kept + 5:
                self._keep()

    def _stop(self):
        if self.task is not None:
            self.task.cancel()
        self.est = self.file = self.task = self.error = None

    def _factor(self):
        return self.state.get("gcode_move", {}).get("speed_factor") or 1.0

    def _buffered(self):
        """seconds of moves that Klipper has read but not executed yet"""
        th = self.state.get("toolhead", {})
        return max(
            (th.get("print_time") or 0.0)
            - (th.get("estimated_print_time") or 0.0),
            0.0,
        )

    def _time(self):
        return (
            self.state["print_stats"].get("print_duration") or 0.0
        ) + self._buffered()

    async def _read(self, path):
        """Reading 200 MB takes a minute or two: own process, lowest priority, Klipper first."""
        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                os.path.abspath(__file__),
                path,
                json.dumps(self.state.get("toolhead", {})),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                preexec_fn=lambda: os.nice(19),
            )
            out, err = await proc.communicate()
            if proc.returncode:
                raise RuntimeError(
                    err.decode(errors="replace").strip().split("\n")[-1]
                )
            table = await self.eventloop.run_in_thread(json.loads, out)
            if self.file == path:
                self.est = Estimator(table, **self.known)
                self.kept = 0
        except asyncio.CancelledError:
            if proc is not None and proc.returncode is None:
                proc.kill()
            raise
        except Exception as e:
            self.error = f"G-Code nicht lesbar: {e}"
            logger.exception("d5x_restzeit")

    def _keep(self):
        """remember the measured values for the next print (and for this one if Moonraker restarts)"""
        est = self.est
        if est is None:
            return
        self.kept = len(est.changes)
        if est.plan_done > 300.0:
            self.known["speed"] = est.speed
        if len(est.changes) >= 5:
            self.known["change"], self.known["slope"] = est.fit
        if est.end_time > 1.0:
            self.known["end"] = est.end_time
        self.db.insert_item(NAMESPACE, "values", dict(self.known))

    async def _handle(self, web_request):
        ps = self.state.get("print_stats", {})
        out = {"state": ps.get("state"), "rest": None, "error": self.error}
        est = self.est
        if est is None or not self.file:
            out["reading"] = self.file is not None and self.error is None
            return out
        p = self.state["virtual_sdcard"].get("file_position") or 0
        i = est.block_at(p)
        rest = est.rest(p, self._factor()) + self._buffered()
        z = est.changes[-1][0] if est.changes else 0.0
        used = ps.get("print_duration") or 0.0
        out.update(
            {
                "reading": False,
                "rest": round(rest, 1),
                "progress": round(used / max(used + rest, 0.1), 4),
                "phase": "move" if i is None else est.blocks[i][2],
                "speed": round(est.speed, 4),
                "change_time": round(est.fit[0] + est.fit[1] * z, 2),
                "changes_total": len(est.change_starts),
                "changes_left": est.changes_left(p),
                "changes_measured": len(est.changes),
            }
        )
        return out


def load_component(config):
    return D5XRestzeit(config)


if __name__ == "__main__":
    json.dump(
        read_gcode(
            sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
        ),
        sys.stdout,
    )
