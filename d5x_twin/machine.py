# SPDX-License-Identifier: AGPL-3.0-or-later
# DTC digital twin - machine description (interface I1): loading, validation, derived arrays.
from __future__ import annotations

import copy
import json
import math
import os
from importlib import resources
from pathlib import Path

import numpy as np

DATA = resources.files("d5x_twin") / "data"


def default_machine_path() -> Path:
    # an older CAD forced by D5X_TWIN_CAD also needs its geometry: v23 moved towers, arms and docks
    old = os.environ.get("D5X_TWIN_CAD") in ("v21", "v20", "v18", "v15")
    v23 = os.environ.get("D5X_TWIN_CAD") == "v23"
    return Path(str(DATA / ("d5x_machine_v23.json" if v23 else "d5x_machine_v21.json" if old else "d5x_machine.json")))


def schema_path(name: str = "schema.json") -> Path:
    return Path(str(DATA / name))


def tilt_machine_path() -> Path:
    """Archived I1 1.1 with the 3-PRS tilting bed (before Tom's decision of 2026-12-03). Kept for the tilt tests
    and for the day the bed tilts again."""
    return Path(str(DATA / "d5x_machine_v12_tilt.json"))


# 3-PRS geometry of CAD v12. A fixed bed (I1 >= 1.2) has none; the values are only used to build the passive
# bed model, which then stays flat (tilt_max 0, stroke 0).
_BED_V12 = {"star_joint_radius": 270.0, "star_joint_z": -20.0, "slider_pivot_radius": 262.0, "strut_length": 90.0,
            "strut_lean_limits": [-31.5, 17.5], "spindle": {"lead": 4.0}}


def validate(d: dict) -> None:
    """Validate a machine dict against schema.json (raises jsonschema.ValidationError)."""
    import jsonschema

    name = Path(str(d.get("$schema", "schema.json"))).name
    schema = json.loads(schema_path(name if (DATA / name).is_file() else "schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(d, schema)


def _default_dynamics() -> dict:
    from .machine_v12 import dynamics_v12

    return dynamics_v12()


class Machine:
    """Typed view on d5x_machine.json with the arrays the kinematics need."""

    def __init__(self, d: dict):
        self.raw = copy.deepcopy(d)
        hx = d["hexapod"]
        self.arm_names = list(hx["arm_names"])
        self.L = float(hx["arm_length"])
        self.h = float(hx["joint_plane_height"])
        self.theta_max = float(hx["arm_angle_max"])
        self.zc_min = float(hx["carriage_z_min"])
        self.zc_max = float(hx["carriage_z_max"])
        self.cone_eff = float(hx["effector_cone_limit"])
        self.cone_car = float(hx["carriage_cone_limit"])
        self.amp_max = float(hx["error_amplification_max"])
        self.target_tilt = [(float(t["r_max"]), float(t["tilt"])) for t in hx["target_head_tilt"]]
        # I1 1.2: the head is held level unless Tom switches tilting on again. The design tilts stay the basis of
        # the joint cones, because the hardware (6 carriages, joints) is unchanged.
        self.head_tilt_enabled = bool(hx.get("head_tilt_enabled", True))
        towers = {t["name"]: t for t in d["towers"]}
        self.tower_names = [t["name"] for t in d["towers"]]
        self.tower_angle = {n: float(t["angle"]) for n, t in towers.items()}
        rc, pc = float(hx["carriage_joint_radius"]), float(hx["carriage_joint_tangential_offset"])
        ctr = d.get("towers_center", [0.0, 0.0])          # v15: tower circle 20 mm towards the door
        # v15: one carriage per tower carries both arms of the pair (3 motors); older machines have one per arm
        self.shared_carriage = int(hx.get("carriages", 6)) == 3
        P = []
        # v23: tower C stands further back than A and B
        radius = {n: float(t.get("joint_radius", rc)) for n, t in towers.items()}
        for name in self.arm_names:              # A1 = tower A, s = -1; A2 = tower A, s = +1
            phi = math.radians(self.tower_angle[name[0]])
            u = np.array([math.cos(phi), math.sin(phi), 0.0])
            # v24: towers A and B are turned (220/320 deg), the ball axes of their joints stay at 210/330
            psi = math.radians(float(towers[name[0]].get("joint_angle", self.tower_angle[name[0]])))
            t = np.array([-math.sin(psi), math.cos(psi), 0.0])
            s = -1.0 if name[1] == "1" else 1.0
            tw = towers[name[0]]
            # v25: towers A and B stand back without turning further, so the joint centre is given directly
            x, y = tw.get("joint_xy", (ctr[0] + radius[name[0]] * u[0], ctr[1] + radius[name[0]] * u[1]))
            P.append(np.array([x, y, 0.0]) + s * float(tw.get("joint_half_spacing", pc)) * t)
        self.P = np.array(P)                     # carriage joint xy (z filled by the IK)
        self.B = np.array([[j["x"], j["y"], 0.0] for j in hx["effector_joints"]])
        bed = d["bed"]
        self.bed_fixed = bed.get("kinematics") == "fixed"
        if self.bed_fixed:
            bed = {**_BED_V12, **bed, "tilt_max": 0.0, "slider_stroke": [0.0, 0.0]}
        self.bed_rs = float(bed["star_joint_radius"])
        self.bed_zs = float(bed["star_joint_z"])
        self.bed_rr = float(bed["slider_pivot_radius"])
        self.bed_ls = float(bed["strut_length"])
        self.bed_tilt_max = float(bed["tilt_max"])
        self.bed_stroke = tuple(float(v) for v in bed["slider_stroke"])
        self.bed_lean = tuple(float(v) for v in bed["strut_lean_limits"])
        self.bed_print_r = float(bed["print_diameter"]) / 2.0
        self.bed_lead = float(bed["spindle"]["lead"])
        self.bed_tower_angles = [self.tower_angle[n] for n in ("A", "B", "C")]
        bv = d["build_volume"]
        self.vol_r = float(bv["diameter"]) / 2.0
        self.vol_h = float(bv["height"])
        self.tool_offsets = {int(t["index"]): np.array(t["offset"], float) for t in d["tools"]}
        self.drives = d["drives"]
        self.geometry = d.get("geometry", {})
        # optional section (schema >= 1.1, DT2); older files fall back to the values of machine_v12.dynamics_v12()
        self.dynamics = d.get("dynamics") or _default_dynamics()

    # ------------------------------------------------------------------ helpers
    def target_head_tilt(self, r: float) -> float:
        """Design target tilt over the bed (kin12.spec: first band strict '<', the others '<=')."""
        for i, (r_max, tilt) in enumerate(self.target_tilt):
            if (r < r_max) if i == 0 else (r <= r_max):
                return tilt
        return 0.0

    def head_tilt_allowed(self, r: float) -> float:
        """Tilt the machine may use over the bed at radius r: the design target, or 0 while the head is held level."""
        return self.target_head_tilt(r) if self.head_tilt_enabled else 0.0

    def to_dict(self) -> dict:
        return copy.deepcopy(self.raw)


def load_machine(path: str | Path | None = None, validate_schema: bool = True) -> Machine:
    p = Path(path) if path else default_machine_path()
    d = json.loads(p.read_text(encoding="utf-8"))
    if validate_schema:
        validate(d)
    return Machine(d)
