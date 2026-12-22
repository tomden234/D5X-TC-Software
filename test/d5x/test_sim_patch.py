"""Die Sim-Korrekturen aus install.sh --sim (patch_heizen.py) müssen auf die Quellen in diesem Repo passen."""

import ast
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_patch_fits_and_can_run_twice(tmp_path):
    c, py = tmp_path / "gpiocmds.c", tmp_path / "clocksync.py"
    shutil.copy(ROOT / "src/gpiocmds.c", c)
    shutil.copy(ROOT / "klippy/clocksync.py", py)
    cmd = [sys.executable, str(ROOT / "deploy/d5x/sim/patch_heizen.py"), c, py]
    subprocess.run(cmd, check=True)
    once = c.read_text(), py.read_text()
    assert "Missed scheduling" not in once[0]
    assert "d5x_offset" in once[1]
    ast.parse(once[1])
    subprocess.run(cmd, check=True)
    assert (c.read_text(), py.read_text()) == once
