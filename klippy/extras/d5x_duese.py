# DTC: clogged nozzle, felt at the purge (Issue 147, 16).
#
# After every tool change the station pushes the same amount of filament at the same speed. The load cell in the INDX
# head shows how hard that is. Above the limit the nozzle is taken for clogged:
#   1. purge again, at most `tries` times (2)
#   2. then d5x_ace.py changes to a spare head with the same material, colour and nozzle
#   3. without one it pauses the print
# This module only measures and purges, d5x_ace.py asks for the result (take()).
#
# Known limit: a print with one tool has no change, so it is only checked at its first purge. What clogs later stays
# unnoticed here.
#
# The limits are NOT measured. DX_DUESE shows what every tool needed, that is how the right ones are found.
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: GPL-3.0-or-later
import collections
import logging
import math

KEEP_S = 10.0  # of samples, during a purge all since its start
REST_S = 0.25  # the head stands still before the purge: this is zero
PART = (
    0.4  # last part of the purge that counts, the pressure has built up by then
)
MIN_PURGE_S = 0.4  # shorter purges say nothing
LATE_S = 2.0  # wait at most so long for the last samples


class D5XDuese:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        self.enable = config.getboolean("enable", True)
        self.limits = list(config.getfloatlist("limit_force"))
        self.measured = config.getboolean("limit_measured", False)
        self.tries = config.getint("tries", 2, minval=0, maxval=5)
        self.samples = collections.deque()  # (print time, grams)
        self.keep_from = math.inf  # print time, while a purge is measured
        self.connected = False
        self.last = {}  # tool -> grams of its last purge
        self.highest = {}  # tool -> highest value that was no clog
        self.result = None  # of the last purge, until d5x_ace takes it
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.gcode.register_command("_DX_DUESE_SPUELEN", self.cmd_SPUELEN)
        self.gcode.register_command(
            "DX_DUESE",
            self.cmd_DUESE,
            desc="Clogged nozzle: AN=0|1 T=<tool> GRENZE=<g> GEMESSEN=0|1, without parameters a report",
        )

    def _ready(self):
        self.kin = self.printer.lookup_object("d5x_kinematics")
        self.toolhead = self.printer.lookup_object("toolhead")
        sv = self.printer.lookup_object("save_variables", None)
        saved = sv.allVariables if sv is not None else {}
        self.enable = bool(saved.get("d5x_duese_an", self.enable))
        self.measured = bool(saved.get("d5x_duese_gemessen", self.measured))
        for t in range(len(self.limits)):
            name = "d5x_duese_grenze_t%d" % t
            self.limits[t] = float(saved.get(name, self.limits[t]))
        probe = self.printer.lookup_object("load_cell_probe", None)
        # Kalico keeps the load cell inside the probe; its own add_client() delivers finished taps, not samples
        cell = getattr(probe, "_load_cell", None)
        if cell is None:
            logging.info("d5x_duese: no load cell, nothing is checked")
            return
        cell.add_client(self._samples)
        self.connected = True

    def _samples(self, msg):
        for row in msg["data"]:
            if row[1] is not None:  # None: not calibrated
                self.samples.append((row[0], row[1]))
        if self.samples:
            oldest = min(self.samples[-1][0] - KEEP_S, self.keep_from)
            while self.samples[0][0] < oldest:
                self.samples.popleft()
        return True

    def _mean(self, start, end):
        """Mean of the samples in this time, None without enough of them; waits for the last ones."""
        give_up = self.reactor.monotonic() + LATE_S
        while not self.samples or self.samples[-1][0] < end:
            now = self.reactor.monotonic()
            if now > give_up or self.printer.is_shutdown():
                return None
            self.reactor.pause(now + 0.02)
        grams = [g for t, g in self.samples if start <= t <= end]
        return sum(grams) / len(grams) if len(grams) >= 10 else None

    def _purge(self, mm, feed):
        """Pushes the filament out, returns the start and the end (print time)."""
        start = self.toolhead.get_last_move_time()
        self.gcode.run_script_from_command("G1 E%.3f F%.1f" % (mm, feed))
        end = self.toolhead.get_last_move_time()
        return start, end

    # ------------------------------------------------------------ commands
    def cmd_SPUELEN(self, gcmd):
        """E= F=  the purge of the station (_DX_STATION_PURGE), head at the chute, nozzle hot, M83"""
        mm = gcmd.get_float("E", above=0.0)
        feed = gcmd.get_float("F", above=0.0)
        tool = self.kin.active_tool
        self.result = None
        limit = self.limits[tool] if 0 <= tool < len(self.limits) else 0.0
        if (
            not self.enable
            or not self.connected
            or limit <= 0.0
            or mm / feed * 60.0 < MIN_PURGE_S
        ):
            self._purge(mm, feed)
            return
        self.toolhead.dwell(REST_S)
        self.keep_from = self.toolhead.get_last_move_time() - REST_S
        try:
            self._measured_purges(gcmd, tool, limit, mm, feed)
        finally:
            self.keep_from = math.inf

    def _measured_purges(self, gcmd, tool, limit, mm, feed):
        rest = None
        for attempt in range(self.tries + 1):
            start, end = self._purge(mm, feed)
            self.toolhead.wait_moves()
            if rest is None:
                # once: after a purge against a clog the pressure stays, that is no zero any more
                rest = self._mean(start - REST_S, start)
            push = self._mean(end - PART * (end - start), end)
            if rest is None or push is None:
                logging.info("d5x_duese: no force for this purge")
                if not attempt:
                    return
                break  # the verdict of the purge before stands: clogged
            # an INDX head shows less under pressure
            grams = abs(push - rest)
            self.last[tool] = round(grams)
            clogged = grams >= limit
            if not clogged or attempt == self.tries:
                break
            gcmd.respond_info(
                "T%d: Düse sieht verstopft aus (%d g beim Spülen, Grenze %d g%s). Freispülen %d von %d."
                % (
                    tool,
                    grams,
                    limit,
                    "" if self.measured else ", ungemessen",
                    attempt + 1,
                    self.tries,
                )
            )
        if attempt:
            # more pellets in the bin than the one the station counts
            self.gcode.run_script_from_command(
                "DX_STATION_COUNT ADD=%d" % attempt
            )
        if not clogged:
            self.highest[tool] = max(self.highest.get(tool, 0), round(grams))
            if attempt:
                gcmd.respond_info(
                    "T%d: Düse ist wieder frei (%d g), der Druck läuft weiter."
                    % (tool, grams)
                )
        self.result = {
            "tool": tool,
            "gramm": round(grams),
            "grenze": limit,
            "gespuelt": attempt,
            "verstopft": clogged,
        }

    def take(self):
        """The tool that stayed clogged at the last purge, or None. Every result is given out once."""
        result, self.result = self.result, None
        return result["tool"] if result and result["verstopft"] else None

    def cmd_DUESE(self, gcmd):
        on = gcmd.get_int("AN", None, minval=0, maxval=1)
        limit = gcmd.get_float("GRENZE", None, minval=20.0, maxval=5000.0)
        measured = gcmd.get_int("GEMESSEN", None, minval=0, maxval=1)
        if limit is not None:
            tool = gcmd.get_int("T", minval=0, maxval=len(self.limits) - 1)
            if self.limits[tool] <= 0.0:
                raise gcmd.error("T%d hat keine Düse" % tool)
            self.limits[tool] = limit
            self._save("grenze_t%d" % tool, limit)
        if on is not None:
            self.enable = bool(on)
            self._save("an", on)
        if measured is not None:
            self.measured = bool(measured)
            self._save("gemessen", measured)
        lines = [
            "Düse verstopft erkennen: %s, Grenzen %s%s"
            % (
                "an" if self.enable else "aus",
                "gemessen" if self.measured else "UNGEMESSEN",
                "" if self.connected else ". Keine Waage: es wird nichts erkannt",
            )
        ]  # fmt: skip
        for t, value in enumerate(self.limits):
            if value <= 0.0:
                continue
            lines.append(
                "T%d: Grenze %d g%s"
                % (
                    t,
                    value,
                    ", zuletzt %d g, frei höchstens %s"
                    % (
                        self.last[t],
                        "%d g" % self.highest[t] if t in self.highest else "-",
                    )
                    if t in self.last
                    else "",
                )
            )
        gcmd.respond_info("\n".join(lines))

    def _save(self, name, value):
        self.gcode.run_script_from_command(
            "SAVE_VARIABLE VARIABLE=d5x_duese_%s VALUE=%s" % (name, value)
        )

    def get_status(self, eventtime):
        return {
            "an": self.enable and self.connected,
            "grenze_g": list(self.limits),
            "gemessen": self.measured,
            "zuletzt_g": {"T%d" % t: g for t, g in self.last.items()},
        }


def load_config(config):
    return D5XDuese(config)
