# DTC (5X): maintenance counters and spool rest per tool and dock
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Counts for every tool: tool changes, print time, filament; for every dock:
visits. Knows what is left on each spool and warns before maintenance is due
or a spool runs empty. The counters live in their own file (not in
save_variables, which is rewritten in place) and survive a restart.

What is counted
  Wechsel (tool)  the head took this tool out of its dock (_TOOLCHANGE only; a
                  manual D5X_SET_TOOL corrects the number and is no change)
  dock visits     every put-down and every pick-up at the dock position. After
                  DX_SWAP_DOCKS the visits go to the dock where the tool is.
  Filament        net E travel really sent to the extruder (retractions cancel
                  out), split into moves of the G-code file and moves of the
                  macros (priming, loading). Dry run counts nothing.
  Druckzeit       Klipper's own print_duration, split over the tools

Commands: DX_WARTUNG, DX_WARTUNG_ERLEDIGT, DX_SPULE (config/d5x/d5x_wartung.cfg).
Status: printer.d5x_wartung (Moonraker: /printer/objects/query?d5x_wartung).
"""

import copy
import json
import logging
import math
import os
import threading
import time

TOOLS = tuple(range(9))  # nozzles T0-T7 and the pen
PEN_TOOL = 8
FORMAT = 1
TICK = 1.0  # s, print time is handed to the tool on the head this often

# maintenance parts: name -> (text, counter of the part, unit, what to do)
TOOL_PARTS = {
    "duese_filament": ("Düse", "filament_mm", 1000.0, "m Filament"),
    "duese_stunden": ("Düse", "druck_s", 3600.0, "Druckstunden"),
    "kupplung_wechsel": ("Kupplung", "wechsel", 1.0, "Wechsel"),
}
DOCK_PART = "dock_besuche"


def new_tool():
    return {
        "wechsel": 0,
        "druck_s": 0.0,
        "filament_mm": 0.0,
        "seit": {part: 0.0 for part in TOOL_PARTS},  # counter at last service
        "spule": None,
    }


def new_data():
    return {
        "format": FORMAT,
        "werkzeuge": {str(t): new_tool() for t in TOOLS},
        "docks": {str(t): {"besuche": 0, "seit": 0} for t in TOOLS},
    }


def merge(data):
    """Counters read from the file on top of an empty set, so that a file from
    an older version keeps working. Raises on values that are no counters."""
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("unknown format")
    res = new_data()
    for t, tool in res["werkzeuge"].items():
        old = data["werkzeuge"].get(t, {})
        tool["wechsel"] = int(old.get("wechsel", 0))
        for key in ("druck_s", "filament_mm"):
            tool[key] = finite(old.get(key, 0.0))
        for part in tool["seit"]:
            tool["seit"][part] = finite(old.get("seit", {}).get(part, 0.0))
        spool = old.get("spule")
        if spool is not None:
            tool["spule"] = {
                "name": str(spool.get("name", "")),
                "rest_mm": finite(spool["rest_mm"]),
                "voll_mm": finite(spool["voll_mm"]),
                "dichte": finite(spool["dichte"]),
            }
            if tool["spule"]["dichte"] <= 0.0:
                raise ValueError("density")
    for t, dock in res["docks"].items():
        old = data["docks"].get(t, {})
        dock["besuche"] = int(old.get("besuche", 0))
        dock["seit"] = int(old.get("seit", 0))
    return res


def finite(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("not finite")
    return value


class D5XWartung:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        cfg_dir = os.path.dirname(
            self.printer.get_start_args().get("config_file", "") or "."
        )
        self.filename = os.path.expanduser(
            config.get(
                "datei",
                os.path.join(os.path.dirname(cfg_dir), "d5x_wartung.json"),
            )
        )
        self.save_s = config.getfloat("speichern_s", 10.0, minval=1.0)
        self.diameter = config.getfloat("filament_durchmesser", 1.75, above=0.0)
        self.density = config.getfloat("dichte", 1.24, above=0.0)
        self.spool_warn_g = config.getfloat(
            "spule_warnung_g", 100.0, minval=0.0
        )
        self.early = config.getfloat("vorwarnung", 0.9, above=0.0, maxval=1.0)
        # 0 = no reminder; <option>_t<n> replaces the value for one tool / dock
        self.limits = {}
        for part in list(TOOL_PARTS) + [DOCK_PART]:
            limit = config.getfloat(part, 0.0, minval=0.0)
            for t in TOOLS:
                self.limits[(part, t)] = config.getfloat(
                    "%s_t%d" % (part, t), limit, minval=0.0
                )
        self.load_error = None
        self.data = self._load()
        self.job = self._new_job()
        self.known_hints = None  # hints already told, None = tell all
        self.last_print_s = 0.0
        self.last_tick = None
        self.dirty = False
        self.save_lock = threading.Lock()
        self.save_seq = self.saved_seq = 0
        self.save_failed = None
        self.kin = self.sv = self.sd = self.print_stats = self.toolhead = None
        self.instant = None
        self.gcode.register_command(
            "DX_WARTUNG", self.cmd_DX_WARTUNG, desc=self.cmd_DX_WARTUNG_help
        )
        self.gcode.register_command(
            "DX_WARTUNG_ERLEDIGT",
            self.cmd_DX_WARTUNG_ERLEDIGT,
            desc=self.cmd_DX_WARTUNG_ERLEDIGT_help,
        )
        self.gcode.register_command(
            "DX_SPULE", self.cmd_DX_SPULE, desc=self.cmd_DX_SPULE_help
        )
        event = self.printer.register_event_handler
        event("klippy:connect", self._connect)
        event("klippy:ready", self._ready)
        event("virtual_sdcard:load_file", self._job_start)
        for name in ("paused", "complete", "error", "cancelled"):
            event("print_stats:%s_printing" % (name,), self._job_event)
        event("klippy:shutdown", self._shutdown)
        event("klippy:disconnect", self._disconnect)

    # ------------------------------------------------------------------ file
    def _load(self):
        if not os.path.exists(self.filename):
            return new_data()
        try:
            with open(self.filename, encoding="utf-8") as f:
                return merge(json.load(f))
        except (ValueError, KeyError, TypeError, AttributeError):
            # keep the damaged file for a look, never count on top of it
            bad = "%s.defekt-%d" % (self.filename, int(time.time()))
            logging.exception("d5x_wartung: %s is damaged", self.filename)
            os.replace(self.filename, bad)
            self.load_error = (
                "Zählerdatei war beschädigt, Zähler beginnen bei 0 (alte"
                " Datei: %s)" % (os.path.basename(bad),)
            )
            return new_data()

    def _write(self, seq, text):
        """Whole new file next to the old one, then swapped: a power loss
        leaves either the old or the new counters, never half a file."""
        with self.save_lock:
            if seq <= self.saved_seq:
                return  # a newer state is already on the disk
            tmp = self.filename + ".neu"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(text)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, self.filename)
                self.saved_seq = seq
                self.save_failed = None
            except OSError as e:
                logging.exception("d5x_wartung: unable to save")
                self.save_failed = str(e)

    def _save(self, wait=False):
        """The disk may take a while: written in a thread, so that the motion
        planning never waits for it."""
        self.dirty = False
        self.save_seq += 1
        text = json.dumps(self.data, indent=1, ensure_ascii=False)
        if wait:
            self._write(self.save_seq, text)
            return
        threading.Thread(
            target=self._write, args=(self.save_seq, text), daemon=True
        ).start()

    # ------------------------------------------------------------------ hooks
    def _connect(self):
        look = self.printer.lookup_object
        self.toolhead = look("toolhead")
        self.kin = look("d5x_kinematics")
        self.sv = look("save_variables", None)
        self.sd = look("virtual_sdcard", None)
        self.print_stats = look("print_stats", None)
        self.instant = look("d5x_instant", None)
        self._wrap_moves()

    def _ready(self):
        self._wrap_toolchange()
        self.reactor.register_timer(self._tick, self.reactor.monotonic() + TICK)
        self.reactor.register_timer(
            self._save_tick, self.reactor.monotonic() + self.save_s
        )

    def _wrap_moves(self):
        """The filament is taken from the moves the toolhead accepted (after
        M221, dry run and bed mesh), not from the text of the G-code."""
        toolhead, plain_move = self.toolhead, self.toolhead.move

        def move(newpos, speed):
            before = toolhead.commanded_pos[3]
            plain_move(newpos, speed)
            travel = toolhead.commanded_pos[3] - before
            if travel:
                self._count_filament(travel)

        toolhead.move = move

    def _wrap_toolchange(self):
        plain = self.gcode.register_command("_TOOLCHANGE", None)
        if plain is None:
            raise self.printer.config_error(
                "[d5x_wartung] needs the macro _TOOLCHANGE (d5x_macros.cfg)"
            )

        def toolchange(gcmd):
            self._count_print_time()  # until now it was the old tool
            before = self._carried()
            forced = gcmd.get("FORCE", "0") == "1"
            done = False
            try:
                plain(gcmd)
                done = True
            finally:
                # also after an error: what was put down is put down
                self._count_change(before, self._carried(), forced and done)

        self.gcode.register_command(
            "_TOOLCHANGE", toolchange, desc="D5X tool change (counted)"
        )

    def _saved(self, name, default):
        return self.sv.allVariables.get(name, default) if self.sv else default

    def _carried(self):
        """Tool on the head, None = empty head or unknown."""
        docked = str(self._saved("dx_tool_docked", 0)) == "1"
        if docked or not self.kin.tool_known:
            return None
        return self.kin.active_tool

    def _dock_of(self, tool):
        """Dock where the tool lives: DX_SWAP_DOCKS and teaching move the saved
        position, the dock with the nearest x is the one."""
        macro = self.printer.lookup_object("gcode_macro _TOOLCHANGE", None)
        var = getattr(macro, "variables", {})
        try:
            xs = [float(v) for v in var["dock_xs"]]
            slot = int(self._saved("d5x_pen_slot", -1))
            if (
                tool == PEN_TOOL
                and int(var.get("pen_default", -1)) >= 0
                and float(var.get("pen_z", -1)) <= 0  # v25: own pen row
                and slot >= 0
            ):
                return slot
            x = float(self._saved("d5x_dock_t%d_x" % (tool,), xs[tool]))
            dock = min(range(len(xs)), key=lambda k: abs(xs[k] - x))
        except (KeyError, ValueError, IndexError):
            return tool
        return dock if dock in TOOLS else tool

    # ------------------------------------------------------------------ counting
    def _count_change(self, before, after, forced):
        if before == after and not (forced and after is not None):
            return
        for tool in (before, after):
            if tool is not None:
                self.data["docks"][str(self._dock_of(tool))]["besuche"] += 1
        if after is not None:
            self.data["werkzeuge"][str(after)]["wechsel"] += 1
            self.job["wechsel"][after] += 1
        self._save()
        self._tell_hints()

    def _count_filament(self, travel):
        tool = self.kin.active_tool
        if tool not in TOOLS or tool == PEN_TOOL:
            return
        entry = self.data["werkzeuge"][str(tool)]
        entry["filament_mm"] += travel
        if entry["spule"] is not None:
            entry["spule"]["rest_mm"] -= travel
        sd = self.sd
        from_file = sd is not None and sd.d5x_deposition_line is not None
        self.job["datei_mm" if from_file else "makro_mm"][tool] += travel
        self.dirty = True

    def _count_print_time(self):
        """Hand the print time since the last call to the tool on the head."""
        if self.print_stats is None:
            return
        now = self.reactor.monotonic()
        total = self.print_stats.get_status(now)["print_duration"]
        gone, self.last_print_s = total - self.last_print_s, total
        if gone <= 0.0 or (self.instant is not None and self.instant.hold):
            return
        tool = self.kin.active_tool
        if tool in TOOLS:
            self.data["werkzeuge"][str(tool)]["druck_s"] += gone
            self.job["druck_s"][tool] += gone
            self.dirty = True

    def _tick(self, eventtime):
        self._count_print_time()
        return self.reactor.monotonic() + TICK

    def _save_tick(self, eventtime):
        if self.dirty:
            self._save()
            self._tell_hints()
        return self.reactor.monotonic() + self.save_s

    def _new_job(self, name=""):
        job = {"datei": name}
        for key in ("wechsel", "datei_mm", "makro_mm", "druck_s"):
            job[key] = {t: 0 if key == "wechsel" else 0.0 for t in TOOLS}
        return job

    def _job_start(self):
        path = self.sd.file_path() if self.sd is not None else None
        self.job = self._new_job(os.path.basename(path or ""))
        self.last_print_s = 0.0
        self.known_hints = None  # open hints are told again for every print
        self._tell_hints()

    def _job_event(self):
        self._count_print_time()
        self._save()
        self._tell_hints()

    def _shutdown(self):
        self._save()

    def _disconnect(self):
        self._save(wait=True)

    # ------------------------------------------------------------------ hints
    def _gram(self, mm, density):
        area = math.pi * (self.diameter / 2.0) ** 2
        return mm * area * density / 1000.0  # mm3 * g/cm3

    def _hints(self):
        """List of {art, werkzeug|dock, faellig, text}."""
        res = []
        if self.load_error:
            res.append(
                {"art": "datei", "faellig": True, "text": self.load_error}
            )
        if self.save_failed:
            text = "Zähler nicht gespeichert: %s" % (self.save_failed,)
            res.append({"art": "datei", "faellig": True, "text": text})
        for t in TOOLS:
            entry = self.data["werkzeuge"][str(t)]
            for part, (name, key, unit, what) in TOOL_PARTS.items():
                self._part_hint(
                    res,
                    {"art": part, "werkzeug": t},
                    "T%d %s" % (t, name),
                    (entry[key] - entry["seit"][part]) / unit,
                    self.limits[(part, t)],
                    what,
                )
            dock = self.data["docks"][str(t)]
            self._part_hint(
                res,
                {"art": DOCK_PART, "dock": t},
                "Dock %d" % (t,),
                dock["besuche"] - dock["seit"],
                self.limits[(DOCK_PART, t)],
                "Besuche",
            )
            spool = entry["spule"]
            if spool is None:
                continue
            rest = self._gram(spool["rest_mm"], spool["dichte"])
            if rest <= self.spool_warn_g:
                empty = rest <= 0.0
                text = "Spule T%d %s" % (
                    t,
                    "ist rechnerisch leer"
                    if empty
                    else "fast leer: noch %.0f g (%.1f m)"
                    % (rest, spool["rest_mm"] / 1000.0),
                )
                res.append(
                    {
                        "art": "spule",
                        "werkzeug": t,
                        "faellig": empty,
                        "text": text,
                    }
                )
        return res

    def _part_hint(self, res, hint, name, used, limit, what):
        if limit <= 0.0 or used < limit * self.early:
            return
        due = used >= limit
        hint["faellig"] = due
        hint["text"] = "%s: Wartung %s (%.0f von %.0f %s)" % (
            name,
            "fällig" if due else "bald fällig",
            used,
            limit,
            what,
        )
        res.append(hint)

    def _tell_hints(self):
        """Every hint once when it comes up and once at the start of a print."""
        hints = {
            (h["art"], h.get("werkzeug"), h.get("dock"), h["faellig"]): h[
                "text"
            ]
            for h in self._hints()
        }
        for key, text in hints.items():
            if self.known_hints is None or key not in self.known_hints:
                self.gcode.respond_info("D5X Wartung: " + text)
        self.known_hints = set(hints)

    # ------------------------------------------------------------------ commands
    def _get_tool(self, gcmd):
        tool = gcmd.get_int("T")
        if tool not in TOOLS:
            raise gcmd.error("T%d gibt es nicht (T0 bis T7, Stift 8)" % (tool,))
        return tool

    cmd_DX_WARTUNG_help = "Zähler je Werkzeug und Dock, Rest je Spule, Hinweise"

    def cmd_DX_WARTUNG(self, gcmd):
        self._count_print_time()
        lines = []
        for t in TOOLS:
            entry = self.data["werkzeuge"][str(t)]
            dock = self.data["docks"][str(t)]
            line = "T%d: %d Wechsel, %.1f h, %.2f m Filament" % (
                t,
                entry["wechsel"],
                entry["druck_s"] / 3600.0,
                entry["filament_mm"] / 1000.0,
            )
            spool = entry["spule"]
            if spool is not None:
                line += ", Spule %snoch %.0f g" % (
                    spool["name"] + " " if spool["name"] else "",
                    max(0.0, self._gram(spool["rest_mm"], spool["dichte"])),
                )
            lines.append(line + " | Dock %d: %d Besuche" % (t, dock["besuche"]))
        lines += ["Hinweis: " + h["text"] for h in self._hints()]
        gcmd.respond_info("\n".join(lines))

    cmd_DX_WARTUNG_ERLEDIGT_help = (
        "Wartung erledigt: T=<n> TEIL=DUESE|KUPPLUNG oder DOCK=<n>"
    )

    def cmd_DX_WARTUNG_ERLEDIGT(self, gcmd):
        dock = gcmd.get_int("DOCK", None)
        if dock is not None:
            if dock not in TOOLS:
                raise gcmd.error("Dock %d ist leer" % (dock,))
            entry = self.data["docks"][str(dock)]
            entry["seit"] = entry["besuche"]
            what = "Dock %d" % (dock,)
        else:
            tool = self._get_tool(gcmd)
            part = gcmd.get("TEIL").upper()
            if part not in ("DUESE", "KUPPLUNG"):
                raise gcmd.error("TEIL muss DUESE oder KUPPLUNG sein")
            self._count_print_time()
            entry = self.data["werkzeuge"][str(tool)]
            for name, (_, key, _, _) in TOOL_PARTS.items():
                if name.startswith(part.lower()):
                    entry["seit"][name] = entry[key]
            what = "T%d %s" % (tool, part)
        self._save()
        self._tell_hints()
        gcmd.respond_info("D5X Wartung: %s erledigt" % (what,))

    cmd_DX_SPULE_help = (
        "Spule eintragen: T=<n> GRAMM=<Filament ohne Spulenkörper>"
        " [DICHTE=<g/cm3>] [NAME=<Text>], GRAMM=0 löscht sie"
    )

    def cmd_DX_SPULE(self, gcmd):
        tool = self._get_tool(gcmd)
        if tool == PEN_TOOL:
            raise gcmd.error("8 ist der Stift, er hat keine Spule")
        gram = gcmd.get_float("GRAMM", minval=0.0, maxval=20000.0)
        density = gcmd.get_float("DICHTE", self.density, above=0.0, maxval=20.0)
        entry = self.data["werkzeuge"][str(tool)]
        if gram:
            length = gram / self._gram(1.0, density)
            entry["spule"] = {
                "name": gcmd.get("NAME", ""),
                "rest_mm": length,
                "voll_mm": length,
                "dichte": density,
            }
            text = "%.0f g (%.1f m)" % (gram, length / 1000.0)
        else:
            entry["spule"] = None
            text = "keine Spule"
        self._save()
        self._tell_hints()
        gcmd.respond_info("D5X Spule T%d: %s" % (tool, text))

    # ------------------------------------------------------------------ status
    def get_status(self, eventtime):
        tools = {}
        for t in TOOLS:
            entry = copy.deepcopy(self.data["werkzeuge"][str(t)])
            entry["dock"] = self._dock_of(t)
            spool = entry["spule"]
            if spool is not None:
                spool["rest_g"] = self._gram(spool["rest_mm"], spool["dichte"])
                spool["voll_g"] = self._gram(spool["voll_mm"], spool["dichte"])
            tools["T%d" % (t,)] = entry
        job = {
            key: {"T%d" % (t,): v for t, v in val.items()}
            if isinstance(val, dict)
            else val
            for key, val in self.job.items()
        }
        return {
            "werkzeuge": tools,
            "docks": copy.deepcopy(self.data["docks"]),
            "druck": job,
            "hinweise": self._hints(),
        }


def load_config(config):
    return D5XWartung(config)
