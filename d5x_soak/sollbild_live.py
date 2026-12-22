# SPDX-License-Identifier: AGPL-3.0-or-later
"""Soll-Bild am laufenden Phantom-Drucker: prüft die Kamerabilder während des Drucks und pausiert bei einem Fund.

Nur aktiv mit D5X_SOLLBILD=1. Simulation: die Bilder kommen aus den gerechneten Twin-Kameras, die Kopfposition
jedes Bildes meldet der Renderer mit (am echten Drucker: Zeitstempel gegen das Bewegungsprotokoll).
"""
from __future__ import annotations

import io
import json
import os
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image

from . import sollbild as sb


class Monitor(threading.Thread):
    def __init__(self, hub, feeds, cam: dict, kin, gdir: Path, clock=time.time):
        """clock: seconds for the watchdog. The test bench gives the print time instead and calls step() itself."""
        super().__init__(daemon=True)
        from d5x_twin.kinematics import Hexapod

        self.hub, self.feeds, self.gdir, self.clock = hub, feeds, Path(gdir), clock
        self.cid, self.cam = cam["id"], sb.Camera(cam, (1280, 720))
        self.hexa = Hexapod(kin.m)
        self.hull = json.loads((Path(__file__).with_name("firmware") / "head_hull_v15.json").read_text(encoding="utf-8"))["points"]
        self.bed = sb.bed_mask(self.cam)
        env = lambda k, d: float(os.environ.get(k, d))
        self.guard = sb.Guard(self._pause, self._warn, timeout=env("D5X_SOLLBILD_WARN_S", 30), pause_after=env("D5X_SOLLBILD_PAUSE_S", 120),
                              warn_layers=int(env("D5X_SOLLBILD_WARN_LAGEN", 2)), pause_layers=int(env("D5X_SOLLBILD_PAUSE_LAGEN", 3)))
        self._job = None
        self.info: dict = {}
        self._reset(None)

    def _reset(self, job):
        self._job = job
        self.outlines, self.foreign = sb.PartMonitor(), sb.ForeignMonitor()
        self.parts, self.soll, self.soll_layer, self.empty, self.seen = {}, {}, None, None, -1
        self.guard.stopped = self.guard.out = False
        self.guard.last = self.guard.last_layer = None
        if job is None:
            return                                   # keep the result of the last print
        self.info = {"job": job["name"], "layer": 0, "pictures": 0, "found": None, "found_layer": None, "warnings": [], "error": None,
                     "per_layer": {}}            # judged pictures per print layer (rate check of the camera feed)
        self.parts = sb.parse_gcode((self.gdir / job["name"]).read_text(encoding="utf-8", errors="replace"))

    def _pause(self, reason: str):
        self.info.update(found=reason, found_layer=self.info.get("layer"))
        self.hub.fault_msg = self.hub.message = "Soll-Bild: " + reason
        self.hub.log("!! Soll-Bild (Simulation): " + reason)
        self.hub.pause()

    def _warn(self, text: str):
        self.info.setdefault("warnings", []).append(text)
        self.hub.log("!! " + text)

    def run(self):
        while True:
            time.sleep(0.2)
            try:
                self.step()
            except Exception as err:                       # never take the printer down
                self.info["error"] = f"{type(err).__name__}: {err}"[:300]
                time.sleep(2.0)

    def step(self):
        job = self.hub.ph.current
        if job is not self._job:
            self._reset(job)
        if job is None:
            return
        printing = self.hub.pr.print_state == "printing" and not self.hub.paused()
        layer = int(job.get("layer") or 0)
        self.info["layer"] = layer
        want = getattr(self.feeds, "want_cam", None)       # only this camera: the renderer then draws it every slot
        want(self.cid) if want else self.feeds.want()
        judged = layer <= self.outlines.skip_layers + 1    # nothing to judge yet is not a failure
        frame = self.feeds.frames.get(self.cid)
        tcp = [float(v) for v in (self.feeds.tcp.get(self.cid) or "").split(",") if v]
        if frame and tcp and frame[2] != self.seen and (printing or self.empty is None):
            self.seen = frame[2]
            scored = self._picture(frame[0], tcp, layer, printing)
            if scored:
                pl = self.info.setdefault("per_layer", {})
                pl[layer] = pl.get(layer, 0) + 1
            judged = scored or judged
        # ticked every round (also without a new picture): the watchdog counts blind seconds and blind layers
        self.guard.tick(self.clock(), judged, printing, layer)

    def _picture(self, jpeg: bytes, tcp: list, layer: int, printing: bool) -> bool:
        cam = self.cam
        rgb = np.array(Image.open(io.BytesIO(jpeg)).convert("RGB").resize((cam.w, cam.h), Image.BILINEAR))
        k = self.hexa.ik(tcp)
        hidden = sb.head_mask(cam, self.hull, tcp, arms=list(zip(k.Bw, k.top)))
        if self.empty is None:
            if layer <= 1:                                 # plate still (almost) empty: the reference picture
                self.empty = (rgb, hidden)
            return False
        done = layer - 1                                   # the layer being printed is not complete yet
        if not printing or done < 1:
            return False
        if done != self.soll_layer:
            self.soll, self.soll_layer = sb.expected(cam, self.parts, done), done
        empty, empty_hidden = self.empty
        allowed = sb.grow(np.logical_or.reduce([m for m, _ in self.soll.values()]), 8)
        near = sb.grow(sb.edges(rgb), 2)                   # once per picture (was computed twice)
        judged = any(sb.outline_score(near, line, hidden) is not None for _, line in self.soll.values())
        new = self.outlines.add(rgb, self.soll, hidden, done, near=near)
        blocked = hidden | empty_hidden
        px = self.foreign.add(sb.foreign_mask(rgb, empty, allowed, blocked, self.bed), blocked)
        self.info["pictures"] += 1
        self.guard.found(new, px)
        return judged
