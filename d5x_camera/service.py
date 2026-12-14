# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local service (127.0.0.1) for the assistant "Kameras einrichten" (AP14)."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from . import cad, calib, render, store, targets

Cam = Literal["K1", "K2"]


class Source(BaseModel):
    url: str = Field(..., max_length=400)


class Settings(BaseModel):
    resolution: str = "1920x1080"
    fps: int = 15
    brightness: int | None = None
    contrast: int | None = None
    white_balance_temperature: int | None = None
    focus_absolute: int | None = None


def guard(request: Request):
    host = (request.headers.get("host") or "").rsplit(":", 1)[0]
    if host not in ("127.0.0.1", "localhost", "testserver") or (request.method != "GET" and request.headers.get("x-d5x") != "1"):
        raise HTTPException(403, "nur von der lokalen Seite aus")


def create_app(data, demo: bool = False) -> FastAPI:
    data = Path(data)
    data.mkdir(parents=True, exist_ok=True)
    app = FastAPI(title="DTC (5X) Kameras", dependencies=[Depends(guard)])
    cams = store.Cameras(data / "d5x_cameras.json")
    shots: dict[str, list] = {"K1": [], "K2": []}
    lock = threading.Lock()

    def model(cam: str) -> tuple[dict, str]:
        """Measured pose if there is one, else CAD."""
        n, d = cad.nominal(cam), cams.get(cam)
        if d.get("intrinsics"):
            n.update(K=np.array(d["intrinsics"]["K"]), dist=np.array(d["intrinsics"]["dist"]), size=tuple(d["intrinsics"]["size"]))
        if d.get("extrinsics"):
            return dict(n, R=np.array(d["extrinsics"]["R"]), t=np.array(d["extrinsics"]["t"])), "gemessen"
        return n, "CAD-Soll"

    def picture(cam: str) -> np.ndarray:
        url = cams.get(cam).get("url")
        if not url:
            raise HTTPException(409, "Für diese Kamera ist noch keine Adresse eingetragen")
        try:
            return store.grab(url)
        except (OSError, ValueError) as e:
            raise HTTPException(502, f"Kein Bild von {cam}: {e}")

    def jpg(img, q=88) -> Response:
        return Response(cv2.imencode(".jpg", img, [1, q])[1].tobytes(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/", response_class=HTMLResponse)
    def index():
        return Path(__file__).with_name("wizard.html").read_text(encoding="utf-8")

    @app.get("/api/state")
    def state():
        return {"cameras": {c: dict(cams.get(c), shots=len(shots[c]), nominal=cad.NOMINAL[c]) for c in ("K1", "K2")}, "targets": targets.load_targets(), "file": str(cams.path)}

    @app.post("/api/{cam}/source")
    def source(cam: Cam, r: Source):
        try:
            store.check_url(r.url)
        except ValueError as e:
            raise HTTPException(422, str(e))
        cams.put(cam, url=r.url)
        return {"ok": True}

    @app.get("/api/{cam}/image")
    def image(cam: Cam, overlay: float = 0.0, reference: Literal["cad", "measured"] = "cad"):
        img = picture(cam)
        if overlay > 0:
            m = cad.nominal(cam) if reference == "cad" else model(cam)[0]
            m = dict(m)
            if reference == "cad" and cams.get(cam).get("intrinsics"):
                m.update(K=model(cam)[0]["K"], dist=model(cam)[0]["dist"], size=model(cam)[0]["size"])
            img = render.overlay(m, img=img, alpha=min(1.0, overlay))
        return jpg(img)

    @app.get("/api/{cam}/twin")
    def twin(cam: Cam):
        return jpg(render.overlay(cad.nominal(cam)))

    @app.get("/api/{cam}/obico")
    def obico(cam: Cam):
        """What Obico gets: one picture every 30 to 60 s, scaled down."""
        img = picture(cam)
        return jpg(cv2.resize(img, (960, round(960 * img.shape[0] / img.shape[1])), interpolation=cv2.INTER_AREA), 75)

    @app.get("/api/{cam}/check")
    def check(cam: Cam):
        m, src = model(cam)
        return {"image": calib.image_quality(picture(cam)), "view": calib.view_checks(m), "pose": src}

    @app.post("/api/{cam}/shot")
    def shot(cam: Cam):
        img = picture(cam)
        c, _ = calib.detect(img, "A4")
        if len(c) < 12:
            raise HTTPException(422, f"Tafel A4 nicht gut genug erkannt ({len(c)} Punkte, nötig 12)")
        with lock:
            if shots[cam] and shots[cam][0].shape != img.shape:
                shots[cam].clear()
            shots[cam].append(img)
            del shots[cam][:-40]
        return {"shots": len(shots[cam]), "corners": len(c)}

    @app.post("/api/{cam}/shots/clear")
    def clear(cam: Cam):
        shots[cam].clear()
        return {"shots": 0}

    @app.post("/api/{cam}/intrinsics")
    def intr(cam: Cam):
        if not shots[cam]:
            raise HTTPException(409, "Noch keine Aufnahmen")
        r = store.tolist(calib.intrinsics(list(shots[cam])))
        if r["ok"]:
            cams.put(cam, intrinsics=r)
        return r

    @app.post("/api/{cam}/extrinsics")
    def extr(cam: Cam):
        d = cams.get(cam).get("intrinsics")
        if not d:
            raise HTTPException(409, "Zuerst die Linse kalibrieren (Schritt 3)")
        img = picture(cam)
        if [img.shape[1], img.shape[0]] != list(d["size"]):
            raise HTTPException(409, "Auflösung hat sich seit der Linsenkalibrierung geändert")
        tg = targets.load_targets(data / "d5x_camera_targets.json" if (data / "d5x_camera_targets.json").exists() else None)
        r = store.tolist(calib.extrinsics(img, cam, np.array(d["K"]), np.array(d["dist"]), tg))
        if r["ok"]:
            cams.put(cam, extrinsics=r, targets={"assumed": tg.get("assumed", True), "boards": tg["boards"]})
        return r

    @app.post("/api/{cam}/fragments")
    def frag(cam: Cam, s: Settings):
        try:
            r = store.fragments(cam, s.model_dump())
        except ValueError as e:
            raise HTTPException(422, str(e))
        cams.put(cam, settings=s.model_dump())
        return r

    @app.get("/targets/{name}")
    def target(name: str):
        if name not in {f"d5x_charuco_{k}.{e}" for k in targets.BOARDS for e in ("pdf", "svg")}:
            raise HTTPException(404)
        d = data / "tafeln"
        if not (d / name).exists():
            targets.write(d)
        return FileResponse(d / name)

    @app.get("/file/d5x_cameras.json")
    def download():
        if not cams.path.exists():
            raise HTTPException(404, "noch nichts gespeichert")
        return FileResponse(cams.path, filename="d5x_cameras.json")

    return app
