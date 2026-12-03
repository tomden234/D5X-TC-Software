# D5X: segmentation service (AP5) - runtime benchmark on the procedural test models.
# SPDX-License-Identifier: AGPL-3.0-or-later
"""``python -m d5x_segment bench --out bench.json``

Measures on the current machine (CPU unless CUDA is present):
* cgal_sdf, auto mode, quality fast / normal / high;
* geosam2 click mode: preparation (render + image features of 12 views), first click,
  second click on another part (features cached), optionally with CPU bf16 autocast;
* geosam2 auto mode (reduced object count) on the minifigure.
Labels are stored next to the JSON (``<out>.labels.npz``) for the result images.
"""
from __future__ import annotations

import json
import os
import platform
import time
from pathlib import Path

import numpy as np

from . import api, testmodels
from .backends import get_backend
from .mesh import Mesh, mesh_to_i2


def click_faces(name: str, mesh: Mesh) -> dict[str, int]:
    """Semantic test clicks per model (chosen from the known procedural geometry)."""
    c = mesh.face_centroids
    n = mesh.face_normals

    def pick(mask, key):
        idx = np.flatnonzero(mask)
        if len(idx) == 0:
            raise RuntimeError(f"no face for click {name}/{key}")
        return int(idx[np.argmax(key(idx))])

    if name == "minifigure":
        return {"Hand rechts": pick((c[:, 0] > 9.0) & (c[:, 2] > 13.0) & (c[:, 2] < 16.5), lambda i: -c[i, 1]),
                "Kopf": pick((c[:, 2] > 30.0) & (c[:, 2] < 34.0), lambda i: -c[i, 1])}
    if name == "mechanical":
        r = np.hypot(c[:, 0], c[:, 1])
        mantle = (r > 11.5) & (r < 12.5) & (c[:, 2] > 15.0) & (c[:, 2] < 23.0)
        return {"Nabe": pick(mantle & (np.abs(c[:, 0]) > 3.0) & (np.abs(c[:, 1]) > 3.0), lambda i: -c[i, 1]),
                "Rippe": pick((np.abs(c[:, 1]) < 1.6) & (c[:, 0] > 14.0) & (c[:, 2] > 9.0), lambda i: n[i, 2])}
    if name == "organic":
        return {"Mittelfinger": pick(c[:, 2] > 40.0, lambda i: c[i, 2]),
                "Daumen": pick(c[:, 0] < -19.0, lambda i: -c[i, 0])}
    if name == "cube_cylinder":
        return {"Stift": pick(c[:, 2] > 30.0, lambda i: c[i, 2])}
    raise KeyError(name)


def _req(mesh: Mesh, mode: str, quality: str, backend: str, clicks=None, options=None) -> dict:
    r = {"i2_version": "0.1", "mesh": mesh_to_i2(mesh), "mode": mode, "quality": quality, "backend": backend,
         "labels_format": "list", "max_parts": 12}
    if clicks:
        r["clicks"] = clicks
    if options:
        r["options"] = options
    return r


def _machine() -> dict:
    info = {"platform": platform.platform(), "processor": platform.processor(), "cpu_count": os.cpu_count(),
            "python": platform.python_version()}
    try:
        import torch
        info["torch"] = torch.__version__
        info["torch_threads"] = torch.get_num_threads()
        info["cuda"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
    except Exception:  # noqa: BLE001
        pass
    return info


def run_bench(models: list[str], out: str | None, skip_geosam2: bool = False,
              bf16_model: str = "minifigure", auto_model: str = "minifigure") -> dict:
    results = {"machine": _machine(), "date": time.strftime("%Y-%m-%d %H:%M"), "runs": []}
    labels: dict[str, np.ndarray] = {}

    def record(model, mesh, kind, res, wall, extra=None):
        row = {"model": model, "faces": mesh.face_count, "kind": kind, "status": res["status"],
               "wall_s": round(wall, 2), "backend": res.get("backend"), "device": res.get("device"),
               "timing_s": res.get("timing_s"), "parts": len(res.get("segments", [])),
               "warnings": res.get("warnings"), "error": res.get("error")}
        if extra:
            row.update(extra)
        results["runs"].append(row)
        if res["status"] == "ok":
            labels[f"{model}|{kind}"] = np.asarray(res["labels"], dtype=np.int32)
        print(json.dumps({k: row[k] for k in ("model", "kind", "status", "wall_s", "parts")}), flush=True)
        if out:
            Path(out).write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
            np.savez_compressed(str(out) + ".labels.npz", **labels)

    for model in models:
        mesh = testmodels.load(model)
        for q in ("fast", "normal", "high"):
            t = time.perf_counter()
            res = api.segment(_req(mesh, "auto", q, "cgal_sdf"))
            record(model, mesh, f"cgal_sdf/auto/{q}", res, time.perf_counter() - t)
        clicks = click_faces(model, mesh)
        first = next(iter(clicks.values()))
        t = time.perf_counter()
        res = api.segment(_req(mesh, "click", "normal", "cgal_sdf", [{"face": first}]))
        record(model, mesh, "cgal_sdf/click/normal", res, time.perf_counter() - t)
        if skip_geosam2 or not get_backend("geosam2").availability()["available"]:
            continue
        gs = get_backend("geosam2")
        t = time.perf_counter()
        prep = api.prepare(_req(mesh, "auto", "high", "geosam2"))
        results["runs"].append({"model": model, "faces": mesh.face_count, "kind": "geosam2/prepare",
                                "status": prep["status"], "wall_s": round(time.perf_counter() - t, 2),
                                "info": prep.get("info"), "error": prep.get("error")})
        print(json.dumps(results["runs"][-1]), flush=True)
        for i, (pname, face) in enumerate(clicks.items()):
            t = time.perf_counter()
            res = api.segment(_req(mesh, "click", "high", "geosam2", [{"face": face}]))
            record(model, mesh, f"geosam2/click/{pname}", res, time.perf_counter() - t,
                   {"click_face": face, "click_index": i})
        if model == bf16_model:
            gs._features.clear()
            pname, face = next(iter(clicks.items()))
            for rep in range(2):
                t = time.perf_counter()
                res = api.segment(_req(mesh, "click", "high", "geosam2", [{"face": face}], {"gs_cpu_bf16": True}))
                record(model, mesh, f"geosam2/click_bf16/{pname}/{'first' if rep == 0 else 'cached'}", res,
                       time.perf_counter() - t, {"click_face": face})
            gs._features.clear()
        if model == auto_model:
            t = time.perf_counter()
            res = api.segment(_req(mesh, "auto", "normal", "geosam2", options={"gs_max_objects": 6,
                                                                              "gs_points_per_side": 16}))
            record(model, mesh, "geosam2/auto/6obj", res, time.perf_counter() - t)
    return results
