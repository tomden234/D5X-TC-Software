# SPDX-License-Identifier: AGPL-3.0-or-later
"""Firmware cross-check: kin_d5x.c of D5X-Klipper (AP9, commit d19246fa) compiled stand-alone.

This is the C kinematics the printer will run, not the step generator: the comparison is exact per
pose (carriage heights, slider positions, limit codes), it does not simulate steps or timing. The
full Kalico simulator needs Linux; with it the same poses can be replayed (AP9 plan_i3.py)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import d5x_geometry as geo

HERE = Path(__file__).parent
CDEF = """
struct d5x_geom;
struct d5x_geom *d5x_geom_alloc(void);
void d5x_geom_free(struct d5x_geom *g);
void d5x_geom_set_head(struct d5x_geom *g, double arm_length, double joint_plane_height, const double *carriage_xy, const double *effector_xy);
void d5x_geom_set_tool_offset(struct d5x_geom *g, double ox, double oy, double oz);
void d5x_geom_set_cone_axes(struct d5x_geom *g, const double *cones);
void d5x_geom_set_limits(struct d5x_geom *g, const double *lim, int count);
void d5x_geom_set_hull(struct d5x_geom *g, const double *pts, int count);
void d5x_geom_set_bed(struct d5x_geom *g, const double *tower_angles, double star_r, double star_z, double pivot_r, double strut_len, double heave);
void d5x_bed_ik(struct d5x_geom *g, double a, double b, double heave, double *out);
void d5x_head_ik(struct d5x_geom *g, const double *pose, double *zc);
int d5x_head_fk(struct d5x_geom *g, const double *zc, const double *guess, double *out);
int d5x_bed_fk(struct d5x_geom *g, const double *slider, const double *guess, double *out);
int d5x_check_pose(struct d5x_geom *g, const double *pose, int flags, double *metrics);
void d5x_joints(struct d5x_geom *g, const double *pose, double *out);
int d5x_check_segment(struct d5x_geom *g, const double *start, const double *end, double move_d, int samples, int flags, double *out);
"""


def find_gcc() -> str | None:
    for c in (os.environ.get("D5X_GCC"), shutil.which("gcc"), r"C:\Strawberry\c\bin\gcc.exe"):
        if c and Path(c).exists():
            return c
    return None


def build(out_dir: Path) -> Path:
    src = b"".join((HERE / f).read_bytes() for f in ("kin_d5x.c", "compiler.h", "trapq.h", "itersolve.h"))
    lib = Path(out_dir) / f"d5x_kin_{hashlib.sha1(src).hexdigest()[:10]}{'.dll' if sys.platform == 'win32' else '.so'}"
    if lib.exists():
        return lib
    gcc = find_gcc()
    if gcc is None:
        raise RuntimeError("gcc not found (set D5X_GCC)")
    lib.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PATH=str(Path(gcc).parent) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([gcc, "-O2", "-shared", "-fPIC", "-static-libgcc", f"-I{HERE}", "-o", str(lib), str(HERE / "kin_d5x.c")],
                   check=True, env=env, capture_output=True, text=True)
    return lib


class Firmware:
    """D5XGeometry of AP9 with the tool offsets of I1."""

    def __init__(self, out_dir, tool_offsets: dict | None = None, params: dict | None = None):
        import cffi

        ffi = cffi.FFI()
        ffi.cdef(CDEF)
        lib = build(Path(out_dir))
        if sys.platform == "win32":
            os.add_dll_directory(str(lib.parent))
        hull = json.loads((HERE / "head_hull_v15.json").read_text(encoding="utf-8"))["points"]      # as in AP9's printer.cfg
        self.g = geo.D5XGeometry({**(params or {}), "head_hull_points": hull}, ffi, ffi.dlopen(str(lib)))
        self.offsets = {int(k): [float(x) for x in v] for k, v in (tool_offsets or {}).items()}
        self._tool = None

    def tool(self, t: int):
        if t != self._tool:
            self.g.set_tool_offset(self.offsets.get(t, (0.0, 0.0, 0.0)))
            self._tool = t

    def check(self, pose6, tool: int = 3):
        """(violation codes, joints[9], metrics) for x, y, z, a, b, p, q."""
        self.tool(tool)
        p7 = self.g.pose7(*pose6)
        bits, met = self.g.check_pose(p7)
        return geo.violation_codes(bits), self.g.joints(p7), met
