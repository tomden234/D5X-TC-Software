# DTC: impact watch (Issue 147, 19). Writes down when the head feels a force that the print does not explain and tells
# the user, with a picture. It never stops or changes the print.
#
# Source: every sample of the load cell in the INDX head (500 per second), not the average that the status shows.
#   - 10 ms are averaged. The force a print causes by itself is taken off: the pressure of the filament, which follows
#     the flow (learned for each tool while it prints), and slow changes (drift of the load cell, weight of the tool).
#     What is left is unexpected.
#   - Watched is only the running print, with the head above the plate. At the docks, at the station, while homing and
#     while probing the head feels forces on purpose, during a retract the pressure jumps.
#   - From log_force on an impact goes to the log, from limit_force on it is also reported.
#   - Every print leaves its highest unexpected force per tool in the log: that is how the right limit is found.
#
# limit_force is NOT measured yet, nobody knows how strong the forces of a normal print are on this machine. Until it
# is, the report says so and it can be switched off: DX_ANSTOSS WARNEN=0. The log goes on.
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: GPL-3.0-or-later
import collections
import json
import logging
import math
import os
import time

from .d5x_kinematics import PEN_TOOL

BLOCK_S = 0.010  # averaged samples
WINDOW_S = 5.0  # memory of the normal force
SETTLE_S = (
    0.5  # after coming from a dock or the station: learn the new force first
)
RETRACT_S = 0.15  # after a retract or its return the pressure is not back yet
QUIET_S = 0.2  # so long below half the mark: the impact is over
LONG_S = 2.0  # a force that stays is one impact, then the new normal
WAIT_S = 25.0  # Klipper shows a move only when it is nearly over, and forgets it 30 s later
MAX_PER_PRINT = (
    200  # lines per print: a limit that is far too low must not fill the disk
)
MAX_BYTES = 5_000_000  # of the log, then it starts again (one old file is kept)
FLOW_LAG_S = 0.04  # smoothing of the flow, like pressure_advance_smooth_time
FLOW_POWER = 0.6  # pressure over flow is a curve: F = a Q^0.6 (measured by INDX_auto_PA on an INDX head)
FILAMENT_MM2 = math.pi * 1.75**2 / 4.0
SEEN_S = 0.5  # printing AND travelling of this length must have been seen before a tool is judged


Move = collections.namedtuple(
    "Move",
    "print_time move_t start_v accel start_x start_y start_z x_r y_r z_r",
)


class Detector:
    """Pure logic. feed() gets one averaged block, returns an impact when it is over (or lasts LONG_S)."""

    def __init__(self, mark):
        self.mark = mark
        self.gain = 0.0  # g per (mm3/s)^0.6 of this tool
        self.seen = [0.0, 0.0]  # s without and with flow
        self.reset()

    def reset(self):
        self.sums = None  # weight, x, y, xx, xy (fading)
        self.since = None
        self.hit = None
        self.last = None
        self.x = 0.0

    def _learn(self, dt, x, y):
        if self.sums is None:
            self.sums = [1e-3, x * 1e-3, y * 1e-3, x * x * 1e-3, x * y * 1e-3]
        keep = math.exp(-dt / WINDOW_S)
        self.sums = [
            keep * s + dt * v for s, v in zip(self.sums, (1.0, x, y, x * x, x * y))
        ]  # fmt: skip
        w, sx, sy, sxx, sxy = self.sums
        mx, my = sx / w, sy / w
        # pulled a little towards the old value: a long line at one speed says nothing about the slope
        self.gain = (sxy / w - mx * my + 0.3 * self.gain) / (
            sxx / w - mx * mx + 0.3
        )
        self.base = my - self.gain * mx
        self.seen[x > 1.0] += dt

    def feed(self, t, grams, flow):
        """(impact or None, unexpected grams or None while learning)"""
        if self.last is not None and not 0.0 < t - self.last < 1.0:
            self.reset()  # samples were lost
        dt = BLOCK_S if self.last is None else min(t - self.last, 0.05)
        self.last = t
        goal = max(0.0, flow) ** FLOW_POWER
        self.x += (goal - self.x) * min(1.0, dt / FLOW_LAG_S)
        if self.since is None:
            self.since = t
        if t - self.since < SETTLE_S or min(self.seen) < SEEN_S:
            self._learn(dt, self.x, grams)
            return None, None
        off = grams - self.base - self.gain * self.x
        hit = self.hit
        if hit is None and abs(off) < self.mark:
            self._learn(dt, self.x, grams)
            return None, off
        if hit is None:
            hit = self.hit = {"t": t, "peak": off, "t_peak": t, "low": None}
        if abs(off) > abs(hit["peak"]):
            hit["peak"], hit["t_peak"] = off, t
        if abs(off) >= self.mark / 2.0:
            hit["low"] = None
        elif hit["low"] is None:
            hit["low"] = t
        over = hit["low"] is not None and t - hit["low"] >= QUIET_S
        if not over and t - hit["t"] < LONG_S:
            return None, off
        hit["duration"] = (hit["low"] if over else t) - hit["t"]
        self.hit = None
        if not over:
            self.sums, self.since = None, t
        return hit, off


def at(moves, t, last=None):
    """Position, speed and move at the time t; moves: oldest first, last: the one before them."""
    for m in moves:
        if m.print_time > t:
            break
        last = m
    if last is None:
        return None, 0.0, None
    dt = min(last.move_t, t - last.print_time)
    way = (last.start_v + 0.5 * last.accel * dt) * dt
    pos = (
        last.start_x + last.x_r * way,
        last.start_y + last.y_r * way,
        last.start_z + last.z_r * way,
    )
    if t > last.print_time + last.move_t:
        return pos, 0.0, None  # standing between two moves
    return pos, last.start_v + last.accel * dt, last


def read_prints(path):
    """The lines of the log that sum up a print. A power cut can leave a broken line, the others still count."""
    rows = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    if row["art"] == "druck" and row["spitze_g"]:
                        rows.append(row)
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        pass
    return rows


class D5XAnstoss:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        self.limit = config.getfloat("limit_force", 400.0, above=0.0)
        self.measured = config.getboolean("limit_measured", False)
        self.log_force = config.getfloat("log_force", 150.0, above=0.0)
        self.warn = config.getboolean("warn", True)
        self.warn_every = config.getfloat("warn_every", 60.0, minval=0.0)
        self.radius = config.getfloat("watch_radius", 215.0, above=0.0)
        self.z_max = config.getfloat("watch_z_max", 505.0, above=0.0)
        self.path = os.path.expanduser(
            config.get("log_file", "~/printer_data/logs/d5x_anstoss.jsonl")
        )
        self.detectors = {}  # one per tool
        self.block = []
        self.blocks = (
            collections.deque()
        )  # (print time, grams) waiting for the moves of that moment
        self.before = None  # the last finished move of the head
        self.pushed = 0.0  # last retract or return
        self.connected = False
        self.job = None  # running summary of this print
        self.count = 0  # reported impacts since the start of Klipper
        self.alert = None  # the last reported one
        self.next_warning = 0.0
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.gcode.register_command(
            "DX_ANSTOSS",
            self.cmd_ANSTOSS,
            desc="Impact watch: WARNEN=0|1 GRENZE=<g> GEMESSEN=0|1, without parameters a report",
        )

    def _ready(self):
        self.kin = self.printer.lookup_object("d5x_kinematics")
        self.job_stats = self.printer.lookup_object("print_stats")
        self.toolhead = self.printer.lookup_object("toolhead")
        saved = self._saved()
        self.warn = bool(saved.get("d5x_anstoss_warnen", self.warn))
        self.limit = float(saved.get("d5x_anstoss_grenze", self.limit))
        self.measured = bool(saved.get("d5x_anstoss_gemessen", self.measured))
        self._set_mark()
        probe = self.printer.lookup_object("load_cell_probe", None)
        # Kalico keeps the load cell inside the probe; its own add_client() delivers finished taps, not samples
        cell = getattr(probe, "_load_cell", None)
        if cell is None:
            logging.info("d5x_anstoss: no load cell, nothing is watched")
            return
        cell.add_client(self._samples)
        self.connected = True

    def _set_mark(self):
        self.mark = min(self.log_force, self.limit)
        for d in self.detectors.values():
            d.mark = self.mark

    def _saved(self):
        sv = self.printer.lookup_object("save_variables", None)
        return sv.allVariables if sv is not None else {}

    # ------------------------------------------------------------ samples
    def _samples(self, msg):
        """One batch of the load cell: rows of (print time, grams, ...)."""
        try:
            if not self._watching():
                self._finish_job()
                self._away()
                self.block = []
                self.blocks.clear()
                return True
            if self.job is None:
                self._start_job()
            for row in msg["data"]:
                if row[1] is None:  # not calibrated
                    continue
                if self.block and row[0] - self.block[0][0] >= BLOCK_S:
                    self._close_block()
                self.block.append(row)
            self._work()
        except Exception:
            # never disturb the print
            logging.exception("d5x_anstoss")
        return True

    def _watching(self):
        if self.job_stats.state != "printing":
            return False
        start = self.printer.lookup_object("gcode_macro _DX_START", None)
        if start is not None and not int(start.variables.get("started", 0)):
            return False  # PRINT_START still homes and probes, or the print is over
        return self.kin.active_tool != PEN_TOOL  # the pen presses on the paper

    def _away(self):
        for d in self.detectors.values():
            d.reset()

    def _close_block(self):
        rows, self.block = self.block, []
        n = len(rows)
        self.blocks.append(
            (sum(r[0] for r in rows) / n, sum(r[1] for r in rows) / n)
        )

    def _moves(self, name, start):
        queue = self.printer.lookup_object("motion_report").dtrapqs.get(name)
        if queue is None:
            return []
        moves, memory = queue.extract_trapq(start)
        # copies: the rows are only valid as long as `memory` lives
        return [Move(*(getattr(m, f) for f in Move._fields)) for m in moves]

    def _work(self):
        if not self.blocks:
            return
        start = self.blocks[0][0]
        head, feed = (
            self._moves("toolhead", start),
            self._moves("extruder", start),
        )
        # everything up to here is known: the move under way appears only when it is nearly over
        known = max(
            (m.print_time + m.move_t for m in head[-1:] + feed[-1:]),
            default=0.0,
        )
        while self.blocks and self.blocks[0][0] <= known:
            t, grams = self.blocks.popleft()
            self._judge(t, grams, at(head, t, self.before)[0], at(feed, t))
        done = [m for m in head if m.print_time + m.move_t <= known]
        self.before = done[-1] if done else self.before
        while self.blocks and self.blocks[0][0] < self.blocks[-1][0] - WAIT_S:
            self.blocks.popleft()

    def _judge(self, t, grams, pos, push):
        if (
            pos is None
            or math.hypot(pos[0], pos[1]) > self.radius
            or pos[2] > self.z_max
        ):
            return self._away()
        speed, move = push[1:]
        if move is not None and not move.y_r:  # extruder alone
            self.pushed = t
        if 0.0 <= t - self.pushed < RETRACT_S:
            return
        tool = self.kin.active_tool
        if tool not in self.detectors:
            self.detectors[tool] = Detector(self.mark)
        hit, off = self.detectors[tool].feed(t, grams, speed * FILAMENT_MM2)
        name = "T%d" % tool
        if off is not None and abs(off) > self.job["peaks"].get(name, 0.0):
            self.job["peaks"][name] = round(abs(off), 1)
        if hit is not None:
            self._impact(hit, name)

    # ------------------------------------------------------------ what was felt
    def _impact(self, hit, tool):
        pos, speed, _ = at(
            self._moves("toolhead", hit["t_peak"] - 5.0), hit["t_peak"]
        )
        info = (
            self.job_stats.get_status(self.reactor.monotonic()).get("info")
            or {}
        )
        force = abs(hit["peak"])
        entry = {
            "art": "stoss",
            "zeit": self._clock(),
            "datei": self.job_stats.filename,
            "schicht": info.get("current_layer"),
            "werkzeug": tool,
            "kraft_g": round(force),
            "richtung": "mehr" if hit["peak"] > 0 else "weniger",
            "dauer_ms": round(hit["duration"] * 1000),
            "ort": [round(v, 1) for v in pos or ()],
            "tempo": round(speed),
            "druckzeit": round(hit["t"], 3),
            "grenze_g": self.limit,
            "gemessen": self.measured,
            "gemeldet": False,
        }
        over = force >= self.limit
        self.job["impacts"] += 1
        self.job["over"] += over
        now = self.reactor.monotonic()
        if over and self.warn and now >= self.next_warning:
            self.next_warning = now + self.warn_every
            entry["gemeldet"] = True
        if self.job["impacts"] <= MAX_PER_PRINT:
            self._write(entry)
        if entry["gemeldet"]:
            self._report(entry, hit)

    def _report(self, entry, hit):
        self.count += 1
        layer = entry["schicht"]
        text = "%s, %d g%s. Der Druck läuft weiter." % (
            entry["werkzeug"],
            entry["kraft_g"],
            "" if layer is None else ", Schicht %s" % layer,
        )
        if not self.measured:
            text += " Die Grenze (%d g) ist noch nicht gemessen." % self.limit
        self.alert = dict(entry, nummer=self.count, message=text)
        self.gcode.respond_info("Anstoß-Wächter: Stoß gespürt: " + text)
        mcu = self.printer.lookup_object("mcu")
        ago = mcu.estimated_print_time(self.reactor.monotonic()) - hit["t"]
        try:
            # flight recorder (Moonraker component d5x_flug): keeps the pictures and values around the impact
            self.printer.lookup_object("webhooks").call_remote_method(
                "d5x_flug_stoss",
                grund="Stoß gespürt: " + text,
                vor_s=round(max(0.0, ago), 2),
                kraft_g=entry["kraft_g"],
            )
        except self.printer.command_error:
            pass  # not installed: the message above and the status object remain

    # ------------------------------------------------------------ one print
    def _start_job(self):
        self.job = {
            "datei": self.job_stats.filename,
            "peaks": {},
            "impacts": 0,
            "over": 0,
        }

    def _finish_job(self):
        """Also called in a pause: then the print has several lines, each with its own highest force."""
        job, self.job = self.job, None
        if job is None or not job["peaks"]:
            return
        self._write(
            {
                "art": "druck",
                "zeit": self._clock(),
                "datei": job["datei"],
                # after the last layer PRINT_END still runs: "printing" is the end of the print here
                "ende": "fertig"
                if self.job_stats.state == "printing"
                else self.job_stats.state,
                "spitze_g": job["peaks"],
                "stoesse": job["impacts"],
                "ueber_grenze": job["over"],
                "grenze_g": self.limit,
            }
        )

    def _clock(self):
        return time.strftime("%Y-%m-%d %H:%M:%S")

    def _write(self, entry):
        try:
            if (
                os.path.exists(self.path)
                and os.path.getsize(self.path) > MAX_BYTES
            ):
                os.replace(self.path, self.path + ".alt")
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            logging.exception("d5x_anstoss: %s not written", self.path)

    # ------------------------------------------------------------ commands
    def cmd_ANSTOSS(self, gcmd):
        warn = gcmd.get_int("WARNEN", None, minval=0, maxval=1)
        limit = gcmd.get_float("GRENZE", None, minval=20.0, maxval=5000.0)
        measured = gcmd.get_int("GEMESSEN", None, minval=0, maxval=1)
        if warn is not None:
            self.warn = bool(warn)
            self._save("warnen", warn)
        if limit is not None:
            self.limit = limit
            self._set_mark()
            self._save("grenze", limit)
        if measured is not None:
            self.measured = bool(measured)
            self._save("gemessen", measured)
        gcmd.respond_info(
            "Anstoß-Wächter: Warnungen %s, Grenze %d g (%s), Protokoll ab %d g%s"
            % (
                "an" if self.warn else "aus",
                self.limit,
                "gemessen" if self.measured else "ungemessen",
                self.mark,
                ""
                if self.connected
                else ". Keine Waage: es wird nichts erkannt",
            )
        )
        if warn is limit is measured is None:
            self._list_prints(gcmd)

    def _save(self, name, value):
        self.gcode.run_script_from_command(
            "SAVE_VARIABLE VARIABLE=d5x_anstoss_%s VALUE=%s" % (name, value)
        )

    def _list_prints(self, gcmd):
        """The highest forces of the last prints: the limit belongs clearly above those of good prints."""
        rows = read_prints(self.path)[-10:]
        if not rows:
            gcmd.respond_info("Noch kein Druck im Protokoll.")
            return
        lines = [
            "%s  %s: höchstens %d g%s"
            % (
                r["zeit"],
                r["datei"],
                max(r["spitze_g"].values()),
                ", %d über der Grenze" % r["ueber_grenze"]
                if r["ueber_grenze"]
                else "",
            )
            for r in rows
        ]
        gcmd.respond_info(
            "Größte Kraft je Druck:\n%s\nDie Grenze gehört deutlich über die Werte guter Drucke:"
            " DX_ANSTOSS GRENZE=<g> GEMESSEN=1" % "\n".join(lines)
        )

    def get_status(self, eventtime):
        return {
            "an": self.connected,
            "warnen": self.warn,
            "grenze_g": self.limit,
            "gemessen": self.measured,
            "anzahl": self.count,
            "alert": self.alert,
        }


def load_config(config):
    return D5XAnstoss(config)
