# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Locations of the optional KI parts (GeoSAM2 code and weights), overridable by environment.

Search order for each item: environment variable, then the D5XSlicer data folder
(``%APPDATA%/D5XSlicer/d5x/segment`` on Windows, ``~/.config/D5XSlicer/d5x/segment`` elsewhere),
then the developer layout ``C:/dev/models`` / ``C:/dev/ext``.
Model weights never live in git or in Nextcloud.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

GEOSAM2_COMMIT = "b5de23c60ab487d407b623d394a1614f9714761c"   # VAST-AI-Research/GeoSAM2 main, 2026-05-07
GEOSAM2_REPO_URL = "https://github.com/VAST-AI-Research/GeoSAM2.git"
GEOSAM2_HF_REVISION = "ba92f5f50418f2fe9af1078448b63176df13b1ee"
GEOSAM2_WEIGHTS = {
    # file name: (size in bytes, sha256) as published on huggingface.co/VAST-AI/GeoSAM2
    "geosam2.pt": (615627435, "2e391c0d9455fe92b69d61cdc94754d9b8081b9b541d09e1b6a3a55ebf6c6de0"),
    "geosam2-bf16.pt": (308000410, "0d169ad2a4ee273646bd44685fdfb72d565dd775a89ec6c13a06bb93a2d4ea84"),
}


def data_dir() -> Path:
    env = os.environ.get("D5X_SEGMENT_HOME")
    if env:
        return Path(env)
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "D5XSlicer" / "d5x" / "segment"


def _first_existing(candidates: list[Path]) -> Path | None:
    for c in candidates:
        if c and c.exists():
            return c
    return None


def geosam2_repo() -> Path | None:
    """Folder that contains the GeoSAM2 ``sam2`` package (repository checkout)."""
    env = os.environ.get("D5X_GEOSAM2_REPO")
    cands = [Path(env)] if env else []
    cands += [data_dir() / "geosam2" / "code", Path("C:/dev/ext/GeoSAM2")]
    found = _first_existing([c for c in cands if (c / "sam2" / "build_sam.py").exists()] or [])
    return found


def geosam2_checkpoint() -> Path | None:
    env = os.environ.get("D5X_GEOSAM2_CKPT")
    cands = [Path(env)] if env else []
    cands += [data_dir() / "geosam2" / "geosam2.pt", Path("C:/dev/models/geosam2/geosam2.pt")]
    return _first_existing(cands)
