# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""In-process entry point of interface I2: ``segment(request: dict) -> dict``.

The HTTP server (``server.py``) and the slicer plugin both call this function, so both transports
behave identically. A request never raises: errors come back as ``status: "error"``.
"""
from __future__ import annotations

import threading
import time
import traceback
from typing import Any

import numpy as np

from . import backends, quality as quality_mod
from .backends.base import SegmentationError
from .mesh import Mesh, MeshError, encode_array, mesh_from_i2, relabel_consecutive
from .naming import name_parts
from .schema import I2_VERSION, validation_errors

_LOCK = threading.Lock()   # one segmentation at a time (models are not re-entrant, RAM)

_ALLOWED_KEYS = {"i2_version", "request_id", "mesh", "mode", "clicks", "quality", "backend", "device",
                 "max_parts", "labels_format", "options"}


def _check_request(req: Any) -> None:
    """Structural checks that do not need jsonschema (the schema is the reference)."""
    if not isinstance(req, dict):
        raise SegmentationError("invalid_request", "request must be a JSON object")
    unknown = set(req) - _ALLOWED_KEYS
    if unknown:
        raise SegmentationError("invalid_request", f"unknown fields: {sorted(unknown)}")
    if req.get("i2_version") != I2_VERSION:
        raise SegmentationError("invalid_request", f"i2_version must be {I2_VERSION!r}")
    if req.get("mode") not in ("click", "auto"):
        raise SegmentationError("invalid_request", "mode must be 'click' or 'auto'")
    if req.get("quality", "normal") not in quality_mod.QUALITY_LEVELS:
        raise SegmentationError("invalid_request", "quality must be fast, normal or high")
    if req.get("backend", "auto") not in ("auto",) + backends.BACKEND_NAMES:
        raise SegmentationError("invalid_request", "unknown backend")
    if req.get("device", "auto") not in ("auto", "cpu", "cuda"):
        raise SegmentationError("invalid_request", "device must be auto, cpu or cuda")
    if req.get("labels_format", "binary") not in ("list", "binary"):
        raise SegmentationError("invalid_request", "labels_format must be list or binary")
    clicks = req.get("clicks", [])
    if not isinstance(clicks, list) or len(clicks) > 32:
        raise SegmentationError("invalid_request", "clicks must be a list (max 32)")
    for c in clicks:
        if not isinstance(c, dict) or not isinstance(c.get("face"), int) or c["face"] < 0:
            raise SegmentationError("invalid_request", "every click needs a face index >= 0")
    if req["mode"] == "click" and not clicks:
        raise SegmentationError("invalid_request", "click mode needs at least one click")
    mp = req.get("max_parts", 16)
    if not isinstance(mp, int) or not 1 <= mp <= 64:
        raise SegmentationError("invalid_request", "max_parts must be an integer 1..64")
    opts = req.get("options", {})
    if not isinstance(opts, dict):
        raise SegmentationError("invalid_request", "options must be an object")
    allowed_opts = set(quality_mod.PARAMS["normal"]) | {"gs_cpu_bf16"}
    if set(opts) - allowed_opts:
        raise SegmentationError("invalid_request", f"unknown options: {sorted(set(opts) - allowed_opts)}")


def _segments_info(mesh: Mesh, labels: np.ndarray, clicked: set[int]) -> list[dict]:
    ids = [int(i) for i in np.unique(labels) if i > 0]
    names = name_parts(mesh, labels, ids)
    areas = mesh.face_areas
    total = float(areas.sum()) or 1.0
    out = []
    for i, (name, src) in zip(ids, names):
        f = np.flatnonzero(labels == i)
        pts = mesh.triangles[f].reshape(-1, 3)
        a = areas[f]
        cen = (mesh.face_centroids[f] * a[:, None]).sum(axis=0) / max(a.sum(), 1e-300)
        out.append({"id": i, "name": name, "name_source": src, "face_count": int(len(f)),
                    "area_mm2": round(float(a.sum()), 4), "area_fraction": round(float(a.sum()) / total, 6),
                    "centroid": [round(float(v), 4) for v in cen],
                    "bbox_min": [round(float(v), 4) for v in pts.min(axis=0)],
                    "bbox_max": [round(float(v), 4) for v in pts.max(axis=0)],
                    "clicked": i in clicked})
    return out


def _error(req: Any, code: str, message: str, t0: float) -> dict:
    out = {"i2_version": I2_VERSION, "status": "error", "error": {"code": code, "message": message},
           "timing_s": {"total": round(time.perf_counter() - t0, 4)}}
    if isinstance(req, dict) and isinstance(req.get("request_id"), str):
        out["request_id"] = req["request_id"]
    return out


def segment(request: dict, *, strict_schema: bool = False, blocking: bool = True) -> dict:
    """Run one I2 request. ``strict_schema`` additionally validates with jsonschema (if installed)."""
    t0 = time.perf_counter()
    try:
        if strict_schema:
            errs = validation_errors(request, "request")
            if errs:
                raise SegmentationError("invalid_request", "; ".join(errs[:5]))
        _check_request(request)
        mesh = mesh_from_i2(request["mesh"])
        for c in request.get("clicks", []):
            if c["face"] >= mesh.face_count:
                raise SegmentationError("invalid_request", f"click face {c['face']} out of range")
        if not _LOCK.acquire(blocking=blocking):
            raise SegmentationError("busy", "another segmentation is running")
        try:
            return _run(request, mesh, t0)
        finally:
            _LOCK.release()
    except SegmentationError as exc:
        return _error(request, exc.code, exc.message, t0)
    except MeshError as exc:
        return _error(request, "invalid_mesh", str(exc), t0)
    except Exception as exc:  # pragma: no cover - last line of defence, keeps the service alive
        return _error(request, "internal", f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=6)}", t0)


def _run(request: dict, mesh: Mesh, t0: float) -> dict:
    mode = request["mode"]
    quality = request.get("quality", "normal")
    clicks = request.get("clicks", [])
    avail = backends.availability()
    name, params, warnings = quality_mod.resolve(quality, request.get("backend", "auto"), mode, avail)
    params.update(request.get("options", {}))
    params["max_parts"] = int(request.get("max_parts", 16))
    params["device"] = request.get("device", "auto")
    t_prep = time.perf_counter()
    backend = backends.get_backend(name)
    result = backend.run(mesh, mode, clicks, params)
    t_run = time.perf_counter()

    labels = np.asarray(result.labels, dtype=np.int64)
    if labels.shape != (mesh.face_count,):
        raise SegmentationError("internal", f"backend returned {labels.shape} labels for {mesh.face_count} faces")
    selected_id = None
    clicked: set[int] = set()
    if mode == "click":
        sel = [s for s in (result.selected or []) if s > 0]
        if not sel:
            warnings.append("Der Klick traf kein erkanntes Teil")
        else:
            # several positive clicks on different parts form one part (the first id)
            for s in sel[1:]:
                labels[labels == s] = sel[0]
        labels = relabel_consecutive(labels)
        if sel:
            first_face = next(c["face"] for c in clicks if c.get("positive", True))
            selected_id = int(labels[first_face]) or None
            if selected_id:
                clicked = {selected_id}
    else:
        labels = relabel_consecutive(labels)
    segments = _segments_info(mesh, labels, clicked)
    t_post = time.perf_counter()

    fmt = request.get("labels_format", "binary")
    timing = {k: round(float(v), 4) for k, v in result.timing.items()}
    timing.update({"prepare": round(t_prep - t0, 4), "backend": round(t_run - t_prep, 4),
                   "naming": round(t_post - t_run, 4), "total": round(time.perf_counter() - t0, 4)})
    out = {
        "i2_version": I2_VERSION,
        "status": "ok",
        "mode": mode,
        "backend": name,
        "backend_version": backend.version,
        "device": result.device,
        "quality": quality,
        "face_count": mesh.face_count,
        "labels": labels.tolist() if fmt == "list" else encode_array(labels, "int32"),
        "segments": segments,
        "selected_segment": selected_id,
        "timing_s": timing,
        "info": result.info,
        "warnings": warnings + list(result.warnings),
    }
    if isinstance(request.get("request_id"), str):
        out["request_id"] = request["request_id"]
    return out


def prepare(request: dict) -> dict:
    """Warm-up for interactive use: same request object as ``segment`` (``mode``/``clicks`` are
    ignored). Renders the views and computes the GeoSAM2 image features of the mesh, so that the
    following clicks only run the fast propagation step. Returns status and timing."""
    t0 = time.perf_counter()
    try:
        _check_request({**request, "mode": "auto", "clicks": []})
        mesh = mesh_from_i2(request["mesh"])
        avail = backends.availability()
        name, params, warnings = quality_mod.resolve(request.get("quality", "normal"),
                                                     request.get("backend", "auto"), "click", avail)
        params.update(request.get("options", {}))
        params["device"] = request.get("device", "auto")
        info: dict = {}
        with _LOCK:
            if name == "geosam2":
                info = backends.get_backend("geosam2").prepare(mesh, params)
        out = {"i2_version": I2_VERSION, "status": "ok", "backend": name, "warnings": warnings,
               "info": info, "timing_s": {"total": round(time.perf_counter() - t0, 4)}}
        if isinstance(request.get("request_id"), str):
            out["request_id"] = request["request_id"]
        return out
    except SegmentationError as exc:
        return _error(request, exc.code, exc.message, t0)
    except MeshError as exc:
        return _error(request, "invalid_mesh", str(exc), t0)
    except Exception as exc:  # pragma: no cover
        return _error(request, "internal", f"{type(exc).__name__}: {exc}", t0)


def health() -> dict:
    from . import __version__
    return {"i2_version": I2_VERSION, "service_version": __version__, "status": "ok",
            "busy": _LOCK.locked()}
