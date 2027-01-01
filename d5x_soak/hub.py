# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the "Druckerzentrale" of the slicer asks a printer for: console, G-code, printer objects, temperatures,
history, file metadata and the tool offset calibration, in Moonraker's shapes (simulation only).

G-code from outside is read like Klipper reads it. Motions while no file is printing are written into a timeline
(timeline.Builder, the same one that plays whole jobs) and played by the same clock, so the device page and the
camera pictures show them. Temperatures, positions and especially the tool offsets are SIMULATED values.
"""
from __future__ import annotations

import base64
import io
import json
import math
import os
import re
import shlex
import threading
import time
import zipfile
from collections import deque
from pathlib import Path

import numpy as np

from d5x_twin.moonraker_mock import GcodeError, MockPrinter
from d5x_twin.reach import Reachability

from . import realism as RL, timeline
from .faults import FaultEngine, FaultError
from .training import Training

LIGHTS = ("light_station", "light_cam_k1", "light_cam_k2", "light_chamber")
SCENES = {"normal": (0.2, 0.2, 0.2, 0.6), "wipe": (1.0, 0.2, 0.6, 0.6), "camera": (0.8, 0.8, 0.8, 0.8), "off": (0.0, 0.0, 0.0, 0.0)}
TEMP_SAMPLES = 1200                     # Moonraker keeps 20 minutes at 1 Hz
MIN_EXTRUDE_TEMP = 170.0

HELP = {
    "G0": "Fahren", "G1": "Fahren (X Y Z F E)", "G28": "Referenzfahrt aller drei Türme", "G4": "Warten", "G90": "Absolute Koordinaten",
    "G91": "Relative Koordinaten", "G92": "Position setzen", "M82": "Extruder absolut", "M83": "Extruder relativ", "M84": "Motoren aus",
    "M104": "Düsentemperatur (T= Werkzeug)", "M105": "Temperaturen melden", "M106": "Bauteillüfter an (S 0-255)", "M107": "Bauteillüfter aus",
    "M109": "Düsentemperatur setzen (Simulation wartet nicht)", "M112": "Not-Halt", "M114": "Position melden", "M115": "Firmware melden",
    "M117": "Text auf dem Display", "M140": "Betttemperatur (beide Zonen)", "M141": "Kammertemperatur", "M190": "Betttemperatur setzen",
    "M191": "Kammertemperatur setzen", "M204": "Beschleunigung", "M220": "Geschwindigkeitsfaktor in Prozent", "M221": "Flussfaktor in Prozent",
    "M400": "Auf das Ende der Bewegungen warten",
    "SET_HEATER_TEMPERATURE": "HEATER= TARGET=", "TURN_OFF_HEATERS": "Alle Heizungen aus", "SET_VELOCITY_LIMIT": "VELOCITY= ACCEL=",
    "SET_GCODE_OFFSET": "Z= oder Z_ADJUST=", "SET_PIN": "PIN=light_... VALUE=0..1", "SAVE_GCODE_STATE": "NAME=", "RESTORE_GCODE_STATE": "NAME=",
    "PAUSE": "Druck pausieren", "RESUME": "Druck fortsetzen", "CANCEL_PRINT": "Druck abbrechen", "CLEAR_PAUSE": "Pause zurücksetzen",
    "FIRMWARE_RESTART": "Steuerung neu starten", "RESTART": "Klipper neu starten", "STATUS": "Zustand melden", "HELP": "Befehle auflisten",
    "RESPOND": "MSG= Text in die Konsole", "QUERY_ENDSTOPS": "Endschalter melden", "PRINT_START": "Startmakro (Simulation: nur Heizziele)",
    "PRINT_END": "Endmakro: Heizungen aus, Werkzeug ins Dock",
    "T0": "Werkzeug T0 holen", "T1": "Werkzeug T1 holen", "T2": "Werkzeug T2 holen", "T3": "Werkzeug T3 holen",
    "T4": "Werkzeug T4 holen", "T5": "Werkzeug T5 holen", "T6": "Werkzeug T6 holen", "T7": "Werkzeug T7 holen",
    "D5X_SELFTEST": "Selbsttest der Antriebe (Bewegung)", "D5X_PRIME_STATION": "Reinigen an der Station (TOOL= MM3=)",
    "D5X_LIGHT": "CHANNEL=light_... VALUE=0..1", "LICHT": "KANAL=alle|station|k1|k2|kamera|kammer WERT=0..1 (ohne KANAL: Szene normal/aus)", "LICHT_UMSCHALTEN": "Licht an/aus", "D5X_LIGHT_SCENE": "NAME=normal|wipe|camera|off", "D5X_PARK_BED": "Bett parken (Bett steht fest)",
    "DX_CAL_TOOLS": "Werkzeugversatz messen: TOOLS=0,1,..  (Simulation)",
    "DX_CALIBRATE": "Maschine kalibrieren: Türme oben, Düse aufs Bett, Netz (Simulation)", "DX_CAL_TOWER": "TOWER=1|2|3 allein oben antasten",
    "DX_CAL_TOP": "Alle drei Türme zusammen, dann Turm 1, 2, 3 einzeln oben antasten", "DX_CAL_RIM": "Einmal rund um die Platte fahren", "DX_CAL_BED": "Düse auf dem Bett kalibrieren",
    "DX_DUESE_REINIGEN": "Düse reinigen und hinten mittig halten", "DX_CAL_MESH": "Bettnetz mit eingesetzter Düse messen", "DX_CAL_STATUS": "Stand der Maschinenkalibrierung",
    "DX_REALISM": "Toleranzen/Störungen (Annahmen) anzeigen oder MODE=ideal|realistic",
    "D5X_FAULT": "Fehler einspielen: ID=<fall> [TRIGGER=toolchange] [FORCE=1] [DELAY=<s>, Vorgabe 15] (Fehlersimulation)", "D5X_FAULT_CLEAR": "Fehler zurücksetzen: [ID=<nummer>]",
}


def parse_line(raw: str) -> tuple[str, dict]:
    """(command, parameters): classic G/M words {"X": "10"}, extended commands {"HEATER": "extruder"}."""
    text = raw.strip()
    cmd = text.split()[0].upper() if text.split() else ""
    rest = text[len(cmd):].strip()
    if re.fullmatch(r"[GMT]\d+(\.\d+)?", cmd):
        return cmd, {m[0].upper(): m[1] for m in re.findall(r"([A-Za-z])\s*([-+]?[0-9]*\.?[0-9]*)", rest)}
    try:
        words = shlex.split(rest, posix=True)
    except ValueError:
        raise GcodeError(f"Malformed command '{text}'")
    return cmd, {k.upper(): v for k, v in (w.split("=", 1) for w in words if "=" in w)}


def _num(par: dict, key: str, default=None) -> float | None:
    if key not in par or par[key] == "":
        return default
    try:
        v = float(par[key])
    except ValueError:
        raise GcodeError(f"Unable to parse '{key}={par[key]}'")
    if not math.isfinite(v):
        raise GcodeError(f"Unable to parse '{key}={par[key]}'")
    return v


DEFINE = re.compile(r"^EXCLUDE_OBJECT_DEFINE\b(.*)$", re.I | re.M)


def object_definitions(text: str) -> list[dict]:
    """Parts of a G-code file as Klipper keeps them in exclude_object.objects: name (upper case), center, polygon
    and the extra parameters the slicer adds (D5XSlicer: HEIGHT)."""
    out = []
    for m in DEFINE.finditer(text):
        try:
            par = {k.upper(): v for k, v in (w.split("=", 1) for w in shlex.split(m.group(1)) if "=" in w)}
        except ValueError:
            continue
        name = par.pop("NAME", "").upper()
        if not name:
            continue
        o = {"name": name}
        try:
            if "CENTER" in par:
                o["center"] = json.loads("[" + par.pop("CENTER") + "]")
            if "POLYGON" in par:
                o["polygon"] = json.loads(par.pop("POLYGON"))
        except ValueError:
            continue
        o.update(par)                                   # Klipper keeps the extra keys as given, e.g. "HEIGHT": "12.4"
        out.append(o)
    return sorted(out, key=lambda o: o["name"])


def _inside(x: float, y: float, poly: list) -> bool:
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i][:2], poly[i - 1][:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


class Session:
    """Manual motions: one growing timeline, played by the same clock as a print."""

    def __init__(self, builder: timeline.Builder, no: int):
        self.b, self.no = builder, no
        self.tl = None
        self.player: timeline.Player | None = None
        self.events: list[tuple[int, object]] = []      # (segment index, function), fired when the clock gets there
        self.key = ""
        self.rev = 0

    def alive(self, pr) -> bool:
        return self.player is not None and pr.player is self.player and self.player.now() < self.tl.duration


class Hub:
    def __init__(self, ph, pr, data_dir: Path):
        self.ph, self.pr = ph, pr
        self.data = Path(data_dir)
        self.data.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.reach = Reachability(pr.kin)
        self.z_home = float(timeline.Builder(pr.kin).z_home)   # follows the CAD (v21: 560, v23: 524)
        self.store: deque = deque(maxlen=1000)           # gcode_store
        self.temps: dict = {}
        self.session: Session | None = None
        self.n_sessions = 0
        self.fan = 0.0
        self.lights = dict(dict.fromkeys(LIGHTS, 0.0), light_chamber=1.0)   # the chamber light is on at power-up
        self.scene = "off"
        self.feed = 25.0                                  # mm/s until the first F word (Klipper)
        self.erel = False
        self.speed_factor, self.extrude_factor = 1.0, 1.0
        self.homing_origin = [0.0, 0.0, 0.0]
        self.saved: dict = {}
        self.message: str | None = None
        self.part_top = 0.0
        self.parts_of: tuple = ("", 0.0, [])             # (file, mtime, exclude_object.objects) of the current file
        self.excluded: list[dict] = []                   # skipped parts of the current print: name, timeline segment
        self.excluded_for = ""
        self.manual_cap = 4.0                             # manual motions play at most this much faster than real
        self.cal_running, self.cal_current, self.cal_pending = False, -1, 0
        self.on_stop: list = []                           # called by emergency stop and restart (camera calibration)
        self.offsets_file = self.data / "d5x_tool_offsets.json"
        self.offsets: dict = {}
        if self.offsets_file.is_file():
            try:
                self.offsets = json.loads(self.offsets_file.read_text(encoding="utf-8"))["tools"]
            except (ValueError, KeyError, OSError):
                self.offsets = {}
        self.cal_file = self.data / "d5x_calibration.json"
        self.mcal: dict = {"simulated": True, "running": False, "step": None, "towers": {}, "top": None, "bed": None, "mesh": None}
        if self.cal_file.is_file():
            try:
                self.mcal.update(json.loads(self.cal_file.read_text(encoding="utf-8")), running=False, step=None)
            except (ValueError, OSError):
                pass
        self.rng = np.random.default_rng()
        self.real = RL.Machine()                         # tolerances and disturbances, all ASSUMED (realism.py); D5X_REALISM=ideal switches them off
        self.real.heater_off("extruder")
        pr.heat_model = self._heat_model
        timeline.TC_HOOK = self._tc_hook
        self.closed = threading.Event()
        self._temp_t = 0.0
        self.faults = FaultEngine(self._fault_act, realism="realistic")       # Fehlersimulation (Training der Fehlerbehandlung), see faults.py
        self.fault_msg: str | None = None
        self._fault_t = time.time()
        self._tc_flag = False
        self._tf = 1.0
        self.watch = None                                 # Obico stand-in, first layer, time lapse (needs the cameras)
        self.sollbild = None                              # camera check against the expected picture (sollbild_live.Monitor)
        self.training = Training(self, self.data)          # Testlauf: viele Fehler nacheinander mit Auswertung
        self.thread = threading.Thread(target=self._tick, daemon=True)
        self.thread.start()

    def close(self):
        self.closed.set()
        self.thread.join(timeout=2)

    # ------------------------------------------------------------------ console
    def log(self, message: str, kind: str = "response"):
        with self.lock:
            self.store.append({"message": message, "time": time.time(), "type": kind})

    def info(self, message: str):
        self.log("// " + message)

    def gcode_store(self, count: int) -> list:
        with self.lock:
            return list(self.store)[-max(0, count):] if count > 0 else []

    # ------------------------------------------------------------------ clock
    def _tick(self):
        while not self.closed.wait(0.05):
            try:
                self.fire()
                self.fault_tick()
                self.training.tick()
                if self.watch:
                    self.watch.tick()
                if self.sollbild:
                    self.sollbild.watch()
                if time.time() - self._temp_t >= 1.0:
                    self._temp_t = time.time()
                    self.sample()
            except Exception as e:                      # the clock must not die
                self.log(f"!! Phantom-Fehler: {type(e).__name__}: {e}")
                time.sleep(1.0)

    # ------------------------------------------------------------------ fault simulation
    def fault_ctx(self) -> dict:
        pr = self.pr
        with pr.lock:
            pl, state, carried = pr.player, pr.print_state, pr.carried
            sample = pl.tl.at(pl.now()) if pl else None
            pos = (pr.pos["X"], pr.pos["Y"], pr.pos["Z"])
        step = sample["step"] if sample else None
        tcp = [float(v) for v in (sample["p"] if sample else pos)]
        return {"printing": state == "printing" or self.ph.current is not None, "paused": self.paused(), "phase": step["phase"] if step else None,
                "tool": carried if sample is None else sample["tool"], "tcp": tcp, "part_top": self.part_top, "part_pos": self._part_pos(pl, sample), "time_scale": pr.time_scale,
                "toolchange": self._tc_flag, "seg": sample["seg"] if sample else None,
                "part": (lambda: self._print_shape(pl.tl, sample["seg"])) if sample else None,
                "travels": (lambda a, b: self._travels(pl.tl, a, b)) if sample else None}

    @staticmethod
    def _print_shape(tl, seg: int) -> dict | None:
        """Centre, radius, outermost corner and sample points of the lines printed up to segment seg."""
        path = tl.path
        rows = path[:int(path[:, 6].searchsorted(seg, "right"))] if len(path) else path
        if not len(rows):
            return None
        xyz = np.asarray(rows[:, 3:6], float)
        own = Hub._object_of(rows[:: max(1, len(rows) // 20000)], xyz[-1, :2])      # the one object that is being printed
        centre = (own.min(0) + own.max(0)) / 2
        far = np.linalg.norm(own - centre, axis=1)
        pts = xyz[:: max(1, len(xyz) // 300)]
        return {"center": centre.tolist(), "radius": float(far.max()), "corner": own[int(far.argmax())].tolist(),
                "top": float(xyz[:, 2].max()), "pts": pts.tolist()}

    @staticmethod
    def _object_of(rows, at) -> np.ndarray:
        """Points (xy) of the lines that hang together with the point `at`, on a grid of 5 mm."""
        a, b = np.asarray(rows[:, 0:2], float), np.asarray(rows[:, 3:5], float)
        xy = np.vstack([a + (b - a) * f for f in np.linspace(0.0, 1.0, 13)] + [np.asarray(at, float)[None]])
        cells = np.floor(xy / 5.0).astype(int)
        free = set(map(tuple, cells.tolist()))
        seen, todo = set(), [tuple(cells[-1].tolist())]
        while todo:
            c = todo.pop()
            if c in free:
                free.remove(c)
                seen.add(c)
                todo += [(c[0] + i, c[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        return xy[[tuple(c) in seen for c in cells.tolist()]]

    @staticmethod
    def _travels(tl, a: int, b: int) -> list:
        """Travel moves over the bed between the segments a and b, as (start, end): where a hair can be pulled."""
        idx = a + np.nonzero(tl.kind[a:b] == timeline.TRAVEL)[0]
        if not len(idx):
            return []
        out = []
        for run in np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1)[-60:]:
            p, q = np.asarray(tl.P[run[0]], float), np.asarray(tl.P[run[-1] + 1], float)
            if 3.0 < np.linalg.norm(q[:2] - p[:2]) < 250.0 and max(np.hypot(*p[:2]), np.hypot(*q[:2])) < 185.0:
                out.append((p.tolist(), q.tolist()))
        return out

    @staticmethod
    def _part_pos(pl, sample) -> list | None:
        """End of the last printed move up to now: where the part is, also while the head is at the docks."""
        path = pl.tl.path if pl and sample else None
        if path is None or not len(path):
            return None
        i = int(path[:, 6].searchsorted(sample["seg"], "right")) - 1
        return [float(v) for v in path[i, 3:6]] if i >= 0 else None

    def fault_tick(self):
        now = time.time()
        dt, self._fault_t = now - self._fault_t, now
        if not self.faults.items and self.faults.realism != "realistic":
            self._tc_flag = False
            return
        self.faults.advance(min(dt, 1.0), self.fault_ctx())
        self._tc_flag = False
        f = self.faults.time_factor()                    # "too fast" / "too slow": the playback really runs faster or slower
        if abs(f - self._tf) > 0.01:
            self._tf = f
            self.pr.fault_factor = f
            if self.pr.player is not None:
                self.pr.player.set_scale(self.pr.time_scale * f)

    def _fault_act(self, kind: str, inst: dict, text: str):
        if kind == "log":
            return self.log(text, "response")
        if kind == "message":
            self.message = text
            self.fault_msg = text
        elif kind == "pause":
            self.fault_msg = text
            self.message = text
            self.pause()
        elif kind == "resume":
            self.message = None
            self.resume()
        elif kind == "cancel":
            self.fault_msg = text
            self.cancel()
        elif kind == "estop":
            self.fault_msg = text
            self.emergency_stop()

    def training_rate(self, rate):
        """A fast live test run (e.g. 50x, 24 h in half an hour): printer and fault clock follow; None restores the old speed."""
        if rate and rate > 1:
            self._rate_saved = (self.pr.time_scale, self.faults.speed)
            self.pr.set_time_scale(rate)
            self.ph.scale = self.pr.time_scale
            self.faults.configure(speed=0.0)               # fault clock = printer clock
        elif getattr(self, "_rate_saved", None):
            ts, fs = self._rate_saved
            self._rate_saved = None
            self.pr.set_time_scale(ts)
            self.ph.scale = self.pr.time_scale
            self.faults.configure(speed=fs)

    def fault_inject(self, fid: str, trigger: str | None = None, params: dict | None = None, force: bool = False,
                     delay: float | None = None) -> dict:
        try:
            return self.faults.inject(fid, self.fault_ctx(), trigger, params, force, delay=delay)
        except FaultError as e:
            raise GcodeError(str(e))

    def fire(self):
        """Report what the manual timeline has reached."""
        with self.lock:
            s = self.session
            if s is None or not s.events:
                return
            if self.pr.player is not s.player:          # somebody else took the head
                return
            t = s.player.now()
            while s.events and _t_of(s.tl, s.events[0][0]) <= t + 1e-9:
                s.events.pop(0)[1]()

    def sample(self):
        pr = self.pr
        with pr.lock:
            pr._heat()
            heat = {k: dict(v) for k, v in pr.heaters.items()}
        with self.lock:
            for k, h in heat.items():
                s = self.temps.setdefault(k, {n: deque(maxlen=TEMP_SAMPLES) for n in ("temperatures", "targets", "powers")})
                s["temperatures"].append(self.faults.heater_overlay(k, round(h["temperature"], 2), h["target"]))
                s["targets"].append(h["target"])
                s["powers"].append(power(h))

    def temperature_store(self) -> dict:
        if not self.temps:
            self.sample()
        with self.lock:
            return {k: {n: list(q) for n, q in s.items()} for k, s in self.temps.items()}

    # ------------------------------------------------------------------ motion session
    def _printing(self) -> bool:
        return self.pr.print_state == "printing" or self.ph.current is not None

    def take_head(self):
        """The head is where the last playback left it; nobody drives it afterwards."""
        pr = self.pr
        with pr.lock:
            if pr.player is None:
                return
            s = pr.player.tl.at(pr.player.now())
            pr.pos.update(X=float(s["p"][0]), Y=float(s["p"][1]), Z=float(s["p"][2]))
            pr.carried = s["tool"]
            pr.player = None
            pr.player_key = None

    def _session(self) -> Session:
        """The running manual timeline, or a new one that starts where the head is now."""
        pr = self.pr
        s = self.session
        if s is not None and s.alive(pr):
            return s
        if s is not None and pr.player is s.player:
            while s.events:                             # finished: whatever was not reported yet
                s.events.pop(0)[1]()
        self.take_head()
        b = timeline.Builder(pr.kin)
        with pr.lock:
            b.start = b.pos = (pr.pos["X"], pr.pos["Y"], pr.pos["Z"])
            b.tool = pr.carried
            b.set_pen(pr.pen_slot)
        b.part_top = self.part_top
        self.n_sessions += 1
        self.session = Session(b, self.n_sessions)
        return self.session

    def _play(self, s: Session, n_before: int):
        """Segments were added: compute the timeline again and keep the clock where it was."""
        pr, ph = self.pr, self.ph
        if len(s.b.P) == n_before:
            return
        old_t = s.player.now() if s.player is not None and pr.player is s.player else 0.0
        s.tl = s.b.finish()
        player = timeline.Player(s.tl, min(pr.time_scale, self.manual_cap))
        player.seek(old_t)
        s.player = player
        s.rev += 1
        old, s.key = s.key, f"hand@{id(self):x}.{s.no}.{s.rev}"
        ph.timelines.pop(old, None)
        for k in [k for k in ph.timelines if k.startswith("hand@") and k != s.key]:
            ph.timelines.pop(k)
        ph.timelines[s.key] = (s.tl, s.tl.pack({"colors": list(timeline.DEFAULT_COLORS), "types": ["PLA"] * timeline.N_TOOLS, "key": s.key,
                                                "notes": ["Handbetrieb aus der Druckerzentrale (Simulation)."]}))
        with pr.lock:
            pr.player, pr.player_key, pr.paused_at = player, s.key, None
            end = s.b.pos
            pr.pos.update(X=end[0], Y=end[1], Z=end[2])
            if s.b.tool >= 0:
                pr.tool = s.b.tool

    def motion(self, build) -> None:
        """build(builder, session) adds segments to the manual timeline."""
        with self.lock:
            s = self._session()
            n = len(s.b.P)
            build(s.b, s)
            self._play(s, n)
            if len(s.b.P) == n:                         # nothing moved: report at once
                while s.events and s.player is None:
                    s.events.pop(0)[1]()

    def manual_motion(self) -> bool:
        s = self.session
        return s is not None and s.alive(self.pr)

    def finish_motion(self):
        """Jump to the end of the manual motion and let go of it: Klipper would complete it before a print."""
        with self.lock:
            s = self.session
            if s is not None and s.player is not None and self.pr.player is s.player:
                s.player.seek(s.tl.duration)
                while s.events:
                    s.events.pop(0)[1]()
                self.take_head()
            self.session = None

    def abort_motion(self, why: str):
        """Stop the manual motion where it is (print start, emergency stop, restart)."""
        with self.lock:
            s = self.session
            if s is not None and s.player is not None and self.pr.player is s.player:
                self.take_head()
            self.session = None
            if self.cal_running:
                self.info(f"DTC (5X) Kalibrierung (Simulation) abgebrochen: {why}")
            self.cal_running, self.cal_current, self.cal_pending = False, -1, 0
            self.mcal.update(running=False, step=None)

    # ------------------------------------------------------------------ G-code
    def run(self, script: str) -> str:
        """One script as Moonraker gets it: logged, executed line by line, the first error stops it."""
        self.log(script, "command")
        for raw in script.splitlines():
            line = raw.split(";")[0].strip()
            if not line:
                continue
            try:
                self.command(line)
            except GcodeError as e:
                self.log(f"!! {e}")
                raise
        return "ok"

    def _need_ready(self):
        if self.pr.klippy_state != "ready":
            raise GcodeError("Printer is shutdown")

    def _need_idle(self, cmd: str):
        if self._printing():
            raise GcodeError(f"{cmd}: während des Drucks gesperrt (Simulation)")

    def _need_homed(self):
        if self.pr.homed_axes != "xyz":
            raise GcodeError("Must home axis first")

    def command(self, line: str):
        cmd, par = parse_line(line)
        pr = self.pr
        if cmd in ("FIRMWARE_RESTART", "RESTART"):
            return self.restart()
        if cmd == "M112":
            return self.emergency_stop()
        if cmd in ("HELP",):
            return self.info("\n// ".join(f"{k}: {v}" for k, v in HELP.items()))
        if cmd == "STATUS":
            return self.info("Klipper state: " + ("Ready" if pr.klippy_state == "ready" else "Shutdown") + " (Simulation)")
        if cmd == "M115":
            return self.log("ok FIRMWARE_NAME:Klipper FIRMWARE_VERSION:d5x-phantom (Simulation)")
        self._need_ready()
        if re.fullmatch(r"T\d+", cmd):
            if int(cmd[1:]) not in timeline.NOZZLES:      # T8/T9: old numbering; the pen has no T number
                return self.info(f'Unknown command:"{cmd}"')
            return self.tool_change(int(cmd[1:]))
        if cmd == "M117":                                 # free text, not G-code words
            self.message = line[4:].strip() or None
            return None
        h = getattr(self, "c_" + cmd.lower().replace(".", "_"), None)
        if h is None and cmd.startswith("D5X_"):
            h = getattr(self, "c_dx_" + cmd[4:].lower(), None)
        if h is None:
            return self.info(f'Unknown command:"{cmd}"')
        return h(par)

    # parts on the plate (Klipper [exclude_object]): the twin stops drawing a skipped part from that moment on
    def parts(self) -> list[dict]:
        name = self.pr.filename or ""
        f = self.ph.gdir / name if name else None
        try:
            mtime = f.stat().st_mtime if f and f.is_file() else 0.0
        except OSError:
            mtime = 0.0
        if self.parts_of[:2] != (name, mtime):
            objs = []
            if mtime:
                try:
                    objs = object_definitions(f.read_text(encoding="utf-8", errors="ignore"))
                except OSError:
                    objs = []
            self.parts_of = (name, mtime, objs)
        if self.excluded_for != name:
            self.excluded, self.excluded_for = [], name
        return self.parts_of[2]

    def current_part(self, x: float, y: float) -> str | None:
        if not self._printing():
            return None
        for o in self.parts():
            if o.get("polygon") and _inside(x, y, o["polygon"]):
                return o["name"]
        return None

    def c_exclude_object(self, par):
        parts = self.parts()
        if "NAME" not in par and "CURRENT" not in par and "RESET" not in par:
            done = [e["name"] for e in self.excluded]
            return self.info("Known objects: " + (", ".join(o["name"] for o in parts) or "none") + ("\n// Excluded objects: " + ", ".join(done) if done else ""))
        if "RESET" in par:
            name = par.get("NAME", "").upper()
            self.excluded = [e for e in self.excluded if name and e["name"] != name]
            return None
        if not self._printing():
            raise GcodeError("EXCLUDE_OBJECT: no print running (Simulation)")
        name = par.get("NAME", "").upper()
        if "CURRENT" in par:
            p = self.pr.player.tl.at(self.pr.player.now())["p"] if self.pr.player else None
            name = self.current_part(float(p[0]), float(p[1])) if p is not None else None
            if not name:
                raise GcodeError("There is no current object to cancel")
        if name not in {o["name"] for o in parts}:
            raise GcodeError(f"Unknown object: {name}")
        if name not in {e["name"] for e in self.excluded}:
            pl = self.pr.player
            seg = int(pl.tl.at(pl.now())["seg"]) if pl else -1
            self.excluded.append({"name": name, "seg": seg})
            if getattr(self, "ph", None) is not None:        # 18.12.: the head no longer drives the skipped part
                self.ph.skip_parts([name])
        self.info(f"Excluding object {name}")

    def c_exclude_object_define(self, par):         # only the file defines parts; from the console it is ignored
        return None

    c_exclude_object_start = c_exclude_object_end = c_exclude_object_define

    # temperatures
    def _heater(self, i: int) -> str:
        if i not in timeline.NOZZLES:
            raise GcodeError("Extruder not configured")
        return MockPrinter._tool_heater(i)

    def _set_target(self, name: str, value: float):
        pr = self.pr
        top = pr.heat_max.get(name, 300.0)
        if value and not 0.0 <= value <= top:
            raise GcodeError(f"Requested temperature ({value:.1f}) out of range (0.0:{top:.1f})")
        with pr.lock:
            pr._heat()
            pr.heaters[name]["target"] = max(0.0, value)

    def c_m104(self, par):
        t = _num(par, "T")
        i = int(t) if t is not None else max(self.pr.carried, 0)
        self._set_target(self._heater(i), _num(par, "S", 0.0))

    c_m109 = c_m104

    def c_m140(self, par):
        v = _num(par, "S", 0.0)
        self._set_target("heater_bed", v)
        self._set_target("heater_generic bed_outer", v)

    c_m190 = c_m140

    def c_m141(self, par):
        self._set_target("heater_generic chamber", _num(par, "S", 0.0))

    c_m191 = c_m141

    def c_set_heater_temperature(self, par):
        name = par.get("HEATER", "")
        low = name.lower()
        full = low if low in self.pr.heaters else "heater_generic " + low
        if full not in self.pr.heaters:
            raise GcodeError(f"The value '{name}' is not valid for HEATER")
        self._set_target(full, _num(par, "TARGET", 0.0))

    def c_turn_off_heaters(self, par):
        with self.pr.lock:
            self.pr._heat()
            for h in self.pr.heaters.values():
                h["target"] = 0.0

    def c_m105(self, par):
        with self.pr.lock:
            self.pr._heat()
            h = self.pr.heaters
            parts = [f"B:{h['heater_bed']['temperature']:.1f} /{h['heater_bed']['target']:.1f}"]
            parts += [f"T{i}:{h[MockPrinter._tool_heater(i)]['temperature']:.1f} /{h[MockPrinter._tool_heater(i)]['target']:.1f}" for i in range(MockPrinter.N_TOOLS)]
        self.log("ok " + " ".join(parts))

    # fan, light, display
    def c_m106(self, par):
        if int(_num(par, "P", 0)) == 0:
            self.fan = min(max(_num(par, "S", 255.0), 0.0), 255.0) / 255.0

    def c_m107(self, par):
        self.fan = 0.0

    def c_set_pin(self, par):
        pin = par.get("PIN", "").lower()
        if pin not in self.lights:
            raise GcodeError(f"The value '{par.get('PIN', '')}' is not valid for PIN")
        v = _num(par, "VALUE")
        if v is None or not 0.0 <= v <= 1.0:
            raise GcodeError("VALUE must be between 0.0 and 1.0")
        self.lights[pin] = v

    def clear_faults(self):
        """The user went on or started anew: faults that have begun are gone, announced ones stay."""
        begun = [i["iid"] for i in list(self.faults.items) if i["state"] not in ("pending", "armed")]
        for iid in begun:
            self.faults.clear(iid)
        if begun:
            self.message = None

    def fault_info(self, r: dict):
        wait = f", kommt in {r['countdown']:.0f} s" if r["state"] == "pending" else f" (Zustand {r['state']})"
        self.info(f"Fehlersimulation: {r['name']} eingespielt{wait}")

    def c_dx_fault(self, par):
        """D5X_FAULT ID=<fall> [TRIGGER=now|toolchange] [FORCE=1] [DELAY=<s>, Vorgabe 15]: spielt einen Fehler der Fehlersimulation ein (Simulation)."""
        fid = par.get("ID", "").lower()
        if not fid:
            return self.info("D5X_FAULT ID=<fall>: Fälle siehe Seite /fehler oder GET /phantom/faults")
        r = self.fault_inject(fid, par.get("TRIGGER", "").lower() or None, None, bool(int(_num(par, "FORCE", 0))), _num(par, "DELAY"))
        self.fault_info(r)

    def c_dx_fault_clear(self, par):
        n = self.faults.clear(int(_num(par, "ID", 0)) or None)
        self.info(f"Fehlersimulation: {n} Fall/Fälle zurückgesetzt")

    def c_dx_light(self, par):
        ch = par.get("CHANNEL", "").lower()
        if ch not in self.lights:
            raise GcodeError(f"D5X_LIGHT: unknown channel '{ch}'")
        self.lights[ch] = min(max(_num(par, "VALUE", 0.0), 0.0), 1.0)

    def c_dx_light_scene(self, par):
        n = par.get("NAME", "normal").lower()
        if n not in SCENES:
            raise GcodeError(f"D5X_LIGHT_SCENE: unknown scene '{n}'")
        self.scene = n
        self.lights.update(zip(LIGHTS, SCENES[n]))

    # LICHT / LICHT_UMSCHALTEN of klipper/d5x_bedienung.cfg (phone app "DTC Control", touch screen): the twin has
    # other channels (light_*) than the cloud printer.cfg (licht_dock/ring/decke), so here: scene normal or off.
    # KANAL= wie das Makro LICHT in config/d5x/d5x_lights.cfg (Klipper): alle|station|k1|k2|kammer|kamera.
    LICHT_KANAL = {"station": ("light_station",), "k1": ("light_cam_k1",), "k2": ("light_cam_k2",),
                   "kamera": ("light_cam_k1", "light_cam_k2"), "kammer": ("light_chamber",), "alle": LIGHTS}

    def c_licht(self, par):
        w = _num(par, "WERT", _num(par, "VALUE"))
        k = par.get("KANAL", "").lower()
        if not k or (k == "alle" and w is None):
            self.c_dx_light_scene({"NAME": "normal" if w is None or w > 0 else "off"})
            return
        if k not in self.LICHT_KANAL:
            raise GcodeError(f"LICHT: unbekannter Kanal '{k}' (alle, station, k1, k2, kamera, kammer)")
        w = 0.6 if w is None else max(0.0, min(1.0, w))
        for pin in self.LICHT_KANAL[k]:
            self.lights[pin] = w

    def c_licht_umschalten(self, par):
        self.c_licht({"WERT": 0.0 if any(v > 0 for v in self.lights.values()) else 0.6})

    def c_d5x_notaus(self, par):
        return self.emergency_stop()

    def c_respond(self, par):
        msg = par.get("MSG", "")
        if par.get("TYPE", "").lower() == "error":
            self.log("!! " + msg)
        else:
            self.info(msg)

    # state words
    def c_g90(self, par):
        self.pr.relative = False

    def c_g91(self, par):
        self.pr.relative = True

    def c_m82(self, par):
        self.erel = False

    def c_m83(self, par):
        self.erel = True

    def c_g92(self, par):
        if "E" in par:
            self.pr.pos["E"] = _num(par, "E", 0.0)
        elif any(k in par for k in "XYZ"):
            raise GcodeError("G92 X/Y/Z wird in der Simulation nicht unterstützt (nur E)")

    def c_m400(self, par):
        pass

    def c_clear_pause(self, par):
        pass

    def c_m204(self, par):
        v = _num(par, "S", _num(par, "P"))
        if v:
            self.pr.limits["max_accel"] = v

    def c_set_velocity_limit(self, par):
        for key, name in (("VELOCITY", "max_velocity"), ("ACCEL", "max_accel"), ("SQUARE_CORNER_VELOCITY", "square_corner_velocity")):
            v = _num(par, key)
            if v is not None and v > 0:
                self.pr.limits[name] = v

    def c_m220(self, par):
        v = _num(par, "S", 100.0)
        if v <= 0:
            raise GcodeError("M220 S must be above 0")
        self.speed_factor = v / 100.0

    def c_m221(self, par):
        v = _num(par, "S", 100.0)
        if v <= 0:
            raise GcodeError("M221 S must be above 0")
        self.extrude_factor = v / 100.0

    def c_set_gcode_offset(self, par):
        for k, axis in enumerate("XYZ"):
            if axis in par:
                self.homing_origin[k] = _num(par, axis, 0.0)
            elif axis + "_ADJUST" in par:
                self.homing_origin[k] += _num(par, axis + "_ADJUST", 0.0)

    def c_save_gcode_state(self, par):
        self.saved[par.get("NAME", "default")] = (self.pr.relative, self.erel, self.feed)

    def c_restore_gcode_state(self, par):
        n = par.get("NAME", "default")
        if n not in self.saved:
            raise GcodeError(f"Unknown g-code state: {n}")
        self.pr.relative, self.erel, self.feed = self.saved[n]

    def c_m114(self, par):
        p = self.position()
        self.log(f"X:{p[0]:.3f} Y:{p[1]:.3f} Z:{p[2]:.3f} E:{self.pr.pos['E']:.3f}")

    def c_query_endstops(self, par):
        self.info("tower_a:open tower_b:open tower_c:open (Simulation)")

    def c_m84(self, par):
        self._need_idle("M84")
        self.abort_motion("Motoren aus")
        self.take_head()
        self.pr.homed_axes = ""

    c_m18 = c_m84

    # motion
    def _check_target(self, p):
        """Where the head may be driven by hand: inside the print volume, or anywhere above the bed that the carriages
        reach (dock row and cleaning station). Collisions are not checked."""
        r = self.reach.reachable(tuple(p))
        codes = {x["code"] for x in r.to_json()["reasons"]}
        if p[2] < -0.001 or codes - {"build_volume"} or math.hypot(p[0], p[1]) > 340.0:
            raise GcodeError(f"Move out of range: {p[0]:.3f} {p[1]:.3f} {p[2]:.3f} [{self.pr.pos['E']:.3f}]")

    def c_g1(self, par):
        pr = self.pr
        self._need_idle("G1")
        f = _num(par, "F")
        if f is not None:
            if f <= 0:
                raise GcodeError("Invalid speed")
            self.feed = f / 60.0
        e = _num(par, "E")
        new_e = None
        if e is not None:
            new_e = pr.pos["E"] + e if (pr.relative or self.erel) else e
            if abs(new_e - pr.pos["E"]) > 1e-9:
                with pr.lock:
                    pr._heat()
                    hot = pr.heaters[MockPrinter._tool_heater(max(pr.carried, 0))]["temperature"]
                if hot < MIN_EXTRUDE_TEMP:
                    raise GcodeError("Extrude below minimum temp")
        if any(k in par for k in "XYZ"):
            self._need_homed()
            with self.lock:
                if not self.manual_motion():
                    self.take_head()                     # the position after a print lives in the player
                target = [pr.pos[k] for k in "XYZ"]
                for i, k in enumerate("XYZ"):
                    v = _num(par, k)
                    if v is not None:
                        target[i] = target[i] + v if pr.relative else v
                self._check_target(target)

                def build(b, s):
                    b.step("Handbetrieb: Fahren", "change")
                    b.move(target, self.feed * self.speed_factor, timeline.TRAVEL)

                self.motion(build)
        if new_e is not None:
            pr.pos["E"] = new_e

    c_g0 = c_g1

    def c_g4(self, par):
        if self._printing():
            return
        sec = _num(par, "P", 0.0) / 1000.0 + _num(par, "S", 0.0)
        if self.manual_motion() and sec > 0:
            self.motion(lambda b, s: b.dwell(min(sec, 600.0)))

    def c_g28(self, par):
        self._need_idle("G28")
        self.motion(lambda b, s: b.homing("start"))
        self.pr.homed_axes = "xyz"

    def _heat_model(self, name, true_t, target, amb, tau, dt):
        return self.real.heat_step(name, true_t, target, amb, tau, dt, fan=self.fan)

    def _tc_hook(self, t: int):
        r = self.real.toolchange(t)
        self._tc_last = r
        return r

    def c_dx_realism(self, par):
        """DX_REALISM [MODE=ideal|realistic]: Toleranzen und Störungen (Annahmen) an/aus oder anzeigen."""
        m = par.get("MODE", "").lower()
        if m in ("ideal", "realistic"):
            self.real.set_mode(m)
        r = self.real
        self.info(f"DTC (5X) Toleranzen (Annahmen, nicht gemessen): {r.mode}, Werkzeugwechsel {r.tc_count}, davon Klemmfehler {r.tc_fail}")

    def tool_change(self, t: int, slot: int | None = None):
        pr = self.pr
        if t not in timeline.NOZZLES and t != timeline.PEN:
            return self.info(f'Unknown command:"T{t}"')
        self._need_idle(f"T{t}")
        self._need_homed()
        self._tc_flag = True

        slot = pr.pen_slot if slot is None else slot

        def build(b, s):
            if t == timeline.PEN and b.tool == t and b.pen_slot != slot:
                b.dock_tool("change")                     # other pen place: put the carried pen back first
            if t == timeline.PEN:
                b.set_pen(slot)
            if b.change(t):
                if t == timeline.PEN:
                    return
                b.wipe(0.0, "wipe")                       # _TOOLCHANGE calls _PRIME_STATION (no filament in the simulation)
                b.leave_station()                         # Frage 8: erst senkrecht aus der Station, dann seitlich
                b.move((b.pos[0], b.pos[1], max(b.pos[2], 80.0)), 150.0)
            else:
                self.info(f"T{t} ist schon auf dem Kopf")

        self.motion(build)
        pr.tool = t
        if t == timeline.PEN:
            pr.pen_slot = slot

    def c__toolchange(self, par):
        t = int(_num(par, "T", -1))
        if int(_num(par, "PUT_ONLY", 0)):
            self._need_idle("_TOOLCHANGE")
            self._need_homed()
            return self.motion(lambda b, s: b.dock_tool("change"))
        self.tool_change(t)

    def c_dx_pen_holen(self, par):
        """DX_PEN_HOLEN [S=0..7] / DX_STIFT [S=0..7]: Stift aus der Stiftreihe holen."""
        s = int(_num(par, "S", 0))
        if "S" in par and s not in range(8):
            return self.info(f"Stiftplatz S={par['S']} gibt es nicht (S=0 bis S=7)")
        self.tool_change(timeline.PEN, s if "S" in par else None)

    def c_dx_stift(self, par):
        self.c_dx_pen_holen(par)

    def c_d5x_set_tool(self, par):
        raise GcodeError("D5X_SET_TOOL: in der Simulation nicht von Hand (T0..T7 benutzen)")

    def c_dx_selftest(self, par):
        self._need_idle("D5X_SELFTEST")
        self._need_homed()

        def build(b, s):
            b.self_test()
            s.events.append((len(b.P), lambda: self.info("DTC (5X) Selbsttest (Simulation): Bewegungen abgefahren, nichts gemessen")))

        self.motion(build)

    def c_dx_prime_station(self, par):
        self._need_idle("D5X_PRIME_STATION")
        self._need_homed()
        t = int(_num(par, "TOOL", -1))
        mm3 = max(0.0, min(_num(par, "MM3", 10.0), 500.0))

        def build(b, s):
            if t >= 0:
                self._heater(t)
                b.change(t)
            if b.tool < 0:
                raise GcodeError("D5X_PRIME_STATION: kein Werkzeug auf dem Kopf")
            b.wipe(mm3, "wipe")
            b.leave_station((0.0, -120.0, 80.0))

        self.motion(build)

    c_dx_wipe_purge = c_dx_prime_station
    c__prime_station = c_dx_prime_station

    def c_dx_duese_reinigen(self, par):
        self._need_idle("DX_DUESE_REINIGEN")
        self._need_homed()

        def build(b, s):
            if b.tool not in timeline.NOZZLES:
                raise GcodeError("Düsenreinigung braucht eine eingesetzte Düse")
            b.wipe(0, "wipe")
            b.leave_station((0.0, 150.0, 150.0))

        self.motion(build)

    def c_dx_park_bed(self, par):
        self.info("D5X_PARK_BED: das Bett steht fest (CAD v15), nichts zu tun")

    def c_dx_tilt(self, par):
        self.info("D5X_TILT: das Bett steht fest (CAD v15), nichts zu tun")

    def c_print_start(self, par):
        self._need_idle("PRINT_START")
        self.pr.apply("PRINT_START " + " ".join(f"{k}={v}" for k, v in par.items()))
        self.info("PRINT_START von Hand (Simulation): nur die Heizziele gesetzt")

    c_start_print = c_print_start

    def c_print_end(self, par):
        self._need_idle("PRINT_END")
        self.c_turn_off_heaters(par)
        self.fan = 0.0
        if self.pr.homed_axes == "xyz":
            self.motion(lambda b, s: b.end_sequence() if b.tool >= 0 else None)

    c_end_print = c_print_end

    def c_pause(self, par):
        self.pause()

    def c_resume(self, par):
        self.clear_faults()
        self.resume()

    def c_cancel_print(self, par):
        self.cancel()

    # ------------------------------------------------------------------ tool offset calibration (simulated)
    def c_dx_cal_tools(self, par):
        words = [w.strip() for w in par.get("TOOLS", "").split(",") if w.strip()]
        if not words:
            return self.info("DX_CAL_TOOLS: keine Werkzeuge angegeben (TOOLS=0,1,..)")
        try:
            tools = [int(float(w)) for w in words]
        except ValueError:
            raise GcodeError(f"Unable to parse 'TOOLS={par['TOOLS']}'")
        self.calibrate(tools)

    def c_dx_cal_one(self, par):
        t = _num(par, "T")
        t = self.pr.carried if t is None else int(t)
        if t < 0:
            raise GcodeError("DX_CAL_ONE: kein Werkzeug auf dem Kopf")
        self.calibrate([t])

    def calibrate(self, tools: list[int]):
        for t in tools:
            self._heater(t)
        self._need_idle("DX_CAL_TOOLS")
        self._need_homed()
        tools = list(dict.fromkeys(tools))
        with self.lock:
            def build(b, s):
                for k, t in enumerate(tools, 1):
                    start = len(b.P)
                    b.offsets([t], k, len(tools))
                    seg = b.cal_marks[-1][0]
                    s.events.append((start, lambda t=t: self._cal_begin(t)))
                    s.events.append((seg, lambda t=t: self._cal_result(t)))
                    s.events.append((len(b.P), self._cal_done))
                b.cal_tools = tools

            self.cal_running = True
            self.cal_pending += len(tools)
            if self.cal_current < 0:
                self.cal_current = tools[0]
            self.info(f"DTC (5X) Kalibrierung Werkzeugversatz (Simulation): {', '.join(f'T{t}' for t in tools)}")
            self.motion(build)

    def _cal_begin(self, t: int):
        self.cal_current = t
        self.info(f"DTC (5X) Kalibrierung T{t} (Simulation): Werkzeug holen, Bettmitte antasten, vor Kamera K3 fahren")

    def _cal_result(self, t: int):
        """Invented offsets: a fixed 'true' offset per tool slot plus some measuring noise. Nothing is measured."""
        true = np.random.default_rng(7000 + t).uniform((-0.18, -0.18, -0.10), (0.18, 0.18, 0.10))
        v, bad = self.real.tool_offset(true)
        self.offsets[str(t)] = {"x": round(float(v[0]), 3), "y": round(float(v[1]), 3), "z": round(float(v[2]), 3),
                                "time": round(time.time(), 1), "simulated": True,
                                "sim_error_mm": round(float(np.linalg.norm(v - true)), 3), "outlier": bad}      # the twin knows the truth; the real printer does not
        self.offsets_file.write_text(json.dumps({"simulated": True, "note": "erfundene Werte des Phantom-Druckers", "tools": self.offsets},
                                                indent=1, ensure_ascii=False), encoding="utf-8")
        self.info(f"action:d5x_tool_offset T={t}")
        o = self.offsets[str(t)]
        self.info(f"DTC (5X) Kalibrierung T{t} (Simulation): Versatz X{o['x']:+.3f} Y{o['y']:+.3f} Z{o['z']:+.3f} mm, simulierter Wert, nicht gemessen")

    def _cal_done(self):
        self.cal_pending = max(0, self.cal_pending - 1)
        if not self.cal_pending:
            self.cal_running, self.cal_current = False, -1
            self.info("DTC (5X) Kalibrierung Werkzeugversatz (Simulation) fertig")

    # ------------------------------------------------------------------ machine calibration: towers on top, nozzle on the bed, mesh
    MCAL_STEPS = ("top", "t1", "t2", "t3", "rim", "bed", "mesh")

    def c_dx_cal_tower(self, par):
        k = int(_num(par, "TOWER", 0))
        if k not in (1, 2, 3):
            raise GcodeError("DX_CAL_TOWER: TOWER=1, 2 oder 3 angeben")
        self.machine_calibration([f"t{k}"])

    def c_dx_cal_top(self, par):
        """All three towers together, then towers 1, 2, 3 one by one."""
        self.machine_calibration(["top", "t1", "t2", "t3"])

    def c_dx_cal_rim(self, par):
        self.machine_calibration(["rim"])

    def c_dx_cal_bed(self, par):
        self.machine_calibration(["bed"])

    def c_dx_cal_mesh(self, par):
        self.machine_calibration(["bed", "mesh"] if not self.mcal.get("bed") else ["mesh"])

    def c_dx_calibrate(self, par):
        steps = list(self.MCAL_STEPS) if _num(par, "FULL", 0) else ["rim", "mesh"]
        self.machine_calibration(steps)

    def c_dx_cal_status(self, par):
        m = self.mcal
        self.info("DTC (5X) Maschinenkalibrierung (Simulation): oben " + ("ok" if m.get("top") else "offen") + ", Düse/Bett " +
                  ("ok" if m.get("bed") else "offen") + ", Netz " + ("ok" if m.get("mesh") else "offen"))

    def machine_calibration(self, steps: list[str]):
        self._need_idle("DX_CALIBRATE")
        self._need_homed()
        if self.mcal["running"]:
            raise GcodeError("DX_CALIBRATE: es läuft schon eine Kalibrierung")
        with self.lock:
            def build(b, s):
                prepared = False
                for st in steps:
                    start = len(b.P)
                    if st in ("t1", "t2", "t3"):
                        b.cal_tower(int(st[1]))
                    elif st == "top":
                        b.cal_top_all()
                    elif st == "rim":
                        b.rim()
                    elif st in ("bed", "mesh"):
                        if not prepared:
                            if b.tool not in timeline.NOZZLES:
                                b.change(0)
                            if b.tool not in timeline.NOZZLES:
                                raise GcodeError("Bettmessung braucht eine eingerastete Düse")
                            b.wipe(0, "wipe")
                            b.leave_station((0.0, -120.0, 65.0))
                            prepared = True
                        if st == "bed":
                            b.center_touch("Düse auf dem Bett kalibrieren: aufsetzen", 3)
                        else:
                            b.bed_probe(None)
                    s.events.append((start, lambda st=st: self._mcal_begin(st)))
                    s.events.append((len(b.P), lambda st=st: self._mcal_result(st)))
                b.lift_clear()
                b.leave_station((0.0, 150.0, 150.0))
                s.events.append((len(b.P), self._mcal_done))

            self.mcal.update(running=True, via_top="top" in steps)
            self.info("DTC (5X) Maschinenkalibrierung (Simulation): " + ", ".join(steps))
            self.motion(build)

    MCAL_TEXT = {"t1": "Turm 1 allein oben antasten", "t2": "Turm 2 allein oben antasten", "t3": "Turm 3 allein oben antasten",
                 "top": "alle drei Türme zusammen oben antasten", "rim": "einmal rund um die Platte fahren", "bed": "Düse auf dem Bett kalibrieren", "mesh": "Bettnetz messen"}

    def _mcal_begin(self, st: str):
        self.mcal["step"] = st
        self.info(f"DTC (5X) Kalibrierung (Simulation): {self.MCAL_TEXT[st]}")

    def _mcal_result(self, st: str):
        """Invented numbers: nothing is measured. Real values come from the Klipper macros of the real printer."""
        r, now = self.rng, round(time.time(), 1)
        m = self.mcal
        if st in ("t1", "t2", "t3"):
            m["towers"][st[1]] = {"offset_mm": round(self.real.tower_touch(), 3), "time": now}
            m["top"] = None                      # a new single touch makes the common reference old
            if st == "t3" and len(m["towers"]) == 3 and self.mcal.get("via_top"):
                offs = [v["offset_mm"] for v in m["towers"].values()]
                spread = round(max(offs) - min(offs), 3)
                m["top"] = {"spread_mm": spread, "ok": spread <= RL.TOL["tower_spread_ok_mm"] or not self.real.on, "time": now}
                if not m["top"]["ok"]:
                    self.info(f"DTC (5X) Kalibrierung (Simulation): WARNUNG Türme {spread} mm auseinander (Grenze {RL.TOL['tower_spread_ok_mm']} mm, Annahme), bitte wiederholen")
        elif st == "top":
            m["top"] = None                      # judged after the three single touches
        elif st == "bed":
            touches = [self.real.probe() for _ in range(3)]
            m["bed"] = {"z0_mm": round(float(0.20 + np.mean(touches)), 3), "spread_mm": round(float(max(touches) - min(touches)), 3), "time": now}
        elif st == "mesh":
            m["mesh"] = {**self.real.bed_mesh(37, self.pr.heaters["heater_bed"]["temperature"] - 24.0), "time": now}
        self._mcal_save()
        self.info(f"DTC (5X) Kalibrierung (Simulation): {self.MCAL_TEXT[st]} fertig, simulierter Wert, nicht gemessen")

    def _mcal_done(self):
        self.mcal.update(running=False, step=None)
        self._mcal_save()
        self.info("DTC (5X) Maschinenkalibrierung (Simulation) fertig")

    def _mcal_save(self):
        try:
            self.cal_file.write_text(json.dumps({k: v for k, v in self.mcal.items() if k not in ("running", "step", "via_top")}, indent=1, ensure_ascii=False),
                                     encoding="utf-8")
        except OSError:
            pass

    def tool_offsets(self) -> dict:
        return {"tools": {k: dict(v) for k, v in list(self.offsets.items())}, "running": self.cal_running, "current": self.cal_current,
                "simulated": True}

    # ------------------------------------------------------------------ print control, stop, restart
    def pause(self):
        if self.pr.print_state != "printing":
            return self.info("Pause: es läuft kein Druck")
        if not self.paused():
            self.pr.pause()
            self.info("Druck pausiert (Simulation)")

    def resume(self):
        if self.pr.print_state != "printing" or not self.paused():
            return self.info("Print is not paused, resume aborted")
        self.pr.resume()
        self.info("Druck fortgesetzt (Simulation)")

    def paused(self) -> bool:
        pr = self.pr
        if pr.print_state != "printing":
            return False
        return self.ph.parked() or (pr.player.paused if pr.player else pr.paused_at is not None)

    def cancel(self):
        if self.ph.current is None:
            return self.info("Abbrechen: es läuft kein Druck")
        self.ph.stop()

    def emergency_stop(self):
        pr = self.pr
        pr.klippy_state = "shutdown"
        if self.ph.current is not None:
            self.ph.current["estop"] = True
            self.ph.stop(hard=True)
            if pr.player:
                pr.player.pause()
        self.abort_motion("Not-Halt")
        for f in self.on_stop:
            f("Not-Halt")
        self.c_turn_off_heaters({})
        self.fan = 0.0
        self.lights = dict.fromkeys(LIGHTS, 0.0)
        self.scene = "off"
        self.log("!! Shutdown due to webhooks request (Not-Halt, Simulation)")
        self.info("Klipper state: Shutdown. FIRMWARE_RESTART startet neu.")

    def restart(self):
        self.lights["light_chamber"] = 1.0
        pr = self.pr
        if self.ph.current is not None:
            self.ph.stop(hard=True)
        t0 = time.time()
        while self.ph.current is not None and time.time() - t0 < 10.0:
            time.sleep(0.02)
        self.abort_motion("Neustart")
        self.faults.clear()
        for f in self.on_stop:
            f("Neustart")
        self.take_head()
        self.c_turn_off_heaters({})
        with pr.lock:
            pr.paused_at, pr.relative, pr.homed_axes = None, False, ""
            pr.print_state, pr.filename, pr.klippy_state = "standby", "", "ready"
        self.erel, self.speed_factor, self.extrude_factor, self.homing_origin, self.saved, self.message = False, 1.0, 1.0, [0.0, 0.0, 0.0], {}, None
        self.fan = 0.0
        self.fault_msg = None
        self.log("// Klipper state: Ready (neu gestartet, Simulation). Achsen sind nicht referenziert: G28.")

    # ------------------------------------------------------------------ status
    def position(self) -> list[float]:
        with self.pr.lock:
            p = self.pr._current()[0]
        return [float(p[0]), float(p[1]), float(p[2])]

    def message_for(self) -> str:
        if self.pr.klippy_state == "shutdown" and self.fault_msg:
            return "Shutdown: " + self.fault_msg + " (Fehlersimulation)"
        return {"ready": "Printer is ready (Simulation)", "shutdown": "Shutdown due to webhooks request (Not-Halt, Simulation)"}.get(
            self.pr.klippy_state, self.pr.klippy_state)

    def objects(self, st: dict) -> dict:
        """The printer objects on top of the mock's status."""
        pr, ph = self.pr, self.ph
        with pr.lock:
            pl, carried, state = pr.player, pr.carried, pr.print_state
            sample = pl.tl.at(pl.now()) if pl else None
            t = pl.now() if pl else 0.0
        job = ph.current or (ph.jobs[0] if ph.jobs else None)
        if state == "standby" or (job and job.get("name") != pr.filename):
            job = None
        printing = state == "printing"
        paused = self.paused()
        if paused:
            state = "paused"
        progress, total, dur, filament, layer, layers = 0.0, 0.0, 0.0, 0.0, None, None
        step = sample["step"] if sample else None
        if job:
            if printing and pl:
                jt, jd = ph.job_clock(pl, t)
                progress = jt / jd if jd else 0.0
                total, dur = t, max(jt - pl.tl.start_end, 0.0)
                m = re.search(r"Schicht (\d+)(?:/(\d+))?", step["label"]) if step else None
                if m:
                    layer, layers = int(m.group(1)), int(m.group(2)) if m.group(2) else None
                    job["layer"], job["layers"] = layer, layers
            else:
                progress = 1.0 if state == "complete" else job.get("progress", 0.0)
                total, dur = job.get("sim_s", 0.0), job.get("print_s", 0.0)
            if layer is None:                            # parked, cancelled or done: the layer it was in stays
                layer, layers = job.get("layer"), job.get("layers")
            filament = round(job.get("filament_mm", 0.0) * min(max(progress, 0.0), 1.0), 1)
        size = 0
        if job:
            f = ph.gdir / job["name"]
            size = f.stat().st_size if f.is_file() else 0
        heater = MockPrinter._tool_heater(carried) if carried >= 0 else "extruder"
        pos = st["toolhead"]["position"]
        e = pr.pos["E"]
        out = dict(st)
        out["webhooks"] = {"state": pr.klippy_state, "state_message": self.message_for()}
        out["print_stats"] = {"filename": pr.filename, "total_duration": round(total, 1), "print_duration": round(dur, 1), "filament_used": filament,
                              "state": state, "message": (self.fault_msg or (job or {}).get("error", "")) if job else (self.fault_msg or ""),
                              "info": {"total_layer": layers, "current_layer": layer}}
        out["virtual_sdcard"] = {"file_path": str(ph.gdir / pr.filename) if job else None, "progress": round(progress, 4), "is_active": printing and not paused,
                                 "file_position": int(size * progress), "file_size": size}
        out["display_status"] = {"progress": round(progress, 4), "message": self.message}
        out["pause_resume"] = {"is_paused": paused}
        moving = self.manual_motion()
        out["idle_timeout"] = {"state": "Printing" if printing or moving else "Ready", "printing_time": round(total, 1)}
        out["toolhead"] = {**st["toolhead"], "extruder": heater, "homed_axes": pr.homed_axes, "minimum_cruise_ratio": 0.5,
                           "axis_minimum": [-210.0, -210.0, 0.0, 0.0], "axis_maximum": [210.0, 210.0, self.z_home, 0.0],
                           "print_time": round(total, 3), "estimated_print_time": round(total, 3), "stalls": 0}
        gpos = [pr.pos["X"], pr.pos["Y"], pr.pos["Z"]] if not printing else pos[:3]
        out["gcode_move"] = {"speed_factor": self.speed_factor, "speed": round(self.feed * 60.0 * self.speed_factor, 1),
                             "extrude_factor": self.extrude_factor, "absolute_coordinates": not pr.relative, "absolute_extrude": not self.erel,
                             "homing_origin": [*self.homing_origin, 0.0],
                             "position": [*(float(v) for v in gpos), e],
                             "gcode_position": [*(float(v) - o for v, o in zip(gpos, self.homing_origin)), e]}
        out["motion_report"] = {**st["motion_report"], "live_extruder_velocity": 0.0}
        for k, h in pr.heaters.items():
            o = {**out[k], "power": power(out[k])}
            o["temperature"] = self.faults.heater_overlay(k, o["temperature"], o["target"])
            if k.startswith("extruder"):
                o["can_extrude"] = o["temperature"] >= MIN_EXTRUDE_TEMP
            out[k] = o
        out["heaters"] = {"available_heaters": list(pr.heaters), "available_sensors": list(pr.heaters)}
        out["fan"] = {"speed": 0.0 if self.faults.fan_off() else round(self.fan, 3), "rpm": 0 if self.faults.fan_off() and self.fan > 0 else None}
        out["d5x_faults"] = {"active": [{"id": i["id"], "state": i["state"], "progress": i["progress"]} for i in self.faults.state()["active"]], "simulated": True}
        for k, v in self.lights.items():
            out["output_pin " + k] = {"value": v}
        out["gcode_macro DX_LIGHT_SCENE"] = {"scene": self.scene}
        out["save_variables"] = {"variables": {}}          # no taught values in the simulation: docks are CAD v15
        out["d5x_kinematics"] = {**st["d5x_kinematics"], "tool": carried, "dry_run": True, "chamber_temp_max": pr.heat_max["heater_generic chamber"]}
        out["d5x_tool_offsets"] = self.tool_offsets()
        parts = self.parts()
        out["exclude_object"] = {"objects": parts, "excluded_objects": sorted(e["name"] for e in self.excluded),
                                 "current_object": self.current_part(float(pos[0]), float(pos[1])) if parts else None}
        out["d5x_realism"] = {"mode": self.real.mode, "assumed": True, "toolchanges": self.real.tc_count, "toolchange_failures": self.real.tc_fail,
                              "last_toolchange": getattr(self, "_tc_last", None)}
        out["d5x_calibration"] = {k: (dict(v) if isinstance(v, dict) else v) for k, v in self.mcal.items()}
        out["d5x_phantom"] = {"simulated": True, "step": step["label"] if step and (printing or moving) else None,
                              "phase": step["phase"] if step and (printing or moving) else None,
                              "time_scale": pr.time_scale, "manual_motion": moving}
        return out

    # ------------------------------------------------------------------ files and history
    def metadata(self, filename: str) -> dict:
        path = self.ph.gdir / Path(filename.replace("\\", "/")).name
        if not path.is_file():
            raise FileNotFoundError(filename)
        st = path.stat()
        md = {"filename": path.name, "size": st.st_size, "modified": st.st_mtime, "uuid": None, "print_start_time": None, "job_id": None}
        try:
            md.update(file_metadata(read_gcode(path)))
        except (ValueError, OSError, zipfile.BadZipFile):
            pass
        thumbs = []
        for w, h, data in thumbnails(path):
            thumbs.append({"width": w, "height": h, "size": len(data), "relative_path": f".thumbs/{path.name}-{w}x{h}.png"})
        if thumbs:
            md["thumbnails"] = thumbs
        for job in self.history(order="desc"):
            if job["filename"] == path.name:
                md["print_start_time"], md["job_id"] = job["start_time"], job["job_id"]
                break
        for j in self.ph.jobs:
            if j["name"] == path.name and j.get("duration_s"):
                md["d5x_sim_duration_s"] = j["duration_s"]       # whole job with start, changes, wiping (simulation)
                break
        return md

    def history(self, limit: int | None = None, start: int = 0, order: str = "desc", since: float | None = None,
                before: float | None = None) -> list[dict]:
        with self.ph.lock:
            jobs = [dict(j) for j in self.ph.jobs]
        out = []
        for k, j in enumerate(jobs):
            t0 = j.get("start_ts") or _iso(j.get("start"))
            running = j.get("state") in ("prüft", "druckt", "wartet")
            t1 = None if running else (j.get("end_ts") or _iso(j.get("end")) or t0)
            state = j.get("state", "")
            status = ("in_progress" if running else "klippy_shutdown" if j.get("estop") else "completed" if state.startswith("fertig")
                      else "cancelled" if state == "abgebrochen" else "error")
            sim, printed = j.get("sim_s", 0.0), j.get("print_s", 0.0)
            f = self.ph.gdir / j["name"]
            meta = {"size": f.stat().st_size, "modified": f.stat().st_mtime} if f.is_file() else {}
            # the slicer's estimate first (same number the slicer shows), the twin's rough one only as a fallback
            for src, dst in (("estimate_s", "estimated_time"), ("slicer_s", "estimated_time"), ("filament_mm", "filament_total"),
                             ("slicer_filament_mm", "filament_total"), ("duration_s", "d5x_sim_duration_s")):
                if j.get(src) is not None:
                    meta[dst] = j[src]
            if j.get("filament_types"):
                meta["filament_type"] = ";".join(j["filament_types"])
            out.append({"job_id": f"{len(jobs) - k:06d}", "user": None, "filename": j["name"], "status": status, "start_time": t0, "end_time": t1,
                        "print_duration": printed, "total_duration": sim,
                        "filament_used": round(j.get("filament_mm", 0.0) * min(max(j.get("progress", 0.0), 0.0), 1.0), 1),
                        "metadata": meta, "auxiliary_data": [], "exists": f.is_file(), "d5x_simulation": True,
                        "d5x_findings": len(j.get("findings", []))})
        out = [x for x in out if (since is None or (x["start_time"] or 0) > since) and (before is None or (x["start_time"] or 0) < before)]
        if order.lower() == "asc":
            out.reverse()
        out = out[max(start, 0):]
        return out if limit is None else out[:max(limit, 0)]

    def totals(self) -> dict:
        jobs = [j for j in self.history() if j["status"] != "in_progress"]
        return {"total_jobs": len(jobs), "total_time": round(sum(j["total_duration"] for j in jobs), 1),
                "total_print_time": round(sum(j["print_duration"] for j in jobs), 1),
                "total_filament_used": round(sum(j["filament_used"] for j in jobs), 1),
                "longest_job": max((j["total_duration"] for j in jobs), default=0.0),
                "longest_print": max((j["print_duration"] for j in jobs), default=0.0)}


def _t_of(tl, seg: int) -> float:
    """Time at which segment `seg` of the timeline begins."""
    n = len(tl.t1)
    return 0.0 if seg <= 0 or not n else float(tl.t1[min(seg, n) - 1])


def _iso(text: str | None) -> float | None:
    from datetime import datetime

    try:
        return datetime.fromisoformat(text).timestamp() if text else None
    except ValueError:
        return None


def power(h: dict) -> float:
    """Simulated heater duty (0..1): full while far below the target, a holding share at the target."""
    if h["target"] <= 0:
        return 0.0
    return round(min(max(0.2 * h["target"] / 300.0 + (h["target"] - h["temperature"]) / 15.0, 0.0), 1.0), 3)


def read_gcode(path: Path) -> str:
    data = path.read_bytes()
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = sorted(n for n in z.namelist() if n.lower().endswith(".gcode"))
            if not names:
                raise ValueError("keine G-Code-Datei im Archiv")
            data = z.read(names[0])
    return data.decode("utf-8", errors="replace")


def thumbnails(path: Path) -> list[tuple[int, int, bytes]]:
    """PNG previews that the slicer wrote into the file."""
    try:
        text = read_gcode(path)
    except (ValueError, OSError, zipfile.BadZipFile):
        return []
    out = []
    for m in re.finditer(r"^; thumbnail begin (\d+)x(\d+) \d+\s*\n(.*?)^; thumbnail end", text, re.M | re.S):
        try:
            data = base64.b64decode("".join(x.lstrip("; ").strip() for x in m.group(3).splitlines()))
        except ValueError:
            continue
        if data.startswith(b"\x89PNG"):
            out.append((int(m.group(1)), int(m.group(2)), data))
    return out


def _duration(text: str) -> float | None:
    parts = re.findall(r"(\d+)\s*([dhms])", text)
    return float(sum(int(v) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[u] for v, u in parts)) if parts else None


def file_metadata(text: str) -> dict:
    """Moonraker's metadata keys, as far as the file itself says them; nothing is filled in otherwise."""
    def conf(key):
        m = re.search(rf"^;\s*{re.escape(key)}\s*[=:]\s*(.+?)\s*$", text, re.M)
        return m.group(1) if m else None

    def first(value):
        if value is None:
            return None
        try:
            return float(re.split(r"[,;]", value)[0])
        except ValueError:
            return None

    md: dict = {}
    m = re.search(r"^;\s*generated by (\S+) (\S+)", text, re.M)
    if m:
        md["slicer"], md["slicer_version"] = m.group(1), m.group(2)
    for key, src in (("layer_height", "layer_height"), ("first_layer_height", "initial_layer_print_height"), ("object_height", "max_z_height"),
                     ("nozzle_diameter", "nozzle_diameter"), ("first_layer_extr_temp", "nozzle_temperature_initial_layer"),
                     ("first_layer_bed_temp", "hot_plate_temp_initial_layer")):
        v = first(conf(src))
        if v is not None:
            md[key] = v
    for key, src in (("filament_total", "filament used [mm]"), ("filament_weight_total", "total filament used [g]")):
        v = conf(src)
        if v is None and key == "filament_weight_total":
            v = conf("filament used [g]")
        if v:
            try:
                md[key] = round(sum(float(x) for x in v.split(",") if x.strip()), 2)
            except ValueError:
                pass
    m = re.search(r"total estimated time:\s*([0-9dhms ]+)", text) or re.search(r"estimated printing time \(normal mode\)\s*=\s*([0-9dhms ]+)", text)
    if m and _duration(m.group(1)) is not None:
        md["estimated_time"] = _duration(m.group(1))
    m = re.search(r"total layer(?:s count| number)\s*[:=]\s*(\d+)", text) or re.search(r"TOTAL_LAYER=(\d+)", text)
    if m:
        md["layer_count"] = int(m.group(1))
    for key, src in (("filament_type", "filament_type"), ("filament_name", "filament_settings_id"), ("filament_colors", "filament_colour")):
        v = conf(src)
        if v:
            md[key] = v if key != "filament_colors" else [c.strip() for c in v.split(";")]
    return md
