# DTC: go on with a print after a power cut (no UPS)
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""[d5x_resume]: the state of the running print is kept on the disk.

While a job runs, a small record (4 KB) is written every `interval` seconds
of print time: file, byte offset of the line that the head is REALLY
executing (Klipper reads the file about two seconds ahead of the motion),
position on that line, layer, tool, temperatures, fan, offsets. The records
go round robin into fixed slots with a checksum, each one is forced to the
disk; a slot torn by the power cut is recognised and the one before is used.
Things that change rarely (bed mesh, objects) are in a second file.

After the restart nothing moves and nothing heats by itself. The module
reads the last record, says what it found (console, dialog in Mainsail,
status object `d5x_resume`) and waits for DX_WEITERDRUCKEN (macro in
d5x_resume.cfg) or DX_WEITERDRUCKEN_NEIN.

The record is up to `interval` old. The exact place comes from the homing:
the tower brakes hold the head where it stopped, so the way of the three
carriages up to their switches tells where the head stood. The point of the
file's path (from the record onwards) that is closest to it is where the
print goes on. Without a match it goes on at the record (a few centimetres
are printed twice, nothing is left out).
"""

import json
import logging
import math
import os
import re
import threading
import time
import zlib

SLOT_SIZE = 4096
SLOTS = 8
MAX_PATH = 10000.0  # mm, more than 8 records can ever be apart
MAGIC = b"D5XR1 "
LINEAR = re.compile(r"^\s*G0?[01](?=[A-Z\s;]|$)", re.IGNORECASE)
WORDS = re.compile(r"([A-Z])\s*([-+]?[0-9]*\.?[0-9]+)", re.IGNORECASE)
# Lines that drive the head by themselves: they are repeated as a whole and
# need no way back to the old place first (T<n>, station, other macros)
OWN_MOTION = re.compile(r"^(T\d+$|D5X_|DX_|_|G28$|PRINT_)", re.I)
# Lines without motion that may stand between the record and the place where
# the head stopped. They are carried out before the print goes on.
PASSIVE = {
    "M73",
    "M104",
    "M106",
    "M107",
    "M117",
    "M140",
    "M141",
    "M204",
    "M205",
    "M220",
    "M221",
    "SET_VELOCITY_LIMIT",
    "SET_PRESSURE_ADVANCE",
    "SET_PRINT_STATS_INFO",
    "EXCLUDE_OBJECT_START",
    "EXCLUDE_OBJECT_END",
}


# ---------------------------------------------------------------------- slots
def pack_slot(record):
    """One record as a block of SLOT_SIZE bytes: magic, checksum, JSON."""
    body = json.dumps(record, separators=(",", ":")).encode()
    head = MAGIC + b"%08x %04d " % (zlib.crc32(body), len(body))
    if len(head) + len(body) > SLOT_SIZE:
        raise ValueError("record of %d bytes too large" % (len(body),))
    return (head + body).ljust(SLOT_SIZE, b"\n")


def unpack_slot(block):
    """The record of a block, None if it is empty or was torn."""
    n = len(MAGIC)
    if block[:n] != MAGIC:
        return None
    try:
        crc, size = int(block[n : n + 8], 16), int(block[n + 9 : n + 13])
        body = block[n + 14 : n + 14 + size]
        if len(body) != size or zlib.crc32(body) != crc:
            return None
        return json.loads(body)
    except ValueError:
        return None


def read_journal(path):
    """All intact records of the journal file, the newest one last."""
    try:
        with open(path, "rb") as f:
            data = f.read(SLOT_SIZE * SLOTS)
    except OSError:
        return []
    recs = [
        unpack_slot(data[i : i + SLOT_SIZE])
        for i in range(0, len(data), SLOT_SIZE)
    ]
    return sorted((r for r in recs if r is not None), key=lambda r: r["q"])


def write_atomic(path, data):
    """Replace a file so that a power cut leaves the old or the new one."""
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    try:
        fd = os.open(os.path.dirname(path) or ".", os.O_RDONLY)
    except OSError:
        return  # no directory handles on this system (Windows)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class JournalWriter:
    """Writes in a thread of its own: a slow disk must not hold up Klipper.
    Only the newest record waits, older ones that were not written yet are
    dropped."""

    def __init__(self, slot_path, job_path):
        self.slot_path, self.job_path = slot_path, job_path
        self.cond = threading.Condition()
        self.slot = self.job = None
        self.busy = self.stopped = False
        self.error = None
        self.written = 0
        self.slowest = 0.0
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def put(self, slot, job=None):
        with self.cond:
            if job is not None:
                self.job = job
            self.slot = slot
            self.cond.notify_all()

    def flush(self, timeout=2.0):
        """Wait until everything is on the disk (print finished, stopped)."""
        end = time.time() + timeout
        with self.cond:
            while (self.slot is not None or self.busy) and time.time() < end:
                self.cond.wait(0.05)
            return self.slot is None and not self.busy

    def close(self):
        with self.cond:
            self.stopped = True
            self.cond.notify_all()

    def _run(self):
        fd = None
        while True:
            with self.cond:
                self.busy = False
                self.cond.notify_all()
                while self.slot is None and not self.stopped:
                    self.cond.wait()
                if self.slot is None:
                    break
                slot, self.slot = self.slot, None
                job, self.job = self.job, None
                self.busy = True
            start = time.perf_counter()
            try:
                if job is not None:
                    write_atomic(self.job_path, json.dumps(job).encode())
                if fd is None:
                    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0)
                    fd = os.open(self.slot_path, flags, 0o644)
                    if os.fstat(fd).st_size < SLOT_SIZE * SLOTS:
                        # full size from the start: later writes change no
                        # metadata, only the slot itself
                        os.lseek(fd, os.fstat(fd).st_size, os.SEEK_SET)
                        os.write(
                            fd,
                            b"\n" * (SLOT_SIZE * SLOTS - os.fstat(fd).st_size),
                        )
                        os.fsync(fd)
                os.lseek(fd, (slot["q"] % SLOTS) * SLOT_SIZE, os.SEEK_SET)
                os.write(fd, pack_slot(slot))
                getattr(os, "fdatasync", os.fsync)(fd)
                self.error = None
                self.written += 1
                self.slowest = max(self.slowest, time.perf_counter() - start)
            except (OSError, ValueError, TypeError) as e:
                self.error = str(e)
        if fd is not None:
            os.close(fd)


# ---------------------------------------------------------------- path of file
def _dist(a, b):
    return math.sqrt(sum((v - w) ** 2 for v, w in zip(a, b)))


def follow(lines, state, max_len):
    """Follow the plain moves of the file without driving them.

    lines   iterable of (offset, text)
    state   dict: pos [x, y, z, e] (raw position = G-code + base), base,
                    abs, abse, ef (extrude factor), r (retracted length),
            v (speed, mm/s), sf (speed factor)
    Yields one entry per linear move: dict(offset, start, end, r, side),
    where `side` are the passive lines since the first entry. Ends at the
    first line that is neither, or after max_len mm.
    """
    pos, base = list(state["pos"]), list(state["base"])
    absc, abse, ef = state["abs"], state["abse"], state["ef"]
    v, sf = state["v"], state["sf"]
    r, side, done = state["r"], [], 0.0
    for offset, text in lines:
        text = text.split(";", 1)[0].strip()
        if not text:
            continue
        word = text.split(None, 1)[0].upper()
        if LINEAR.match(text):
            start = list(pos)
            try:
                args = {
                    k.upper(): float(num)
                    for k, num in WORDS.findall(text.split(None, 1)[1])
                }
            except IndexError:
                args = {}
            for i, k in enumerate("XYZ"):
                if k in args:
                    pos[i] = args[k] + (base[i] if absc else pos[i])
            if "E" in args:
                e = args["E"] * ef
                pos[3] = e + (base[3] if absc and abse else pos[3])
            if "F" in args:
                v = args["F"] * sf
            yield {
                "offset": offset,
                "v": v,
                "start": start,
                "end": list(pos),
                "base": list(base),
                "abs": absc,
                "abse": abse,
                "r": r,
                "side": list(side),
            }
            de = pos[3] - start[3]
            r = max(0.0, r - de)
            done += _dist(start[:3], pos[:3])
            if done > max_len:
                return
        elif word in ("G90", "G91"):
            absc = word == "G90"
        elif word in ("M82", "M83"):
            abse = word == "M82"
        elif word == "G92":
            for k, num in WORDS.findall(text[3:]):
                if k.upper() in "XYZE":
                    i = "XYZE".index(k.upper())
                    base[i] = pos[i] - float(num) * (ef if i == 3 else 1.0)
        elif word in PASSIVE:
            side.append(text)
        else:
            return


def find_stop(entries, first_f, stop, tol, expect=0.0, flat=False, near=0.25):
    """The place on the path where the head stopped: (entry, fraction, gap).

    entries from follow(), first_f fraction already done on the first one,
    stop (x, y, z) measured. The path can pass the same place several times:
    of all places that are at most `near` mm further away than the best one
    the first one after `expect` (mm of path) wins, else the last one before
    it. flat: compare x and y only. None if nothing is closer than tol."""
    hits, way = [], 0.0
    if flat:
        stop = stop[:2]
    dim = len(stop)
    for n, e in enumerate(entries):
        full = _dist(e["start"][:3], e["end"][:3])
        way += full
        a, b = e["start"][:dim], e["end"][:dim]
        d2 = sum((w - v) ** 2 for v, w in zip(a, b))
        f = 0.0
        if d2 > 1e-12:
            f = sum((s - v) * (w - v) for s, v, w in zip(stop, a, b)) / d2
            f = min(1.0, max(0.0, f))
        if n == 0:
            f = max(f, first_f)
        p = [v + f * (w - v) for v, w in zip(a, b)]
        hits.append((_dist(p, stop), n, f, way - (1.0 - f) * full))
    if not hits:
        return None
    best = min(hits)[0]
    if best > tol:
        return None
    hits = [h for h in hits if h[0] <= best + near]
    late = [h for h in hits if h[3] >= expect]
    gap, n, f, _ = late[0] if late else hits[-1]
    return entries[n], f, gap


def way_to(entries, offset, f):
    """Length of the path up to fraction f of the line at offset, None if
    the path does not get there."""
    way = 0.0
    for e in entries:
        full = _dist(e["start"][:3], e["end"][:3])
        if e["offset"] == offset:
            return way + f * full
        if e["offset"] > offset:
            return way
        way += full
    return None


def fraction(start, end, live):
    """How much of the line start..end is done when the head is at live."""
    d2 = sum((w - v) ** 2 for v, w in zip(start[:3], end[:3]))
    if d2 < 1e-12:
        return 0.0
    f = sum((p - v) * (w - v) for p, v, w in zip(live, start, end)) / d2
    return min(1.0, max(0.0, f))


def file_lines(f, offset):
    """(offset, text) of the lines of a binary file from offset on."""
    f.seek(offset)
    for raw in f:
        yield offset, raw.decode("utf-8", "replace").rstrip("\r\n")
        offset += len(raw)


def line_crc(f, offset):
    f.seek(offset)
    return zlib.crc32(f.readline(1000))


def duration(seconds):
    m = int(max(0.0, seconds) / 60.0 + 0.5)
    if m < 60:
        return "%d min" % (m,)
    if m < 48 * 60:
        return "%d h %02d min" % (m // 60, m % 60)
    return "%d Tagen" % (m // 1440,)


# ------------------------------------------------------------------ line watch
class Line:
    """One line of the file that is being executed or waits for its motion."""

    __slots__ = (
        "offset",
        "pos",
        "end",
        "speed",
        "modal",
        "r",
        "word",
        "linear",
        "t0",
        "t1",
        "open",
        "done",
    )

    def __init__(self, offset, pos, speed, modal, r, linear, word):
        self.offset, self.pos, self.end = offset, pos, pos
        self.speed, self.modal, self.r = speed, modal, r
        self.linear, self.word = linear, word
        self.t0 = self.t1 = None
        self.open = 0
        self.done = False


class SdGCode:
    """Stands between virtual_sdcard and the G-code dispatcher, so that every
    line of the file (and only those) is seen before and after it runs."""

    def __init__(self, gcode, owner):
        self._gcode, self._owner = gcode, owner

    def __getattr__(self, name):
        return getattr(self._gcode, name)

    def run_script(self, script):
        owner = self._owner
        if not owner.watching(script):
            return self._gcode.run_script(script)
        owner.line_begin(script)
        self._gcode.run_script(script)
        owner.line_end()


# record states of a print that ended without being done
ENDED = ("fehler", "abbruch")


class D5XResume:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        cfg_dir = os.path.dirname(
            self.printer.get_start_args().get("config_file", "") or "."
        )
        self.path = os.path.expanduser(
            config.get(
                "path", os.path.join(os.path.dirname(cfg_dir), "d5x_resume")
            )
        )
        # seconds between two records
        self.interval = config.getfloat("interval", 0.25, minval=0.05)
        # how far the measured stop may be away from the path (mm)
        self.match = config.getfloat("match_distance", 1.0, minval=0.0)
        # clearance (mm) between printed parts and the head when it moves
        # sideways: at the top during homing and on the way back
        self.clearance = config.getfloat("clearance", 5.0, minval=0.5)
        self.printer.load_object(config, "gcode_move")
        self.sd = self.printer.load_object(config, "virtual_sdcard")
        self.print_stats = self.printer.load_object(config, "print_stats")
        self.gcode_move = self.printer.lookup_object("gcode_move")
        self.writer = None
        self.timer = None
        self.dead = False
        self.seq = 0
        self._clear_run()
        # what was found after the restart
        self.found = self.found_job = None
        self.records = []
        self.pending = None
        self.stage = "idle"  # idle, frage, laeuft
        self.stop_pose = self.plan = None
        self.stop_flat = self.first_try = False
        self.measure = False
        self.offers = 0
        self.last_result = None
        # rescue: what the file looked like where each layer began
        self.marks, self.marks_id = {}, None
        self.last_rec = self.stop_found = None
        self.rescue = self.rest_file = None
        self.stage_before = "frage"
        reg = self.printer.register_event_handler
        reg("klippy:connect", self._connect)
        reg("klippy:ready", self._ready)
        reg("klippy:shutdown", self._shutdown)
        reg("klippy:disconnect", self._disconnect)
        reg("homing:homing_move_begin", self._homing_begin)
        reg("homing:homing_move_end", self._homing_end)
        reg("print_stats:complete_printing", self._job_over)
        reg("print_stats:cancelled_printing", self._job_cancel)
        reg("print_stats:error_printing", self._job_error)
        reg("gcode:command_error", self._command_error)
        for name in (
            "_DX_RESUME_BEGIN",
            "_DX_RESUME_TOOL",
            "_DX_RESUME_GO",
            "DX_WEITERDRUCKEN_NEIN",
            "DX_WEITERDRUCKEN_STATUS",
            "DX_REST_DATEI",
        ):
            func = "cmd_" + name.lstrip("_")
            self.gcode.register_command(
                name,
                getattr(self, func),
                desc=getattr(self, func + "_help"),
            )

    def _clear_run(self):
        self.lines = []  # Line objects with motion that is not finished
        self.head = 0  # index of the first one that is not finished
        self.cur = None
        self.after = None
        self.modal = None
        self.job = None
        self.rev = 0
        self.job_new = False
        self.job_seen = None
        self.zmax = None
        self.retracted = 0.0
        self.last_key = None
        self.temps = {}
        self.layer_seen = None

    # -------------------------------------------------------------- start, end
    def _connect(self):
        self.toolhead = self.printer.lookup_object("toolhead")
        self.kin = self.toolhead.get_kinematics()
        self.mcu = self.printer.lookup_object("mcu")
        self.tools = self.printer.lookup_object("d5x_kinematics", None)
        self.heaters = self.printer.lookup_object("heaters")
        self.fan = self.printer.lookup_object("fan", None)
        self.mesh = self.printer.lookup_object("bed_mesh", None)
        self.objects = self.printer.lookup_object("exclude_object", None)
        self.variables = self.printer.lookup_object("save_variables", None)
        self.sd.gcode = SdGCode(self.gcode, self)
        self._safe_variables()

    def _safe_variables(self):
        """SAVE_VARIABLE rewrites its file in place: a power cut in that
        moment leaves an empty file, and with it the calibration and the
        tool that is in the head would be lost. Same command, but the file
        is replaced in one step."""
        if self.variables is None:
            return
        old = self.gcode.register_command("SAVE_VARIABLE", None)
        if old is None:
            return
        sv = self.variables

        def save(gcmd):
            plain, sv.filename = sv.filename, sv.filename + ".neu"
            try:
                old(gcmd)
                with open(sv.filename, "rb") as f:
                    data = f.read()
                os.remove(sv.filename)
                write_atomic(plain, data)
            finally:
                sv.filename = plain

        self.gcode.register_command(
            "SAVE_VARIABLE",
            save,
            desc=getattr(sv, "cmd_SAVE_VARIABLE_help", None),
        )

    def _ready(self):
        self.dead = False
        try:
            os.makedirs(self.path, exist_ok=True)
        except OSError:
            logging.exception("d5x_resume: %s", self.path)
        slots = os.path.join(self.path, "stand.bin")
        job = os.path.join(self.path, "auftrag.json")
        self.records = read_journal(slots)
        self.found = self.records[-1] if self.records else None
        if self.found is not None:
            self.seq = self.found["q"]
            try:
                with open(job, "rb") as f:
                    self.found_job = json.loads(f.read())
            except (OSError, ValueError):
                self.found_job = None
        self.writer = JournalWriter(slots, job)
        # after all others: d5x_instant sets its observer at klippy:ready too
        self.reactor.register_callback(self._hook_moves)
        if self.found is None or self.found.get("st") in (None, "leer"):
            return
        self._load_marks((self.found_job or {}).get("id"))
        self._judge()
        if self.found["st"] in ENDED:
            self.stage = "rettung"
            self._offer_rescue()
            return
        self._offer_rescue()
        self.reactor.register_callback(
            self._offer, self.reactor.monotonic() + 3.0
        )

    def _hook_moves(self, eventtime):
        first = self.toolhead.deposition_observer

        def observe(move):
            if first is not None:
                first(move)
            cur = self.cur
            if cur is not None and not cur.done:
                self._note_move(cur, move)

        self.toolhead.deposition_observer = observe

    def _shutdown(self):
        # the last record stays: it is what the print goes on from
        self.dead = True

    def _disconnect(self):
        self.dead = True
        if self.writer is not None:
            self.writer.flush(1.0)
            self.writer.close()

    def _job_over(self):
        if self.dead or self.stage == "laeuft":
            return
        self._stop_timer()
        self._clear_run()
        self.last_rec = self.rescue = None
        self._new_marks(None)
        self._write_empty()

    def _job_error(self):
        # an error of a line in the file (not a shutdown): this print is over
        self._job_end("fehler")

    def _command_error(self):
        # going on failed (heater, homing, ...): nothing is lost, ask again
        if self.stage == "laeuft" and self.pending is not None:
            self.stage = self.stage_before
            self.measure = False
            self._restore_stop()

    def _write_empty(self):
        if self.writer is None:
            return
        self.seq += 1
        self.writer.put({"q": self.seq, "st": "leer"})

    def _stop_timer(self):
        if self.timer is not None:
            self.reactor.unregister_timer(self.timer)
            self.timer = None

    # ------------------------------------------------------- watching the job
    def watching(self, text):
        if self.dead:
            return False
        text = text.lstrip()
        return bool(text) and text[0] != ";"

    def line_begin(self, text):
        gm, sd = self.gcode_move, self.sd
        if self.job is None:
            self._new_job()
        m = self.modal
        if (
            m is None
            or m["base"] != gm.base_position
            or m["sf"] != gm.speed_factor
            or m["ef"] != gm.extrude_factor
            or m["hom"] != gm.homing_position
        ):
            self.modal = self._modal()
        linear = LINEAR.match(text) is not None
        self.cur = Line(
            sd.file_position,
            tuple(gm.last_position),
            gm.speed,
            self.modal,
            self.retracted,
            linear,
            "G1" if linear else text.split(None, 1)[0].upper(),
        )

    def line_end(self):
        cur = self.cur
        if cur is None:
            return
        gm = self.gcode_move
        cur.end = end = tuple(gm.last_position)
        if cur.linear:
            de = end[3] - cur.pos[3]
            if de:
                self.retracted = max(0.0, self.retracted - de)
                if de > 0.0 and end[:2] != cur.pos[:2]:
                    if self.zmax is None or end[2] > self.zmax:
                        self.zmax = end[2]
        else:
            self.modal = self._modal()
            self._job_changes()
        cur.done = True
        self.after = (self.sd.next_file_position, end, gm.speed)
        layer = self.print_stats.info_current_layer
        if layer != self.layer_seen:
            self.layer_seen = layer
            if layer is not None:
                self._mark_layer(layer)

    def _note_move(self, line, move):
        if line.t0 is None and not line.open:
            self.lines.append(line)
        line.open += 1

        def timed(end, line=line, move=move):
            if line.t0 is None:
                line.t0 = end - (move.accel_t + move.cruise_t + move.decel_t)
            line.t1 = end
            line.open -= 1

        move.timing_callbacks.append(timed)

    def _modal(self):
        """What the lines so far have set (does not change with moves)."""
        gm, th = self.gcode_move, self.toolhead
        instant = self.printer.lookup_object("d5x_instant", None)
        limits = getattr(instant, "_speed_base", None) or (
            th.max_velocity,
            th.max_accel,
        )
        sf = gm.speed_factor
        ext = th.get_extruder().get_status(self.reactor.monotonic())
        return {
            "base": list(gm.base_position),
            "hom": list(gm.homing_position),
            "abs": gm.absolute_coord,
            "abse": gm.absolute_extrude,
            "sf": sf,
            "ef": gm.extrude_factor,
            "vel": [limits[0], limits[1], th.square_corner_velocity],
            "mcr": getattr(th, "min_cruise_ratio", None),
            "pa": [ext.get("pressure_advance"), ext.get("smooth_time")],
            "lay": [
                self.print_stats.info_current_layer,
                self.print_stats.info_total_layer,
            ],
            "obj": getattr(self.objects, "current_object", None),
        }

    def _new_job(self):
        sd = self.sd
        self._clear_run()
        name = self.print_stats.filename
        head = b""
        try:
            with open(sd.file_path(), "rb") as f:
                head = f.read(65536)
        except (OSError, TypeError):
            pass
        self.job = {
            "id": "%08x%08x" % (int(time.time()), zlib.crc32(name.encode())),
            "file": name,
            "size": sd.file_size,
            "head": zlib.crc32(head),
        }
        # a new print: the interrupted one is over
        self.pending = self.found = self.found_job = None
        self.rescue = self.rest_file = self.last_rec = None
        self._new_marks(self.job["id"])
        self.stage = "idle"
        self._start_timer()

    def _start_timer(self):
        self.job_new = True
        self.job_seen = None
        self._job_changes()
        if self.timer is None:
            self.timer = self.reactor.register_timer(
                self._tick, self.reactor.NOW
            )

    def _job_changes(self):
        """Mesh and objects: only when they are different from before."""
        mesh = self.mesh.z_mesh if self.mesh is not None else None
        eo = self.objects
        objs = getattr(eo, "objects", [])
        gone = getattr(eo, "excluded_objects", [])
        seen = (id(mesh), len(objs), len(gone))
        if seen == self.job_seen:
            return
        self.job_seen = seen
        self.job["mesh"] = None
        if mesh is not None:
            self.job["mesh"] = {
                "name": mesh.get_profile_name(),
                "params": dict(mesh.get_mesh_params()),
                "points": mesh.get_probed_matrix(),
            }
        self.job["objects"] = list(objs)
        self.job["excluded"] = list(gone)
        self.rev += 1
        self.job["rev"] = self.rev
        self.job_new = True

    # ---------------------------------------------------------------- records
    def _live(self, print_time):
        """Where the head is commanded to be at print_time."""
        if self.tools is not None:
            pose = self.tools._live_pose(self.reactor.monotonic())
            return [float(v) for v in pose[:3]]
        return list(self.toolhead.get_position()[:3])

    def _place(self, now):
        """(offset, pos, speed, modal, r, fraction, word) of the line under
        way at the print time now."""
        lines, n = self.lines, self.head
        while n < len(lines):
            ln = lines[n]
            if ln.t1 is None or ln.open or not ln.done or ln.t1 > now:
                break
            n += 1
        if n > 200 or n == len(lines):
            del lines[:n]
            n = 0
        self.head = n
        if n < len(lines):
            ln = lines[n]
            f = 0.0
            if ln.linear and ln.done and ln.t0 is not None and ln.t0 < now:
                f = fraction(ln.pos, ln.end, self._live(now))
            return ln.offset, ln.pos, ln.speed, ln.modal, ln.r, f, ln.word
        cur = self.cur
        if not cur.done:
            return (
                cur.offset,
                cur.pos,
                cur.speed,
                cur.modal,
                cur.r,
                0.0,
                cur.word,
            )
        offset, pos, speed = self.after
        return offset, pos, speed, self.modal, self.retracted, 0.0, ""

    def _paused_state(self, modal):
        """Paused: the head is parked, the print goes on where it was."""
        state = self.gcode_move.saved_states.get("PAUSE_STATE")
        if state is None:
            return None, modal
        modal = dict(
            modal,
            base=list(state["base_position"]),
            hom=list(state["homing_position"]),
            abs=state["absolute_coord"],
            abse=state["absolute_extrude"],
            sf=state["speed_factor"],
            ef=state["extrude_factor"],
        )
        return tuple(state["last_position"]), modal

    def _temperatures(self, paused):
        """Targets of the heaters; while the print is paused the ones it had
        before (the nozzle is on standby then)."""
        temps = {n: h.target_temp for n, h in self.heaters.heaters.items()}
        if paused:
            macro = self.printer.lookup_object("gcode_macro PAUSE", None)
            hot = getattr(macro, "variables", {}).get("hot_c", 0.0)
            if hot:
                temps["extruder"] = float(hot)
        instant = self.printer.lookup_object("d5x_instant", None)
        temps.update(getattr(instant, "_hold_hot", {}))
        if any(temps.values()) or not any(self.temps.values()):
            self.temps = temps
        # all off at once is TURN_OFF_HEATERS (power fail input, emergency
        # stop), not the print: keep what it printed with
        return self.temps

    def _tick(self, eventtime):
        if self.dead or self.job is None or self.cur is None:
            return eventtime + self.interval
        try:
            self._record(eventtime)
        except Exception:
            logging.exception("d5x_resume: record")
        if self.writer.error and self.writer.error != self.last_result:
            self.last_result = self.writer.error
            self.gcode.respond_raw(
                "!! DTC: Druckstand kann nicht gesichert werden (%s). Nach"
                " einem Stromausfall ist kein Weiterdrucken möglich."
                % (self.writer.error,)
            )
        return eventtime + self.interval

    def _record(self, eventtime):
        now = self.mcu.estimated_print_time(eventtime)
        offset, pos, speed, modal, r, f, word = self._place(now)
        paused = self.print_stats.state == "paused"
        if paused:
            old, modal = self._paused_state(modal)
            pos = old or pos
        if word == "PRINT_END":
            state = "ende"
        elif self.zmax is None:
            state = "start"
        else:
            state = "pause" if paused else "druck"
        docked = 0
        if self.variables is not None:
            docked = self.variables.allVariables.get("dx_tool_docked", 0)
        tool, known = None, True
        if self.tools is not None:
            tool, known = self.tools.active_tool, self.tools.tool_known
        temps = self._temperatures(paused)
        key = (offset, round(f, 3), state, tool, docked, tuple(temps.values()))
        if key == self.last_key and not self.job_new:
            return
        self.last_key = key
        st = self.print_stats.get_status(eventtime)
        self.seq += 1
        rec = {
            "q": self.seq,
            "st": state,
            "id": self.job["id"],
            "rev": self.rev,
            "wall": round(time.time(), 2),
            "off": offset,
            "f": round(f, 5),
            "pos": [round(v, 5) for v in pos],
            "live": [round(v, 3) for v in self._live(now)],
            "v": speed,
            "word": word,
            "r": round(r, 5),
            "zmax": self.zmax,
            "tool": tool if known else None,
            "docked": int(bool(docked)),
            "temps": {n: round(t, 1) for n, t in temps.items()},
            "fan": self.fan.fan.last_req_value if self.fan else 0.0,
            "tilt": bool(getattr(self.tools, "tilt_enabled", False)),
            "m": modal,
            "dur": [
                round(st["total_duration"], 1),
                round(st["total_duration"] - st["print_duration"], 1),
                round(st["filament_used"], 2),
            ],
        }
        job = None
        if self.job_new:
            self.job_new = False
            job = dict(self.job)
        self.writer.put(rec, job)
        self.last_rec = rec

    # ----------------------------------------------------------------- layers
    def _marks_path(self):
        return os.path.join(self.path, "schichten.jsonl")

    def _new_marks(self, job_id):
        self.marks, self.marks_id = {}, job_id
        try:
            with open(self._marks_path(), "w") as f:
                f.write(json.dumps({"id": job_id}) + "\n")
        except OSError:
            logging.exception("d5x_resume: %s", self._marks_path())

    def _load_marks(self, job_id):
        self.marks, self.marks_id = {}, job_id
        try:
            with open(self._marks_path(), "r") as f:
                if json.loads(f.readline()).get("id") != job_id:
                    return
                for line in f:
                    rec = json.loads(line)  # a cut last line ends the list
                    self.marks[rec["m"]["lay"][0]] = rec
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

    def _mark_layer(self, layer):
        """The file has just begun a layer: everything needed to go on, or to
        print the rest, from exactly here."""
        gm = self.gcode_move
        tool, known = None, True
        if self.tools is not None:
            tool, known = self.tools.active_tool, self.tools.tool_known
        st = self.print_stats.get_status(self.reactor.monotonic())
        docked = 0
        if self.variables is not None:
            docked = self.variables.allVariables.get("dx_tool_docked", 0)
        rec = {
            "q": 0,
            "st": "schicht",
            "id": self.job["id"],
            "rev": self.rev,
            "wall": round(time.time(), 2),
            "off": self.sd.next_file_position,
            "f": 0.0,
            "pos": [round(v, 5) for v in gm.last_position],
            "live": [round(v, 3) for v in gm.last_position[:3]],
            "v": gm.speed,
            "word": "",
            "r": round(self.retracted, 5),
            "zmax": self.zmax or 0.0,
            "tool": tool if known else None,
            "docked": int(bool(docked)),
            "temps": {
                n: round(t, 1) for n, t in self._temperatures(False).items()
            },
            "fan": self.fan.fan.last_req_value if self.fan else 0.0,
            "tilt": bool(getattr(self.tools, "tilt_enabled", False)),
            "m": self.modal,
            "dur": [
                round(st["total_duration"], 1),
                round(st["total_duration"] - st["print_duration"], 1),
                round(st["filament_used"], 2),
            ],
        }
        self.marks[layer] = rec
        try:
            with open(self._marks_path(), "a") as f:
                f.write(json.dumps(rec, separators=(",", ":")) + "\n")
        except OSError:
            logging.exception("d5x_resume: %s", self._marks_path())

    def _offer_rescue(self):
        """What the person can choose from: the last good layer."""
        p, rec = self.pending, self.found
        self.rescue = None
        if p is None or rec is None or not self.marks or rec.get("tilt"):
            return
        now = rec["m"]["lay"][0] or 0
        # layer n of a mark is the first one to print: n-1 layers are good
        good = [n - 1 for n in self.marks if 2 <= n <= now]
        if not good:
            return
        times = []
        for n in range(2, max(good) + 2):
            mark = self.marks.get(n)
            times.append(round(mark["dur"][0]) if mark else None)
        self.rescue = {
            "datei": p["datei"],
            "art": rec["st"] if rec["st"] in ENDED else "strom",
            "gut_min": min(good),
            "gut_max": max(good),
            "schichten": rec["m"]["lay"][1],
            "zeit_s": times,  # zeit_s[g - 1]: print time of g good layers
        }

    def _job_cancel(self):
        self._job_end("abbruch")

    def _job_end(self, art):
        """Stopped by an error or by the person: keep it, so that the print
        can be rescued from a layer the person picks."""
        if self.dead or self.stage == "laeuft":
            return
        rec, job = self.last_rec, dict(self.job or {})
        fresh = self.job_new
        self._stop_timer()
        self._clear_run()
        self.last_rec = None
        if rec is None or (rec["m"]["lay"][0] or 0) < 2 or not self.marks:
            self._write_empty()
            return
        self.seq += 1
        rec = dict(rec, st=art, q=self.seq, wall=round(time.time(), 2))
        where = self.toolhead.get_status(self.reactor.monotonic())
        if where.get("homed_axes"):
            rec["live"] = [
                round(v, 3) for v in self.toolhead.get_position()[:3]
            ]
        self.writer.put(rec, job if fresh else None)
        self.found, self.found_job = rec, job
        self._judge()
        self.stage = "rettung"
        self._offer_rescue()
        if self.rescue is not None and art == "fehler":
            self.gcode.respond_raw(
                "echo: DTC: Rettung möglich: in der App die letzte gute"
                " Schicht wählen (höchstens %d)." % (self.rescue["gut_max"],)
            )

    def _restore_stop(self):
        if self.stop_found is not None:
            self.found, self.stop_found = self.stop_found, None

    def _use_mark(self, gut):
        """Go on as if the print had stopped where layer gut+1 began."""
        mark = self.marks.get(gut + 1)
        if mark is None:
            raise self.gcode.error(
                "DTC: Für Schicht %d ist nichts gespeichert." % (gut + 1,)
            )
        stop = self.found
        # the head still keeps clear of everything that was ever printed
        rec = dict(
            mark,
            zmax=max(stop["zmax"] or 0.0, mark["zmax"]),
            live=stop["live"],
            q=stop["q"],
        )
        self.stop_found, self.found = stop, rec
        self.records = [rec]
        temps = rec["temps"]
        self.pending.update(
            werkzeug=rec["tool"],
            abgelegt=stop["docked"],
            duese=temps.get("extruder", 0.0),
            bett=temps.get("heater_bed", 0.0),
            kammer=temps.get("chamber", 0.0),
            schicht=gut + 1,
            eigene_fahrt=False,
        )

    cmd_DX_REST_DATEI_help = "Rest ab GUT=<Schicht> als eigene Datei schreiben"

    def cmd_DX_REST_DATEI(self, gcmd):
        """Writes the rest of the print as a file of its own; starts nothing."""
        if self.pending is None or self.stage not in ("frage", "rettung"):
            raise gcmd.error("DTC: Es gibt keinen unterbrochenen Druck.")
        gut = gcmd.get_int("GUT", minval=1)
        mark = self.marks.get(gut + 1)
        if mark is None:
            raise gcmd.error(
                "DTC: Für Schicht %d ist nichts gespeichert." % (gut + 1,)
            )
        try:
            src = self._open_file()
        except (OSError, ValueError):
            raise gcmd.error(
                "DTC: Die G-Code-Datei fehlt oder wurde seitdem geändert."
            )
        from .d5x_rest import write_rest  # tests load this module alone

        root, ext = os.path.splitext(self.found_job["file"].lstrip("/"))
        name = "%s_rest_ab_%d%s" % (root, gut + 1, ext or ".gcode")

        def breathe():
            self.reactor.pause(self.reactor.monotonic() + 0.001)

        try:
            info = write_rest(
                src,
                os.path.join(self.sd.sdcard_dirname, name),
                mark,
                self.found_job.get("excluded", []),
                breathe,
            )
        except (OSError, ValueError) as e:
            raise gcmd.error("DTC: %s" % (e,))
        self.rest_file = dict(info, datei=name, gut=gut)
        gcmd.respond_info(
            "DTC: „%s“ ist geschrieben (ab Schicht %d). Erst das alte Teil vom"
            " Bett nehmen, dann die Datei starten." % (name, gut + 1)
        )

    # ----------------------------------------------------- after the restart
    def _open_file(self):
        """Path of the job's file if it is still the same one."""
        job, rec = self.found_job, self.found
        path = os.path.join(self.sd.sdcard_dirname, job["file"].lstrip("/"))
        with open(path, "rb") as f:
            if (
                os.fstat(f.fileno()).st_size != job["size"]
                or zlib.crc32(f.read(65536)) != job["head"]
                or rec["off"] > job["size"]
            ):
                raise ValueError("changed")
        return path

    def _free_height(self, xyz):
        """Height of the nozzle when the first carriage reaches its switch.
        Up to there the head goes straight up, above it also sideways."""
        rails = getattr(self.kin, "head_rails", [])
        ends = [r.get_homing_info().position_endstop for r in rails]
        pose = self.kin.geo.pose7(xyz[0], xyz[1], xyz[2], 0, 0, 0, 0)
        z = self.kin.geo.joints(pose)[:6]
        if len(ends) == 3:
            z = [max(z[0:2]), max(z[2:4]), max(z[4:6])]
        return xyz[2] + min(e - c for e, c in zip(ends, z))

    def _judge(self):
        """What was found, and whether the print can go on."""
        rec, job = self.found, self.found_job
        p = {
            "datei": (job or {}).get("file", ""),
            "stand": rec["st"],
            "moeglich": False,
            "grund": "",
            "warnung": [],
            "werkzeug_fragen": False,
        }
        self.pending = p
        self.stage = "frage"
        if job is None or job.get("id") != rec.get("id"):
            p["grund"] = "Die Auftragsdaten fehlen oder sind beschädigt."
            return
        m, temps = rec["m"], rec["temps"]
        z = rec["pos"][2]
        if rec["zmax"] is not None:
            z = min(z, rec["zmax"])  # not the height of docks and station
        z -= m["base"][2]
        p.update(
            hoehe=round(z, 3),
            schicht=m["lay"][0],
            schichten=m["lay"][1],
            werkzeug=rec["tool"],
            abgelegt=rec["docked"],
            prozent=round(100.0 * rec["off"] / max(1, job["size"]), 1),
            duese=temps.get("extruder", 0.0),
            bett=temps.get("heater_bed", 0.0),
            kammer=temps.get("chamber", 0.0),
            teil_hoch=rec["zmax"],
            eigene_fahrt=bool(OWN_MOTION.match(rec["word"])),
            seit_s=max(0.0, time.time() - rec["wall"]),
        )
        if rec["st"] == "start":
            p["grund"] = (
                "Es war noch nichts gedruckt. Bitte den Druck neu starten."
            )
            return
        if rec["st"] == "ende":
            p["grund"] = "Der Druck war schon fertig (Ende lief gerade)."
            return
        if rec["tilt"]:
            p["grund"] = "Gekippte Drucke werden nicht fortgesetzt."
            return
        try:
            self._open_file()
        except (OSError, ValueError):
            p["grund"] = "Die G-Code-Datei fehlt oder wurde seitdem geändert."
            return
        # homing: straight up only until the first carriage is at its switch
        free = self._free_height(rec["live"])
        p["frei_bis"] = round(free, 1)
        if rec["zmax"] + self.clearance > free:
            p["grund"] = (
                "Ein gedrucktes Teil ist %.0f mm hoch. Der Kopf fährt bei der"
                " Referenzfahrt schon ab %.0f mm seitlich und würde es"
                " treffen." % (rec["zmax"], free)
            )
            return
        p["moeglich"] = True
        # during a tool change nobody knows for sure what is in the head
        if rec["tool"] is None or re.match(r"T\d+$", rec["word"]):
            p["werkzeug_fragen"] = True

    def _bed_warning(self, eventtime):
        p = self.pending
        bed = self.heaters.heaters.get("heater_bed")
        if bed is None or not p.get("bett"):
            return
        temp, _ = bed.get_temp(eventtime)
        p["bett_ist"] = round(temp, 1)
        if temp < p["bett"] - 10.0:
            p["warnung"] = [
                "Das Bett ist auf %.0f °C abgekühlt (Druck: %.0f °C). Bitte"
                " prüfen, ob das Teil noch fest sitzt." % (temp, p["bett"])
            ]

    def _offer(self, eventtime):
        """Ask. Repeated twice, because the web page connects later than
        Klipper after the computer has started."""
        p = self.pending
        if p is None or self.stage != "frage" or self.dead:
            return
        self._bed_warning(eventtime)
        say = self.gcode.respond_raw
        text = [self._sentence()] + p["warnung"]
        if self.offers == 0:
            for t in text:
                say("echo: DTC: " + t)
        say("// action:prompt_begin Druck unterbrochen")
        for t in text:
            say("// action:prompt_text " + t)
        if not p["moeglich"]:
            say(
                "// action:prompt_footer_button Verstanden"
                "|DX_WEITERDRUCKEN_NEIN|primary"
            )
        else:
            if p["werkzeug_fragen"]:
                t = p["werkzeug"]
                say(
                    "// action:prompt_text Der Strom fiel beim"
                    " Werkzeugwechsel aus. Bitte nachsehen: Was steckt im"
                    " Kopf?"
                )
                if t is not None:
                    say(
                        "// action:prompt_button %s steckt im Kopf"
                        "|DX_WEITERDRUCKEN WERKZEUG=%d|primary"
                        % ("Stift" if t == 8 else "T%d" % t, t)
                    )
                say(
                    "// action:prompt_button Kopf ist leer"
                    "|DX_WEITERDRUCKEN WERKZEUG=-1|primary"
                )
            else:
                say(
                    "// action:prompt_footer_button Weiterdrucken"
                    "|DX_WEITERDRUCKEN|primary"
                )
            say(
                "// action:prompt_footer_button Nicht weiterdrucken"
                "|DX_WEITERDRUCKEN_NEIN|error"
            )
        say("// action:prompt_show")
        self.offers += 1
        if self.offers < 3:
            self.reactor.register_callback(
                self._offer, eventtime + (20.0 if self.offers == 1 else 60.0)
            )

    def _sentence(self):
        p = self.pending
        if not p.get("hoehe") and not p["moeglich"]:
            return "Der letzte Druck wurde unterbrochen. " + p["grund"]
        layer = ""
        if p["schicht"] is not None:
            layer = "Schicht %s von %s, " % (p["schicht"], p["schichten"])
        text = "„%s“ wurde vor %s unterbrochen (%sHöhe %.2f mm, %.0f %%)." % (
            p["datei"],
            duration(p["seit_s"]),
            layer,
            p["hoehe"],
            p["prozent"],
        )
        if not p["moeglich"]:
            return text + " Weiterdrucken geht nicht: " + p["grund"]
        return text + " Weiterdrucken?"

    def _close_prompt(self):
        self.gcode.respond_raw("// action:prompt_end")

    def _homing_begin(self, hmove):
        # from here on the head leaves the place
        if self.measure and self._earlier_try() is None:
            self.first_try = True
            self._note_try(os.path.join(self.path, "halt.json"), True)

    def _homing_end(self, hmove):
        """First homing move after the power cut: where did the head stand?
        The brakes keep the carriages in place, so the way up to the switches
        tells the height of each one."""
        if not self.measure or self.kin is None:
            return
        rails = getattr(self.kin, "head_rails", [])
        ways = {}
        for sp in getattr(hmove, "stepper_positions", []):
            if sp.trig_pos is not None:
                ways[sp.stepper_name] = (
                    sp.trig_pos - sp.start_pos
                ) * sp.stepper.get_step_dist()
        self.measure = False
        self.stop_flat = False
        try:
            spos = {}
            for rail in rails:
                end = rail.get_homing_info().position_endstop
                for s in rail.get_steppers():
                    spos[s.get_name()] = end - ways[s.get_name()]
            for s in self.kin.get_steppers():
                spos.setdefault(s.get_name(), s.get_commanded_position())
            self.stop_pose = [float(v) for v in self._pose(spos)[:3]]
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            logging.exception("d5x_resume: stop position")
            self.stop_pose = None
        self._remember_stop()

    def _remember_stop(self):
        """A second power cut while going on: the head has already left the
        place. The first measurement counts; if there was none yet, the head
        was on its way straight up: x and y are still right."""
        path = os.path.join(self.path, "halt.json")
        old = self._earlier_try()
        if old is not None and not self.first_try:
            if old["halt"] is not None:
                self.stop_pose = old["halt"]
                return
            self.stop_flat = True
        self.first_try = False
        self._note_try(path, self.stop_flat)

    def _earlier_try(self):
        try:
            with open(os.path.join(self.path, "halt.json"), "rb") as f:
                old = json.loads(f.read())
            if old["id"] == self.found["id"] and old["q"] == self.found["q"]:
                return old
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def _note_try(self, path, flat=False):
        stop = None if flat else self.stop_pose
        data = {"id": self.found["id"], "q": self.found["q"], "halt": stop}
        try:
            write_atomic(path, json.dumps(data).encode())
        except OSError:
            logging.exception("d5x_resume: %s", path)

    def _pose(self, spos):
        instant = self.printer.lookup_object("d5x_instant", None)
        rails = self.kin.head_rails
        if instant is not None and len(rails) == 3:
            zc = [spos[r.get_steppers()[0].get_name()] for r in rails]
            return instant._level_head_pose(self.kin.geo, zc)
        return self.kin.calc_position(spos)

    @staticmethod
    def _path_state(rec):
        m = rec["m"]
        return {
            "pos": rec["pos"],
            "base": m["base"],
            "abs": m["abs"],
            "abse": m["abse"],
            "ef": m["ef"],
            "r": rec["r"],
            "v": rec["v"],
            "sf": m["sf"],
        }

    def _follow(self, path, rec, offset, beyond):
        """The moves from rec on, up to `beyond` mm after the line at offset."""
        entries, way = [], 0.0
        with open(path, "rb") as f:
            state = self._path_state(rec)
            for e in follow(file_lines(f, rec["off"]), state, MAX_PATH):
                entries.append(e)
                if e["offset"] > offset:
                    way += _dist(e["start"][:3], e["end"][:3])
                    if way > beyond:
                        break
        if not entries:
            return [], 0.0
        same = entries[0]["offset"] == rec["off"]
        return entries, rec["f"] if same else 0.0

    def _make_plan(self):
        """Where exactly the print goes on.

        The motors lose their 24 V up to a few tenths of a second before the
        computer stops writing records: the newest record can be ahead of
        the place where the head stopped. So the measured place is looked
        for from the oldest record on, and without a measurement the print
        goes on from the record before the newest one."""
        newest = self.found
        path = self._open_file()
        plan = dict(
            self._path_state(newest),
            offset=newest["off"],
            f=newest["f"],
            start=newest["pos"],
            end=None,
            side=[],
            gemessen=None,
            eigen=bool(OWN_MOTION.match(newest["word"])),
        )
        if newest["st"] != "druck":
            return plan
        older = [
            r
            for r in self.records
            if r.get("id") == newest["id"]
            and r["st"] == "druck"
            and r["rev"] == newest["rev"]
            and r["word"] in ("G1", "")
            and newest["wall"] - r["wall"] < 5.0
        ]
        # The path is searched up to about a second beyond the newest record.
        # That length counts from the newest one: how much was driven between
        # the oldest and the newest says nothing about it.
        beyond = newest["off"], max(300.0, newest["v"]) + 50.0
        for rec in older if self.stop_pose is not None else []:
            entries, first_f = self._follow(path, rec, *beyond)
            way = way_to(entries, newest["off"], newest["f"])
            if way is None and not plan["eigen"]:
                continue  # a tool change lies between
            if way is None:
                way = sum(_dist(e["start"][:3], e["end"][:3]) for e in entries)
            expect = way - max(20.0, newest["v"]) * 0.3
            stop = self._without_mesh(self.stop_pose)
            hit = find_stop(
                entries, first_f, stop, self.match, expect, self.stop_flat
            )
            if hit is not None:
                entry, f, gap = hit
                plan.update(entry, f=f, gemessen=gap, eigen=False)
                return plan
            break
        if plan["eigen"]:
            return plan
        rec = older[-2] if len(older) > 1 else newest
        entries, first_f = self._follow(path, rec, *beyond)
        if way_to(entries, newest["off"], 0.0) is None:
            rec = newest
            entries, first_f = self._follow(path, rec, *beyond)
        if entries:
            plan.update(entries[0], f=first_f)
        return plan

    def _without_mesh(self, pos):
        """The measured height follows the bed mesh, the file does not."""
        mesh = self.mesh.z_mesh if self.mesh is not None else None
        if mesh is None:
            return pos
        fade = self.mesh.fade_target
        up = mesh.calc_z(pos[0], pos[1]) - fade
        return pos[:2] + [pos[2] - fade - self.mesh.get_z_factor(pos[2]) * up]

    # --------------------------------------------------------------- commands
    cmd_DX_RESUME_BEGIN_help = "Weiterdrucken: Prüfen und sperren (intern)"

    def cmd_DX_RESUME_BEGIN(self, gcmd):
        before = self.stage
        if self.pending is None or before not in ("frage", "rettung"):
            raise gcmd.error("DTC: Es gibt keinen unterbrochenen Druck.")
        if self.print_stats.state in ("printing", "paused"):
            raise gcmd.error("DTC: Es läuft schon ein Druck.")
        gut = gcmd.get_int("GUT", None, minval=1)
        if gut is None and before == "rettung":
            raise gcmd.error(
                "DTC: Bitte die letzte gute Schicht angeben:"
                " DX_WEITERDRUCKEN GUT=<Schicht>"
            )
        self._judge()
        self.stage = before
        p = self.pending
        if not p["moeglich"]:
            raise gcmd.error(
                "DTC: Weiterdrucken geht nicht: %s" % (p["grund"],)
            )
        unknown = self.tools is not None and not self.tools.tool_known
        if (p["werkzeug_fragen"] or unknown) and gcmd.get(
            "WERKZEUG", None
        ) is None:
            raise gcmd.error(
                "DTC: Der Strom fiel beim Werkzeugwechsel aus. Bitte im Kopf"
                " nachsehen und DX_WEITERDRUCKEN WERKZEUG=<Nummer> senden"
                " (Kopf leer: WERKZEUG=-1)."
            )
        if gut is not None:
            self._use_mark(gut)
        self.stage_before = before
        self.stage = "laeuft"
        self.stop_pose = self.plan = None
        self.measure = True
        self._close_prompt()

    cmd_DX_RESUME_TOOL_help = "Weiterdrucken: Werkzeug im Kopf (intern)"

    def cmd_DX_RESUME_TOOL(self, gcmd):
        """The answer of the person: tool number, -1 = the head is empty."""
        t = gcmd.get_int("T", minval=-1, maxval=8)
        run = gcmd.run_script
        if t < 0:
            # also without a restart (DX_RETTEN): the head may have become
            # unknown after the place was saved
            if self.found["tool"] is None or not self.tools.tool_known:
                run("D5X_SET_TOOL T=0")
            run("SAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1")
        else:
            run("D5X_SET_TOOL T=%d" % (t,))
            run("SAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=0")

    cmd_DX_RESUME_GO_help = "Weiterdrucken: zurück ans Teil, Datei fortsetzen"

    def cmd_DX_RESUME_GO(self, gcmd):
        if self.stage != "laeuft":
            raise gcmd.error("DTC: erst DX_WEITERDRUCKEN")
        travel = gcmd.get_float("F", 9000.0, above=0.0) / 60.0
        down = gcmd.get_float("FZ", 600.0, above=0.0) / 60.0
        lift = gcmd.get_float("LIFT", 10.0, minval=1.0)
        rec, job, run = self.found, self.found_job, gcmd.run_script
        self._restore_mesh(gcmd, job)
        self.plan = plan = self._make_plan()
        m, gm = rec["m"], self.gcode_move
        own = plan["eigen"]
        # the file, without starting it
        self.sd._reset_file()
        self.sd._load_file(gcmd, job["file"], check_subdirs=True)
        self._restore_objects(run, job, m)
        self._restore_limits(run, rec)
        for text in plan["side"]:
            run(text)
        f, a = plan["f"], plan["start"]
        b = plan["end"] or a
        at = [v + f * (w - v) for v, w in zip(a, b)]
        ef = m["ef"]
        gm.extrude_factor, gm.speed_factor = ef, m["sf"]
        gm.homing_position = list(m["hom"])
        if not own:
            # over the part: high enough, then straight down to the place
            top = max(at[2], rec["zmax"]) + lift
            pos = gm.position_with_transform()
            if pos[2] < top:
                pos[2] = top
                gm.move_with_transform(list(pos), travel)
            pos[:2] = at[:2]
            gm.move_with_transform(list(pos), travel)
            if pos[2] > top:
                pos[2] = top
                gm.move_with_transform(list(pos), travel)
            if plan["r"] > 0.0 and rec["tool"] not in (None, 8):
                # the file believes the filament is pulled back
                pos[3] -= min(plan["r"], 20.0)
                gm.move_with_transform(list(pos), 25.0)
            pos[2] = at[2]
            gm.move_with_transform(list(pos), down)
        gm.reset_last_position()
        e = gm.last_position[3]
        # the raw E axis starts at 0 after a restart: shift the origin
        gm.base_position = list(plan["base"])
        gm.base_position[3] = e - (at[3] - plan["base"][3])
        gm.absolute_coord, gm.absolute_extrude = plan["abs"], plan["abse"]
        gm.speed = plan["v"]
        # the rest of the line that was cut in the middle
        offset = plan["offset"]
        if f > 0.0 and plan["end"] is not None:
            pos = gm.position_with_transform()
            for i in range(3):
                pos[i] = b[i]
            pos[3] = e + (1.0 - f) * (b[3] - a[3])
            with open(self.sd.file_path(), "rb") as fh:
                it = file_lines(fh, offset)
                next(it)
                offset = next(it, (job["size"], ""))[0]
            gm.move_with_transform(list(pos), gm.speed)
            gm.last_position = list(pos)
        self._continue(offset, rec, job)
        stop = self.stop_pose
        self.last_result = {
            "datei": job["file"],
            "offset": plan["offset"],
            "anteil": round(f, 5),
            "punkt": [round(v, 4) for v in at[:3]],
            "halt": [round(v, 4) for v in stop] if stop else None,
            "gefunden": plan["gemessen"] is not None,
        }
        logging.info("d5x_resume: %s", json.dumps(self.last_result))
        gcmd.respond_info(
            "DTC: Druck läuft weiter bei X%.2f Y%.2f Z%.2f (%s)"
            % (
                at[0] - plan["base"][0],
                at[1] - plan["base"][1],
                at[2] - plan["base"][2],
                "Halteort beim Referenzieren gemessen"
                if plan["gemessen"] is not None
                else "letzter gesicherter Punkt",
            )
        )

    def _continue(self, offset, rec, job):
        """Start the file in the middle, with the counters of the print."""
        total, idle, filament = rec["dur"]
        now = self.reactor.monotonic()
        self._clear_run()
        self.job = {
            k: job[k] for k in ("id", "file", "size", "head") if k in job
        }
        self.rev = job.get("rev", 0)
        self.zmax, self.retracted = rec["zmax"], rec["r"]
        self.temps = dict(rec["temps"])
        self.sd.file_position = offset
        self.print_stats.print_start_time = now - total
        self.print_stats.prev_pause_duration = idle
        self.print_stats.init_duration = 0.0
        self.print_stats.filament_used = filament
        (
            self.print_stats.info_current_layer,
            self.print_stats.info_total_layer,
        ) = rec["m"]["lay"]
        self.pending = self.found = self.found_job = None
        self.rescue = self.stop_found = self.last_rec = None
        self.layer_seen = rec["m"]["lay"][0]
        self.stage = "idle"
        self.sd.do_resume()
        self._start_timer()

    def _restore_mesh(self, gcmd, job):
        saved = job.get("mesh")
        if self.mesh is None:
            return
        if not saved:
            self.mesh.set_mesh(None)
            return
        from . import bed_mesh

        mesh = bed_mesh.ZMesh(saved["params"], saved["name"])
        try:
            mesh.build_mesh(saved["points"])
        except bed_mesh.BedMeshError as e:
            raise gcmd.error("DTC: Bettnetz: %s" % (e,))
        self.mesh.set_mesh(mesh)

    def _restore_objects(self, run, job, m):
        if self.objects is None or not job.get("objects"):
            return
        self.objects.objects = list(job["objects"])
        for name in job.get("excluded", []):
            run("EXCLUDE_OBJECT NAME=%s" % (name,))
        if m.get("obj"):
            run("EXCLUDE_OBJECT_START NAME=%s" % (m["obj"],))

    def _restore_limits(self, run, rec):
        m = rec["m"]
        text = (
            "SET_VELOCITY_LIMIT VELOCITY=%.3f ACCEL=%.3f"
            " SQUARE_CORNER_VELOCITY=%.3f" % tuple(m["vel"])
        )
        if m.get("mcr") is not None:
            text += " MINIMUM_CRUISE_RATIO=%.4f" % (m["mcr"],)
        run(text)
        if m["pa"][0] is not None:
            run(
                "SET_PRESSURE_ADVANCE ADVANCE=%.6f SMOOTH_TIME=%.6f"
                % (m["pa"][0], m["pa"][1])
            )
        run("M106 S%.2f" % (255.0 * rec["fan"],))

    cmd_DX_WEITERDRUCKEN_NEIN_help = "Unterbrochenen Druck verwerfen"

    def cmd_DX_WEITERDRUCKEN_NEIN(self, gcmd):
        if self.pending is None:
            gcmd.respond_info("DTC: Es gibt keinen unterbrochenen Druck.")
            return
        self.pending = self.found = self.found_job = None
        self.rescue = self.rest_file = None
        self.stage = "idle"
        self.measure = False
        self._close_prompt()
        self._write_empty()
        gcmd.respond_info("DTC: Der unterbrochene Druck ist verworfen.")

    cmd_DX_WEITERDRUCKEN_STATUS_help = "Zeigt, ob ein Druck unterbrochen ist"

    def cmd_DX_WEITERDRUCKEN_STATUS(self, gcmd):
        if self.pending is None:
            gcmd.respond_info("DTC: Es gibt keinen unterbrochenen Druck.")
        else:
            gcmd.respond_info("DTC: " + self._sentence())

    def get_status(self, eventtime):
        w = self.writer
        return {
            "stand": self.stage,
            "pending": self.pending,
            "letztes": self.last_result,
            "rettung": self.rescue,
            "rest": self.rest_file,
            "gesichert": w.written if w is not None else 0,
            "langsamste_ms": round(1000.0 * w.slowest, 1) if w else 0.0,
            "fehler": w.error if w is not None else None,
        }


def load_config(config):
    return D5XResume(config)
