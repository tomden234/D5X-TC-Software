# DTC (5X): two Anycubic ACE 2 Pro feed the eight nozzles T0-T7
#
# Config section [d5x_ace], see config/d5x/d5x_ace.cfg. Commands are typed as D5X_ACE_...; Klipper cannot register names
# with a digit in second place, so they are registered as DX_ACE_... and dispatched by [d5x_kinematics].
#
# How it works
#   - Device protocol: the unchanged ACE 2 codec of multiACE+ (d5x_multiace/). Transport: USB, or the simulated ACE of
#     d5x_ace_mock.py, which answers the same bytes.
#   - One lane feeds one tool for good (head_lanes). The pen (tool 8) has no lane and is never "empty".
#   - Which tool is on the head is read from [d5x_kinematics]; the tool change macros know nothing about the ACE.
#   - Filament end while printing: a spare head with the same material, colour and nozzle takes over, else the print
#     is paused with a message that says which tool, which lane and what to do.
#   - Lane of another tool empty: nothing happens until the job asks for that tool, then the print is paused before
#     the change. RESUME refuses while the lane is empty, then does the change and goes on.
#   - Messages: console, and the status object printer.d5x_ace ("alert") for the slicer and the app. Phone messages
#     belong to Moonraker; "d5x_notify" is called when a Moonraker component has registered it.
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import logging
import os

from . import d5x_ace_mock
from .d5x_multiace import ace_protocol_v2

DEFAULT_LANES = "0:0, 0:1, 0:2, 0:3, 1:0, 1:1, 1:2, 1:3"
DEFAULT_NOZZLES = "0.25, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1.0"
STATE_VERSION = 5
RECONNECT_S = 5.0
ERROR_TEXT = {
    "feed_error": "Vorschub gestört",
    "rollback_error": "Rückzug gestört",
    "assist_error": "Nachförderung gestört",
    "preload_error": "Einzug gestört",
    "stuck_error": "Filament klemmt",
    "tangled_error": "Filament verheddert",
    "motor_error": "Motorfehler",
}


# ---------------------------------------------------------------- pure logic
def norm_color(c):
    """'#ff0000' or 'FF0000FF' -> 'FF0000', nothing -> ''"""
    return str(c or "").strip().lstrip("#").upper()[:6]


def same_filament(a, b, any_color=False):
    """Material, colour and nozzle must be known and equal."""
    material = (a.get("material") or "").strip().upper()
    if not material or material != (b.get("material") or "").strip().upper():
        return False
    color = norm_color(a.get("color"))
    if not any_color and (not color or color != norm_color(b.get("color"))):
        return False
    return abs(float(a["nozzle"]) - float(b["nozzle"])) <= 0.01


def find_spare(head, heads, usable, explicit=None):
    """Spare head for `head` or None. usable: bool per head (lane known and not empty). explicit: fixed order."""
    mine = heads[head]
    if mine["spare"] == "none":
        return None
    for i in explicit or range(len(heads)):
        if (
            i != head
            and usable[i]
            and heads[i]["enabled"]
            and same_filament(mine, heads[i], mine["spare"] == "farbe")
        ):
            return i
    return None


def parse_lane_map(text):
    """'0:0, -, 1:3' -> [(0, 0), None, (1, 3)]"""
    out = []
    for part in text.replace("\n", ",").split(","):
        part = part.strip()
        if part == "-":
            out.append(None)
        elif part:
            unit, slot = part.split(":")
            out.append((int(unit), int(slot)))
    return out


def parse_tools(text):
    """'3, T6' -> [3, 6]"""
    return [
        int(x.strip().upper().lstrip("T")) for x in text.split(",") if x.strip()
    ]


# ---------------------------------------------------------------- one device
class AceLink:
    """One ACE 2 Pro: sends requests, keeps the last status. Never blocks."""

    def __init__(self, transport):
        self.transport = transport
        self.codec = ace_protocol_v2.AceProtocolV2()
        self.buf = bytearray()
        self.seq = 0
        self.pending = {}
        self.status = None
        self.last_rx = None

    def request(self, method, **params):
        self.seq = (self.seq + 1) & 0xFFFF or 1
        self.pending[self.seq] = method
        self.transport.write(
            self.codec.encode_request(
                {"id": self.seq, "method": method, "params": params}
            )
        )

    def poll(self, eventtime):
        """Read the answers; returns [(method, message)] of refused requests."""
        refused = []
        waiting = self.transport.in_waiting
        if waiting:
            self.buf.extend(self.transport.read(waiting))
        for reply in self.codec.decode_frames(self.buf):
            self.last_rx = eventtime
            method = self.pending.pop(reply.get("id"), None)
            if reply.get("code", 0) != 0:
                refused.append((method, reply.get("msg")))
            elif method == "get_status":
                self.status = reply.get("result") or {}
        return refused

    def slot(self, index):
        slots = (self.status or {}).get("slots") or []
        if index >= len(slots):
            return None
        return {
            "present": slots[index].get("status") != "empty",
            "state": slots[index].get("slot_status", "unknown"),
        }

    def close(self):
        try:
            self.transport.close()
        except Exception:
            logging.exception("d5x_ace: close")


def open_serial(path):
    import serial

    return serial.Serial(
        port=path,
        baudrate=ace_protocol_v2.AceProtocolV2.DEFAULT_BAUD,
        timeout=0,
        write_timeout=0.05,
    )


# ---------------------------------------------------------------- [d5x_ace]
class D5XAce:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        backend = config.getchoice(
            "backend", {"auto": "auto", "mock": "mock", "ace2": "ace2"}, "auto"
        )
        if backend == "auto":
            # [d5x_sim] exists on the virtual printer only
            backend = "mock" if config.has_section("d5x_sim") else "ace2"
        self.backend = backend
        self.units = config.getint("units", 2, minval=1, maxval=4)
        self.lanes = parse_lane_map(config.get("head_lanes", DEFAULT_LANES))
        self.n = len(self.lanes)
        if self.n > 8:
            raise config.error(
                "head_lanes: old list with 10 tools, the nozzles are T0-T7 now"
            )
        used = [lane for lane in self.lanes if lane is not None]
        if len(set(used)) != len(used):
            raise config.error("head_lanes: one lane feeds two tools")
        if any(u >= self.units or not 0 <= s < 4 for u, s in used):
            raise config.error("head_lanes: no such ACE or lane")
        nozzles = config.getfloatlist(
            "head_nozzles", [float(x) for x in DEFAULT_NOZZLES.split(",")]
        )
        if len(nozzles) != self.n:
            raise config.error("head_nozzles: one value per tool needed")
        self.serials = [
            s.strip() for s in config.get("serials", "").split(",") if s.strip()
        ]
        self.spare_enable = config.getboolean("spare_enable", True)
        self.runout_extra_mm = config.getfloat(
            "runout_extra_mm", 0.0, minval=0.0
        )
        self.poll_interval = config.getfloat("poll_interval", 0.5, above=0.05)
        self.reply_timeout = config.getfloat("reply_timeout", 3.0, above=0.0)
        self.assist_speed = config.getint("assist_speed", 50, minval=1)
        self.feed_speed = config.getint("feed_speed", 50, minval=1)
        self.park_retract_mm = config.getfloat(
            "park_retract_mm", 0.0, minval=0.0
        )
        self.swap_macro = config.get("swap_macro", "_DX_ACE_SWAP")
        self.state_file = os.path.expanduser(
            config.get("state_file", "~/printer_data/config/d5x_heads.json")
        )
        self.explicit_spares = {}
        for i in range(self.n):
            fixed = parse_tools(config.get("spare_t%d" % i, ""))
            if fixed:
                self.explicit_spares[i] = fixed
        self.heads = [
            {
                "material": "",
                "color": "",
                "nozzle": nozzles[i],
                "enabled": self.lanes[i] is not None,
                "spare": "auto",
            }
            for i in range(self.n)
        ]
        self._load_heads()
        # devices
        self.links = [None] * self.units
        self.mock_devices = [
            d5x_ace_mock.VirtualAce2(
                uid=(0x10 + u, 0x20, 0x30), clock=self.reactor.monotonic
            )
            for u in range(self.units if self.backend == "mock" else 0)
        ]
        self.next_connect = 0.0
        # state
        self.lane_now = [None] * self.n
        self.sensor_empty = [False] * self.n  # sensor at the head (D5X_RUNOUT)
        self.handled = [False] * self.n  # filament end already dealt with
        self.clogged = [False] * self.n  # nozzle, felt at the purge (d5x_duese)
        self.in_swap = False
        self.active = -1
        self.remap = list(range(self.n))
        self.pending_tool = -1  # tool change the job still waits for
        self.seen = [False] * self.units  # answered since the start of Klipper
        self.assisted = -1  # tool whose lane pushes filament after
        self.extra_from = None  # E position when the active lane ran empty
        self.mock_e = None
        self.passthrough = 0  # inside PRINT_START / PRINT_END
        self.alert = None
        self.orig = {}
        for name, func, desc in (
            ("STATUS", self.cmd_STATUS, "Lanes and heads"),
            ("FEED", self.cmd_FEED, "HEAD= LENGTH= [SPEED=]"),
            ("RETRACT", self.cmd_RETRACT, "HEAD= LENGTH= [SPEED=]"),
            ("REMAP", self.cmd_REMAP, "T= HEAD= or RESET=1"),
            ("ALERT_CLEAR", self.cmd_ALERT_CLEAR, "Acknowledge the message"),
            ("DRY", self.cmd_DRY, "UNIT= TEMP= DURATION= (min)"),
            ("DRY_STOP", self.cmd_DRY_STOP, "UNIT="),
        ):
            self.gcode.register_command("DX_ACE_" + name, func, desc=desc)
        if self.backend == "mock":
            self.gcode.register_command(
                "DX_ACE_MOCK",
                self.cmd_MOCK,
                desc="Simulated ACE: HEAD= REMAIN=mm | ERROR=name | REFILL=1 | SILENT=0/1",
            )
        self.gcode.register_command(
            "DX_HEAD_SET",
            self.cmd_HEAD_SET,
            desc="HEAD= MATERIAL= COLOR= SPARE=auto|none|farbe ENABLED=",
        )
        self.gcode.register_command(
            "DX_RUNOUT",
            self.cmd_RUNOUT,
            desc="Filament end seen by the sensor at the head: HEAD= [CLEAR=1]",
        )
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.printer.register_event_handler("klippy:disconnect", self._close)

    # ------------------------------------------------------------ heads file
    HEAD_KEYS = ("material", "color", "enabled", "spare")

    def _load_heads(self):
        try:
            with open(self.state_file) as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        # older files have another lane order: better no data than wrong data
        if data.get("version") != STATE_VERSION:
            return
        for i, head in enumerate(data.get("heads", [])[: self.n]):
            if head and self.lanes[i] is not None:
                self.heads[i].update(
                    {k: head[k] for k in self.HEAD_KEYS if k in head}
                )

    def _save_heads(self):
        try:
            with open(self.state_file + ".tmp", "w") as f:
                json.dump(
                    {"version": STATE_VERSION, "heads": self.heads}, f, indent=1
                )
            os.replace(self.state_file + ".tmp", self.state_file)
        except OSError:
            logging.exception("d5x_ace: %s not written", self.state_file)

    # ------------------------------------------------------------ connection
    def _ready(self):
        # At klippy:ready every macro has its final name (rename_existing runs at klippy:connect)
        for i in range(self.n):
            if self.lanes[i] is not None:
                self._wrap("T%d" % i, lambda gcmd, t=i: self._cmd_tool(gcmd, t))
        self._wrap("DX_PRIME_STATION", self._cmd_prime)
        self._wrap("PRINT_START", self._cmd_print_start)
        self._wrap("PRINT_END", self._cmd_print_end)
        self._wrap("RESUME", self._cmd_resume)
        self.reactor.register_timer(self._poll, self.reactor.NOW)

    def _close(self):
        for u, link in enumerate(self.links):
            if link is not None:
                link.close()
                self.links[u] = None

    def _connect(self, eventtime):
        if None not in self.links or eventtime < self.next_connect:
            return
        self.next_connect = eventtime + RECONNECT_S
        paths = self.serials
        if self.backend == "ace2" and not paths:
            paths = ace_protocol_v2.AceProtocolV2.discover()
            if len(paths) != self.units:
                return  # which one is ACE 1 would be a guess
        for u in range(self.units):
            if self.links[u] is not None:
                continue
            try:
                if self.backend == "mock":
                    port = d5x_ace_mock.MockSerial(self.mock_devices[u])
                elif u < len(paths):
                    port = open_serial(paths[u])
                else:
                    continue
            except Exception as e:
                logging.info("d5x_ace: ACE %d not reachable: %s", u + 1, e)
                continue
            self.links[u] = AceLink(port)
            self.links[u].last_rx = eventtime

    def _poll(self, eventtime):
        self._connect(eventtime)
        self._mock_consume()
        for u, link in enumerate(self.links):
            if link is None:
                continue
            try:
                for method, msg in link.poll(eventtime):
                    logging.warning(
                        "d5x_ace: ACE %d refused %s: %s", u + 1, method, msg
                    )
                if eventtime - link.last_rx > self.reply_timeout:
                    raise OSError("no answer")
                link.request("get_status")
                self.seen[u] = self.seen[u] or link.status is not None
            except Exception:
                logging.exception("d5x_ace: ACE %d lost", u + 1)
                lane = self.lanes[self.assisted]
                if self.assisted >= 0 and lane[0] == u:
                    self.assisted = -1
                link.close()
                self.links[u] = None
                self.next_connect = eventtime + RECONNECT_S
        self._sync_tool()
        before = self.lane_now
        self.lane_now = [
            self.links[lane[0]].slot(lane[1])
            if lane is not None and self.links[lane[0]] is not None
            else None
            for lane in self.lanes
        ]
        for h, now in enumerate(self.lane_now):
            self._watch_lane(h, before[h], now)
        self._check_active()
        return eventtime + self.poll_interval

    # ------------------------------------------------------------ what happens in the lanes
    def _watch_lane(self, h, before, now):
        """Changes of one lane. The active tool while printing is dealt with in _check_active."""
        if now is None or before is None:
            return
        if now["present"] and not before["present"]:
            self.handled[h] = self.sensor_empty[h]
            self._respond("%s: Filament ist wieder da." % self._name(h))
            if self.pending_tool < 0 and h == self.active:
                self._assist(h, True)
            return
        if h == self.active and self._printing():
            return
        if before["present"] and not now["present"]:
            text = "%s: Filament zu Ende." % self._name(h)
            if self._printing():
                text += " Der Druck läuft weiter, bis T%d gebraucht wird." % h
            self._set_alert("runout", h, text)
        elif now["state"] in ERROR_TEXT and now["state"] != before["state"]:
            self._set_alert("ace_error", h, self._error_text(h))

    def _check_active(self):
        h = self.active
        if h < 0 or self.lanes[h] is None or not self._printing():
            self.extra_from = None
            if not self._printing() and not self._paused():
                self.pending_tool = -1  # the job was cancelled
            return
        if self.handled[h]:
            return
        reason = self._trouble(h)
        if reason is None:
            return
        if reason == "runout" and not self.sensor_empty[h]:
            # the rest between lane and nozzle may be printed first
            if self.extra_from is None:
                self.extra_from = self._e_pos()
            if self._e_pos() - self.extra_from < self.runout_extra_mm:
                return
        self.extra_from = None
        self.handled[h] = True
        self.reactor.register_callback(lambda e: self._handle(h))

    def _trouble(self, h):
        """Why tool h cannot print: 'runout', 'ace_error', 'ace_offline' or None (also None while the lane is unknown,
        for example without any ACE connected)."""
        if self.lanes[h] is None:
            return None
        if self.sensor_empty[h]:
            return "runout"
        now = self.lane_now[h]
        if now is None:
            return "ace_offline" if self.seen[self.lanes[h][0]] else None
        if not now["present"]:
            return "runout"
        return "ace_error" if now["state"] in ERROR_TEXT else None

    def _handle(self, h):
        """Filament end or ACE error at the active tool; waits for the G-code line under way (a tool change runs through)."""
        with self.gcode.get_mutex():
            self._sync_tool()
            reason = self._trouble(h)
            if not self._printing() or h != self.active or reason is None:
                self.handled[h] = False
                return
            try:
                spare = self._spare_for(h) if reason == "runout" else None
                if spare is None:
                    self._pause(reason, h)
                else:
                    self._change_head(h, spare)
                    self._after_purge()
            except self.printer.command_error as e:
                logging.exception("d5x_ace: pause failed")
                self.gcode.respond_raw("!! ACE: %s" % e)

    def _after_purge(self, resumed=False):
        """d5x_duese felt a clogged nozzle and could not rinse it: spare head, without one a pause."""
        duese = self.printer.lookup_object("d5x_duese", None)
        if duese is None or self.in_swap or self.passthrough:
            return
        while resumed or self._printing():
            h = duese.take()
            if h is None:
                return
            self._sync_tool()
            self.clogged[h] = True
            spare = self._spare_for(h)
            if spare is None:
                return self._pause("clog", h)
            self._change_head(
                h, spare
            )  # its purge may find the next clogged nozzle
            if self._paused():
                return

    def _change_head(self, h, spare):
        self.in_swap = True  # the purge of the spare head is judged afterwards
        try:
            self._swap(h, spare)
        finally:
            self.in_swap = False

    def _why(self, h):
        """What is wrong with the head that has to be replaced"""
        return "Düse verstopft" if self.clogged[h] else "Filament zu Ende"

    def _swap(self, h, spare):
        self._move_remap(h, spare)
        self._set_alert(
            "clog" if self.clogged[h] else "swap",
            h,
            "%s: %s. T%d druckt mit dem gleichen Filament weiter."
            % (self._name(h), self._why(h), spare),
            spare=spare,
        )
        self.gcode.run_script_from_command("SAVE_GCODE_STATE NAME=dx_ace_spot")
        spot = self.printer.lookup_object("gcode_move").saved_states[
            "dx_ace_spot"
        ]
        hot = self._nozzle_target()
        try:
            self.gcode.run_script_from_command(
                "%s FROM=%d TO=%d" % (self.swap_macro, h, spare)
            )
        except self.printer.command_error as e:
            logging.exception("d5x_ace: change to the spare head failed")
            # without the "Error evaluating ..." the macros put in front
            error = str(e).split("CommandError: ")[-1].strip()
            self._swap_failed(h, spare, spot, error, hot)
        self._sync_tool()

    def _nozzle_target(self):
        extruder = self.printer.lookup_object("extruder", None)
        return extruder.get_heater().target_temp if extruder else 0.0

    def _swap_failed(self, h, spare, spot, error, hot=0.0):
        """The head may be anywhere now: pause, and RESUME finishes the change and goes back to the spot of the print."""
        self._set_alert(
            "swap_failed",
            h,
            "%s: %s. Der Wechsel auf T%d hat nicht geklappt, "
            "Druck pausiert. Kopf und Docks prüfen, dann Weiter drücken. (%s)"
            % (self._name(h), self._why(h), spare, error),
            pause=True,
            spare=spare,
        )
        self.pending_tool = self.remap.index(spare)
        states = self.printer.lookup_object("gcode_move").saved_states
        kin = self.printer.lookup_object("d5x_kinematics")
        # a tool that may hang half on the head (d5x_sitz.cfg): stop where it is, PAUSE would park over the part
        pause = "PAUSE" if kin.tool_known else "BASE_PAUSE"
        self.gcode.run_script_from_command(
            "RESTORE_GCODE_STATE NAME=dx_ace_spot\n%s" % pause
        )
        if hot > 0.0:
            # the seat check has switched the nozzle off before PAUSE could note it: RESUME would print cold
            self.gcode.run_script_from_command(
                "SET_GCODE_VARIABLE MACRO=PAUSE VARIABLE=hot_c VALUE=%.1f" % hot
            )
        states["PAUSE_STATE"] = spot

    def _move_remap(self, h, spare):
        self.remap = [spare if p == h else p for p in self.remap]

    def _spare_for(self, h):
        if not self.spare_enable:
            return None
        usable = [
            self.lane_now[i] is not None
            and self._trouble(i) is None
            and not self.clogged[i]
            for i in range(self.n)
        ]
        return find_spare(h, self.heads, usable, self.explicit_spares.get(h))

    def _pause(self, reason, h):
        where = self._name(h)
        if reason == "runout":
            text = "%s: Filament zu Ende. Druck pausiert. %s" % (
                where,
                self._refill_text(h),
            )
        elif reason == "clog":
            text = (
                "%s: Düse verstopft. Freispülen hat nicht geholfen, ein "
                "Ersatzwerkzeug mit gleichem Material, gleicher Farbe und "
                "gleicher Düse ist nicht da. Druck pausiert. Düse reinigen, "
                "dann Weiter drücken." % where
            )
        elif reason == "ace_offline":
            text = (
                "%s: ACE antwortet nicht. Druck pausiert. USB-Kabel und "
                "Strom der ACE prüfen, dann Weiter drücken." % where
            )
        else:
            text = (
                "%s Druck pausiert. Störung an der ACE beheben, dann "
                "Weiter drücken." % self._error_text(h)
            )
        self._set_alert(reason, h, text, pause=True)
        self.gcode.run_script_from_command("PAUSE")

    # ------------------------------------------------------------ texts and messages
    def _name(self, h):
        u, s = self.lanes[h]
        return "T%d (ACE %d, Fach %d)" % (h, u + 1, s + 1)

    def _refill_text(self, h):
        u, s = self.lanes[h]
        return (
            "Neue Spule in ACE %d, Fach %d einlegen, Filament bis zum "
            "Werkzeug vorschieben, dann Weiter drücken." % (u + 1, s + 1)
        )

    def _error_text(self, h):
        now = self.lane_now[h] or {}
        return "%s: %s." % (
            self._name(h),
            ERROR_TEXT.get(now.get("state"), "Störung"),
        )

    def _respond(self, text):
        self.gcode.respond_info("ACE: " + text)

    def _set_alert(self, reason, h, text, pause=False, spare=-1):
        self.alert = {
            "reason": reason,
            "head": h,
            "message": text,
            "pause": pause,
            "spare": spare,
            "time": self.reactor.monotonic(),
        }
        if pause:
            self.gcode.respond_raw("!! ACE: " + text)
        else:
            self._respond(text)
        try:
            self.printer.lookup_object("webhooks").call_remote_method(
                "d5x_notify", level="error" if pause else "warn", message=text
            )
        except self.printer.command_error:
            pass  # no Moonraker component listens; it reads the status object

    # ------------------------------------------------------------ printer state
    def _printing(self):
        stats = self.printer.lookup_object("print_stats", None)
        return stats is not None and stats.state == "printing"

    def _paused(self):
        return self.printer.lookup_object("pause_resume").is_paused

    def _e_pos(self):
        return self.printer.lookup_object("gcode_move").last_position[3]

    def _sync_tool(self):
        """Feed assist follows the tool on the head."""
        kin = self.printer.lookup_object("d5x_kinematics")
        saved = self.printer.lookup_object("save_variables").allVariables
        docked = str(saved.get("dx_tool_docked", 0)) == "1"
        tool = kin.active_tool if kin.tool_known and not docked else -1
        if tool >= self.n:
            tool = -1  # the pen: no lane
        if tool != self.active:
            self._mock_consume()
            self.active = tool
            self.extra_from = self.mock_e = None
            if self.assisted >= 0:
                self._assist(self.assisted, False)
        if tool >= 0 and self.assisted != tool:
            self._assist(tool, True)

    def _assist(self, h, on):
        lane = self.lanes[h]
        link = self.links[lane[0]] if lane is not None else None
        if not on:
            self.assisted = -1
        if link is None:
            return
        now = self.lane_now[h]
        if on and (now is None or not now["present"]):
            return
        try:
            if on:
                link.request(
                    "start_feed_assist", index=lane[1], speed=self.assist_speed
                )
                self.assisted = h
            else:
                link.request("stop_feed_assist", index=lane[1])
                if self.park_retract_mm > 0.0:
                    link.request(
                        "unwind_filament",
                        index=lane[1],
                        length=int(self.park_retract_mm),
                        speed=self.feed_speed,
                    )
        except Exception:
            # the poll finds the lost connection and reports it
            logging.exception("d5x_ace: feed assist T%d", h)

    def _mock_consume(self):
        """Simulated ACE: what the extruder pushes out leaves the active lane (a retract and its return do not count)."""
        if not self.mock_devices:
            return
        e = self._e_pos()
        if self.mock_e is None:
            self.mock_e = e
        elif e > self.mock_e:
            lane = self.lanes[self.active] if self.active >= 0 else None
            if lane is not None:
                self.mock_devices[lane[0]].consume(lane[1], e - self.mock_e)
            self.mock_e = e

    # ------------------------------------------------------------ commands of the job
    def _wrap(self, name, func):
        orig = self.gcode.register_command(name, None)
        if orig is not None:
            self.orig[name] = orig
            self.gcode.register_command(name, func)

    def _with_params(self, gcmd, name, **changed):
        """The same command with other parameters."""
        params = dict(gcmd.get_command_parameters())
        params.update({k: str(v) for k, v in changed.items()})
        line = " ".join([name] + ['%s="%s"' % kv for kv in params.items()])
        return self.gcode.create_gcode_command(name, line, params)

    def _cmd_tool(self, gcmd, tool):
        if self.passthrough or not self._printing():
            return self.orig["T%d" % tool](gcmd)
        self._sync_tool()
        target = self.remap[tool]
        if target != self.active:
            reason = self._trouble(target)
            spare = self._spare_for(target) if reason == "runout" else None
            if spare is not None:
                self._move_remap(target, spare)
                self._set_alert(
                    "swap",
                    target,
                    "%s: Filament zu Ende. T%d druckt mit dem gleichen "
                    "Filament weiter." % (self._name(target), spare),
                    spare=spare,
                )
                target = spare
            elif reason is not None:
                self.pending_tool = tool
                return self._pause(reason, target)
        name = "T%d" % target
        self.orig[name](self.gcode.create_gcode_command(name, name, {}))
        self._sync_tool()

    def _cmd_prime(self, gcmd):
        """The slicer names the tool of the file; the spare head may carry it now."""
        tool = gcmd.get_int("TOOL", -1)
        if self._printing() and not self.passthrough and 0 <= tool < self.n:
            gcmd = self._with_params(
                gcmd, "DX_PRIME_STATION", TOOL=self.remap[tool]
            )
        self.orig["DX_PRIME_STATION"](gcmd)
        self._after_purge()

    def _cmd_print_start(self, gcmd):
        """Before anything moves or heats: every tool of the job needs filament."""
        self.remap = list(range(self.n))
        self.handled = [False] * self.n
        self.sensor_empty = [False] * self.n
        self.clogged = [False] * self.n
        self.pending_tool = -1
        self.extra_from = self.alert = None
        first = gcmd.get("TOOL", "0")
        try:
            tools = parse_tools(gcmd.get("TOOLS", first))
            first = parse_tools(first)[0]
        except (ValueError, IndexError):
            return self._run_through("PRINT_START", gcmd)  # refused there
        missing = []
        for tool in tools:
            if not 0 <= tool < self.n or self._trouble(tool) is None:
                continue
            empty = self._trouble(tool) == "runout"
            spare = self._spare_for(tool) if empty else None
            if spare is not None:
                self._move_remap(tool, spare)
                self._respond(
                    "%s ist leer, T%d druckt mit dem gleichen Filament."
                    % (self._name(tool), spare)
                )
            else:
                missing.append(tool)
        if missing:
            text = "Druck nicht gestartet. " + " ".join(
                {
                    "runout": "%s: kein Filament." % self._name(t),
                    "ace_offline": "%s: ACE antwortet nicht." % self._name(t),
                }.get(self._trouble(t), self._error_text(t))
                for t in missing
            )
            self._set_alert("start", missing[0], text)
            raise gcmd.error(text)
        if self.remap != list(range(self.n)):
            tools = list(dict.fromkeys(self.remap[t] for t in tools))
            gcmd = self._with_params(
                gcmd,
                "PRINT_START",
                TOOL=self.remap[first],
                TOOLS=",".join(str(t) for t in tools),
            )
        self._run_through("PRINT_START", gcmd)

    def _cmd_print_end(self, gcmd):
        self._run_through("PRINT_END", gcmd)

    def _run_through(self, name, gcmd):
        """The macros inside name real heads, not tools of the file."""
        self.passthrough += 1
        try:
            self.orig[name](gcmd)
        finally:
            self.passthrough -= 1

    def _cmd_resume(self, gcmd):
        if not self._paused():
            return self.orig["RESUME"](gcmd)
        self._sync_tool()
        tool = self.pending_tool
        head = self.remap[tool] if tool >= 0 else self.active
        change = tool >= 0
        reason = self._trouble(head) if head >= 0 else None
        if reason is not None and not gcmd.get_int("FORCE", 0):
            spare = self._spare_for(head) if reason == "runout" else None
            if spare is None:
                text = {
                    "runout": "%s: noch kein Filament. %s"
                    % (self._name(head), self._refill_text(head)),
                    "ace_offline": "%s: ACE antwortet noch nicht."
                    % self._name(head),
                }.get(reason, self._error_text(head))
                raise gcmd.error(text + " (RESUME FORCE=1 übergeht das.)")
            self._move_remap(head, spare)
            head, change = spare, True
        if change and head != self.active:
            # with the nozzle at standby: RESUME heats, wipes and drives back
            name = "T%d" % head
            self.orig[name](self.gcode.create_gcode_command(name, name, {}))
            self._sync_tool()
        self.pending_tool = -1
        if head >= 0:
            self.handled[head] = reason is not None
            self.clogged[head] = False  # somebody has cleaned it
        self.alert = None
        self.assisted = -1  # an ACE that was lost or in error forgot it
        self._sync_tool()
        self.orig["RESUME"](gcmd)
        self._after_purge(resumed=True)  # RESUME purges: still clogged?

    # ------------------------------------------------------------ own commands
    def _head(self, gcmd):
        h = gcmd.get_int("HEAD", minval=0, maxval=self.n - 1)
        if self.lanes[h] is None:
            raise gcmd.error("T%d hat kein ACE-Fach" % h)
        return h

    def _unit(self, gcmd):
        u = gcmd.get_int("UNIT", 1, minval=1, maxval=self.units) - 1
        if self.links[u] is None:
            raise gcmd.error("ACE %d ist nicht verbunden" % (u + 1))
        return self.links[u]

    def _feed(self, gcmd, method):
        u, s = self.lanes[self._head(gcmd)]
        if self.links[u] is None:
            raise gcmd.error("ACE %d ist nicht verbunden" % (u + 1))
        self.links[u].request(
            method,
            index=s,
            length=int(gcmd.get_float("LENGTH", above=0.0)),
            speed=gcmd.get_int("SPEED", self.feed_speed, minval=1),
        )

    def cmd_FEED(self, gcmd):
        self._feed(gcmd, "feed_filament")

    def cmd_RETRACT(self, gcmd):
        self._feed(gcmd, "unwind_filament")

    def cmd_REMAP(self, gcmd):
        if gcmd.get_int("RESET", 0):
            self.remap = list(range(self.n))
        else:
            tool = gcmd.get_int("T", minval=0, maxval=self.n - 1)
            if self.lanes[tool] is None:
                raise gcmd.error("T%d hat kein ACE-Fach" % tool)
            self.remap[tool] = self._head(gcmd)
        self._respond(
            " ".join("T%d->T%d" % (t, p) for t, p in enumerate(self.remap))
        )

    def cmd_ALERT_CLEAR(self, gcmd):
        self.alert = None

    def cmd_HEAD_SET(self, gcmd):
        h = self._head(gcmd)
        head = self.heads[h]
        spare = gcmd.get("SPARE", head["spare"]).lower()
        if spare not in ("auto", "none", "farbe"):
            raise gcmd.error("SPARE=auto, none oder farbe")
        head["spare"] = spare
        head["material"] = gcmd.get("MATERIAL", head["material"]).strip()
        head["color"] = norm_color(gcmd.get("COLOR", head["color"]))
        head["enabled"] = bool(gcmd.get_int("ENABLED", int(head["enabled"])))
        self._save_heads()
        self.printer.send_event("d5x:heads_changed")
        self._respond("T%d %s" % (h, json.dumps(head)))

    def cmd_DRY(self, gcmd):
        self._unit(gcmd).request(
            "drying",
            temp=gcmd.get_int("TEMP", 50, minval=35, maxval=65),
            duration=gcmd.get_int("DURATION", 240, minval=1),
        )

    def cmd_DRY_STOP(self, gcmd):
        self._unit(gcmd).request("drying_stop")

    def cmd_RUNOUT(self, gcmd):
        h = self._head(gcmd)
        self.sensor_empty[h] = not gcmd.get_int("CLEAR", 0)
        self.handled[h] = False  # the next poll deals with it

    def cmd_MOCK(self, gcmd):
        u, s = self.lanes[self._head(gcmd)]
        dev = self.mock_devices[u]
        remain = gcmd.get_float("REMAIN", None, minval=0.0)
        if remain is not None:
            dev.set_remaining(s, remain)
        error = gcmd.get("ERROR", None)
        if error is not None:
            if error != "none" and error not in d5x_ace_mock.SLOT_ERRORS:
                raise gcmd.error(
                    "ERROR=none, " + ", ".join(d5x_ace_mock.SLOT_ERRORS)
                )
            dev.set_error(s, None if error == "none" else error)
        if gcmd.get_int("REFILL", 0):
            dev.refill(s)
        silent = gcmd.get_int("SILENT", None)
        if silent is not None:
            dev.silent = bool(silent)

    def cmd_STATUS(self, gcmd):
        lines = [
            "%s, verbunden: %s"
            % (
                "simuliert" if self.backend == "mock" else "ACE 2 Pro",
                ", ".join(
                    "ACE %d %s" % (u + 1, "nein" if link is None else "ja")
                    for u, link in enumerate(self.links)
                ),
            )
        ]
        for h, lane in enumerate(self.lanes):
            if lane is None:
                continue
            now, head = self.lane_now[h], self.heads[h]
            state = "?" if now is None else now["state"]
            if now is not None and not now["present"]:
                state = "leer"
            lines.append(
                "%s: %s, %s %s, Düse %g%s%s"
                % (
                    self._name(h),
                    state,
                    head["material"] or "-",
                    head["color"] or "-",
                    head["nozzle"],
                    "" if self.remap[h] == h else ", -> T%d" % self.remap[h],
                    ", am Kopf" if h == self.active else "",
                )
            )
        if self.alert:
            lines.append(self.alert["message"])
        gcmd.respond_info("\n".join(lines))

    def get_status(self, eventtime):
        return {
            "backend": self.backend,
            "connected": [link is not None for link in self.links],
            "lanes": [list(x) if x is not None else None for x in self.lanes],
            "lane_state": [
                "none" if lane is None else now["state"] if now else "unknown"
                for lane, now in zip(self.lanes, self.lane_now)
            ],
            "empty": [
                self.sensor_empty[h] or bool(now and not now["present"])
                for h, now in enumerate(self.lane_now)
            ],
            "heads": [dict(h) for h in self.heads],
            "active_head": self.active,
            "remap": list(self.remap),
            "pending_tool": self.pending_tool,
            "alert": dict(self.alert) if self.alert else {},
            "has_alert": self.alert is not None,
            "clogged": list(self.clogged),
        }


def load_config(config):
    return D5XAce(config)
