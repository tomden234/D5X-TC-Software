# DTC geometry helper for the C kinematics (kin_d5x.c)
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Pure Python (no klippy imports) so that it can be used by the Klipper
# kinematics (kinematics/d5x.py), by the G-code module (extras/d5x_kinematics.py)
# and by stand-alone tests against the digital twin (test/d5x/).
"""Machine geometry of the DTC (interface I1, d5x_machine.json v12).

Pose conventions (I3 v0.1):
  toolhead position: [X, Y, Z, E, A, B, P, Q]
    X Y Z  nozzle tip (TCP) in machine world coordinates (mm)
    A B    bed angles (deg): bed normal n = Ry(B) Rx(A) ez
    P Q    head tilt (deg, >= 0) and azimuth (deg, 0 = +X, counter-clockwise)
  trapq pose (7): x, y, z, a, b, i, j with i = sin P cos Q, j = sin P sin Q
"""

import math

# Default values: I1 d5x_machine.json (CAD v15, 04.12.2026: 3 carriages, tower
# circle 20 mm towards the door). Cone axes = Hexapod.cone_axes() of the twin.
DEFAULTS = {
    # head (delta)
    "tower_angles": [210.0, 330.0, 90.0],
    "towers_center": [0.0, -20.0],
    "tower_radius_extra": [0.0, 0.0, 0.0],  # v23: tower C stands further back
    "carriage_joint_radius": 280.0,
    "carriage_joint_tangential_offset": 40.0,
    "arm_length": 540.0,
    "joint_plane_height": 191.0,
    "effector_joints": [
        -63.30127,
        39.641016,
        -23.30127,
        -29.641016,
        23.30127,
        -29.641016,
        63.30127,
        39.641016,
        40,
        80,
        -40,
        80,
    ],
    "effector_cone_axes": [
        -0.410646107,
        -0.34866343,
        0.84249842,
        -0.405632407,
        -0.367464113,
        0.83691844,
        0.405632407,
        -0.367464113,
        0.83691844,
        0.410646107,
        -0.34866343,
        0.84249842,
        1.99614678e-05,
        0.387713985,
        0.921779727,
        -1.99614678e-05,
        0.387713985,
        0.921779727,
    ],
    "carriage_cone_axes": [
        -0.436215758,
        -0.259840645,
        0.861509519,
        -0.415274192,
        -0.277564427,
        0.86631711,
        0.415274192,
        -0.277564427,
        0.86631711,
        0.436215758,
        -0.259840645,
        0.861509519,
        0.00335481286,
        0.525350309,
        0.850879426,
        -0.00335481286,
        0.525350309,
        0.850879426,
    ],
    "arm_angle_max": 68.0,
    "effector_cone_limit": 57.0,
    "carriage_cone_limit": 40.0,
    "error_amplification_max": 8.0,
    "carriage_z_min": 455.0,
    "carriage_z_max": 1266.0,
    # bed (3-PRS)
    "bed_star_joint_radius": 270.0,
    "bed_star_joint_z": -20.0,
    "bed_slider_pivot_radius": 262.0,
    "bed_strut_length": 90.0,
    "bed_heave": 0.0,
    "bed_tilt_max": 30.0,
    "bed_slider_min": -120.0,
    "bed_slider_max": 150.2,
    "bed_strut_lean_min": -31.5,
    "bed_strut_lean_max": 17.5,
    "bed_condition_max": 1000.0,
    # build volume and simplified head hull
    "print_radius": 210.0,
    "print_height": 500.0,
    "plate_radius": 220.0,
    "clearance": 2.3,
    # Head hull for the bed-plane collision check: discs (height above the
    # nozzle tip, radius) around the tool axis = band-wise maximum radius of
    # the CAD head body (v12, nozzle zone h < 3 / r < 6 left out), i.e.
    # stricter than the body itself. A point hull from the CAD
    # (head_hull_file, scripts/d5x/make_head_hull.py) replaces it.
    "head_hull": [
        (3.2, 20.6),
        (6, 24.0),
        (8, 30.4),
        (10, 31.2),
        (12, 35.2),
        (15, 68.0),
        (20, 46.5),
        (25, 39.2),
        (30, 62.8),
        (40, 65.3),
        (60, 66.0),
        (80, 66.0),
        (120, 66.2),
        (160, 94.9),
        (200, 52.2),
        (247, 52.2),
    ],
    "head_hull_points": None,
}

ARM_NAMES = ["a1", "a2", "b1", "b2", "c1", "c2"]
CARRIAGE_NAMES = ["a", "b", "c"]  # CAD v15: one carriage per tower
LEG_NAMES = ["a", "b", "c"]

# Index order of the limit table (kin_d5x.c, enum LIM_*)
LIMIT_KEYS = [
    "carriage_z_min",
    "carriage_z_max",
    "arm_angle_max",
    "effector_cone_limit",
    "carriage_cone_limit",
    "error_amplification_max",
    "bed_tilt_max",
    "bed_slider_min",
    "bed_slider_max",
    "bed_strut_lean_min",
    "bed_strut_lean_max",
    "bed_condition_max",
    "print_radius",
    "print_height",
    "clearance",
    "plate_radius",
]

# Violation bits (kin_d5x.c, enum V_*) = reason codes of the twin (DT1)
VIOLATIONS = [
    "build_volume",
    "bed_tilt",
    "bed_stroke",
    "bed_strut",
    "bed_singularity",
    "angle_representation",
    "arm_reach",
    "arm_angle",
    "carriage_stroke",
    "joint_effector",
    "joint_carriage",
    "head_singularity",
    "collision",
    "numeric",
]

# Check flags (kin_d5x.c, enum CF_*)
CF_VOLUME = 1 << 0
CF_AMPLIFICATION = 1 << 1
CF_BED_COND = 1 << 2
CF_COLLISION = 1 << 3
CF_ALL = CF_VOLUME | CF_AMPLIFICATION | CF_BED_COND | CF_COLLISION

METRIC_NAMES = [
    "arm_angle_max",
    "joint_effector_max",
    "joint_carriage_max",
    "error_amplification",
    "bed_condition",
    "bed_tilt",
    "slider_min",
    "slider_max",
    "strut_lean_min",
    "strut_lean_max",
    "carriage_z_min",
    "carriage_z_max",
    "bed_radius",
    "bed_height",
    "hull_clearance",
    "bed_yaw",
]


def violation_codes(bits):
    return [name for k, name in enumerate(VIOLATIONS) if bits & (1 << k)]


def carriage_xy(params):
    """Carriage joint xy of the arms A1 A2 B1 B2 C1 C2 (like the twin:
    A1 = tower A, s = -1; A2 = tower A, s = +1)."""
    rc = params["carriage_joint_radius"]
    # one value for all towers, or one per tower (CAD v25: A, B 33.5, C 28.5)
    pc = params["carriage_joint_tangential_offset"]
    pcs = list(pc) if isinstance(pc, (list, tuple)) else [pc] * 3
    angles = params["tower_angles"]
    # v24: the towers are turned, the ball axes of the carriage joints are not (tangential offset direction)
    axes = params.get("joint_angles") or angles
    out = []
    for k in range(6):
        phi = math.radians(angles[k // 2])
        ux, uy = math.cos(phi), math.sin(phi)
        psi = math.radians(axes[k // 2])
        tx, ty = -math.sin(psi), math.cos(psi)
        s = -1.0 if k % 2 == 0 else 1.0
        cx, cy = params.get("towers_center", (0.0, 0.0))
        r = rc + params.get("tower_radius_extra", (0.0, 0.0, 0.0))[k // 2]
        p = pcs[k // 2]
        out += [cx + r * ux + s * p * tx, cy + r * uy + s * p * ty]
    return out


def hull_points(params, ring=24):
    """Hull points (head frame): from head_hull_points if given, else rings
    of `ring` points on the head_hull discs."""
    pts = params.get("head_hull_points")
    if pts:
        return [list(map(float, p)) for p in pts]
    out = []
    for h, r in params["head_hull"]:
        # polygon around the disc (circumscribed: radius / cos(pi / ring))
        rr = r / math.cos(math.pi / ring)
        for k in range(ring):
            a = 2.0 * math.pi * k / ring
            out.append([rr * math.cos(a), rr * math.sin(a), h])
    return out


def head_axis(p_deg, q_deg):
    """Tool axis projection (i, j) from head tilt P and azimuth Q."""
    p, q = math.radians(p_deg), math.radians(q_deg)
    return math.sin(p) * math.cos(q), math.sin(p) * math.sin(q)


def head_angles(i, j):
    """Inverse of head_axis: (P, Q) in degrees (Q = 0 if P = 0)."""
    s = math.sqrt(i * i + j * j)
    if s < 1e-12:
        return 0.0, 0.0
    return math.degrees(math.asin(min(1.0, s))), math.degrees(
        math.atan2(j, i)
    ) % 360.0


def axis_angle_deg(i0, j0, i1, j1):
    """Angle between two tool axes given by their projections (deg)."""
    k0 = math.sqrt(max(0.0, 1.0 - i0 * i0 - j0 * j0))
    k1 = math.sqrt(max(0.0, 1.0 - i1 * i1 - j1 * j1))
    c = i0 * i1 + j0 * j1 + k0 * k1
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


class D5XGeometry:
    """Owns the C geometry object (struct d5x_geom) and wraps the C helpers."""

    def __init__(self, params, ffi_main, ffi_lib):
        p = dict(DEFAULTS)
        p.update(params or {})
        self.params = p
        self.ffi = ffi_main
        self.lib = ffi_lib
        self.geom = ffi_main.gc(ffi_lib.d5x_geom_alloc(), ffi_lib.d5x_geom_free)
        self.carriage_xy = carriage_xy(p)
        ffi_lib.d5x_geom_set_head(
            self.geom,
            p["arm_length"],
            p["joint_plane_height"],
            self._arr(self.carriage_xy),
            self._arr(p["effector_joints"]),
        )
        ffi_lib.d5x_geom_set_cone_axes(
            self.geom,
            self._arr(
                list(p["effector_cone_axes"]) + list(p["carriage_cone_axes"])
            ),
        )
        ffi_lib.d5x_geom_set_bed(
            self.geom,
            self._arr(p["tower_angles"]),
            p["bed_star_joint_radius"],
            p["bed_star_joint_z"],
            p["bed_slider_pivot_radius"],
            p["bed_strut_length"],
            p["bed_heave"],
        )
        lim = [float(p[k]) for k in LIMIT_KEYS]
        ffi_lib.d5x_geom_set_limits(self.geom, self._arr(lim), len(lim))
        hull = hull_points(p)
        self.hull_count = len(hull)
        ffi_lib.d5x_geom_set_hull(
            self.geom,
            self._arr([c for pt in hull for c in pt] or [0.0]),
            len(hull),
        )
        self.tool_offset = (0.0, 0.0, 0.0)

    def _arr(self, values, n=None):
        values = [float(v) for v in values]
        return self.ffi.new("double[]", values if n is None else n)

    # ------------------------------------------------------------------ poses
    @staticmethod
    def pose7(x, y, z, a=0.0, b=0.0, p=0.0, q=0.0):
        i, j = head_axis(p, q)
        return [x, y, z, a, b, i, j]

    def set_tool_offset(self, offset):
        self.tool_offset = tuple(float(v) for v in offset)
        self.lib.d5x_geom_set_tool_offset(self.geom, *self.tool_offset)

    def joints(self, pose):
        out = self.ffi.new("double[9]")
        self.lib.d5x_joints(self.geom, self._arr(pose), out)
        return list(out)

    def head_ik(self, pose):
        out = self.ffi.new("double[6]")
        self.lib.d5x_head_ik(self.geom, self._arr(pose), out)
        return list(out)

    def bed_ik(self, a, b, heave=None):
        out = self.ffi.new("double[25]")
        h = self.params["bed_heave"] if heave is None else heave
        self.lib.d5x_bed_ik(self.geom, a, b, h, out)
        o = list(out)
        return {
            "slider": o[0:3],
            "lean": o[3:6],
            "R": [o[6:9], o[9:12], o[12:15]],
            "p": o[15:18],
            "yaw": o[18],
            "tilt": o[19],
            "ok": bool(o[20]),
            "dr": o[21:24],
        }

    def check_pose(self, pose, flags=CF_ALL):
        m = self.ffi.new("double[16]")
        bits = self.lib.d5x_check_pose(self.geom, self._arr(pose), flags, m)
        return bits, dict(zip(METRIC_NAMES, list(m)))

    def check_segment(self, start, end, move_d, samples, flags=CF_ALL):
        out = self.ffi.new("double[4]")
        bits = self.lib.d5x_check_segment(
            self.geom,
            self._arr(start),
            self._arr(end),
            move_d,
            samples,
            flags,
            out,
        )
        return bits, list(out)

    def head_fk(self, zc, guess=(0.0, 0.0, 150.0, 0.0, 0.0, 0.0)):
        out = self.ffi.new("double[6]")
        it = self.lib.d5x_head_fk(
            self.geom, self._arr(zc), self._arr(guess), out
        )
        return (list(out) if it >= 0 else None), it

    def bed_fk(self, slider, guess=(0.0, 0.0, 0.0)):
        out = self.ffi.new("double[3]")
        it = self.lib.d5x_bed_fk(
            self.geom, self._arr(slider), self._arr(guess), out
        )
        return (list(out) if it >= 0 else None), it

    def bed_world_to_bed(self, a, b, point):
        """World point -> bed coordinates (for the F semantics of I3)."""
        st = self.bed_ik(a, b)
        R, p = st["R"], st["p"]
        d = [point[k] - p[k] for k in range(3)]
        return [sum(R[r][c] * d[r] for r in range(3)) for c in range(3)]
