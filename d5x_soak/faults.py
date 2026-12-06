# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fehler-Engine des Phantom-Druckers: spielt Fehler aus dem Katalog zur Laufzeit ein, lässt sie wachsen, prüft die
Erkennung (Sensormodell) und löst die Reaktion aus. Nur Simulation, keine Hardware.

Ablauf eines Falls:  armed (wartet z. B. auf den nächsten Werkzeugwechsel) -> developing (Fehler wächst, Sensoren prüfen
jede Sekunde) -> detected -> reacted (Pause, Abbruch, Not-Halt, Warnung) -> resolved/stuck, oder ohne Erkennung -> damage.
Am Ende steht eine Bewertung (grade). Zeiten sind Simulationssekunden; ``speed`` legt fest, wie schnell sie laufen.
Reiner Python-Code ohne Abhängigkeiten, damit die Logik ohne Dienst testbar ist.
"""
from __future__ import annotations

import math
import random
import threading

from . import faultfx, realism as RL
from .fault_catalog import CATALOG, CATEGORIES, SENSORS

LEVEL = {"warn": 1, "pause": 2, "pause_retry": 2, "cancel": 3, "estop": 4}
HANDLED = {"pause", "pause_retry", "cancel", "estop"}              # stops the escalation
GRADES = {
    "ok": "Richtig erkannt und richtig reagiert",
    "late": "Richtig reagiert, aber zu spät",
    "weak": "Erkannt, Reaktion zu schwach",
    "harsh": "Erkannt, Reaktion zu hart",
    "missed": "Übersehen: Schaden eingetreten",
    "unnoticed": "Unbemerkt abgeklungen (kein Schaden)",
    "pending": "läuft",
    "false_alarm": "Fehlalarm (kein Fehler da)",
}
PERIOD = 1.0                                                       # sensor check period, simulated seconds
DEFAULT_SPEED = 5.0
DEFAULT_DELAY = 15.0                                               # real seconds before an injected fault starts
MAX_DELAY = 60.0


class FaultError(Exception):
    pass


def _fmt(text: str, inst: dict) -> str:
    try:
        return text.format(**inst["params"])
    except (KeyError, IndexError, ValueError):
        return text


class FaultEngine:
    """act(kind, inst, text): kind is log | pause | cancel | estop | resume | message; the hub carries them out."""

    def __init__(self, act, seed: int | None = None, realism: str = "ideal"):
        self.act = act
        self.realism = realism                                     # ideal: old model | realistic: blind spots, latency, false alarms, lost reactions (realism.py)
        self.false_n, self.false_down, self._fa_resume = 0, 0.0, []
        self.false_log: list[dict] = []
        self.lock = threading.RLock()
        self.rng = random.Random(seed)
        self.t = 0.0
        self.speed = DEFAULT_SPEED                                 # 0: like the print clock
        self.monitors = dict.fromkeys(SENSORS, True)
        self.sensitivity = 1.0
        self.camera_warns_only = False                             # camera AI set to "report only" instead of pausing
        self.items: list[dict] = []
        self._out: list[tuple] = []
        self.history: list[dict] = []
        self.n = 0
        self.ctx: dict = {}

    # ------------------------------------------------------------------ catalog and settings
    @staticmethod
    def catalog() -> list[dict]:
        return [{k: v for k, v in f.items() if k != "react"} | {"react": f["react"]["action"], "react_msg": f["react"]["msg"]} for f in CATALOG.values()]

    def configure(self, speed=None, monitors=None, sensitivity=None, realism=None):
        with self.lock:
            if realism in ("ideal", "realistic"):
                self.realism = realism
            if speed is not None:
                self.speed = max(0.0, min(float(speed), 200.0))
            if sensitivity is not None:
                self.sensitivity = max(0.1, min(float(sensitivity), 3.0))
            for k, v in (monitors or {}).items():
                if k in self.monitors:
                    self.monitors[k] = bool(v)

    # ------------------------------------------------------------------ inject / clear
    def inject(self, fid: str, ctx: dict, trigger: str | None = None, params: dict | None = None, force: bool = False,
               seed: int | None = None, delay: float | None = None) -> dict:
        """delay: real seconds (0..60, default 15) the case stays "pending", so there is time to open the cameras."""
        try:
            wait = DEFAULT_DELAY if delay is None else float(delay)
        except (TypeError, ValueError):
            raise FaultError(f"Verzögerung ist keine Zahl: {delay}")
        wait = max(0.0, min(wait, MAX_DELAY)) if math.isfinite(wait) else DEFAULT_DELAY
        spec = CATALOG.get(fid)
        if spec is None:
            raise FaultError(f"unbekannter Fehler: {fid}")
        with self.lock:
            if spec["req"] == "printing" and not ctx.get("printing") and not force:
                raise FaultError(f"„{spec['name']}“ braucht einen laufenden Druck (oder „trotzdem einspielen“)")
            if any(i["id"] == fid and i["state"] in ("pending", "armed", "developing", "detected", "retrying") for i in self.items):
                raise FaultError(f"„{spec['name']}“ läuft schon")
            self.n += 1
            sd = seed if seed is not None else self.rng.random()
            brng = random.Random(f"blind-{sd}")                    # own stream: the old sequence stays untouched
            blind = sorted(d for d in {d["sensor"] for d in spec["det"]} if brng.random() > RL.coverage(d))
            tool = ctx.get("tool", -1)
            p = {k: (v if v is not None else max(int(tool), 0)) for k, v in spec["params"].items()}
            p.update(params or {})
            auto = [k for k, v in spec["params"].items() if v is None and k not in (params or {})]
            if spec["cam"] and "cam" not in p:
                p["cam"] = "K2"
            trig = trigger or spec["trig"]
            inst = {"iid": self.n, "id": fid, "name": spec["name"], "cat": spec["cat"], "sev": spec["sev"], "params": p, "state": "armed",
                    "trigger": trig, "t_inject": self.t, "t_onset": None, "progress": 0.0, "events": [], "detected_by": None, "t_detect": None,
                    "reaction": None, "grade": "pending", "grade_text": GRADES["pending"], "anchor": None, "rng": random.Random(sd), "blind": blind,
                    "next_check": 0.0, "act_at": None, "retry_at": None, "retries": 0, "countdown": wait, "force": force, "auto": auto}
            self.items.append(inst)
            self._event(inst, "inject", f"Fehler eingespielt: {spec['name']}" + (" (wartet auf den nächsten Werkzeugwechsel)" if trig == "toolchange" else ""))
            if wait > 0:
                inst["state"] = "pending"
                self._event(inst, "pending", f"Fehler kommt in {wait:.0f} s")
            else:
                self._due(inst, ctx)
            return self._view(inst)

    def _due(self, inst, ctx):
        """The delay is over: begin, or wait for the next toolchange."""
        inst["countdown"] = 0.0
        if inst["trigger"] != "toolchange" or ctx.get("phase") == "change" or ctx.get("toolchange"):
            self._begin(inst, ctx)
        else:
            inst["state"] = "armed"

    def _countdown(self, inst, dt_wall, ctx):
        inst["countdown"] -= dt_wall
        if inst["countdown"] > 1e-9:
            return
        if CATALOG[inst["id"]]["req"] == "printing" and not inst["force"] and not ctx.get("printing"):
            inst["state"], inst["countdown"] = "finished", 0.0
            self._grade(inst, "unnoticed")
            self._event(inst, "end", "Kein Druck mehr: Fehler nicht gestartet")
            self._archive(inst)
            return
        if int(ctx.get("tool", -1)) >= 0:                          # "current tool" means the one at the start of the fault
            inst["params"].update(dict.fromkeys(inst["auto"], int(ctx["tool"])))
        self._due(inst, ctx)

    def clear(self, iid: int | None = None) -> int:
        """Remove one case (or all): the cause is gone, visuals and overlays vanish. Returns how many were removed."""
        with self.lock:
            keep, gone = [], 0
            for i in self.items:
                if iid is None or i["iid"] == iid:
                    gone += 1
                    if i["state"] not in ("armed", "pending") and i["grade"] == "pending":
                        i["grade"], i["grade_text"] = "unnoticed", "von Hand zurückgesetzt"
                    if i["state"] != "pending":                    # never started: nothing to report
                        self._archive(i, "zurückgesetzt")
                else:
                    keep.append(i)
            self.items = keep
            return gone

    # ------------------------------------------------------------------ the clock
    def _emit(self, kind, inst, text):
        self._out.append((kind, inst["iid"], inst["id"], text))

    def advance(self, dt_wall: float, ctx: dict) -> None:
        """Move the clock; the printer's reactions run after the lock is released (the hub holds other locks)."""
        with self.lock:
            self.ctx = ctx
            sp = self.speed or float(ctx.get("time_scale", 1.0))
            dt = max(0.0, dt_wall) * sp
            self.t += dt
            if self.realism == "realistic":
                self._false_alarms(dt, ctx)
            for inst in list(self.items):
                try:
                    if inst["state"] == "pending":                 # counts real time, not the fault clock
                        self._countdown(inst, max(0.0, dt_wall), ctx)
                    else:
                        self._step(inst, ctx)
                except Exception as e:                             # one broken case must not stop the others
                    self._event(inst, "error", f"Fehler im Fehlermodell: {type(e).__name__}: {e}")
                    inst["state"] = "stuck"
            out, self._out = self._out, []
        for kind, iid, fid, text in out:
            self.act(kind, {"iid": iid, "id": fid}, text)

    def _false_alarms(self, dt: float, ctx: dict):
        """Sensors that report a fault although there is none: the printer stops (half of them) and somebody has to resume."""
        for at in [a for a in self._fa_resume if self.t >= a]:
            self._fa_resume.remove(at)
            self._out.append(("resume", 0, "false_alarm", "Fehlalarm quittiert, weiter"))
        if not ctx.get("printing") or ctx.get("paused") or self._fa_resume or dt <= 0:
            return
        for sensor, on in self.monitors.items():
            if not on or self.rng.random() >= 1.0 - math.exp(-RL.false_rate(sensor) * dt / 3600.0):
                continue
            stop = self.rng.random() < 0.5
            text = f"Fehlalarm: {SENSORS[sensor].split(' (')[0]} meldet einen Fehler, der nicht da ist" + (" (Druck pausiert)" if stop else " (nur Warnung)")
            self.false_n += 1
            self.false_log.insert(0, {"t": round(self.t, 1), "sensor": sensor, "stop": stop})
            del self.false_log[200:]
            self._out.append(("log", 0, "false_alarm", "!! " + text))
            if stop:
                self.false_down += RL.OPERATOR_S
                self._fa_resume.append(self.t + RL.OPERATOR_S)
                self._out.append(("pause", 0, "false_alarm", text))
                return
            self._out.append(("message", 0, "false_alarm", text))

    def _begin(self, inst, ctx):
        spec = CATALOG[inst["id"]]
        inst["state"], inst["t_onset"] = "developing", self.t
        tcp = list(ctx.get("tcp") or (0.0, 0.0, 250.0))
        part = ctx.get("part_pos")                                 # last printed point: the part, wherever the head is now
        inst["anchor"] = {"tcp": tcp, "part": list(part or tcp), "top": float(part[2] if part else ctx.get("part_top", 0.0)),
                          "tool": int(ctx.get("tool", -1)), "seg": ctx.get("seg"),
                          "print": ctx["part"]() if ctx.get("part") else None}
        inst["vp"], inst["scan"], inst["threads"], inst["drops"] = 0.0, ctx.get("seg"), [], []
        self._event(inst, "onset", f"Fehler beginnt: {spec['desc']}")

    def _healthy_cams(self, spec, inst) -> list[str]:
        bad = {i["params"].get("cam") for i in self.items if CATALOG[i["id"]]["cam"] in ("dark", "freeze") and i["state"] != "armed"
               and i["progress"] > 0.3}
        return [c for c in spec["cams"] if c not in bad]

    def _step(self, inst, ctx):
        spec = CATALOG[inst["id"]]
        st = inst["state"]
        if st == "armed":
            if ctx.get("phase") == "change" or ctx.get("toolchange"):
                self._begin(inst, ctx)
            return
        if st in ("resolved", "stuck", "damage", "finished"):
            if inst["t_onset"] is not None:
                inst["progress"] = min(1.0, (self.t - inst["t_onset"]) / max(spec["develop"], 0.1))
                self._grow(inst, spec, ctx)
            return
        age = self.t - inst["t_onset"]
        inst["progress"] = min(1.0, age / max(spec["develop"], 0.1))
        self._grow(inst, spec, ctx)
        if st == "developing":
            while inst["next_check"] <= age:
                inst["next_check"] += PERIOD
                if self._check(inst, spec):
                    break
            if inst["state"] == "developing":
                if spec["esc"] is not None and age >= spec["esc"]:
                    return self._damage(inst, spec)
                if spec["esc"] is None and age >= spec["develop"] + 8:
                    inst["state"] = "finished"
                    self._grade(inst, "unnoticed" if spec["sev"] <= 2 else "missed")
                    self._event(inst, "end", "Fehler ohne Erkennung abgeklungen" if spec["sev"] <= 2 else "Fehler nicht erkannt")
                    self._archive(inst)
        if inst["state"] == "detected" and self.t >= inst["act_at"]:
            self._react(inst, spec)
        if inst["state"] == "retrying" and self.t >= inst["retry_at"]:
            self._retry(inst, spec)
        if inst["state"] in ("detected", "reacted") and spec["esc"] is not None and inst["reaction"] not in HANDLED and age >= spec["esc"]:
            self._damage(inst, spec)

    def _grow(self, inst, spec, ctx):
        """What is to be seen: it stops growing once the printer has stopped; travel moves leave threads."""
        kind = spec["visual"]
        if kind in faultfx.FROZEN_ON_PAUSE and (inst["reaction"] in HANDLED or ctx.get("paused")):
            return
        inst["vp"] = inst["progress"]
        seg = ctx.get("seg")
        if kind == "strings" and seg is not None and inst["scan"] is not None and seg > inst["scan"]:
            if ctx.get("travels"):
                inst["threads"] = (inst["threads"] + ctx["travels"](inst["scan"], seg))[-60:]
            inst["scan"] = seg
        if kind == "spaghetti" and ctx.get("part_pos") and len(inst["drops"]) < 40:
            p = list(ctx["part_pos"])
            if not inst["drops"] or math.dist(inst["drops"][-1], p) > 4.0:
                inst["drops"].append(p)

    # ------------------------------------------------------------------ detection, reaction, damage
    def _check(self, inst, spec) -> bool:
        for d in spec["det"]:
            if inst["progress"] < d["at"]:
                continue
            if not self.monitors.get(d["sensor"], True):
                continue
            if self.realism == "realistic" and d["sensor"] in inst["blind"]:
                continue
            if d["sensor"] == "cam_ai" and not self._healthy_cams(spec, inst):
                continue
            if inst["rng"].random() < min(1.0, d["p"] * self.sensitivity):
                lag = RL.latency(d["sensor"]) * inst["rng"].uniform(0.5, 1.8) if self.realism == "realistic" else 0.0
                inst["state"], inst["detected_by"], inst["t_detect"] = "detected", d["sensor"], self.t + lag
                inst["act_at"] = self.t + lag + CATALOG[inst["id"]]["react"]["delay"]
                where = ""
                if d["sensor"] == "cam_ai":
                    where = " (" + "/".join(self._healthy_cams(spec, inst)[:3]) + ")"
                self._event(inst, "detect", f"Erkannt durch {SENSORS[d['sensor']]}{where}: {d['note'] or spec['name']}")
                return True
        return False

    def _react(self, inst, spec):
        r = spec["react"]
        if self.realism == "realistic" and r["action"] != "warn" and inst["rng"].random() < RL.REACT_FAIL:
            self._event(inst, "lost", "Reaktion ging verloren (Annahme: Bus oder Host fällt kurz aus), nur Warnung")
            r = dict(r, action="warn", msg="Meldung ohne Reaktion: " + r["msg"])
        if self.camera_warns_only and inst["detected_by"] == "cam_ai" and r["action"].startswith("pause"):
            r = dict(r, action="warn")
        inst["reaction"] = r["action"]
        text = _fmt(r["msg"], inst)
        sev = "!! " if r["action"] in ("estop", "cancel") or r["action"].startswith("pause") else "// "
        self._emit("log", inst, sev + text)
        if r["action"] == "warn":
            self._emit("message", inst, text)
            inst["state"] = "reacted"
        elif r["action"] == "pause":
            self._emit("pause", inst, text)
            inst["state"] = "reacted"
        elif r["action"] == "pause_retry":
            self._emit("pause", inst, text)
            inst["state"], inst["retry_at"] = "retrying", self.t + (r["retry_s"] or 8.0)
        elif r["action"] == "cancel":
            self._emit("cancel", inst, text)
            inst["state"] = "reacted"
        elif r["action"] == "estop":
            self._emit("estop", inst, text)
            inst["state"] = "reacted"
        self._event(inst, "react", f"Reaktion: {r['action']}: {text}")
        if inst["state"] == "reacted":
            self._grade_reaction(inst, spec)
            self._archive(inst) if r["action"] in ("estop", "cancel") else None

    def _retry(self, inst, spec):
        r = spec["react"]
        inst["retries"] += 1
        if inst["rng"].random() < r["retry_ok"]:
            msg = _fmt(r["ok_msg"], inst) or "behoben"
            self._emit("log", inst, "// " + msg)
            self._emit("resume", inst, msg)
            inst["state"] = "resolved"
            self._event(inst, "resolved", f"Selbst behoben nach Versuch {inst['retries']}: {msg}")
            self._grade_reaction(inst, spec)
            self._archive(inst)
        else:
            msg = _fmt(r["fail_msg"], inst) or "nicht behoben"
            self._emit("log", inst, "!! " + msg)
            self._emit("message", inst, msg)
            inst["state"] = "stuck"
            self._event(inst, "stuck", f"Nicht behoben: {msg}")
            self._grade_reaction(inst, spec)
            self._archive(inst)

    def _damage(self, inst, spec):
        msg = _fmt(spec["esc_msg"] or "Folgeschaden", inst)
        self._emit("log", inst, "!! SCHADEN (Simulation): " + msg)
        if spec["esc_action"] == "estop":
            self._emit("estop", inst, msg)
        elif spec["esc_action"] == "cancel":
            self._emit("cancel", inst, msg)
        inst["state"] = "damage"
        self._event(inst, "damage", "Schaden: " + msg)
        self._grade(inst, "missed")
        self._archive(inst)

    def _grade_reaction(self, inst, spec):
        got, exp = LEVEL[inst["reaction"]], LEVEL[spec["expect"]]
        delay = inst["t_detect"] - inst["t_onset"]
        if got < exp:
            g = "weak"
        elif got > exp:
            g = "harsh"
        else:
            g = "ok" if delay <= spec["ok_s"] else "late"
        self._grade(inst, g)

    def _grade(self, inst, g):
        inst["grade"], inst["grade_text"] = g, GRADES[g]
        self._event(inst, "grade", "Bewertung: " + GRADES[g])

    def _event(self, inst, kind, text):
        t = self.t - (inst["t_onset"] if inst["t_onset"] is not None else inst["t_inject"])
        inst["events"].append({"t": round(self.t, 1), "dt": round(t, 1), "kind": kind, "text": text})

    def _archive(self, inst, note: str = ""):
        if any(h["iid"] == inst["iid"] for h in self.history):
            return
        v = self._view(inst)
        v["note"] = note
        self.history.insert(0, v)
        del self.history[60:]

    # ------------------------------------------------------------------ effects on the simulated printer
    def heater_overlay(self, name: str, temp: float, target: float) -> float:
        """Temperature the printer reports for a heater while a thermal fault is active."""
        with self.lock:
            for i in self.items:
                h = CATALOG[i["id"]]["fx"].get("heater")
                if not h or i["state"] in ("armed",) or i["t_onset"] is None:
                    continue
                pr = i["progress"]
                tool = i["params"].get("tool")
                mine = (name == f"extruder{tool}" or (tool == 0 and name == "extruder")) if h in ("runaway", "dead", "open", "slow", "noisy", "creep") else False
                if h == "runaway" and mine:
                    temp = max(temp, target) + pr * 150.0
                elif h == "dead" and mine and target > 0:
                    temp = temp - (temp - 25.0) * pr
                elif h == "open" and mine:
                    temp = -50.0 if pr > 0.5 else temp
                elif h == "slow" and mine and target > 0:
                    temp = temp - (temp - 25.0) * 0.45 * pr
                elif h == "noisy" and mine:
                    temp = temp + math.sin(self.t * 7.0) * 25.0 * pr
                elif h == "creep" and mine:
                    temp = temp + pr * 12.0
                elif h == "bed_dead" and name.startswith("heater_bed") and target > 0:
                    temp = temp - (temp - 24.0) * pr * 0.8
                elif h == "chamber_hot" and name == "heater_generic chamber":
                    temp = max(temp, target) + pr * 40.0
            return round(temp, 2)

    def time_factor(self) -> float:
        with self.lock:
            f = 1.0
            for i in self.items:
                k = CATALOG[i["id"]]["fx"].get("time_factor")
                if k and i["t_onset"] is not None and i["state"] in ("developing", "detected", "retrying") and i["reaction"] not in HANDLED:
                    f *= 1.0 + (k - 1.0) * min(1.0, i["progress"] * 3.0)
            return f

    def fan_off(self) -> bool:
        with self.lock:
            return any(CATALOG[i["id"]]["fx"].get("fan_off") and i["t_onset"] is not None for i in self.items)

    def cam_modes(self) -> dict:
        with self.lock:
            out = {}
            for i in self.items:
                m = CATALOG[i["id"]]["cam"]
                if m and i["t_onset"] is not None and i["progress"] > 0.3:
                    out[i["params"].get("cam", "K2")] = m
            return out

    # ------------------------------------------------------------------ shapes for the 3D page and the camera pictures
    def visuals(self) -> list[dict]:
        with self.lock:
            out = []
            for i in self.items:
                if i["t_onset"] is None:
                    continue
                running = i["state"] in ("developing", "detected", "retrying") and i["reaction"] not in HANDLED
                out += faultfx.visual(CATALOG[i["id"]]["visual"], i, running)
            return out

    # ------------------------------------------------------------------ state for the page
    def _view(self, inst) -> dict:
        spec = CATALOG[inst["id"]]
        age = None if inst["t_onset"] is None else round(self.t - inst["t_onset"], 1)
        return {"iid": inst["iid"], "id": inst["id"], "name": inst["name"], "cat": inst["cat"], "sev": inst["sev"], "state": inst["state"],
                "countdown": round(max(inst["countdown"], 0.0), 1),
                "progress": round(inst["progress"], 3), "age": age, "develop": spec["develop"], "esc": spec["esc"], "params": inst["params"],
                "trigger": inst["trigger"], "detected_by": inst["detected_by"],
                "detect_s": None if inst["t_detect"] is None or inst["t_onset"] is None else round(inst["t_detect"] - inst["t_onset"], 1),
                "reaction": inst["reaction"], "expect": spec["expect"], "ok_s": spec["ok_s"], "grade": inst["grade"], "grade_text": inst["grade_text"],
                "events": list(inst["events"]), "retries": inst["retries"]}

    def state(self) -> dict:
        with self.lock:
            return {"t": round(self.t, 1), "speed": self.speed, "sensitivity": self.sensitivity, "monitors": dict(self.monitors),
                    "active": [self._view(i) for i in self.items], "history": list(self.history), "cam_modes": self.cam_modes(),
                    "time_factor": round(self.time_factor(), 2), "grades": GRADES, "realism": self.realism,
                    "false_alarms": {"n": self.false_n, "down_s": round(self.false_down), "log": self.false_log[:20]}, "sensors": SENSORS, "categories": CATEGORIES}
