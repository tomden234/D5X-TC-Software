# D5X: segmentation service (AP5) - installs the optional KI part from inside the slicer (G4).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""One-click installation of the GeoSAM2 path, started from the plugin ("KI einrichten").

Steps (each skipped when already done, every download checked):
1. Python packages into ``<data_dir>/env`` with the slicer's bundled ``uv`` (fallback: pip):
   PyTorch + torchvision from download.pytorch.org (``cpu`` or ``cu128`` wheels), then
   hydra-core, omegaconf, iopath, opencv-python-headless, pillow, tqdm, scipy, trimesh, embreex.
2. GeoSAM2 code (Apache-2.0) as a zip of the pinned commit from GitHub into
   ``<data_dir>/geosam2/code`` (only ``sam2/``, LICENSE, NOTICE, README.md).
3. GeoSAM2 weights ``geosam2.pt`` (Apache-2.0, 615,627,435 bytes, SHA-256 pinned) from
   Hugging Face into ``<data_dir>/geosam2/geosam2.pt``.

Nothing is installed outside ``<data_dir>``; no system settings are changed. Total download
about 0.9 GB (CPU) or 3.5 GB (CUDA, mostly PyTorch).
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from . import config

Progress = Callable[[str, float], None]   # (message, fraction 0..1 or -1 for unknown)

TORCH_INDEX = {"cpu": "https://download.pytorch.org/whl/cpu", "cuda": "https://download.pytorch.org/whl/cu128"}
TORCH_PACKAGES = ["torch>=2.3", "torchvision"]
OTHER_PACKAGES = ["hydra-core>=1.3", "omegaconf>=2.3", "iopath", "opencv-python-headless", "pillow", "tqdm",
                  "numpy", "scipy", "trimesh", "embreex"]
CODE_URL = f"https://codeload.github.com/VAST-AI-Research/GeoSAM2/zip/{config.GEOSAM2_COMMIT}"
WEIGHTS_URL = (f"https://huggingface.co/VAST-AI/GeoSAM2/resolve/{config.GEOSAM2_HF_REVISION}/geosam2.pt")


def env_dir() -> Path:
    return config.data_dir() / "env"


def plan(variant: str = "cpu") -> list[str]:
    """Steps that still need to run (empty list = everything installed)."""
    steps = []
    if not (env_dir() / "torch").exists():
        steps.append(f"packages:{variant}")
    if not (config.data_dir() / "geosam2" / "code" / "sam2" / "build_sam.py").exists():
        steps.append("code")
    w = config.data_dir() / "geosam2" / "geosam2.pt"
    if not w.exists() or w.stat().st_size != config.GEOSAM2_WEIGHTS["geosam2.pt"][0]:
        steps.append("weights")
    return steps


def find_uv() -> str | None:
    env = os.environ.get("D5X_UV")
    if env and Path(env).exists():
        return env
    exe = "uv.exe" if sys.platform == "win32" else "uv"
    cands = [Path(sys.executable).parent / "tools" / "uv" / exe,
             Path(sys.base_prefix).parent / "tools" / "uv" / exe,
             Path(sys.base_prefix).parent / "resources" / "tools" / "uv" / exe]
    for c in cands:
        if c.exists():
            return str(c)
    return shutil.which("uv")


def python_executable() -> str:
    """The interpreter that will run the service (the slicer's bundled Python)."""
    env = os.environ.get("D5X_SEGMENT_PYTHON")
    if env:
        return env
    base = Path(sys.base_prefix)
    for c in (base / "python.exe", base / "bin" / "python3", base / "bin" / "python"):
        if c.exists():
            return str(c)
    return sys.executable


def install_command(packages: list[str], index_url: str | None, uv: str | None, python: str,
                    target: Path) -> list[str]:
    if uv:
        cmd = [uv, "pip", "install", "--python", python, "--no-python-downloads", "--target", str(target)]
    else:
        cmd = [python, "-m", "pip", "install", "--target", str(target), "--upgrade"]
    if index_url:
        cmd += ["--index-url", index_url]
    return cmd + packages


def sha256_of(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def download(url: str, dst: Path, progress: Progress, expected_size: int | None = None,
             expected_sha256: str | None = None) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "D5XSlicer-segment-setup"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as out:
        total = int(r.headers.get("Content-Length") or expected_size or 0)
        done = 0
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            out.write(b)
            done += len(b)
            progress(f"{dst.name}: {done / 1e6:.0f} MB", done / total if total else -1.0)
    size = tmp.stat().st_size
    if expected_size is not None and size != expected_size:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"{dst.name}: size {size} != {expected_size}")
    if expected_sha256 is not None and sha256_of(tmp) != expected_sha256:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"{dst.name}: SHA-256 mismatch")
    tmp.replace(dst)
    return dst


def extract_geosam2(zip_path: Path, dest: Path) -> int:
    """Extract only the inference package (sam2/) and the licence files; returns file count.
    Paths are checked so that no entry can escape ``dest``."""
    keep_top = {"sam2"}
    keep_files = {"LICENSE", "NOTICE", "README.md"}
    n = 0
    dest.mkdir(parents=True, exist_ok=True)
    root = dest.resolve()
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            parts = Path(info.filename).parts
            if len(parts) < 2 or info.is_dir():
                continue
            rel = Path(*parts[1:])            # strip "GeoSAM2-<commit>/"
            if rel.parts[0] not in keep_top and str(rel) not in keep_files:
                continue
            if rel.suffix in (".so", ".pyd", ".dll", ".exe"):
                continue
            target = (dest / rel).resolve()
            if root not in target.parents:
                raise RuntimeError(f"unsafe path in archive: {info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            n += 1
    return n


def run_setup(variant: str, progress: Progress) -> None:
    """Run all missing steps. ``variant``: 'cpu' (Hendrik, AMD) or 'cuda' (Tom, NVIDIA)."""
    if variant not in TORCH_INDEX:
        raise ValueError("variant must be cpu or cuda")
    steps = plan(variant)
    uv = find_uv()
    py = python_executable()
    for i, step in enumerate(steps):
        frac0 = i / max(len(steps), 1)
        if step.startswith("packages"):
            for pkgs, index in ((TORCH_PACKAGES, TORCH_INDEX[variant]), (OTHER_PACKAGES, None)):
                cmd = install_command(pkgs, index, uv, py, env_dir())
                progress("Installiere " + ", ".join(pkgs), frac0)
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
                res = subprocess.run(cmd, capture_output=True, text=True, creationflags=flags)
                if res.returncode != 0:
                    raise RuntimeError("Paketinstallation fehlgeschlagen:\n" + res.stderr[-2000:])
        elif step == "code":
            zp = config.data_dir() / "geosam2" / "geosam2_code.zip"
            download(CODE_URL, zp, lambda m, f: progress("GeoSAM2-Code: " + m, frac0))
            extract_geosam2(zp, config.data_dir() / "geosam2" / "code")
            zp.unlink(missing_ok=True)
        elif step == "weights":
            size, sha = config.GEOSAM2_WEIGHTS["geosam2.pt"]
            download(WEIGHTS_URL, config.data_dir() / "geosam2" / "geosam2.pt",
                     lambda m, f: progress("GeoSAM2-Gewichte: " + m, frac0 + f / max(len(steps), 1) if f >= 0 else frac0),
                     expected_size=size, expected_sha256=sha)
    progress("KI-Teileerkennung eingerichtet", 1.0)
