# DTC: the nozzle measures its own pressure advance and its highest flow (Issue 147, 17). Only between prints.
#
# Over the purge chute, in the air, with the load cell of the INDX head:
#   1. more and more filament until the force says that it does not melt fast enough any more -> highest flow
#   2. slow and fast in turns with several pressure advance values -> the one that leaves no pressure behind
# The values belong to a nozzle AND its filament (tool, material, colour). After every tool change the ones of the tool
# in the head are set; a tool without values gets the pressure_advance of [extruder]. The highest flow is only stored
# and shown: how fast a print is, is up to the slicer.
#
# Idea and method: INDX_auto_PA (github.com/oliv2776/INDX_auto_PA, commit 47a925ce16933bcdfedd7c42f0b7a86ed41456c6,
# AGPL-3.0-or-later). It is an experiment for one printer, tested there on one nozzle, no delta. The arithmetic taken
# from it is in d5x_pa_rechnung.py, the origin of every part is named there. This file is our own.
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: AGPL-3.0-or-later
import json
import logging
import math
import os
import time

import numpy as np

from . import d5x_pa_rechnung as rechnung

STATE_VERSION = 1
LATE_S = 3.0  # wait at most so long for the last samples
REST_S = 0.15  # the last part of the pause before a level is its zero
PAUSE_S = 0.4
SMOOTH_S = (
    0.04  # pressure_advance_smooth_time while measuring, the default of Klipper
)
REACH_MM = 2.0  # so far from the chute the to and fro may go, checked with the CAD of v24
MOVE_MM2 = 3.8  # filament per mm of the way to and fro, below max_extrude_cross_section (4)
SLOW_PART = 0.2  # of the fast flow; with less the nozzle runs empty after every step down
FAST_PART = 0.6  # of the highest flow, at most so fast in the advance test
SIGNS = {
    "kraft": "die Kraft steigt zu stark",
    "unruhe": "die Kraft wird unruhig",
    "kalt": "die Düse kühlt aus",
    "rutscht": "der Motor rutscht durch",
}


class NotUsable(Exception):
    """The measurement ran, but its result must not be used."""


class D5XDruckausgleich:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        self.enable = config.getboolean("enable", True)
        self.path = os.path.expanduser(config.get("state_file"))
        self.height = config.getfloat("height", 12.0, minval=5.0, maxval=60.0)
        self.delay = config.getfloat("sensor_delay", 0.003, minval=0.0)
        self.max_force = config.getfloat("max_force", 2200.0, above=0.0)
        self.levels = config.getint("flow_levels", 14, minval=8, maxval=30)
        self.level_time = config.getfloat("flow_level_time", 1.5, above=0.5)
        self.advance_max = config.getfloat("advance_max", 0.08, above=0.0)
        self.advance_steps = config.getint("advance_steps", 9, minval=5)
        self.cycles = config.getint("advance_cycles", 9, minval=4)
        self.slow_s, self.fast_s = config.getfloatlist("advance_times", count=2)
        # nozzle diameter -> (highest flow of the flow test, fast flow of the advance test), mm3/s
        self.flows = {
            float(line[0]): (float(line[1]), float(line[2]))
            for line in config.getlists("flows", seps=(",", "\n"), count=3)
        }
        for nozzle, (top, fast) in self.flows.items():
            # never faster than this, see cmd_MESSEN
            way = self._way(min(fast, FAST_PART * top)) / 2.0
            if way > REACH_MM:
                raise config.error(
                    "d5x_druckausgleich: advance_times and flows of the %.2f mm nozzle move the head %.1f mm to each "
                    "side, only %.1f mm are free over the chute"
                    % (nozzle, way, REACH_MM)
                )
        self.temperatures = {
            name.strip().upper(): float(value)
            for name, value in config.getlists(
                "temperatures", seps=(":", ","), count=2
            )
        }
        self.values = []
        self.samples = None  # list while something is measured
        self.connected = False
        self.ready = False
        self.queue = []
        self.job = {"werkzeug": -1, "schritt": "", "anteil": 0.0}
        self.running = self.stop = False
        self.used_mm = 0.0
        self.results = {}  # tool -> text of the last run
        for event, handler in (
            ("klippy:ready", self._ready),
            ("d5x:tool_changed", self._apply),
            ("d5x:heads_changed", self._apply),
            ("print_stats:start_printing", self._apply),
        ):
            self.printer.register_event_handler(event, handler)
        self.gcode.register_command(
            "_DX_DRUCKAUSGLEICH_MESSEN", self.cmd_MESSEN
        )
        self.gcode.register_command(
            "DX_DRUCKAUSGLEICH",
            self.cmd_DRUCKAUSGLEICH,
            desc="Pressure advance and highest flow per nozzle and filament: T=<tool> [TEMP=] or ALLE=1 [NUR_FEHLENDE=1] "
            "measures, STOPP=1, AN=0|1, VERGESSEN=<tool>, without parameters a report",
        )

    # ------------------------------------------------------------ setup
    def _ready(self):
        self.kin = self.printer.lookup_object("d5x_kinematics")
        self.toolhead = self.printer.lookup_object("toolhead")
        self.kinematics = self.toolhead.get_kinematics()
        self.stepper = self.printer.lookup_object("extruder").extruder_stepper
        self.default = self.stepper.config_pa
        self.ace = self.printer.lookup_object("d5x_ace", None)
        self.job_stats = self.printer.lookup_object("print_stats", None)
        sv = self.printer.lookup_object("save_variables", None)
        saved = sv.allVariables if sv is not None else {}
        self.enable = bool(saved.get("d5x_druckausgleich_an", self.enable))
        self._load()
        probe = self.printer.lookup_object("load_cell_probe", None)
        # Kalico keeps the load cell inside the probe; its own add_client() delivers finished taps, not samples
        cell = getattr(probe, "_load_cell", None)
        if cell is not None:
            cell.add_client(self._collect)
            self.connected = True
        self.ready = True
        # the other modules get ready first: d5x_kinematics then knows the tool in the head
        self.reactor.register_callback(lambda eventtime: self._apply())

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self.values = list(json.load(f)["werte"])
        except FileNotFoundError:
            return
        except (OSError, ValueError, KeyError, TypeError):
            logging.exception("d5x_druckausgleich: %s is unreadable", self.path)

    def _store(self):
        temp = self.path + ".tmp"
        data = {"version": STATE_VERSION, "werte": self.values}
        try:
            with open(temp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1, ensure_ascii=False)
            os.replace(temp, self.path)
        except OSError:  # disk full: no reason to stop the printer
            logging.exception("d5x_druckausgleich: %s not written", self.path)
            self.printer.lookup_object("gcode").respond_info(
                "DTC: Druckausgleich gilt nur bis zum Neustart. Die Datei lässt sich nicht schreiben, ist die Speicherkarte voll?"
            )

    # ------------------------------------------------------------ values
    def _head(self, tool):
        heads = self.ace.heads if self.ace is not None else []
        return heads[tool] if 0 <= tool < len(heads) else None

    def lookup(self, tool):
        """Values for what is in this tool now: its own, else those of another nozzle of this size with this filament."""
        head = self._head(tool)
        if head is None or not head["material"]:
            return None
        same = [
            v
            for v in self.values
            if v["material"] == head["material"].upper()
            and v["farbe"] == head["color"]
            and v["duese"] == head["nozzle"]
        ]
        own = [v for v in same if v["werkzeug"] == tool]
        return (own or same or [None])[-1]

    def _apply(self, *args):
        """Pressure advance of the tool in the head. Nothing during a measurement, that ends with _apply() itself."""
        if not self.ready or not self.enable or self.job["werkzeug"] >= 0:
            return
        value = self.lookup(self.kin.active_tool)
        advance = value["pa"] if value is not None else self.default
        if abs(advance - self.stepper.pressure_advance) > 1e-6:
            self._set_advance(advance)

    def _set_advance(self, advance):
        self.gcode.run_script_from_command(
            "SET_PRESSURE_ADVANCE ADVANCE=%.4f" % advance
        )

    # ------------------------------------------------------------ force
    def _collect(self, msg):
        if self.samples is not None:
            self.samples += [
                (row[0], row[1]) for row in msg["data"] if row[1] is not None
            ]
        return True

    def _force(self, start, end):
        """(times, grams) of this part, times corrected by the delay of the load cell; waits for the last samples."""
        give_up = self.reactor.monotonic() + LATE_S
        while not self.samples or self.samples[-1][0] - self.delay < end:
            now = self.reactor.monotonic()
            if now > give_up or self.printer.is_shutdown():
                raise NotUsable("die Waage schickt keine Werte")
            self.reactor.pause(now + 0.02)
        t, g = np.array(self.samples).T
        t = t - self.delay
        part = slice(*np.searchsorted(t, (start, end)))
        # everything before is done with
        self.samples = self.samples[part.start :]
        return t[part], g[part]

    # ------------------------------------------------------------ the two tests
    def _run(self, script):
        self.gcode.run_script_from_command(script)

    def _extrude(self, mm3, seconds, sideways=0.0):
        mm = mm3 / self.area
        self.used_mm += mm
        if sideways:
            self._run(
                "G1 X%.4f E%.5f F%.3f"
                % (sideways, mm, abs(sideways) / seconds * 60.0)
            )
        else:
            self._run("G1 E%.5f F%.3f" % (mm, mm / seconds * 60.0))

    def _flow_test(self, top, target):
        """More and more filament; ends early at the first sure sign. Returns (highest flow or None, sign, exponent)."""
        heater = self.printer.lookup_object("extruder").get_heater()
        levels = []
        self._set_advance(0.0)
        for i in range(self.levels):
            flow = top * (0.15 + 0.85 * i / (self.levels - 1))
            self.toolhead.dwell(PAUSE_S)
            start = self.toolhead.get_last_move_time()
            self._extrude(flow * self.level_time, self.level_time)
            end = self.toolhead.get_last_move_time()
            self.toolhead.wait_moves()
            temp = heater.get_temp(self.reactor.monotonic())[0]
            t, g = self._force(start - REST_S, end)
            zero = g[t < start]
            push = g[t > start + 0.5 * (end - start)]
            if len(zero) < 8 or len(push) < 20:
                raise NotUsable("die Waage schickt zu wenig Werte")
            # an INDX head shows less under pressure
            levels.append(
                {
                    "flow": flow,
                    "force": abs(float(np.mean(push) - np.mean(zero))),
                    "sign": float(np.sign(np.mean(push) - np.mean(zero))),
                    "spread": float(np.std(push)),
                    "drop": target - temp,
                }
            )
            self.job["anteil"] = 0.2 * (i + 1) / self.levels
            verdict = rechnung.judge_levels(levels)
            if verdict["flow"] is not None or levels[-1]["force"] > (
                self.max_force
            ):
                break
        self.direction = float(np.sign(sum(lv["sign"] for lv in levels)))
        if verdict["curve"] is None:
            raise NotUsable("schon bei wenig Filament zu viel Kraft")
        logging.info(
            "d5x_druckausgleich: levels %s %s",
            [(round(lv["flow"], 1), round(lv["force"])) for lv in levels],
            verdict,
        )
        flow, sign = verdict["flow"], verdict["sign"]
        if flow is None and levels[-1]["force"] > self.max_force:
            flow, sign = levels[-1]["flow"], "kraft"
        return flow, sign, verdict["curve"][1]

    def _way(self, fast):
        """mm sideways of one cycle, half of it to each side of the chute."""
        return fast * (SLOW_PART * self.slow_s + self.fast_s) / MOVE_MM2

    def _advance_test(self, fast, exponent):
        """Slow and fast in turns, once per pressure advance value."""
        slow = SLOW_PART * fast
        way = self._way(fast)
        self._run("G1 X%.4f F600" % (-way / 2.0))
        blocks, side = [], 1.0
        for i in range(self.advance_steps):
            advance = self.advance_max * i / (self.advance_steps - 1)
            self._run(
                "SET_PRESSURE_ADVANCE ADVANCE=%.4f SMOOTH_TIME=%.3f"
                % (advance, SMOOTH_S)
            )
            up, down, end = [], [], []
            start = self.toolhead.get_last_move_time()
            for cycle in range(self.cycles + 1):
                for flow, seconds, times in (
                    (slow, self.slow_s, up),
                    (fast, self.fast_s, down),
                ):
                    self._extrude(
                        flow * seconds,
                        seconds,
                        side * flow * seconds / MOVE_MM2,
                    )
                    self.toolhead.register_lookahead_callback(times.append)
                side = -side
            # the last slow part, on the spot where the next value begins
            self._extrude(
                slow * self.slow_s,
                self.slow_s,
                side * slow * self.slow_s / MOVE_MM2,
            )
            self.toolhead.register_lookahead_callback(end.append)
            self._run("G1 X%.4f F600" % (-side * slow * self.slow_s / MOVE_MM2))
            self.toolhead.wait_moves()
            t, g = self._force(start, end[0])
            block = {
                "pa": advance,
                # the first cycle still has the pressure of the start in it
                "up": up[1:],
                "down": down[1:],
                "end": end[0],
            }
            smooth = SMOOTH_S if advance else 0.0
            blocks.append(
                rechnung.judge_block(
                    t, self.direction * g, block, slow, fast, exponent, smooth
                )
            )
            self.job["anteil"] = 0.2 + 0.75 * (i + 1) / self.advance_steps
        logging.info(
            "d5x_druckausgleich: ms missing %s",
            [
                (b["pa"], round(1000.0 * float(np.median(b["rest"])), 1))
                for b in blocks
                if b["rest"]
            ],
        )
        return rechnung.judge_advance(blocks, self.advance_max)

    # ------------------------------------------------------------ one tool
    def _refusal(self, tool):
        """Why this tool cannot be measured now, or None."""
        if self.job_stats is not None and self.job_stats.state in (
            "printing",
            "paused",
        ):
            return "Der Drucker druckt. Gemessen wird nur vor dem Druck"
        if self.kin.dry_run:
            return "Trockenlauf ist an, da kommt kein Filament"
        if not self.connected:
            return "Keine Waage am Kopf gefunden"
        homed = self.toolhead.get_status(self.reactor.monotonic())["homed_axes"]
        if not all(axis in homed for axis in "xyz"):
            return "Der Drucker kennt seine Position nicht, erst G28"
        head = self._head(tool)
        if head is None or head["nozzle"] not in self.flows:
            return "T%d hat keine Düse, die gemessen werden kann" % tool
        if not head["material"]:
            return (
                "T%d: kein Filament eingetragen (D5X_HEAD_SET HEAD=%d MATERIAL= COLOR=)"
                % (tool, tool)
            )
        return None

    def cmd_MESSEN(self, gcmd):
        """T= [TEMP=]  one tool, from the change to the wiped nozzle"""
        tool = gcmd.get_int("T", minval=0, maxval=7)
        refusal = self._refusal(tool)
        if refusal:
            raise gcmd.error(refusal)
        head = dict(self._head(tool))
        material = head["material"].upper()
        temp = gcmd.get_float(
            "TEMP", self.temperatures.get(material), above=0.0
        )
        if temp is None:
            raise gcmd.error(
                "Keine Temperatur für %s bekannt, bitte TEMP= angeben"
                % material
            )
        top, fast = self.flows[head["nozzle"]]
        self.area = math.pi * 1.75**2 / 4.0
        self.used_mm = 0.0
        self.job.update(werkzeug=tool, schritt="wechseln", anteil=0.0)
        problem, advance = "", None
        try:
            self._run("T%d" % tool)
            self._run("_DX_DRUCKAUSGLEICH_PLATZ HOEHE=%.2f" % self.height)
            self._run("M109 S%.1f" % temp)
            self._run("SAVE_GCODE_STATE NAME=dx_druckausgleich\nG91\nM83")
            try:
                self.samples = []
                spot = self.toolhead.get_position()
                self.kinematics.purge_spot = (spot[0], spot[1], REACH_MM)
                # fresh filament at the tip
                self._extrude(12.0, 1.5)
                self.job["schritt"] = "tempo"
                limit, sign, exponent = self._flow_test(top, temp)
                highest = (
                    limit * (1.0 - rechnung.DERATE)
                    if limit is not None
                    else top
                )
                self.job["schritt"] = "ecken"
                advance = self._advance_test(
                    min(fast, FAST_PART * highest), exponent
                )
                problem = advance["problem"]
            except NotUsable as e:
                problem = str(e)
            finally:
                self.samples = None
                self.kinematics.purge_spot = None
                self._run(
                    "RESTORE_GCODE_STATE NAME=dx_druckausgleich\n"
                    "SET_PRESSURE_ADVANCE ADVANCE=%.4f SMOOTH_TIME=%.3f"
                    % (self.default, self.stepper.config_smooth_time)
                )
            self.job["schritt"] = "wischen"
            self._run(
                "DX_STATION_COUNT ADD=%d"
                % math.ceil(self.used_mm * self.area / 10.5)
            )
            self._run(
                "DX_PRIME_STATION TOOL=%d TEMP=%.1f TYPE=%s"
                % (tool, temp, material)
            )
        finally:
            self.job.update(werkzeug=-1, schritt="", anteil=0.0)
        if not problem:
            self.values = [
                v
                for v in self.values
                if (v["werkzeug"], v["material"], v["farbe"])
                != (tool, material, head["color"])
            ]
            self.values.append(
                {
                    "werkzeug": tool,
                    "duese": head["nozzle"],
                    "material": material,
                    "farbe": head["color"],
                    "temp": temp,
                    "pa": round(advance["pa"], 4),
                    "tempo": round(highest, 1),
                    "tempo_ende": sign,  # empty: more would work too, the test ended there
                    "zeit": time.strftime("%Y-%m-%d %H:%M"),
                }
            )
            self._store()
            text = "T%d %s: %s, %.1f g" % (
                tool,
                material,
                self._text(self.values[-1]),
                self.used_mm * self.area * 1.24 / 1000.0,
            )
        else:
            text = "T%d %s: nicht übernommen, %s" % (tool, material, problem)
        logging.info("d5x_druckausgleich: %s %s", text, advance)
        self.results[tool] = text
        self._apply()
        gcmd.respond_info(text)

    @staticmethod
    def _text(value):
        text = "Druckausgleich %.3f s, Höchsttempo %s%.0f mm³/s" % (
            value["pa"],
            "" if value["tempo_ende"] else "mindestens ",
            value["tempo"],
        )
        if value["tempo_ende"]:
            text += " (darüber: %s)" % SIGNS[value["tempo_ende"]]
        return text

    # ------------------------------------------------------------ several tools
    def _next(self, eventtime):
        """One tool after the other, each a G-code command of its own: between them STOPP=1 and a print get their turn."""
        why = None
        while self.queue and why is None:
            tool, temp = self.queue.pop(0)
            if self.stop:
                why = "gestoppt"
                break
            why = self._refusal(tool)
            if why is not None:
                break
            try:
                self.gcode.run_script(
                    "_DX_DRUCKAUSGLEICH_MESSEN T=%d%s"
                    % (tool, " TEMP=%.1f" % temp if temp else "")
                )
            except self.printer.command_error as e:
                why = str(e)
        self.queue, self.stop = [], False
        if self.job_stats is None or self.job_stats.state not in (
            "printing",
            "paused",
        ):
            self.gcode.run_script("M104 S0")
        self.running = False
        self.gcode.respond_info(
            "Druckausgleich: fertig"
            if why is None
            else "Druckausgleich abgebrochen: %s" % why
        )

    def cmd_DRUCKAUSGLEICH(self, gcmd):
        on = gcmd.get_int("AN", None, minval=0, maxval=1)
        tool = gcmd.get_int("T", None, minval=0, maxval=7)
        forget = gcmd.get_int("VERGESSEN", None, minval=0, maxval=7)
        temp = gcmd.get_float("TEMP", None, above=0.0)
        if gcmd.get_int("STOPP", 0):
            if self.running:
                self.stop = True
                gcmd.respond_info(
                    "Druckausgleich: hält nach diesem Werkzeug an"
                )
            return
        if on is not None:
            self.enable = bool(on)
            self._run(
                "SAVE_VARIABLE VARIABLE=d5x_druckausgleich_an VALUE=%d" % on
            )
            if on:
                self._apply()
            else:
                self._set_advance(self.default)
        if forget is not None:
            self.values = [v for v in self.values if v["werkzeug"] != forget]
            self._store()
            self._apply()
        if tool is None and not gcmd.get_int("ALLE", 0):
            return self._report(gcmd)
        if self.running:
            raise gcmd.error("Die Messung läuft schon")
        tools = [tool] if tool is not None else self._loaded()
        if gcmd.get_int("NUR_FEHLENDE", 0):
            values = {t: self.lookup(t) for t in tools}
            tools = [
                t for t, v in values.items() if v is None or v["werkzeug"] != t
            ]
        if not tools:
            gcmd.respond_info("Druckausgleich: nichts zu messen")
            return
        refusal = self._refusal(tools[0])
        if refusal:
            raise gcmd.error(refusal)
        self.queue = [(t, temp) for t in tools]
        self.running, self.stop, self.results = True, False, {}
        gcmd.respond_info(
            "Druckausgleich: misst %s. Etwa %d Minuten und %d g Filament."
            % (
                ", ".join("T%d" % t for t in tools),
                math.ceil(3.5 * len(tools)),
                math.ceil(1.2 * len(tools)),
            )
        )
        self.reactor.register_callback(self._next)

    def _loaded(self):
        """Tools with a nozzle and a filament, the one in the head first."""
        heads = self.ace.heads if self.ace is not None else []
        tools = [
            i
            for i, head in enumerate(heads)
            if head["enabled"]
            and head["material"]
            and head["nozzle"] in self.flows
        ]
        return sorted(tools, key=lambda t: (t != self.kin.active_tool, t))

    def _report(self, gcmd):
        lines = [
            "Druckausgleich: %s%s"
            % (
                "gemessene Werte an" if self.enable else "aus",
                ""
                if self.connected
                else ". Keine Waage: es kann nicht gemessen werden",
            )
        ]
        for tool in self._loaded():
            value = self.lookup(tool)
            text = "nicht gemessen"
            if value is not None:
                text = self._text(value)
                if value["werkzeug"] != tool:
                    text += (
                        ", von T%d mit dem gleichen Filament"
                        % (value["werkzeug"])
                    )
            lines.append(
                "T%d %s: %s" % (tool, self._head(tool)["material"], text)
            )
        gcmd.respond_info("\n".join(lines))

    def get_status(self, eventtime):
        values = {}
        if self.ready:
            for tool in self._loaded():
                value = self.lookup(tool)
                if value is not None:
                    values["T%d" % tool] = {
                        "pa": value["pa"],
                        "tempo": value["tempo"],
                        "von": value["werkzeug"],
                        "zeit": value["zeit"],
                    }
        return {
            "an": self.enable,
            "laeuft": self.running,
            "werkzeug": self.job["werkzeug"],
            "schritt": self.job["schritt"],
            "anteil": round(self.job["anteil"], 2),
            "offen": [tool for tool, _ in self.queue],
            "ergebnis": dict(
                ("T%d" % tool, text) for tool, text in self.results.items()
            ),
            "werte": values,
        }


def load_config(config):
    return D5XDruckausgleich(config)
