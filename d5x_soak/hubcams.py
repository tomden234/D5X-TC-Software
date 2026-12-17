# SPDX-License-Identifier: AGPL-3.0-or-later
"""Camera calibration of the four cameras K1-K4 for the hub: /d5x/cameras, on top of d5x_camera (AP14).

SIMULATION: the 3D scene behind the live pictures has no calibration boards. The boards pictures are therefore
computed by AP14's ray caster (d5x_camera.render) for a "true" camera that sits a little beside the CAD pose; the
AP14 detection and solvers then really run on those pictures and have to find that pose again. The live picture of
the camera is only used for the image check of the first step."""
from __future__ import annotations

import math
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from d5x_camera import cad, calib, render, store

SIZE = (1280, 720)
LENS_PICTURES = 14
DIST = np.array([-0.10, 0.02, 0.0008, -0.0006, 0.0])
# how far the simulated "true" camera is off its CAD pose: shift mm, tilt deg down, roll deg
OFFSET = {"K1": ((7.0, -5.0, 9.0), 1.4, 0.8), "K2": ((-6.0, 4.0, 5.0), -1.1, -0.6), "K3": ((4.0, 3.0, 3.0), 0.9, 0.5),
          "K4": ((-5.0, 6.0, 4.0), 1.2, -0.7)}
# assumed places of the AP14 boards (d5x_camera/targets.py) for each camera, machine frame, mm
BOARDS = {
    "K1": {"bett": {"board": "A3", "origin": [-157.5, 50.0, 0.0], "x_axis": [1, 0, 0], "y_axis": [0, -1, 0],
                    "where": "Tafel A3 flach auf das Bett, Hinterkante 50 mm vor der Bettmitte, lange Seite entlang X"},
           "bett_vorn": {"board": "A4", "origin": [-125.0, 230.0, 0.0], "x_axis": [1, 0, 0], "y_axis": [0, -1, 0],
                         "where": "Tafel A4 flach davor auf die Kameraseite des Betts"}},
    # K2 since 09.12.2026 at tower B (front right), looking down at the bed
    "K2": {"bett": {"board": "A3", "origin": [-180.0, 120.0, 0.0], "x_axis": [1, 0, 0], "y_axis": [0, -1, 0],
                    "where": "Tafel A3 flach auf das Bett, hintere Hälfte, lange Seite entlang X"},
           "bett_vorn": {"board": "A4", "origin": [-60.0, -40.0, 0.0], "x_axis": [1, 0, 0], "y_axis": [0, -1, 0],
                         "where": "Tafel A4 flach auf die vordere Bettseite, zur Kamera K2 hin"}},
    "K3": {"stehend": {"board": "A4", "origin": [125.0, 0.0, 182.0], "x_axis": [-1, 0, 0], "y_axis": [0, 0, -1],
                       "where": "Tafel A4 aufrecht in die Bettmitte stellen, Druckseite zur Kamera K3"}},
    # K4 (new 09.12.2026) at the left end of the dock row, looking along it
    "K4": {"dock": {"board": "A4", "origin": [-100.0, -100.0, 650.0], "x_axis": [0, -1, 0], "y_axis": [0, 0, -1],
                    "where": "Tafel A4 aufrecht zwischen T1 und T2 in die Dockreihe halten, Druckseite nach links zur Kamera K4"}},
}
STEPS = (
    ("Livebild prüfen", "Helligkeit, Schärfe und Verdeckung des aktuellen Kamerabilds."),
    ("Linse vermessen", f"Die kleine Tafel A4 in {LENS_PICTURES} Lagen vor die Kamera halten (Simulation: die Aufnahmen werden berechnet)."),
    ("Lage vermessen", "Die Tafeln an ihre Plätze legen; die Kamera bestimmt daraus ihre Lage."),
    ("Speichern", "Ergebnis sichern."),
)


class Cancelled(Exception):
    pass


def nominal(c: dict) -> dict:
    """CAD v15 pose of one camera (entry of phantom.camera_list) in the form of d5x_camera.cad.nominal()."""
    pos, tgt = np.array(c["pos"], float), np.array(c["target"], float)
    d = tgt - pos
    flat = math.hypot(float(d[0]), float(d[1]))
    look = [float(d[0]) / flat, float(d[1]) / flat]
    down = math.degrees(math.atan2(-float(d[2]), flat))
    R = cad.rotation(look, down)
    return {"K": cad.K_from_fov(SIZE, c["hfov"]), "dist": np.zeros(5), "R": R, "t": -R @ pos, "C": pos, "size": SIZE,
            "nominal": {"look": look, "down_deg": down}}


def true_camera(c: dict) -> dict:
    """The simulated real camera: a little beside the CAD pose, with a lens of its own."""
    n = nominal(c)
    shift, tilt, roll = OFFSET[c["id"]]
    R = cad.rotation(n["nominal"]["look"], n["nominal"]["down_deg"] + tilt, roll)
    C = n["C"] + np.array(shift)
    # The overhead camera sees the bed from over a metre away. Its small projected
    # targets need finer sampling in the simulated images for a stable pose fit.
    size = (2560, 1440) if c["id"] == "K1" else SIZE
    return {"K": cad.K_from_fov(size, c["hfov"] * 1.012), "dist": DIST, "R": R, "t": -R @ C, "C": C, "size": size}


class CameraCalibration:
    def __init__(self, cams: list[dict], data: Path, feeds, hub):
        self.cams = {c["id"]: c for c in cams}
        self.data, self.feeds, self.hub = Path(data), feeds, hub
        self.store = store.Cameras(self.data / "d5x_cameras.json")
        self.lock = threading.RLock()
        self.run: dict[str, dict] = {}
        hub.on_stop.append(self.cancel_all)

    # ------------------------------------------------------------------ views
    def saved(self, cid: str) -> dict:
        return self.store.get(cid)

    def overview(self, base: str) -> list[dict]:
        out = []
        for cid, c in self.cams.items():
            d = self.saved(cid)
            out.append({"id": cid, "role": c["role"], "snapshot": f"{base}/webcam/{cid}/snapshot", "stream": f"{base}/webcam/{cid}/stream",
                        "calibrated": bool(d.get("result")), "time": d.get("time"), "error_px": d.get("error_px"),
                        "summary": d.get("summary") or "Noch nicht kalibriert", "simulated": True})
        return out

    def state(self, cid: str, base: str = "") -> dict:
        with self.lock:
            r = self.run.get(cid)
            if r is None:
                d = self.saved(cid)
                done = bool(d.get("result"))
                r = {"state": "done" if done else "idle", "n": len(STEPS) if done else 0, "progress": 1.0 if done else 0.0, "waiting": False,
                     "result": d.get("result"), "message": d.get("summary") or "Noch nicht kalibriert. Auf „Start“ drücken."}
            n = r["n"]
            result = dict(r["result"]) if r["result"] else None
            if result and result.get("image"):
                result["image"] = base + result["image"]
            return {"id": cid, "state": r["state"], "step": STEPS[min(n, len(STEPS) - 1)][0] if r["state"] != "idle" else "",
                    "progress": round(r["progress"], 3), "waiting": r["waiting"], "simulated": True,
                    "steps": [{"title": t, "text": self._step_text(cid, i, x), "done": i < n} for i, (t, x) in enumerate(STEPS)],
                    "result": result, "message": r["message"]}

    def _step_text(self, cid: str, i: int, text: str) -> str:
        if i != 2:
            return text
        return ". ".join(b["where"] for b in BOARDS[cid].values()) + " (Plätze angenommen; Simulation: die Aufnahme wird berechnet)."

    # ------------------------------------------------------------------ actions
    def action(self, cid: str, what: str):
        """Returns an error text if the action is not possible now."""
        with self.lock:
            r = self.run.get(cid)
            if what == "start":
                if self.hub.pr.print_state == "printing":
                    return "Während eines Drucks können keine Tafeln aufs Bett: erst nach dem Druck kalibrieren."
                if self.hub.pr.klippy_state != "ready":
                    return "Printer is shutdown"
                if r and r["state"] == "running":
                    return None
                r = {"state": "running", "n": 0, "progress": 0.02, "waiting": False, "result": None, "message": "Livebild wird geholt ...",
                     "stop": threading.Event(), "lens": None, "checks": None}
                self.run[cid] = r
                self._spawn(cid, r, self._check_picture)
            elif what == "next":
                if r and r["state"] == "running" and r["waiting"]:
                    r["waiting"] = False
                    self._spawn(cid, r, self._lens if r["n"] == 1 else self._pose)
                elif not r or r["state"] != "running":
                    return "Es läuft keine Kalibrierung: erst „Start“."
            elif what == "cancel":
                if r and r["state"] == "running":
                    r["stop"].set()
                    self.run.pop(cid)
            elif what == "reset":
                if r and r.get("stop"):
                    r["stop"].set()
                self.run.pop(cid, None)
                if self.store.d["cameras"].pop(cid, None) is not None:
                    self._write()
            else:
                return "action muss start, next, cancel oder reset sein"
        return None

    def cancel_all(self, why: str = ""):
        with self.lock:
            for r in self.run.values():
                if r["state"] == "running":
                    r["stop"].set()
                    r.update(state="failed", waiting=False, message=f"Abgebrochen: {why}")

    def _write(self):
        self.store.path.parent.mkdir(parents=True, exist_ok=True)
        import json

        self.store.path.write_text(json.dumps(self.store.d, indent=1, ensure_ascii=False), encoding="utf-8")

    def _spawn(self, cid, r, work):
        def go():
            try:
                work(cid, r)
            except Cancelled:
                pass
            except Exception as e:                        # shown in the page, never a crash
                self._set(r, state="failed", waiting=False, message=f"Fehlgeschlagen: {type(e).__name__}: {e}"[:300])

        threading.Thread(target=go, daemon=True).start()

    def _set(self, r, **kw):
        with self.lock:
            if r["stop"].is_set():
                raise Cancelled
            r.update(kw)

    # ------------------------------------------------------------------ steps
    def _check_picture(self, cid, r):
        end = time.time() + 15.0
        while not self.feeds.fresh(cid) and time.time() < end:
            if r["stop"].is_set():
                raise Cancelled
            self.feeds.want()
            time.sleep(0.1)
        f = self.feeds.fresh(cid)
        if f:
            img = cv2.imdecode(np.frombuffer(f[0], np.uint8), cv2.IMREAD_COLOR)
            q = calib.image_quality(img)
            r["checks"] = q["checks"]
            bad = [c["name"] for c in q["checks"] if not c["ok"]]
            note = "Livebild (3D-Simulation) geprüft: " + ("in Ordnung." if not bad else "auffällig bei " + ", ".join(bad) + ".")
        else:
            r["checks"] = None
            note = "Kein Livebild erhalten, Bildprüfung übersprungen."
        self._set(r, n=1, progress=0.15, waiting=True, message=note + " Tafel A4 bereitlegen, dann „Weiter“.")

    def _lens(self, cid, r):
        self._set(r, progress=0.17, message="Aufnahmen der Tafel werden berechnet (Simulation) ...")
        true = true_camera(self.cams[cid])

        def step(k):
            self._set(r, progress=0.17 + 0.5 * k / LENS_PICTURES, message=f"Linse: Aufnahme {k} von {LENS_PICTURES} (Simulation)")

        pictures = render.calibration_set(true, n=LENS_PICTURES, seed=3, on_picture=step)
        self._set(r, progress=0.68, message="Linse wird berechnet ...")
        lens = calib.intrinsics(pictures)
        if not lens["ok"]:
            self._set(r, state="failed", message="Linse nicht bestimmbar: " + lens["reason"])
            return
        where = " ".join(b["where"] + "." for b in BOARDS[cid].values())
        self._set(r, n=2, progress=0.75, waiting=True, lens=lens,
                  message=f"Linse bestimmt (Rest {lens['rms_px']:.2f} px aus {lens['used']} Aufnahmen, Simulation). {where} Dann „Weiter“.")

    def _pose(self, cid, r):
        self._set(r, progress=0.78, message="Aufnahme der Tafeln wird berechnet (Simulation) ...")
        c, lens = self.cams[cid], r["lens"]
        true, ref = true_camera(c), nominal(c)
        picture = render.picture(true, BOARDS[cid], seed=11)
        self._set(r, progress=0.88, message="Lage wird berechnet ...")
        pose = calib.extrinsics(picture, cid, lens["K"], lens["dist"], {"boards": BOARDS[cid]}, ref)
        if not pose["ok"]:
            self._set(r, state="failed", message="Lage nicht bestimmbar: " + pose.get("reason", ""))
            return
        shown = cv2.cvtColor(picture, cv2.COLOR_GRAY2BGR)
        for t in BOARDS[cid].values():
            pts, _ = calib.detect(picture, t["board"])
            for x, y in pts:
                cv2.circle(shown, (int(round(x)), int(round(y))), 4, (40, 220, 40), 1, cv2.LINE_AA)
        cv2.putText(shown, f"{cid} SIMULATION (berechnete Aufnahme)", (16, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 140, 255), 2, cv2.LINE_AA)
        self.data.mkdir(parents=True, exist_ok=True)
        (self.data / f"kamera_{cid}.jpg").write_bytes(cv2.imencode(".jpg", shown, [1, 85])[1].tobytes())
        pos_err = float(np.linalg.norm(pose["C"] - true["C"]))
        ang_err = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(pose["R"] @ true["R"].T) - 1) / 2))))
        delta, err = float(np.linalg.norm(pose["delta_mm"])), float(pose["reprojection_px"])
        summary = (f"Simulation: Lage {delta:.1f} mm / {pose['delta_deg']:.1f}° neben dem CAD-Soll, Rest {err:.2f} px "
                   f"(gegen die simulierte wahre Lage {pos_err:.1f} mm / {ang_err:.2f}°)")
        result = store.tolist({
            "simulated": True, "error_px": round(err, 3), "summary": summary, "image": f"/d5x/cameras/{cid}/image",
            "intrinsics": {"rms_px": round(lens["rms_px"], 3), "pictures": lens["used"], "size": list(lens["size"]),
                           "fx": round(float(lens["K"][0][0]), 1), "fy": round(float(lens["K"][1][1]), 1),
                           "hfov_deg": round(math.degrees(2 * math.atan(lens["size"][0] / 2 / float(lens["K"][0][0]))), 2)},
            "extrinsics": {"position_mm": np.round(pose["C"], 1), "reprojection_px": round(err, 3), "delta_mm": np.round(pose["delta_mm"], 1),
                           "delta_deg": round(pose["delta_deg"], 2), "angles": {k: round(v, 2) for k, v in pose["angles"].items()},
                           "boards": pose["seen"]},
            "advice": pose["advice"], "image_checks": r["checks"],
            "simulation_check": {"position_error_mm": round(pos_err, 2), "angle_error_deg": round(ang_err, 3),
                                 "text": "Abweichung vom Ergebnis zur Lage, die die Simulation vorgegeben hat"},
        })
        now = round(time.time(), 1)
        with self.lock:
            if r["stop"].is_set():
                raise Cancelled
            self.store.put(cid, intrinsics=lens, extrinsics=pose, time=now, error_px=round(err, 3), summary=summary, result=result, simulated=True,
                           boards=BOARDS[cid])
            r.update(state="done", n=len(STEPS), progress=1.0, waiting=False, result=result, message=summary)
