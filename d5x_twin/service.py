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


class Payload(BaseModel):
    mass: float = Field(..., ge=0, description="mass of the printed part / load on the bed, kg")
    com_bed: Vec3 = Field([0.0, 0.0, 0.0], description="centre of mass in bed coordinates, mm")


class DynamicsRequest(BaseModel):
    path: Optional[list[dict]] = Field(None, description="waypoints {p, n, bed, f, tool} like /simulate")
    gcode: Optional[str] = Field(None, description="G-code excerpt (same dialect as /simulate)")
    options: dict = Field({}, description="planner limits (max_accel, max_velocity, square_corner_velocity, minimum_cruise_ratio, "
                                          "tilt_rate_max, tilt_accel_max, head_tilt_rate_max, head_tilt_accel_max, carriage_speed_max, "
                                          "slider_speed_max) and dt (sampling, s)")
    payload: Optional[Payload] = None
    nozzle_force: Optional[Vec3] = Field(None, description="external force on the nozzle (world, N); the bed gets the reaction")
    series: bool = Field(False, description="return the time series per sample (large)")


class LiveConnectRequest(BaseModel):
    url: str = Field("http://127.0.0.1:7125", description="Moonraker address (fixed address, H4)")
    websocket: bool = True


class DryRunRequest(BaseModel):
    gcode: str = Field(..., description="moves only (G0/G1/G4/G90/G91/M400); heating, extrusion, tool change and homing are refused")
    send: bool = Field(False, description="send after a successful check; only if the service was started with dry-run sending enabled")
    collision: bool = False


def create_app(machine_path: str | None = None, cache: str | None = None, allow_dry_run_send: bool = False) -> FastAPI:
    app = FastAPI(title="D5X-TC Digital Twin", version=__version__,
                  description="Reachability, collision, motion simulation, dynamics and live state of the D5X-TC (interface for the D5XSlicer). "
                              "Units mm and deg (dynamics: N, Nm). Bed coordinates: origin at the bed centre on the print surface, z normal to the bed.")
    m = load_machine(machine_path or os.environ.get("D5X_MACHINE"))
    kin = Kinematics(m)
    state = {"scene": None, "scene_error": None, "dyn": None, "live": None, "live_html": None}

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

    # ------------------------------------------------------------------ DT2: dynamics
    def dyn():
        if state["dyn"] is None:
            from .dynamics import Dynamics

            state["dyn"] = Dynamics(kin, cache=cache or os.environ.get("D5X_TWIN_CACHE_GEOMETRY"))
        return state["dyn"]

    @app.post("/dynamics")
    def dynamics_endpoint(r: DynamicsRequest):
        """Klipper-like planning + rigid-body inverse dynamics: carriage/slider forces, motor torques against the
        motor curve, arm forces (tension + / compression -) at both joints, strut forces; peaks and limit violations."""
        from .dynamics import run

        if not r.path and not r.gcode:
            raise HTTPException(422, "path or gcode required")
        path = r.path if r.path else parse_gcode(r.gcode)
        pl = {"mass": r.payload.mass, "com_bed": r.payload.com_bed} if r.payload else None
        try:
            return run(kin, path, r.options, dyn(), payload=pl, nozzle_force=r.nozzle_force, series=r.series)
        except ValueError as e:
            raise HTTPException(422, str(e))

    # ------------------------------------------------------------------ DT2: live connection (read-only + dry run)
    def live(required: bool = True):
        if state["live"] is None and os.environ.get("D5X_MOONRAKER_URL"):
            from .live import LiveTwin

            try:
                state["live"] = LiveTwin(kin, os.environ["D5X_MOONRAKER_URL"]).connect()
            except Exception as e:
                if required:
                    raise HTTPException(503, f"printer not reachable: {e}")
        return state["live"]

    @app.post("/live/connect")
    def live_connect(r: LiveConnectRequest):
        from .live import LiveTwin

        if state["live"] is not None:
            state["live"].close()
            state["live"] = None
        try:
            state["live"] = LiveTwin(kin, r.url).connect(websocket=r.websocket)
        except Exception as e:
            raise HTTPException(503, f"printer not reachable: {e}")
        return {"connected": True, "url": state["live"].client.base, "objects": sorted(state["live"].objects)}

    @app.post("/live/disconnect")
    def live_disconnect():
        if state["live"] is not None:
            state["live"].close()
            state["live"] = None
        return {"connected": False}

    @app.get("/live/state")
    def live_state(transforms: bool = False, collision: bool = False):
        """Printer status and the twin in the reported pose (joint positions -> forward kinematics, else commanded
        position -> inverse kinematics), checked by the twin. transforms=true adds the body transforms for the viewer."""
        lt = live(required=False)
        if lt is None:
            return {"connected": False, "hint": "POST /live/connect {url} or set D5X_MOONRAKER_URL"}
        if collision and lt.reach.scene is None:
            lt.reach.scene = scene()
        return lt.state(transforms=transforms, collision=collision)

    @app.post("/live/dry_run")
    def live_dry_run(r: DryRunRequest):
        """Checks moves in the twin (dry run: no heating, no extrusion, conservative limits). Sends only if requested
        AND the service was started with dry-run sending enabled (`d5x-twin serve --allow-dry-run-send`)."""
        from .live import DryRunCommander

        lt = live(required=True)
        if lt is None:
            raise HTTPException(409, "not connected (POST /live/connect)")
        if r.collision and lt.reach.scene is None:
            lt.reach.scene = scene()
        cmd = DryRunCommander(lt, allow_send=allow_dry_run_send, collision=r.collision)
        return cmd.execute(r.gcode, send=r.send)

    @app.get("/live/view")
    def live_view():
        """Viewer page (same as the print preview) that follows the printer via /live/state."""
        from fastapi.responses import HTMLResponse

        from .preview import build_data, render

        if state["live_html"] is None:
            sample = {"t": 0.0, "point_bed": [0.0, 0.0, 50.0], "bed": [0.0, 0.0], "ok": True, "reasons": [], "tool": 3}
            data = build_data(kin, {"samples": [sample], "duration_s": 0.0}, None,
                              cache or os.environ.get("D5X_TWIN_CACHE_GEOMETRY"), 1, "D5X-TC Live", "/live/state?transforms=true")
            state["live_html"] = render(data)
        return HTMLResponse(state["live_html"])

    return app


def main(host: str = "127.0.0.1", port: int = 8765, allow_dry_run_send: bool = False):
    import uvicorn

    if host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("the twin service binds to localhost only")
    uvicorn.run(create_app(allow_dry_run_send=allow_dry_run_send), host=host, port=port)
