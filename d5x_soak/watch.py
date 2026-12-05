# SPDX-License-Identifier: AGPL-3.0-or-later
"""Überwachung eines Phantom-Drucks: Fehlererkennung wie Obico, Kontrolle der ersten Schicht, Zeitraffer.

Alles Simulation: Die Bilder kommen aus den gerechneten Kameras, die Urteile aus dem Sensormodell der Fehlersimulation.
Es ist weder ein Obico-Server noch eine Bildauswertung angeschlossen.
"""
from __future__ import annotations

import io
import json
import re
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

from .fault_catalog import CATALOG

SETTINGS = {"obico": True, "obico_pause": True, "first_layer": True, "first_layer_pause": True, "timelapse": True}
MAX_FRAMES = 360                       # more: every second picture goes, the interval doubles
MAX_JOBS = 12
WIDTH = 640
PICTURE_TIMEOUT = 20.0
FIRST_LAYER_FAULTS = ("first_layer", "nozzle_scratch", "part_detach", "warp_corner", "spaghetti", "nozzle_clog", "under_extrusion", "nozzle_blob")
SAFE_ID = re.compile(r"^[0-9]{8}_[0-9]{6}(_[0-9]+)?$")


def camera_view(items: list[dict]) -> tuple[float, str | None]:
    """(0..1 how sure a camera AI would be that something is wrong, name of the case) from the running faults."""
    best, name = 0.0, None
    for i in items:
        det = next((d for d in CATALOG[i["id"]]["det"] if d["sensor"] == "cam_ai"), None)
        if det is None or i["t_onset"] is None or i["state"] in ("pending", "armed", "resolved", "finished"):
            continue
        if i["detected_by"] == "cam_ai":
            score = 0.95
        else:                                                     # grows while the fault becomes visible
            score = min(0.65, max(0.0, i["progress"] / max(det["at"], 0.05) - 0.4))
        if score > best:
            best, name = score, i["name"]
    return round(best, 2), name


def small_jpeg(data: bytes) -> bytes:
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(data)).convert("RGB")
        if im.width > WIDTH:
            im = im.resize((WIDTH, round(im.height * WIDTH / im.width)))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=82)
        return out.getvalue()
    except Exception:                                             # no Pillow or a broken picture: keep it as it is
        return data


class Watch:
    def __init__(self, hub, feeds, data: Path):
        self.hub, self.feeds = hub, feeds
        self.dir = Path(data) / "d5x_watch"
        self.lock = threading.RLock()
        self.settings = dict(SETTINGS)
        try:
            saved = json.loads((self.dir / "settings.json").read_text(encoding="utf-8"))
            self.settings.update({k: bool(v) for k, v in saved.items() if k in SETTINGS})
        except (OSError, ValueError, AttributeError):
            pass
        self.events: list[dict] = []
        self.first: dict | None = None                # result of the first layer check of the current or last print
        self.rec: dict | None = None                  # the running recording
        self.wait: list[dict] = []                    # pictures asked for
        self._seen: set[int] = set()
        self._job = None
        self._layer = 0
        self._t = 0.0
        self._apply()

    # ------------------------------------------------------------------ settings
    def _apply(self):
        e = self.hub.faults
        e.monitors["cam_ai"] = self.settings["obico"]
        e.camera_warns_only = not self.settings["obico_pause"]

    def configure(self, body: dict) -> dict:
        with self.lock:
            changed = {k: bool(v) for k, v in body.items() if k in SETTINGS}
            if changed:
                self.settings.update(changed)
                self.dir.mkdir(parents=True, exist_ok=True)
                (self.dir / "settings.json").write_text(json.dumps(self.settings), encoding="utf-8")
                if "obico" in changed or "obico_pause" in changed:
                    self._apply()
            return self.state()

    # ------------------------------------------------------------------ clock
    def tick(self):
        now = time.time()
        if now - self._t < 0.25:
            return
        self._t = now
        with self.lock:
            self._detections()
            self._print(now)
            self._pictures(now)

    def _detections(self):
        for i in list(self.hub.faults.items):
            if i["detected_by"] == "cam_ai" and i["iid"] not in self._seen:
                self._seen.add(i["iid"])
                self.events.insert(0, {"time": round(time.time(), 1), "name": i["name"],
                                       "action": "Druck pausiert" if self.settings["obico_pause"] else "nur gemeldet"})
                del self.events[30:]

    def _print(self, now: float):
        ph, pr = self.hub.ph, self.hub.pr
        job = ph.current
        if job is not self._job:
            self._finish()
            self._job, self._layer = job, 0
            if job is not None:
                self.first = None
        if job is None:
            return
        with pr.lock:
            pl, printing = pr.player, pr.print_state == "printing"
            sample = pl.tl.at(pl.now()) if pl and printing else None
        m = re.search(r"Schicht (\d+)(?:/(\d+))?", sample["step"]["label"]) if sample and sample.get("step") else None
        if self.first and self.first["state"] == "läuft":
            for i in list(self.hub.faults.items):
                if i["id"] in FIRST_LAYER_FAULTS and i["t_onset"] is not None and i["progress"] > 0.15 and i["name"] not in self.first["faults"]:
                    self.first["faults"].append(i["name"])
            if self.hub.paused() and self.first["faults"]:    # stopped within the first layer: judge it now
                self._judge()
        if not m or self.hub.paused():
            return
        layer = int(m.group(1))
        job["layer"] = layer                                  # shown while parked, also if no page asked before
        if m.group(2):
            job["layers"] = int(m.group(2))
        if layer == 1:
            if self.settings["first_layer"] or self.settings["timelapse"]:
                self.feeds.want()                             # the cameras are warm when the picture is due
            if self.settings["first_layer"] and self.first is None:
                self.first = {"state": "läuft", "job": job["name"], "faults": []}
        if layer == self._layer:
            return
        self._layer = layer
        if layer >= 2 and self.first and self.first["state"] == "läuft":
            self._judge()
        if self.settings["timelapse"]:
            if self.rec is None:
                self._new_recording(job)
            if (layer - 1) % self.rec["every"] == 0 and not any(w["kind"] == "frame" for w in self.wait):
                self._ask("K1", "frame", now)

    def _judge(self):
        bad = self.first["faults"]
        self.first.update(state="auffällig" if bad else "in Ordnung", time=round(time.time(), 1), picture=None,
                          text=("Auffällig: " + ", ".join(bad)) if bad else "Keine Auffälligkeit nach der ersten Schicht.")
        self._ask("K3", "first", time.time())
        self.hub.log(("!! " if bad else "// ") + "Erste Schicht (Simulation): " + self.first["text"])
        run = self.hub.training.live                      # a test run pauses and resumes by its own faults
        if bad and self.settings["first_layer_pause"] and not self.hub.paused() and not (run and run.active):
            self.hub.message = "Erste Schicht prüfen"
            self.hub.pause()
            self.first["paused"] = True

    # ------------------------------------------------------------------ pictures
    def _ask(self, cam: str, kind: str, now: float):
        self.feeds.want()
        old = self.feeds.frames.get(cam)
        self.wait.append({"cam": cam, "kind": kind, "since": now, "n": old[2] if old else 0})

    def _pictures(self, now: float):
        for w in list(self.wait):
            self.feeds.want()
            f = self.feeds.frames.get(w["cam"])
            if f and f[2] > w["n"] and f[1] >= w["since"]:
                self.wait.remove(w)
                self._store(w["kind"], small_jpeg(f[0]))
            elif now - w["since"] > PICTURE_TIMEOUT:
                self.wait.remove(w)

    def _store(self, kind: str, data: bytes):
        self.dir.mkdir(parents=True, exist_ok=True)
        if kind == "first":
            (self.dir / "erste_schicht.jpg").write_bytes(data)
            if self.first:
                self.first["picture"] = f"/phantom/watch/first.jpg?t={int(time.time())}"
            return
        r = self.rec
        if r is None:
            return
        folder = self.dir / r["id"]
        folder.mkdir(parents=True, exist_ok=True)
        r["last"] += 1
        (folder / f"{r['last']:06d}.jpg").write_bytes(data)
        files = sorted(folder.glob("*.jpg"))
        if len(files) > MAX_FRAMES:
            for p in files[1::2]:
                p.unlink(missing_ok=True)
            r["every"] *= 2
        r["frames"] = len(list(folder.glob("*.jpg")))
        self._meta(r)

    def _meta(self, r: dict):
        (self.dir / r["id"] / "info.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")

    def _new_recording(self, job: dict):
        stamp = datetime.now()
        rid, k = stamp.strftime("%Y%m%d_%H%M%S"), 1
        while (self.dir / rid).exists():
            k += 1
            rid = f"{stamp:%Y%m%d_%H%M%S}_{k}"
        self.rec = {"id": rid, "name": job["name"], "when": stamp.isoformat(timespec="seconds"), "frames": 0, "last": 0, "every": 1}
        # only our own numbered recordings are tidied up
        old = sorted(p for p in self.dir.glob("*") if p.is_dir() and SAFE_ID.match(p.name))
        for p in old[:max(0, len(old) - MAX_JOBS + 1)]:
            shutil.rmtree(p, ignore_errors=True)

    def _finish(self):
        self.rec = None
        self.wait = [w for w in self.wait if w["kind"] != "frame"]
        if self.first and self.first["state"] == "läuft":
            self.first = None

    # ------------------------------------------------------------------ for the page
    def recordings(self) -> list[dict]:
        out = []
        for p in sorted(self.dir.glob("*/info.json"), reverse=True) if self.dir.is_dir() else []:
            try:
                r = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            out.append({"id": r["id"], "name": r["name"], "when": r["when"], "frames": r["frames"],
                        "active": bool(self.rec and self.rec["id"] == r["id"])})
        return out

    def frames(self, rid: str) -> list[str]:
        if not SAFE_ID.match(rid) or not (self.dir / rid).is_dir():
            raise KeyError(rid)
        return [p.name for p in sorted((self.dir / rid).glob("*.jpg"))]

    def picture(self, rid: str, name: str) -> bytes:
        if name not in self.frames(rid):
            raise KeyError(name)
        return (self.dir / rid / name).read_bytes()

    def state(self) -> dict:
        with self.lock:
            e = self.hub.faults
            enabled = e.monitors["cam_ai"]                    # the single faults page switches the same sensor
            score, what = camera_view(list(e.items))
            blind = {c for c, m in e.cam_modes().items() if m in ("dark", "freeze")}
            if not enabled:
                level, score, text = "aus", 0.0, "Fehlererkennung ist ausgeschaltet."
            elif {"K1", "K2", "K3"} <= blind:
                level, text = "blind", "Keine Kamera liefert ein brauchbares Bild."
            elif score >= 0.7:
                level, text = "fehler", f"Fehler erkannt: {what}"
            elif score >= 0.3:
                level, text = "verdacht", f"Verdacht: {what}"
            else:
                level, text = "ok", "Alles unauffällig." if self.hub._printing() else "Wartet auf einen Druck."
            return {"simulated": True, "settings": dict(self.settings, obico=enabled),
                    "obico": {"level": level, "score": score, "text": text, "blind": sorted(blind), "events": list(self.events[:8])},
                    "first_layer": dict(self.first) if self.first else None, "recordings": self.recordings()}
