# DTC test helpers: build kin_d5x.c stand-alone and load the geometry
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Builds klippy/chelper/kin_d5x.c + trapq.c into a small shared library with
the system gcc and loads it with cffi, without importing the klippy package
(works on Windows with MinGW gcc and on Linux)."""

import glob
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import cffi

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHELPER = ROOT / "klippy" / "chelper"
KINEMATICS = ROOT / "klippy" / "kinematics"


def _load_file_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def find_gcc():
    gcc = os.environ.get("D5X_GCC") or shutil.which("gcc")
    if gcc:
        return gcc
    # WinLibs installed by winget (Windows)
    base = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages")
    hits = glob.glob(
        os.path.join(
            base, "BrechtSanders.WinLibs*", "mingw64", "bin", "gcc.exe"
        )
    )
    return hits[0] if hits else None


_CACHE = {}


def load_lib():
    """Return (ffi, lib) for kin_d5x.c + trapq.c (built once per process)."""
    if "lib" in _CACHE:
        return _CACHE["ffi"], _CACHE["lib"]
    gcc = find_gcc()
    if gcc is None:
        raise RuntimeError("gcc not found (set D5X_GCC)")
    chelper = _load_file_module("d5x_chelper_defs", CHELPER / "__init__.py")
    outdir = pathlib.Path(tempfile.mkdtemp(prefix="d5x_kin_"))
    ext = ".dll" if sys.platform.startswith("win") else ".so"
    lib_path = outdir / ("d5x_kin" + ext)
    cmd = [
        gcc,
        "-Wall",
        "-O2",
        "-shared",
        "-fPIC",
        "-o",
        str(lib_path),
        str(CHELPER / "kin_d5x.c"),
        str(CHELPER / "trapq.c"),
    ]
    env = dict(os.environ)
    env["PATH"] = os.path.dirname(gcc) + os.pathsep + env.get("PATH", "")
    subprocess.run(cmd, check=True, env=env)
    if sys.platform.startswith("win"):
        os.add_dll_directory(os.path.dirname(gcc))
    ffi = cffi.FFI()
    ffi.cdef("struct stepper_kinematics; struct trapq; struct d5x_geom;")
    ffi.cdef(chelper.defs_trapq)
    ffi.cdef(chelper.defs_kin_d5x)
    lib = ffi.dlopen(str(lib_path))
    _CACHE.update(ffi=ffi, lib=lib, path=lib_path)
    return ffi, lib


def geometry_module():
    return _load_file_module("d5x_geometry", KINEMATICS / "d5x_geometry.py")


def make_geometry(params=None):
    """Geometry of CAD v12 (6 carriages, archived tilt machine) unless params
    are given: the legacy tests and tooling compare against the v12 twin."""
    from v12_params import V12_PARAMS

    ffi, lib = load_lib()
    mod = geometry_module()
    return mod, mod.D5XGeometry(params or dict(V12_PARAMS), ffi, lib)


def make_geometry_v15(params=None):
    """Geometry with the defaults of d5x_geometry.py (CAD v15)."""
    ffi, lib = load_lib()
    mod = geometry_module()
    return mod, mod.D5XGeometry(params or {}, ffi, lib)
