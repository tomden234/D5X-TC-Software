# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - posed CAD geometry and collision checks (python-fcl).
"""Collision scene.

Library choice: python-fcl (Flexible Collision Library, BSD) on trimesh meshes. FCL gives exact
triangle-mesh collision and distance queries with bounding-volume hierarchies (OBB/RSS), which is the
standard in robotics (MoveIt, OMPL) and fast enough for long paths; trimesh (MIT) does mesh I/O and
convex hulls. Both are AGPL-compatible.

Bodies and their motion relative to the STEP reference pose:
- static         frame, chamber, docks with parked tools, filament box, cabinet, cables
- head           effector, INDX head, active tool          -> T_head(state) * T_head(ref)^-1
- carriage_XN    carriage + guide + clamps                 -> translation along z
- arm_tube_XN    CFK tube                                  -> rigid motion of the arm axis
- arm_end_XN     forks, cross pieces, bearings at both ends -> like the tube
- bed            plate, sheet, star, heater, star joints    -> bed pose (3-PRS incl. parasitic motion)
- slider_X       bed slider, nut, guide carriages           -> translation along z
- strut_X        bed strut with bearings                    -> rotation about the slider pivot
Checked pairs avoid parts that touch by design (joints, carriage on its rail, slider on spindle).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from .cad_import import default_cache_dir
from .kinematics import Kinematics, MachineState
from .transforms import minimal_rotation


def body_transforms(ref: MachineState, st: MachineState, arm_names) -> dict:
    """Rigid transforms (R, t) of every moving body from the STEP reference pose `ref` to the state `st`:
    a point x of a body in the reference pose is at R @ x + t. Used by the collision scene, the dynamics
    (mass properties are given in the reference pose) and the preview."""
    T = {}
    r = ref
    Rh = st.head.R @ r.head.R.T
    T["head"] = (Rh, st.head.tcp - Rh @ r.head.tcp)
    T["nozzle"] = T["head"]
    for j, n in enumerate(arm_names):
        T[f"carriage_{n}"] = (np.eye(3), np.array([0.0, 0.0, st.head.zc[j] - r.head.zc[j]]))
        Ra = minimal_rotation(r.head.arm[j], st.head.arm[j])
        ta = st.head.Bw[j] - Ra @ r.head.Bw[j]
        T[f"arm_tube_{n}"] = (Ra, ta)
        T[f"arm_end_{n}"] = (Ra, ta)
    T["bed"] = (st.bed.R, st.bed.p)
    for i, X in enumerate("ABC"):
        T[f"slider_{X}"] = (np.eye(3), np.array([0.0, 0.0, st.bed.slider[i] - r.bed.slider[i]]))
        d0 = r.bed.star[i] - r.bed.pivot[i]
        d1 = st.bed.star[i] - st.bed.pivot[i]
        Rs = minimal_rotation(d0, d1)
        T[f"strut_{X}"] = (Rs, st.bed.pivot[i] - Rs @ r.bed.pivot[i])
    T["static"] = (np.eye(3), np.zeros(3))
    T["shell"] = T["static"]
    return T


def reference_state(kin: Kinematics) -> MachineState:
    """Machine state of the STEP reference pose (d5x_machine.json geometry.reference_pose)."""
    ref = kin.m.geometry.get("reference_pose", {"tcp": [0.0, 0.0, 150.0], "tool": 3})
    return kin.state(ref["tcp"], (0, 0, 1), (0.0, 0.0), int(ref.get("tool", 3)))


def _bvh(v, f):
    import fcl

    m = fcl.BVHModel()
    m.beginModel(len(v), len(f))
    m.addSubModel(np.asarray(v, np.float64), np.asarray(f, np.int32))
    m.endModel()
    return m


class Scene:
    def __init__(self, kin: Kinematics, cache: str | Path | None = None, mode: str = "hull",
                 clearance: float | None = None, nozzle_exclusion: float = 4.0):
        import fcl

        self.fcl = fcl
        self.kin = kin
        self.m = kin.m
        self.cache = Path(cache) if cache else default_cache_dir()
        self.mode = mode
        g = self.m.geometry
        defl = float(g.get("linear_deflection", 0.3))
        # tessellation chords lie up to `defl` inside curved surfaces -> add it to the clearance (stay strict)
        self.clearance = (float(g.get("clearance_min", 2.0)) if clearance is None else clearance) + defl
        self.nozzle_exclusion = nozzle_exclusion
        self.distances_default = True      # False = collision only (about 50x faster, no clearance margin)
        if not (self.cache / "report.json").exists():
            raise FileNotFoundError(f"no converted CAD in {self.cache}; run `d5x-twin convert-cad <STEP folder>` first")
        self.report = json.loads((self.cache / "report.json").read_text(encoding="utf-8"))
        t0 = time.time()
        self.objs = {}
        ref = self.m.geometry.get("reference_pose", {"tcp": [0.0, 0.0, 150.0], "tool": 3})
        self.nozzle_zone = (float(g.get("nozzle_zone_height", 3.0)), float(g.get("nozzle_zone_radius", 6.0)))
        for p in sorted((self.cache / "bodies").glob("*.npz")):
            name = p.stem
            if name == "excluded":
                continue
            z = np.load(p)
            if name == "head":
                # The head always uses its exact (full) mesh: it is the body that comes closest to bed and part,
                # and the hull of the tool would cover the nozzle. The nozzle tip touches bed and part by design,
                # so the zone below `h` above the tip and within radius `r` is split off as body "nozzle".
                v, f = z["full_v"].astype(float), z["full_f"]
                rel = v - np.asarray(ref["tcp"], float)
                inz = (rel[:, 2] < self.nozzle_zone[0]) & (np.hypot(rel[:, 0], rel[:, 1]) < self.nozzle_zone[1])
                tri_in = inz[f].any(axis=1)
                self.objs["nozzle"] = fcl.CollisionObject(_bvh(v, f[tri_in]), fcl.Transform())
                self.objs["head"] = fcl.CollisionObject(_bvh(v, f[~tri_in]), fcl.Transform())
                continue
            v, f = (z["hull_v"], z["hull_f"]) if mode == "hull" else (z["full_v"], z["full_f"])
            self.objs[name] = fcl.CollisionObject(_bvh(v, f), fcl.Transform())
        self.load_seconds = time.time() - t0
        self.ref_tool = int(ref.get("tool", 3))
        self.ref = kin.state(ref["tcp"], (0, 0, 1), (0.0, 0.0), self.ref_tool)
        self.arm_names = self.m.arm_names

    # ------------------------------------------------------------------ poses
    def transforms(self, st: MachineState) -> dict:
        return body_transforms(self.ref, st, self.arm_names)

    def pairs(self, with_part: bool):
        arms = [f"arm_tube_{n}" for n in self.arm_names]
        ends = [f"arm_end_{n}" for n in self.arm_names]
        cars = [f"carriage_{n}" for n in self.arm_names]
        P = [("head", "static"), ("head", "bed"), ("bed", "static"), ("nozzle", "static"), ("nozzle", "bed")]
        for X in "ABC":
            P.append((f"strut_{X}", "static"))
        for i, a in enumerate(arms):
            P += [(a, "static"), (a, "bed"), (a, "head")]
            P += [(a, c) for k, c in enumerate(cars) if k != i]
            P += [(a, b) for b in arms[i + 1:]]
        for e in ends:
            P += [(e, "static"), (e, "bed")]
        if with_part:
            P += [("head", "part")] + [(a, "part") for a in arms] + [(e, "part") for e in ends]
        if "shell" in self.objs:                                   # v15: chamber skin as an own body
            P += [("head", "shell"), ("nozzle", "shell")] + [(a, "shell") for a in arms + ends]
        if self.m.bed_fixed:
            P = [p for p in P if p != ("bed", "static")]           # a fixed bed rests on its springs
        if self.m.shared_carriage:                                 # v15: one carriage per tower carries both arms
            P = [(a, b) for a, b in P if not (a.startswith("arm_tube_") and b.startswith("carriage_") and a[-2] == b[-2])]
        return [p for p in P if p[0] in self.objs and (p[1] in self.objs or p[1] == "part")]

    # ------------------------------------------------------------------ checks
    def check(self, st: MachineState, printed_part=None, distances: bool | None = None) -> dict:
        """Collision (and clearance) check of one machine state.
        printed_part: (vertices, faces) in bed coordinates, or a trimesh.Trimesh."""
        fcl = self.fcl
        if distances is None:
            distances = self.distances_default
        T = self.transforms(st)
        for name, (R, t) in T.items():
            if name in self.objs:
                self.objs[name].setTransform(fcl.Transform(R, t))
        part = None
        if printed_part is not None:
            v, f = (printed_part.vertices, printed_part.faces) if hasattr(printed_part, "vertices") else printed_part
            part = fcl.CollisionObject(_bvh(v, f), fcl.Transform(st.bed.R, st.bed.p))
        out, dmin = [], None
        for a, b in self.pairs(part is not None):
            oa, ob = self.objs[a], (part if b == "part" else self.objs[b])
            req = fcl.CollisionRequest(num_max_contacts=64, enable_contact=True)
            res = fcl.CollisionResult()
            if fcl.collide(oa, ob, req, res):
                pts = [np.asarray(c.pos) for c in res.contacts]
                if b == "part":
                    pts = [p for p in pts if np.linalg.norm(p - st.tcp_world) > self.nozzle_exclusion]
                    if not pts and res.contacts:
                        continue
                out.append({"a": a, "b": b, "kind": "collision", "point": (pts[0].round(2).tolist() if pts else None)})
                dmin = 0.0 if dmin is None else min(dmin, 0.0)
                continue
            if distances and self.clearance > 0 and b != "part" and a != "nozzle":
                dreq = fcl.DistanceRequest(enable_nearest_points=True)
                dres = fcl.DistanceResult()
                d = fcl.distance(oa, ob, dreq, dres)
                dmin = d if dmin is None else min(dmin, d)
                if d < self.clearance:
                    out.append({"a": a, "b": b, "kind": "clearance", "distance": round(float(d), 3),
                                "point": np.asarray(dres.nearest_points[0]).round(2).tolist()})
        return {"pairs": out, "min_distance": dmin, "mode": self.mode, "clearance": self.clearance}

    def posed_meshes(self, st: MachineState, which: str = "full"):
        """Posed meshes per body (for display/animation)."""
        import trimesh

        T = self.transforms(st)
        out = {}
        for p in sorted((self.cache / "bodies").glob("*.npz")):
            name = p.stem
            if name == "excluded" or name not in T:
                continue
            z = np.load(p)
            v, f = z[f"{which}_v"].astype(float), z[f"{which}_f"]
            R, t = T[name]
            out[name] = trimesh.Trimesh(v @ R.T + t, f, process=False)
        return out
