# SPDX-License-Identifier: AGPL-3.0-or-later
"""The twin must not load the same G-code again and again (27 GB of RAM seen) and has a memory guard."""
import threading
import time

from d5x_soak import klipper_view as kv


def test_toolpath_loaded_once_even_when_asked_often(monkeypatch):
    calls = []

    def slow_get(self, path, timeout=4.0):
        calls.append(path)
        time.sleep(0.2)
        return b"G1 X1 Y1 E1\n"

    monkeypatch.setattr(kv.Klipper, "get", slow_get)
    k = kv.Klipper("http://127.0.0.1:1")
    for _ in range(300):                       # the page asks about 30 times a second
        k.toolpath_async("a.gcode")
    deadline = time.time() + 5
    while "a.gcode" not in k.jobs and time.time() < deadline:
        time.sleep(0.05)
    assert "a.gcode" in k.jobs
    assert len(calls) == 1
    assert threading.active_count() < 10


def test_process_memory_is_readable_and_guard_limits_exist():
    assert kv.process_mb() > 10
    assert kv.MEMORY_LIMIT_MB > kv.MEMORY_WARN_MB > 500
