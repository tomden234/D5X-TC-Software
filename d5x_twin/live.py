# SPDX-License-Identifier: AGPL-3.0-or-later
# DTC digital twin - live connection to the printer via Moonraker (read-only + checked dry run) (DT2).
"""Live connection.

Reading (always allowed): Moonraker HTTP `/printer/objects/query` and the websocket subscription
`printer.objects.subscribe` (JSON-RPC, notifications `notify_status_update` with partial updates that
are merged). The twin shows the machine in the reported pose:
- if the printer reports the joint positions (object `d5x_kinematics`: carriage_z[6], slider[3],
  tool_axis, tool - requested from AP9 as Schnittstellenwunsch), the pose comes from the forward
  kinematics of the twin (hexapod Newton, 3-PRS Newton) and is compared with the commanded position;
- otherwise from the commanded position `toolhead.position` = [X, Y, Z, E, A, B] (bed coordinates and
  bed angles, provisional I3 dialect) via the inverse kinematics.
Every live pose is checked by the twin (reachability, limits; collision if a CAD scene is given).

Writing (DryRunCommander) only in dry-run mode and only after a check in the twin:
- whitelist G0/G1/G4/G90/G91/M400; heating, extrusion (any E word), tool change, homing and every
  other command are refused;
- printer must be ready, not printing, all heaters off (target 0) and homed;
- feed rates are clamped and conservative limits (SET_VELOCITY_LIMIT) are sent first;
- the moves are planned and simulated in the twin from the live position (reachability, joint speeds,
  collision with the CAD if available, motor/arm loads if the dynamics is available); any finding
  refuses the whole batch;
- what is sent is the canonical script that was checked (absolute G1 moves), and only with
  `allow_send=True` (default: check only).
"""
from __future__ import annotations

import json
import math
import re
import threading
import time
import urllib.parse
import urllib.request

import numpy as np

from .transforms import rot_from_z

DEFAULT_OBJECTS = {
    "webhooks": ["state", "state_message"],
    "print_stats": ["state", "filename"],
    "toolhead": ["position", "homed_axes", "max_velocity", "max_accel", "square_corner_velocity"],
    "motion_report": ["live_position", "live_velocity"],
    "extruder": ["temperature", "target"],
    "heater_bed": ["temperature", "target"],
    "d5x_kinematics": None,
}


class MoonrakerError(RuntimeError):
    pass


class MoonrakerClient:
    """Minimal Moonraker client (stdlib HTTP; websocket via the `websockets` package)."""

    def __init__(self, url: str = "http://127.0.0.1:7125", timeout: float = 3.0, api_key: str | None = None):
        u = urllib.parse.urlparse(url if "://" in url else "http://" + url)
        if u.scheme not in ("http", "https"):
            raise ValueError("Moonraker URL must be http(s)://host:port")
        self.base = f"{u.scheme}://{u.netloc}"
        self.timeout = timeout
        self.api_key = api_key          # never logged or stored in files

    @property
    def ws_url(self) -> str:
        u = urllib.parse.urlparse(self.base)
        return ("wss" if u.scheme == "https" else "ws") + f"://{u.netloc}/websocket"

    def _req(self, method: str, path: str, query: str = "", body: dict | None = None):
        url = self.base + path + (("?" + query) if query else "")
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if self.api_key:
            req.add_header("X-Api-Key", self.api_key)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                d = json.loads(r.read().decode("utf-8"))
        except Exception as e:                      # connection refused, timeout, HTTP error
            raise MoonrakerError(f"{method} {path}: {e}") from e
        if "error" in d:
            raise MoonrakerError(str(d["error"]))
        return d.get("result")

    def server_info(self) -> dict:
        return self._req("GET", "/server/info")

    def printer_info(self) -> dict:
        return self._req("GET", "/printer/info")

    def objects_list(self) -> list:
        return self._req("GET", "/printer/objects/list")["objects"]

    def query(self, objects: dict) -> tuple[dict, float]:
        q = "&".join(urllib.parse.quote(k) + ("=" + ",".join(v) if v else "") for k, v in objects.items())
        r = self._req("GET", "/printer/objects/query", q)
        return r["status"], float(r.get("eventtime", 0.0))

    def gcode_script(self, script: str):
        """Low level; use DryRunCommander - it is the only caller in this package."""
        return self._req("POST", "/printer/gcode/script", body={"script": script})


class Subscription(threading.Thread):
    """Websocket subscription; merges the partial status updates into `status`."""

    def __init__(self, client: MoonrakerClient, objects: dict, on_update=None):
        super().__init__(daemon=True)
        self.client, self.objects, self.on_update = client, objects, on_update
        self.status: dict = {}
        self.eventtime = 0.0
        self.updated = 0.0
        self.error: str | None = None
        self.connected = threading.Event()
        self._halt = threading.Event()
        self._lock = threading.Lock()

    def snapshot(self):
        with self._lock:
            return json.loads(json.dumps(self.status)), self.eventtime, self.updated

    def _merge(self, diff: dict, eventtime: float):
        with self._lock:
            for obj, fields in diff.items():
                self.status.setdefault(obj, {}).update(fields)
            self.eventtime = eventtime
            self.updated = time.time()
        if self.on_update:
            self.on_update(self)

    def run(self):
        try:
            from websockets.sync.client import connect
        except ImportError:
            self.error = "package 'websockets' missing (pip install websockets)"
            return
        hdr = {"X-Api-Key": self.client.api_key} if self.client.api_key else None
        try:
            with connect(self.client.ws_url, open_timeout=self.client.timeout, additional_headers=hdr) as ws:
                ws.send(json.dumps({"jsonrpc": "2.0", "method": "printer.objects.subscribe",
                                    "params": {"objects": self.objects}, "id": 1}))
                while not self._halt.is_set():
                    try:
                        raw = ws.recv(timeout=0.5)
                    except TimeoutError:
                        continue
                    msg = json.loads(raw)
                    if msg.get("id") == 1 and "result" in msg:
                        self._merge(msg["result"].get("status", {}), float(msg["result"].get("eventtime", 0.0)))
                        self.connected.set()
                    elif msg.get("method") == "notify_status_update":
                        diff, et = msg["params"][0], float(msg["params"][1])
                        self._merge(diff, et)
                    elif msg.get("method") == "notify_klippy_disconnected":
                        self.error = "klippy disconnected"
        except Exception as e:
            self.error = f"websocket: {e}"

    def stop(self):
        self._halt.set()


class LiveTwin:
    """Twin synchronised with the printer (read-only)."""

    def __init__(self, kin, url: str = "http://127.0.0.1:7125", scene=None, api_key: str | None = None,
                 objects: dict | None = None, timeout: float = 3.0):
        from .reach import Reachability

        self.kin = kin
        self.client = MoonrakerClient(url, timeout, api_key)
        self.reach = Reachability(kin, scene, amp_check=False)
        self.objects = dict(objects or DEFAULT_OBJECTS)
        self.sub: Subscription | None = None
        self.status: dict = {}
        self.eventtime = 0.0
        self.updated = 0.0
        self.source = "none"
        self._fk_guess = None

    # ------------------------------------------------------------------ connection
    def connect(self, websocket: bool = True, wait: float = 3.0) -> "LiveTwin":
        avail = set(self.client.objects_list())
        self.objects = {k: v for k, v in self.objects.items() if k in avail}
        self.poll()
        if websocket:
            self.sub = Subscription(self.client, self.objects)
            self.sub.start()
            self.sub.connected.wait(wait)
        return self

    def close(self):
        if self.sub:
            self.sub.stop()
            self.sub.join(timeout=2)
            self.sub = None

    def poll(self) -> dict:
        self.status, self.eventtime = self.client.query(self.objects)
        self.updated = time.time()
        self.source = "http"
        return self.status

    def _current(self):
        if self.sub is not None and self.sub.connected.is_set() and not self.sub.error:
            st, et, up = self.sub.snapshot()
            return st, et, up, "websocket"
        self.poll()
        return self.status, self.eventtime, self.updated, "http"

    # ------------------------------------------------------------------ twin
    def commanded(self, status: dict) -> dict:
        pos = (status.get("toolhead") or {}).get("position") or [0.0, 0.0, 0.0, 0.0]
        a = float(pos[4]) if len(pos) > 4 else 0.0
        b = float(pos[5]) if len(pos) > 5 else 0.0
        return {"point_bed": [float(pos[0]), float(pos[1]), float(pos[2])], "e": float(pos[3]) if len(pos) > 3 else 0.0,
                "bed_angles": [a, b]}

    def machine_state(self, status: dict):
        """(MachineState, info) from the joint positions if reported, else from the commanded position."""
        cmd = self.commanded(status)
        # real Klipper: toolhead.position is the end of the queued moves; follow the head where it is now
        now = (status.get("motion_report") or {}).get("live_position")
        if now:
            cmd["point_bed"] = [float(v) for v in now[:3]]
        dk = status.get("d5x_kinematics")
        axis = np.asarray((dk or {}).get("tool_axis", (0.0, 0.0, 1.0)), float)
        tool = int((dk or {}).get("tool", 3))
        if dk and "carriage_z" in dk and "slider" in dk:
            k = self.kin
            a, b, heave = k.bed.fk(dk["slider"], guess=tuple(cmd["bed_angles"]) + (0.0,))
            bp = k.bed.pose(a, b, heave)
            guess = self._fk_guess or (k.bed_to_world(cmd["point_bed"], (a, b), heave), rot_from_z(bp.R @ axis))
            tcp_ref, Rh, ok = k.hexa.fk(dk["carriage_z"], guess_tcp=guess[0], guess_R=guess[1])
            self._fk_guess = (tcp_ref, Rh) if ok else None
            off = k.m.tool_offsets.get(tool, np.zeros(3))
            tcp_w = tcp_ref + Rh @ off
            n_w = Rh[:, 2]
            M = rot_from_z(n_w).T @ Rh
            yaw = math.degrees(math.atan2(M[1, 0], M[0, 0]))
            p_bed = bp.R.T @ (tcp_w - bp.p)
            n_bed = bp.R.T @ n_w
            st = k.state(p_bed, n_bed, (a, b), tool, heave, yaw)
            dev = float(np.linalg.norm(p_bed - np.asarray(cmd["point_bed"])))
            return st, {"from": "joints (forward kinematics)", "fk_ok": bool(ok), "point_bed": p_bed, "normal_bed": n_bed,
                        "bed_angles": [a, b], "heave": heave, "deviation_mm": dev, "tool": tool}
        st = self.kin.state(cmd["point_bed"], axis, tuple(cmd["bed_angles"]), tool)
        return st, {"from": "commanded position (inverse kinematics)", "point_bed": np.asarray(cmd["point_bed"]),
                    "normal_bed": axis, "bed_angles": cmd["bed_angles"], "heave": 0.0, "deviation_mm": None, "tool": tool}

    def state(self, transforms: bool = False, names: list | None = None, collision: bool = False) -> dict:
        try:
            status, et, up, src = self._current()
        except Exception as e:
            return {"connected": False, "error": str(e), "url": self.client.base}
        st, info = self.machine_state(status)
        chk = self.reach.check_state(st, info["point_bed"], collision=collision)
        heaters = {h: status[h] for h in ("extruder", "heater_bed") if h in status}
        out = {
            "connected": True, "url": self.client.base, "source": src, "eventtime": et, "age_s": round(time.time() - up, 3),
            "printer": {"state": (status.get("webhooks") or {}).get("state"), "print_state": (status.get("print_stats") or {}).get("state"),
                        "homed_axes": (status.get("toolhead") or {}).get("homed_axes"), "heaters": heaters,
                        "live_velocity": (status.get("motion_report") or {}).get("live_velocity")},
            "commanded": self.commanded(status),
            "twin": {"pose_from": info["from"], "point_bed": np.round(info["point_bed"], 4).tolist(),
                     "normal_bed": np.round(info["normal_bed"], 6).tolist(), "bed_angles": [round(float(x), 4) for x in info["bed_angles"]],
                     "tool": info["tool"], "deviation_mm": None if info["deviation_mm"] is None else round(info["deviation_mm"], 4),
                     "tcp_world": st.tcp_world.round(3).tolist(), "head_tilt": round(st.head_tilt, 3),
                     "carriage_z": st.head.zc.round(3).tolist(), "slider": st.bed.slider.round(3).tolist(),
                     "ok": chk.ok, "reasons": [x["code"] for x in chk.reasons]},
        }
        if transforms:
            from .geometry import reference_state
            from .preview import live_transforms

            if names is None:
                names = sorted([f"arm_{n}" for n in self.kin.m.arm_names] + [f"carriage_{n}" for n in self.kin.m.arm_names]
                               + ["bed", "head"] + [f"slider_{x}" for x in "ABC"] + [f"strut_{x}" for x in "ABC"])
            out["transforms"] = live_transforms(self.kin, reference_state(self.kin), names, st)
            out["transform_names"] = names
        return out


# ====================================================================== dry run (writing)
DRY_RUN_LIMITS = {"max_velocity": 50.0, "max_accel": 500.0, "square_corner_velocity": 5.0, "tilt_rate_max": 4.0,
                  "tilt_accel_max": 40.0, "head_tilt_rate_max": 10.0, "head_tilt_accel_max": 100.0}
ALLOWED = {"G0", "G1", "G4", "G90", "G91", "M400"}
HEATING = re.compile(r"^(M104|M109|M140|M190|M141|M191|M106|SET_HEATER_TEMPERATURE|TEMPERATURE_WAIT|SET_TEMPERATURE_FAN_TARGET|"
                     r"PREHEAT|HEAT|PRINT_START|START_PRINT)", re.I)
REFUSE_TEXT = {
    "heating": "Heizen ist im Trockenlauf verboten",
    "extrusion": "Extrusion (E-Wort) ist im Trockenlauf verboten",
    "tool_change": "Werkzeugwechsel ist im Trockenlauf nicht freigegeben (Andocken wird im Twin nicht simuliert)",
    "homing": "Referenzfahrt nur am Drucker selbst starten",
    "not_allowed": "Befehl im Trockenlauf nicht freigegeben (Whitelist: G0 G1 G4 G90 G91 M400)",
    "bad_number": "Zahl nicht lesbar",
}


class DryRunCommander:
    """Sends motion commands to the printer only in dry-run mode and only after a twin check."""

    def __init__(self, live: LiveTwin, allow_send: bool = False, limits: dict | None = None, dynamics=None,
                 collision: bool = False):
        self.live = live
        self.allow_send = bool(allow_send)
        self.limits = dict(DRY_RUN_LIMITS, **(limits or {}))
        for k, v in DRY_RUN_LIMITS.items():               # never looser than the conservative defaults
            self.limits[k] = min(self.limits[k], v)
        self.dynamics = dynamics
        self.collision = collision
        self.log: list[dict] = []

    def parse(self, gcode: str, start: dict):
        """-> (moves, refused, dwell). Positions absolute in bed coordinates, angles in deg."""
        pos = {"X": start["point_bed"][0], "Y": start["point_bed"][1], "Z": start["point_bed"][2],
               "A": start["bed_angles"][0], "B": start["bed_angles"][1]}
        rel, feed = False, None
        moves, refused = [], []
        for ln, raw in enumerate(gcode.splitlines(), 1):
            line = raw.split(";")[0].strip().upper()
            if not line:
                continue
            cmd = line.split()[0]
            if HEATING.match(cmd):
                refused.append({"line": ln, "text": raw.strip(), "reason": "heating", "detail": REFUSE_TEXT["heating"]})
                continue
            if re.match(r"^T\d+$", cmd):
                refused.append({"line": ln, "text": raw.strip(), "reason": "tool_change", "detail": REFUSE_TEXT["tool_change"]})
                continue
            if cmd == "G28":
                refused.append({"line": ln, "text": raw.strip(), "reason": "homing", "detail": REFUSE_TEXT["homing"]})
                continue
            if cmd not in ALLOWED:
                refused.append({"line": ln, "text": raw.strip(), "reason": "not_allowed", "detail": REFUSE_TEXT["not_allowed"]})
                continue
            if cmd == "G90":
                rel = False
                continue
            if cmd == "G91":
                rel = True
                continue
            if cmd in ("G4", "M400"):
                continue
            words = dict((w[0], w[1:]) for w in re.findall(r"[A-Z][-+]?[0-9.]*", line[len(cmd):]))
            if "E" in words:
                refused.append({"line": ln, "text": raw.strip(), "reason": "extrusion", "detail": REFUSE_TEXT["extrusion"]})
                continue
            unknown = set(words) - set("XYZABF")
            if unknown:
                refused.append({"line": ln, "text": raw.strip(), "reason": "not_allowed", "detail": f"Achse/Wort {sorted(unknown)} nicht freigegeben"})
                continue
            try:
                vals = {k: float(v) for k, v in words.items()}
            except ValueError:
                refused.append({"line": ln, "text": raw.strip(), "reason": "bad_number", "detail": REFUSE_TEXT["bad_number"]})
                continue
            if "F" in vals:
                feed = vals["F"] / 60.0
            for k in "XYZAB":
                if k in vals:
                    pos[k] = pos[k] + vals[k] if rel else vals[k]
            f = min(feed or self.limits["max_velocity"], self.limits["max_velocity"])
            moves.append({"p": [pos["X"], pos["Y"], pos["Z"]], "bed": [pos["A"], pos["B"]], "f": f, "line": ln})
        return moves, refused

    def printer_checks(self, live_state: dict) -> list[str]:
        p = live_state.get("printer", {})
        out = []
        if p.get("state") != "ready":
            out.append(f"Drucker nicht bereit (state={p.get('state')})")
        if p.get("print_state") in ("printing", "paused"):
            out.append(f"Drucker druckt gerade (print_stats={p.get('print_state')})")
        for h, v in (p.get("heaters") or {}).items():
            if float(v.get("target") or 0.0) > 0.0:
                out.append(f"Heizung {h} ist an (Soll {v.get('target')}) - Trockenlauf nur ohne Heizung")
        homed = (p.get("homed_axes") or "").lower()
        if not all(a in homed for a in "xyz"):
            out.append("Drucker nicht referenziert (homed_axes=" + repr(homed) + ")")
        if not live_state.get("twin", {}).get("ok", False):
            out.append("aktuelle Lage im Twin nicht gueltig: " + ", ".join(live_state.get("twin", {}).get("reasons", [])))
        return out

    def check(self, gcode: str) -> dict:
        from .reach import Reachability
        from .simulate import simulate

        ls = self.live.state()
        rep = {"ok": False, "sent": False, "dry_run": True, "refused": [], "printer": [], "twin": None, "script": None}
        if not ls.get("connected"):
            rep["printer"] = [f"keine Verbindung: {ls.get('error')}"]
            return rep
        rep["printer"] = self.printer_checks(ls)
        start = {"point_bed": ls["twin"]["point_bed"], "bed_angles": ls["twin"]["bed_angles"]}
        moves, refused = self.parse(gcode, start)
        rep["refused"] = refused
        if not moves:
            rep["twin"] = {"ok": True, "note": "keine Bewegung"}
        else:
            path = [{"p": start["point_bed"], "bed": start["bed_angles"], "n": ls["twin"]["normal_bed"], "tool": ls["twin"]["tool"]}]
            path += [dict(m, n=ls["twin"]["normal_bed"], tool=ls["twin"]["tool"]) for m in moves]
            scene = self.live.reach.scene if self.collision else None
            sim = simulate(Reachability(self.live.kin, scene), path, collision=self.collision and scene is not None,
                           opts=dict(self.limits, dt=0.05))
            twin = {"ok": sim["ok"], "duration_s": sim["duration_s"], "violations": sim["violations"],
                    "first_problem": next(({"t": s["t"], "line": s["line"], "reasons": s["reasons"]} for s in sim["samples"] if s["reasons"]), None)}
            if self.dynamics is not None:
                from .dynamics import run as run_dyn

                dyn = run_dyn(self.live.kin, path, dict(self.limits, dt=0.05), self.dynamics, series=False)
                twin["dynamics_ok"] = dyn["ok"]
                twin["dynamics_violations"] = dyn["violations"]
                twin["ok"] = twin["ok"] and dyn["ok"]
            rep["twin"] = twin
            lim = self.limits
            lines = [f"SET_VELOCITY_LIMIT VELOCITY={lim['max_velocity']:.0f} ACCEL={lim['max_accel']:.0f} "
                     f"SQUARE_CORNER_VELOCITY={lim['square_corner_velocity']:.1f}", "G90"]
            for m in moves:
                lines.append("G1 X{:.4f} Y{:.4f} Z{:.4f} A{:.4f} B{:.4f} F{:.0f}".format(*m["p"], *m["bed"], m["f"] * 60.0))
            rep["script"] = "\n".join(lines)
        rep["ok"] = not rep["refused"] and not rep["printer"] and bool(rep["twin"] and rep["twin"].get("ok"))
        return rep

    def execute(self, gcode: str, send: bool = True) -> dict:
        rep = self.check(gcode)
        rep["send_requested"] = bool(send)
        if rep["ok"] and send and self.allow_send and rep["script"]:
            self.live.client.gcode_script(rep["script"])
            rep["sent"] = True
        elif send and not self.allow_send:
            rep["note"] = "Senden nicht freigegeben (allow_send=False): nur geprueft"
        self.log.append({"t": time.time(), "ok": rep["ok"], "sent": rep["sent"], "refused": [r["reason"] for r in rep["refused"]]})
        return rep
