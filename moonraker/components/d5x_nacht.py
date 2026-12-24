# DTC (5X): quiet night mode (Issue 147, point 20)
#
# Between two times of day (22:00 to 06:00 at first) a running print goes to 50 % speed by itself and back to 100 % in
# the morning. A speed set by hand always wins: the automatic then leaves this print alone until somebody switches it on
# again. Before a print that touches the night, both finish times are calculated from the G-code.
#
#   GET  /server/d5x/nacht                          settings and what happens in the running print
#   POST /server/d5x/nacht         an, von, bis     change the settings
#   GET  /server/d5x/nacht/vorschau  filename       both finish times if this file were started now
#   POST /server/d5x/nacht/wahl    leise, filename  quiet tonight? without filename: for the running print
#
# moonraker.conf:  [d5x_nacht]
#                  zone: Europe/Berlin
#
# Known limit: a speed command inside the print file (M220, only with the prime tower, which is off for this printer)
# looks like one given by hand. The print then stays at the speed of the file.
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
import time
import zoneinfo
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

NAMESPACE = "d5x_nacht"
QUIET = 0.5  # "Leise 50 %", same step as in the phone app
EPS = 0.005
SETTLE_S = 1.5  # Klipper reports the new speed a moment after the command
CHUNKS = (
    2000  # the walk through the night looks at the print in this many pieces
)
SETTINGS = {"an": True, "von": "22:00", "bis": "06:00"}
CLOCK = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def same(a, b):
    return abs(a - b) < EPS


class Night:
    """The hours between two times of day, in the time zone of the printer (also across the change of summer time)."""

    def __init__(self, von, bis, zone):
        self.von, self.bis, self.zone = von, bis, zone

    def _at(self, day, clock):
        h, m = map(int, clock.split(":"))
        return day.replace(
            hour=h, minute=m, second=0, microsecond=0
        ).timestamp()

    def windows(self, t):
        """the three nights around t as (start, end)"""
        day = datetime.fromtimestamp(t, self.zone)
        for n in (-1, 0, 1):
            d = day + timedelta(days=n)
            end = d if self.von < self.bis else d + timedelta(days=1)
            yield self._at(d, self.von), self._at(end, self.bis)

    def at(self, t):
        """(is it night at t, when that changes)"""
        if self.von == self.bis:
            return False, t + 86400.0
        for a, b in self.windows(t):
            if a <= t < b:
                return True, b
        return False, min(a for a, _ in self.windows(t) if a > t)


def walk(segments, t, night):
    """Finish time of the segments (seconds at 100 %, seconds at 50 %), one after the other, begun at t."""
    dark, change = night.at(t)
    for day_s, night_s in segments:
        left = 1.0
        while left > 0.0:
            need = night_s if dark else day_s
            if t + left * need <= change:
                t += left * need
                break
            left -= (change - t) / need
            t = change
            dark, change = night.at(t)
    return t


class Speed:
    """Who set the speed? Decides what to send. Knows nothing about Moonraker."""

    def __init__(self, job=None):
        job = job or {}
        self.file = job.get("file")
        self.ours = bool(job.get("ours"))  # the 50 % come from here
        self.hand = bool(job.get("hand"))  # set by hand: hands off
        self.choice = job.get("choice")  # None: as set, True / False: asked
        self.expected = None
        self.sending = None  # (from, to) while a command waits in Klipper
        self.settle = 0.0

    def stored(self):
        return {k: getattr(self, k) for k in ("file", "ours", "hand", "choice")}

    def begin(self, file, factor, choice=None):
        """a print begins, or Moonraker or Klipper came back in the middle of one"""
        if file != self.file:
            self.file, self.choice, self.hand = file, choice, False
        elif choice is not None:  # the same file again, asked again
            self.choice = choice
        self.sort_out(factor)

    def sort_out(self, factor):
        """What does the speed mean now? Also after a pause, which brings back the speed from before the pause."""
        self.ours = same(factor, QUIET) and self.ours
        if not self.ours and not same(factor, 1.0):
            self.hand = True
        self.expected = factor

    def seen(self, factor, now):
        """new speed reported by Klipper while printing"""
        if self.sending is not None:
            if not any(same(factor, f) for f in self.sending):
                self.hand, self.ours = True, False
            return
        if now < self.settle or same(factor, self.expected):
            return
        self.hand, self.ours, self.expected = True, False, factor

    def next(self, factor, quiet):
        """(from, to) if the speed has to change now. quiet: it is night and the mode is on"""
        if self.sending is not None or self.hand:
            return None
        if quiet and not self.ours and same(factor, 1.0):
            return 1.0, QUIET
        if not quiet and self.ours:
            return QUIET, 1.0
        return None

    def sent(self, now, factor):
        """The command ran, factor is the speed after it. During a pause it changes nothing: then it is sent again."""
        start, to = self.sending
        self.sending = None
        if self.hand:
            pass
        elif same(factor, to):
            self.ours, self.expected = same(to, QUIET), to
        elif same(factor, start):
            self.expected = start
        else:
            self.hand, self.ours, self.expected = True, False, factor
        self.settle = now + SETTLE_S


def segments(day, night, speed, fit, end, start_s, p=0):
    """[(seconds at 100 %, seconds at 50 %)] from file position p on. day, night: Estimators of the same file, planned at
    100 % and at 50 %; the slow plan is less than twice as long, because short moves never reach their speed anyway."""
    cuts = {p, day.pos[-1]}
    step = max(1, len(day.pos) // CHUNKS)
    cuts.update(q for q in day.pos[::step] if q > p)
    inside = {}
    for i, b in enumerate(day.blocks):
        if b[1] > p:
            cuts.update((max(b[0], p), b[1]))
            inside[max(b[0], p)] = i
    cuts = sorted(cuts)
    out, block_end = [], -1
    base, slope = fit
    for a, b in zip(cuts, cuts[1:]):
        if a in inside:
            block = day.blocks[inside[a]]
            block_end = block[1]
            if block[2] == "change":
                s = max(base + slope * block[4], 1.0)
                out.append((s, s * day.change_factor(QUIET)))
            elif block[2] == "start":
                out.append((start_s, start_s))
            elif block[2] == "end":
                out.append((end, end))
        if a >= block_end:
            n = (day.plan_at(b) - day.plan_at(a)) * speed
            q = (night.plan_at(b) - night.plan_at(a)) * speed
            out.append((n, max(q, n)))
    return [s for s in out if s[0] > 0.0]


class D5XNacht:
    def __init__(self, config):
        self.server = config.get_server()
        self.eventloop = self.server.get_event_loop()
        self.zone = zoneinfo.ZoneInfo(config.get("zone", "Europe/Berlin"))
        self.db = self.server.lookup_component("database")
        self.rz = self.server.load_component(config, "d5x_restzeit")
        self.set = dict(SETTINGS)
        self.starts = {}  # PRINT_START temperatures -> seconds until the first line was printed
        self.speed = Speed()
        self.answers = {}  # file -> choice, given before the start
        self.state = {}
        self.was = None
        self.tables = {}  # (path, time, size) -> (Estimator 100 %, Estimator 50 %, start line)
        self.reading = {}
        self.error = None
        self.task = None
        self.retry = 0.0
        self.measured = False
        self.timer = self.eventloop.register_timer(self._tick)
        from ..common import RequestType

        for path, kind, fn in (
            ("", RequestType.GET | RequestType.POST, self._handle),
            ("/vorschau", RequestType.GET, self._handle_preview),
            ("/wahl", RequestType.POST, self._handle_choice),
        ):
            self.server.register_endpoint("/server/d5x/nacht" + path, kind, fn)
        self.server.register_event_handler("server:klippy_ready", self._ready)
        self.server.register_event_handler(
            "server:klippy_disconnect", self._gone
        )

    async def component_init(self):
        stored = await self.db.get_item(NAMESPACE, "values", {})
        self.set.update(
            {k: v for k, v in stored.get("set", {}).items() if k in SETTINGS}
        )
        self.starts = dict(stored.get("starts", {}))
        self.speed = Speed(stored.get("job"))
        self.timer.start(delay=1.0)

    def _keep(self):
        self.db.insert_item(
            NAMESPACE,
            "values",
            {
                "set": self.set,
                "starts": self.starts,
                "job": self.speed.stored(),
            },
        )

    @property
    def night(self):
        return Night(self.set["von"], self.set["bis"], self.zone)

    # --- the running print
    def _gone(self):
        self.state, self.was = {}, None
        self.speed.sending = None

    async def _ready(self):
        self._gone()
        api = self.server.lookup_component("klippy_apis")
        try:
            state = await api.subscribe_objects(
                {
                    "print_stats": [
                        "state",
                        "filename",
                        "print_duration",
                        "total_duration",
                    ],
                    "virtual_sdcard": ["file_path", "file_position"],
                    "gcode_move": ["speed_factor"],
                    "toolhead": [
                        "max_velocity",
                        "max_accel",
                        "square_corner_velocity",
                        "minimum_cruise_ratio",
                    ],
                },
                self._status,
            )
        except self.server.error as e:
            logger.info(f"d5x_nacht: {e}")
            return
        self._status(state, 0.0)

    def _status(self, status, eventtime):
        for name, values in status.items():
            self.state.setdefault(name, {}).update(values)
        ps = self.state.get("print_stats", {})
        state, file = ps.get("state"), ps.get("filename") or ""
        factor, sp = self._factor(), self.speed
        before, self.was = self.was, state
        old = sp.stored()
        if state == "printing":
            if before not in ("printing", "paused") or file != sp.file:
                sp.begin(file, factor, self.answers.pop(file, None))
                self.measured = False
                self._read(
                    self.state.get("virtual_sdcard", {}).get("file_path")
                )
            elif before == "paused":
                sp.sort_out(factor)
            else:
                sp.seen(factor, time.monotonic())
            self._learn_start(ps)
        if sp.stored() != old:
            self._keep()

    def _factor(self):
        return self.state.get("gcode_move", {}).get("speed_factor") or 1.0

    def _quiet_wanted(self):
        """is this print to be quiet at night?"""
        choice = self.speed.choice
        return self.set["an"] if choice is None else choice

    def _tick(self, eventtime):
        state = self.state.get("print_stats", {}).get("state")
        sp, change = self.speed, None
        if state == "printing":
            sp.seen(self._factor(), time.monotonic())
            quiet = self._quiet_wanted() and self.night.at(time.time())[0]
            change = sp.next(self._factor(), quiet)
        elif state not in (None, "paused") and sp.file is not None:
            # the print is over: the next one must not begin slowly by accident
            if sp.ours and same(self._factor(), QUIET):
                change = sp.next(self._factor(), False)
            elif sp.sending is None:
                self.speed = Speed()
                self._keep()
        if change is not None and eventtime >= self.retry:
            sp.sending = change
            self.task = self.eventloop.create_task(self._send(sp, *change))
        return eventtime + 1.0

    async def _send(self, sp, start, to):
        api = self.server.lookup_component("klippy_apis")
        try:
            await api.run_gcode(
                f"DX_TEMPO_WENN VON={start * 100:g} NACH={to * 100:g}"
            )
            now = await api.query_objects({"gcode_move": ["speed_factor"]})
            factor = now["gcode_move"]["speed_factor"]
        except self.server.error as e:
            logger.info(f"d5x_nacht: {e}")
            sp.sending = None
            self.retry = self.eventloop.get_loop_time() + 10.0
            return
        if sp.sending is not None:
            self.state.setdefault("gcode_move", {})["speed_factor"] = factor
            sp.sent(time.monotonic(), factor)
            self._keep()

    # --- finish times
    def _key(self, path):
        st = os.stat(path)
        return path, st.st_mtime, st.st_size

    def _read(self, path):
        """Both plans of the file, in a process of its own at the lowest priority (200 MB take a few minutes)."""
        if not path or not os.path.isfile(path):
            return None
        key = self._key(path)
        if key in self.tables:
            return self.tables[key]
        if key not in self.reading:
            self.reading[key] = self.eventloop.create_task(self._reader(key))
        return None

    async def _reader(self, key):
        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                os.path.abspath(__file__),
                key[0],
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
            day, night, line = await self.eventloop.run_in_thread(
                json.loads, out
            )
            from .d5x_restzeit import Estimator

            while len(self.tables) > 3:
                self.tables.pop(next(iter(self.tables)))
            self.tables[key] = Estimator(day), Estimator(night), line
            self.error = None
        except asyncio.CancelledError:
            if proc is not None and proc.returncode is None:
                proc.kill()
            raise
        except Exception as e:
            self.error = f"G-Code nicht lesbar: {e}"
            self.tables[key] = None
            logger.exception("d5x_nacht")
        finally:
            self.reading.pop(key, None)

    def _learn_start(self, ps):
        """heating, homing and mesh before the first line: known once a file with the same temperatures was printed"""
        if self.measured or not (ps.get("print_duration") or 0.0) > 0.0:
            return
        self.measured = True
        t = self._read(self.state.get("virtual_sdcard", {}).get("file_path"))
        s = (ps.get("total_duration") or 0.0) - ps["print_duration"]
        # a Moonraker that starts in the middle of a print sees a large print_duration: the difference is still right
        if t and t[2] and s > 0.0:
            self.starts[t[2]] = round(s, 1)
            self._keep()

    def _finish(self, table, now, p=0, elapsed=0.0):
        """(finish quiet, finish at 100 %, is the start included)"""
        day, night, line = table
        est, known = self.rz.est, self.rz.known
        fit, speed = (known["change"], known["slope"]), known["speed"]
        if p and est is not None:
            fit, speed = est.fit, est.speed
        start = self.starts.get(line)
        segs = segments(
            day,
            night,
            speed,
            fit,
            known["end"],
            max((start or 0.0) - elapsed, 0.0),
            p,
        )
        return (
            walk(segs, now, self.night),
            now + sum(s[0] for s in segs),
            start is not None or line is None,
        )

    async def _handle_preview(self, web_request):
        file = web_request.get_str("filename")
        fm = self.server.lookup_component("file_manager")
        root = os.path.realpath(fm.get_directory("gcodes"))
        path = os.path.realpath(os.path.join(root, file))
        if not path.startswith(root + os.sep) or not os.path.isfile(path):
            raise self.server.error("Datei nicht gefunden", 404)
        now = time.time()
        dark, change = self.night.at(now)
        out = {"an": self.set["an"], "von": self.set["von"]}
        out["bis"], out["reading"], out["error"] = self.set["bis"], False, None
        # a print that is surely over before the night begins needs no question and no reading
        rough = (fm.get_file_metadata(file) or {}).get("estimated_time") or 0.0
        if not dark and 0.0 < rough and now + 2.0 * rough + 1800.0 < change:
            return dict(out, frage=False)
        table = self._read(path)
        if table is None and self._key(path) in self.reading:
            # small files are ready at once, a large one shows "rechnet" in the page
            await asyncio.wait({self.reading[self._key(path)]}, timeout=2.0)
            table = self._read(path)
        if table is None:
            broken = self._key(path) in self.tables
            return dict(
                out,
                frage=self.set["an"],
                reading=not broken,
                error=self.error if broken else None,
            )
        quiet, full, exact = self._finish(table, now)
        return dict(
            out,
            frage=self.set["an"] and quiet - full > 30.0,
            fertig_leise=round(quiet),
            fertig_normal=round(full),
            mit_start=exact,
        )

    async def _handle_choice(self, web_request):
        quiet = web_request.get_boolean("leise")
        file = web_request.get_str("filename", None)
        if file is not None:
            self.answers = {file: quiet}  # only the last question counts
            return {"leise": quiet}
        if self.was not in ("printing", "paused"):
            raise self.server.error("Es läuft kein Druck", 409)
        sp = self.speed
        sp.choice = quiet
        if quiet and sp.hand and same(self._factor(), 1.0):
            sp.hand, sp.expected = False, 1.0
        elif quiet and sp.hand:
            raise self.server.error(
                "Das Tempo ist von Hand gestellt. Erst auf 100 % stellen.", 409
            )
        self._keep()
        return self._report()

    async def _handle(self, web_request):
        from ..common import RequestType

        if web_request.get_request_type() == RequestType.POST:
            new = dict(self.set)
            new["an"] = web_request.get_boolean("an", new["an"])
            for k in ("von", "bis"):
                new[k] = web_request.get_str(k, new[k])
                if not CLOCK.fullmatch(new[k]):
                    raise self.server.error("Uhrzeit bitte als HH:MM", 400)
            if new["von"] == new["bis"]:
                raise self.server.error(
                    "Beginn und Ende dürfen nicht gleich sein", 400
                )
            self.set = new
            self._keep()
        return self._report()

    def _report(self):
        now, sp = time.time(), self.speed
        dark, change = self.night.at(now)
        out = dict(self.set, nacht=dark, wechsel=round(change), stand=None)
        if self.was not in ("printing", "paused"):
            return out
        f = self._factor()
        out["tempo"] = round(f * 100)
        out["stand"] = (
            "hand"
            if sp.hand
            else "leise"
            if sp.ours
            else "wartet"
            if self._quiet_wanted()
            else "aus"
        )
        table = self._read(self.state["virtual_sdcard"].get("file_path"))
        p = self.state["virtual_sdcard"].get("file_position") or 0
        if table and not sp.hand:
            ps = self.state["print_stats"]
            spent = (ps.get("total_duration") or 0.0) - (
                ps.get("print_duration") or 0.0
            )
            quiet, full, exact = self._finish(table, now, p, spent)
            out.update(
                fertig_leise=round(quiet),
                fertig_normal=round(full),
                mit_start=exact or (ps.get("print_duration") or 0.0) > 0.0,
            )
            out["fertig"] = (
                out["fertig_leise"]
                if self._quiet_wanted()
                else out["fertig_normal"]
            )
        return out


def load_component(config):
    return D5XNacht(config)


def start_line(path):
    """The temperatures of PRINT_START: files with the same ones need about the same time to get ready."""
    with open(path, "rb") as f:
        for raw in f:
            if raw.upper().startswith((b"PRINT_START", b"DX_PLOT_START")):
                words = raw.decode(errors="replace").upper().split()
                keep = ("BED=", "CHAMBER=", "CHAMBER_WAIT=", "BED_SOAK=")
                return " ".join(
                    words[:1] + [w for w in words if w.startswith(keep)]
                )
    return None


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from d5x_restzeit import read_gcode

    limits = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    json.dump(
        [
            read_gcode(sys.argv[1], limits),
            read_gcode(sys.argv[1], limits, QUIET),
            start_line(sys.argv[1]),
        ],
        sys.stdout,
    )
