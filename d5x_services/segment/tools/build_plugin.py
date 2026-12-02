#!/usr/bin/env python3
# D5X: AP5 - builds the installable OrcaSlicer plugin folder and zip.
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Usage: python tools/build_plugin.py [--out dist]

Creates ``dist/D5X-Teile-erkennen/`` with the entry file ``d5x_teile_erkennen.py`` and the wheel
``d5x_segment-<version>-py3-none-any.whl`` next to it (OrcaSlicer extracts wheels that sit next to
a plugin entry file and puts them on sys.path), plus ``dist/D5X-Teile-erkennen.zip`` for
Plugins -> Install from file. Pure Python, no compiler needed.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "dist"))
    a = ap.parse_args()
    out = Path(a.out)
    folder = out / "D5X-Teile-erkennen"
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    # build from a temporary copy so that setuptools leaves no build/ or *.egg-info in the repo
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        src.mkdir()
        for name in ("pyproject.toml", "README.md"):
            shutil.copy2(ROOT / name, src / name)
        shutil.copytree(ROOT / "d5x_segment", src / "d5x_segment",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "-q",
                        "-w", str(folder), str(src)], check=True)
    shutil.copy2(ROOT / "plugin" / "d5x_teile_erkennen.py", folder / "d5x_teile_erkennen.py")
    zpath = out / "D5X-Teile-erkennen.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(folder.iterdir()):
            z.write(f, f"D5X-Teile-erkennen/{f.name}")
    for f in sorted(folder.iterdir()):
        print(f"{f.name}  {f.stat().st_size} bytes")
    print(f"zip: {zpath}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
