"""Die Sim-Korrekturen aus install.sh --sim (patch_heizen.py) müssen auf die Quellen in diesem Repo passen."""

import ast
import importlib.util
import shutil
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_patch_fits_and_can_run_twice(tmp_path):
    c, py = tmp_path / "gpiocmds.c", tmp_path / "clocksync.py"
    shutil.copy(ROOT / "src/gpiocmds.c", c)
    shutil.copy(ROOT / "klippy/clocksync.py", py)
    sched = tmp_path / "sched.c"
    shutil.copy(ROOT / "src/sched.c", sched)
    cmd = [sys.executable, str(ROOT / "deploy/d5x/sim/patch_heizen.py")]
    cmd += [c, py, sched]
    subprocess.run(cmd, check=True)
    once = c.read_text(), py.read_text()
    assert "Missed scheduling" not in once[0]
    assert "d5x_offset" in once[1]
    assert "pos == &sentinel_timer" in sched.read_text()
    ast.parse(once[1])
    subprocess.run(cmd, check=True)
    assert (c.read_text(), py.read_text()) == once


def test_second_board_keeps_a_constant_offset_after_a_stall(tmp_path):
    """Laptop 22.12. at 50x and 100x: "stepcompress ... Invalid sequence" in the extruder (second board)."""
    c, py = tmp_path / "gpiocmds.c", tmp_path / "clocksync.py"
    shutil.copy(ROOT / "src/gpiocmds.c", c)
    shutil.copy(ROOT / "klippy/clocksync.py", py)
    sched = tmp_path / "sched.c"
    shutil.copy(ROOT / "src/sched.c", sched)
    cmd = [sys.executable, str(ROOT / "deploy/d5x/sim/patch_heizen.py")]
    cmd += [c, py, sched]
    subprocess.run(cmd, check=True)
    spec = importlib.util.spec_from_file_location("sim_clocksync", py)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    freq = 50_000_000.0

    def sync(cls, start, rtt, *args):
        """clock estimate of a board that started at second <start>, known to +- rtt/2"""
        reactor = types.SimpleNamespace(register_timer=lambda cb: None)
        s = cls(reactor, *args)
        s.mcu_freq = freq
        true = -start * freq
        s.d5x_offset = (true - 0.4 * rtt * freq, true + 0.6 * rtt * freq)
        s.time_avg = 1000.0
        s.clock_avg = s.time_avg * freq + sum(s.d5x_offset) / 2
        s.clock_est = (s.time_avg, s.clock_avg, freq)
        return s

    main = sync(mod.ClockSync, 20, 0.3)
    second = sync(mod.SecondarySync, 23, 0.3, main)
    # board second = shared time - start, print time = main board second: offset 23 - 20
    steps = []
    for print_time, rtt in ((990.0, 0.3), (990.5, 3.0), (1100.0, 0.001)):
        main.d5x_offset = (-20 * freq - rtt * freq / 3, -20 * freq + 1.0)
        assert second.calibrate_clock(print_time, 1100.0) == (3.0, freq)
        steps.append(second.print_time_to_clock(print_time))
    assert steps == sorted(steps)
    assert steps[0] == int((990.0 - 3.0) * freq)
