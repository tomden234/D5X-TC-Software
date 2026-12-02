# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - local HTTP service for the slicer (FastAPI). Binds to 127.0.0.1 only.
from __future__ import annotations

import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from . import __version__
from .kinematics import Kinematics
from .machine import load_machine
from .reach import Reachability
from .simulate import parse_gcode, simulate

Vec3 = list[float]


class ReachRequest(BaseModel):
    point_bed: Vec3 = Field(..., description="point in bed coordinates (mm)")
    normal_bed: Vec3 = Field([0.0, 0.0, 1.0], description="tool axis in bed coordinates (points from nozzle up)")
    bed_angles: list[float] = Field([0.0, 0.0], description="bed angles a (about X), b (about Y) in deg - provisional until I3")
    tool: int = Field(3, ge=0, le=7)
    bed_heave: float = 0.0
    head_yaw: float = 0.0
    collision: bool = Field(False, description="also check collisions with the CAD geometry")


class PathRequest(BaseModel):
    points_bed: list[Vec3]
    normals_bed: Optional[list[Vec3]] = None
    bed_angles: Optional[list[list[float]]] = None
    tool: int = Field(3, ge=0, le=7)
    step: float = Field(1.0, gt=0)
    collision: bool = False
    stop_at_first: bool = False


class Mesh(BaseModel):
    vertices: list[Vec3]
    faces: list[list[int]]


class CollisionRequest(ReachRequest):
    printed_part: Optional[Mesh] = Field(None, description="already printed part, triangle mesh in bed coordinates")
    distances: bool = True
    collision: bool = True


class SimulateRequest(BaseModel):
    path: Optional[list[dict]] = None
    gcode: Optional[str] = None
    collision: bool = False
    options: dict = {}


def create_app(machine_path: str | None = None, cache: str | None = None) -> FastAPI:
    app = FastAPI(title="D5X-TC Digital Twin", version=__version__,
                  description="Reachability, collision and motion simulation of the D5X-TC (interface for the D5XSlicer). "
                              "Units mm and deg. Bed coordinates: origin at the bed centre on the print surface, z normal to the bed.")
    m = load_machine(machine_path or os.environ.get("D5X_MACHINE"))
    kin = Kinematics(m)
    state = {"scene": None, "scene_error": None}

    def scene():
        if state["scene"] is None and state["scene_error"] is None:
            try:
                from .geometry import Scene
                state["scene"] = Scene(kin, cache or os.environ.get("D5X_TWIN_CACHE_GEOMETRY"))
            except Exception as e:        # no converted CAD
                state["scene_error"] = str(e)
        return state["scene"]

    def reach(collision: bool) -> Reachability:
        sc = scene() if collision else None
        if collision and sc is None:
            raise HTTPException(503, f"collision geometry not available: {state['scene_error']}")
        return Reachability(kin, sc)

    @app.get("/health")
    def health():
        return {"ok": True, "version": __version__, "machine": m.raw["machine"], "cad_revision": m.raw["cad_revision"]}

    @app.get("/machine")
    def machine():
        return m.to_dict()

    @app.post("/reachable")
    def reachable(r: ReachRequest):
        res = reach(r.collision).reachable(r.point_bed, r.normal_bed, tuple(r.bed_angles), r.tool, r.bed_heave, r.head_yaw, collision=r.collision)
        return res.to_json()

    @app.post("/reachable_path")
    def reachable_path(r: PathRequest):
        return reach(r.collision).reachable_path(r.points_bed, r.normals_bed, r.bed_angles, r.tool, r.step, collision=r.collision, stop_at_first=r.stop_at_first)

    @app.post("/collision")
    def collision(r: CollisionRequest):
        sc = scene()
        if sc is None:
            raise HTTPException(503, f"collision geometry not available: {state['scene_error']}")
        st = kin.state(r.point_bed, r.normal_bed, tuple(r.bed_angles), r.tool, r.bed_heave, r.head_yaw)
        part = (r.printed_part.vertices, r.printed_part.faces) if r.printed_part else None
        out = sc.check(st, printed_part=part, distances=r.distances)
        out["ok"] = not out["pairs"]
        return out

    @app.post("/simulate")
    def sim(r: SimulateRequest):
        if not r.path and not r.gcode:
            raise HTTPException(422, "path or gcode required")
        path = r.path if r.path else parse_gcode(r.gcode)
        return simulate(reach(r.collision), path, collision=r.collision, opts=r.options)

    return app


def main(host: str = "127.0.0.1", port: int = 8765):
    import uvicorn

    uvicorn.run(create_app(), host=host, port=port)
