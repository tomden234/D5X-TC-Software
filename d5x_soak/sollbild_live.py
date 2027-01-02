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
from .sollbild_seite import Side


class Monitor(threading.Thread):
    def __init__(self, hub, feeds, cam: dict, kin, gdir: Path, clock=time.time):
        """clock: seconds for the watchdog. The test bench gives the print time instead and calls step() itself."""
        super().__init__(daemon=True)
        from d5x_twin.kinematics import Hexapod

        self.hub, self.feeds, self.gdir, self.clock = hub, feeds, Path(gdir), clock
        self.cid, self.cam = cam["id"], sb.Camera(cam, (1280, 720))
        self.hexa = Hexapod(kin.m)
        self.hull = json.loads((Path(__file__).with_name("firmware") / sb.HEAD_HULL).read_text(encoding="utf-8"))["points"]
        self.bed = sb.bed_mask(self.cam)
        env = lambda k, d: float(os.environ.get(k, d))
        self.guard = sb.Guard(self._pause, self._warn, timeout=env("D5X_SOLLBILD_WARN_S", 30), pause_after=env("D5X_SOLLBILD_PAUSE_S", 120),
                              warn_layers=int(env("D5X_SOLLBILD_WARN_LAGEN", 2)), pause_layers=int(env("D5X_SOLLBILD_PAUSE_LAGEN", 3)))
        # K3 looks flat over the plate: nozzle, height of the parts, corners, threads. D5X_SOLLBILD_SEITE= (empty) turns it off
        self.sides = [Side(self.cid, self.cam, self.hull, self.hexa)]
        flat = os.environ.get("D5X_SOLLBILD_SEITE", "K3")
        for i, cid in enumerate(c for c in flat.split(",") if c and c != self.cid):      # the first one watches the nozzle too
            from .phantom import camera_list

            self.sides.append(Side(cid, sb.Camera(next(c for c in camera_list(kin.m.raw) if c["id"] == cid), (1280, 720)), self.hull, self.hexa, nozzle=i == 0))
        self._job = None
        self.info: dict = {}
        self._reset(None)

    def _reset(self, job):
        self._job = job
        self.outlines, self.scene = sb.PartMonitor(), None
        for side in self.sides:
            side.reset({}, sb.Part("DRUCK"))
        self.parts, self.loose, self.soll, self.soll_layer = {}, sb.Part("DRUCK"), {}, None
        self.seen, self.last_jpeg, self.last_head, self.moved, self.why = -1, None, None, False, "kein Kamerabild"
        self.halted, self.told_full, self.accepted = False, False, set()
        self.grain = None                                # of the first picture
        self.beat = self.clock()
        self.guard.stopped = self.guard.out = False
        self.guard.last = self.guard.last_layer = None
        if job is None:
            return                                   # keep the result of the last print
        self.info = {"job": job["name"], "layer": 0, "pictures": 0, "found": None, "found_layer": None, "warnings": [], "error": None,
                     "per_layer": {}}            # judged pictures per print layer (rate check of the camera feed)
        self.parts, self.loose = sb.parse_file((self.gdir / job["name"]).read_text(encoding="utf-8", errors="replace"))
        for side in self.sides:
            side.reset(self.parts, self.loose)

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
                self._blind(self.info["error"])
                time.sleep(2.0)

    def _printing(self) -> tuple[bool, int]:
        job = self.hub.ph.current
        return self.hub.pr.print_state == "printing" and not self.hub.paused(), int((job or {}).get("layer") or 0)

    def _blind(self, why: str):
        """The check itself failed: that counts as a picture that could not be judged."""
        printing, layer = self._printing()
        self.guard.tick(self.clock(), False, printing, layer, why)

    def watch(self):
        """Called by the hub's clock, not by this thread: a check that hangs or has died must not go unnoticed."""
        if self._job is None or self.hub.ph.current is not self._job:
            return
        if self.clock() - self.beat > 5.0 or not self.is_alive():
            self._blind("Erkennung antwortet nicht")

    def _head(self):
        """Where the printer itself says the head is (the position sent with the picture stands still with a hanging camera)."""
        player = getattr(self.hub.pr, "player", None)
        return None if player is None else [float(v) for v in player.tl.at(player.now())["p"][:3]]

    def _resumed(self):
        """The user looked and went on: what was found counts as accepted, and the check works on for the rest of the print."""
        self.halted = False
        self.guard.stopped = self.guard.out = False
        self.guard.last = self.guard.last_layer = None
        if self.scene is not None:
            self.accepted |= self.scene.accept()
        self.accepted |= self.outlines.failed
        for side in self.sides:
            self.accepted |= side.accept()

    def step(self):
        self.beat = self.clock()
        job = self.hub.ph.current
        if job is not self._job:
            self._reset(job)
        if job is None:
            return
        printing, layer = self._printing()
        self.info["layer"] = layer
        if self.hub.paused():
            self.halted = True
        elif self.halted and printing:
            self._resumed()
        want = getattr(self.feeds, "want_cam", None)       # only this camera: the renderer then draws it every slot
        for side in self.sides:
            want(side.cid) if want else self.feeds.want()
        for side in self.sides:
            self._side(side, layer, printing)
        judged = False
        frame = self.feeds.frames.get(self.cid)
        tcp = [float(v) for v in (self.feeds.tcp.get(self.cid) or "").split(",") if v]
        if frame and tcp and frame[2] != self.seen and (printing or self.scene is None):
            self.seen = frame[2]
            head = (*(self._head() or (self.clock(),)), layer * 10.0)          # without a player only the time tells: it always moves
            if frame[0] == self.last_jpeg:                 # the same bytes twice: normal while the head waits (heating), else the camera hangs
                # once moved is moved: every layer the head comes back to the same places
                self.moved |= max(abs(p - q) for p, q in zip(head, self.last_head)) >= 1.0
                judged = not self.moved and self.scene is not None and self.scene.usable
                self.why = "Kamerabild steht"
            else:
                self.last_jpeg, self.last_head, self.moved = frame[0], head, False
                judged = self._picture(frame[0], tcp, layer, printing)
            if judged:
                self.why = "kein Kamerabild"
                pl = self.info.setdefault("per_layer", {})
                pl[layer] = pl.get(layer, 0) + 1
        # ticked every round (also without a new picture): the watchdog counts blind seconds and blind layers
        self.guard.tick(self.clock(), judged, printing, layer, self.why)

    def _skip(self) -> set[str]:
        """Skipped parts stop growing, their expected picture does not: they are not judged any more."""
        return self.accepted | {e["name"] for e in getattr(self.hub, "excluded", ())}

    def _side(self, side: Side, layer: int, printing: bool):
        """The checks close to the parts and at the nozzle. They add findings; the watchdog hangs on the main camera alone."""
        frame = self.feeds.frames.get(side.cid)
        tcp = [float(v) for v in (self.feeds.tcp.get(side.cid) or "").split(",") if v]
        if frame and tcp and frame[2] != side.seen and (printing or side.scene is None):
            side.seen = frame[2]
            rgb = np.array(Image.open(io.BytesIO(frame[0])).convert("RGB").resize((side.cam.w, side.cam.h), Image.BILINEAR))
            player = getattr(self.hub.pr, "player", None)
            tool = int(player.tl.at(player.now()).get("tool", -1)) if player else int(getattr(self.hub.pr, "carried", 0) or 0)
            found = side.picture(rgb, tcp, layer, tool, printing, self._skip())
            if found:
                self.guard.found(more=found)
        if printing and layer - side.judged >= self.guard.pause_layers and side.cid != self.cid and not side.told:
            side.told = True
            self._warn(f"Kamera {side.cid} fällt aus ({side.why}): Düse und Höhe der Teile werden nicht geprüft")

    def _picture(self, jpeg: bytes, tcp: list, layer: int, printing: bool) -> bool:
        """-> could this picture be judged?"""
        cam = self.cam
        rgb = np.array(Image.open(io.BytesIO(jpeg)).convert("RGB").resize((cam.w, cam.h), Image.BILINEAR))
        grain = sb.grain(rgb)
        self.grain = self.grain or max(grain, 0.05)
        if grain > sb.NOISY * self.grain:                   # the watchdog warns, then pauses
            self.why = "Kamerabild verrauscht, Linse und Kabel prüfen"
            return False
        k = self.hexa.ik(tcp)
        hidden = sb.head_mask(cam, self.hull, tcp, arms=list(zip(k.Bw, k.top)))
        if self.scene is None:
            if layer > 1:
                self.why = "kein Bild der leeren Platte"
                return False
            self.scene = sb.SceneMonitor(rgb, hidden, self.bed)      # plate still (almost) empty: the reference picture
            return True
        if not printing:
            return False
        done = layer - 1                                   # the layer being printed is not complete yet
        if done != self.soll_layer:
            self.soll, self.soll_layer = sb.expected(cam, self.parts, max(done, 1)), done
            self.beside = sb.part_mask(cam, self.loose, max(done, 1))
        # begun: an open infill without a bottom lets the plate show through at first
        gone, px = self.scene.add(rgb, self.soll, hidden, self.beside, begun=done >= 6)
        self.info["pictures"] += 1
        if not self.scene.usable:
            self.why = self.scene.why
            if self.scene.full and not self.told_full:     # the camera is fine, but there is nothing to compare: say so, do not stop
                self.told_full = True
                self._warn("Der Druck füllt die Platte: die Fehlererkennung kann nichts vergleichen")
            return self.scene.full
        self.outlines.add(rgb, self.soll, hidden, done, light=self.scene.light)
        skip = self._skip()
        lost = {n for n in self.outlines.failed if n in self.soll and not self.scene.vouches(n)}
        self.guard.found(lost - skip, px, gone - skip)
        return True
