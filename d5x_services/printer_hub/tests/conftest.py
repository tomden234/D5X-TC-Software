# SPDX-License-Identifier: AGPL-3.0-or-later
# D5XSlicer (D5X-TC) - printer hub (AP2): pytest fixtures (Moonraker mock, twin service, C++ command line tool).
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from d5x_moonraker_mock import MockServer  # noqa: E402

REPO = HERE.parents[2]


def _cli_path() -> Path | None:
    env = os.environ.get("D5X_HUB_CLI")
    cands = [Path(env)] if env else []
    cands += [REPO / "build" / "src" / "d5x" / "printer_hub" / cfg / "d5x_hub_cli.exe" for cfg in ("Release", "RelWithDebInfo", "Debug")]
    cands += [REPO / "build" / "src" / "d5x" / "printer_hub" / "d5x_hub_cli"]
    for c in cands:
        if c.exists():
            return c
    return None


@pytest.fixture
def mock():
    with MockServer(time_scale=200.0, print_seconds=60.0) as m:
        yield m


@pytest.fixture(scope="session")
def twin_url():
    """The real twin service (d5x_twin.service), in-process on a free port of 127.0.0.1."""
    try:
        import uvicorn
        from d5x_twin.service import create_app
    except Exception as e:  # pragma: no cover
        pytest.skip(f"d5x_twin not installed: {e}")
    app = create_app()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    th = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    th.start()
    t0 = time.time()
    while not server.started:
        if time.time() - t0 > 30:
            raise RuntimeError("twin service did not start")
        time.sleep(0.05)
    url = f"http://127.0.0.1:{port}"
    yield url
    server.should_exit = True
    th.join(timeout=10)
    sock.close()


@pytest.fixture(scope="session")
def cli():
    exe = _cli_path()
    if exe is None:
        pytest.skip("d5x_hub_cli not built (set D5X_HUB_CLI)")

    def run(*args, printer=None, twin=None, timeout=900, expect=None):
        cmd = [str(exe)]
        if printer:
            cmd += ["--printer", printer]
        if twin:
            cmd += ["--twin", twin]
        cmd += [str(a) for a in args]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8")
        try:
            out = json.loads(p.stdout) if p.stdout.strip() else None
        except json.JSONDecodeError:
            out = p.stdout
        if expect is not None:
            assert p.returncode == expect, f"exit {p.returncode}, stdout={p.stdout[:2000]} stderr={p.stderr[:2000]}"
        return p.returncode, out

    return run


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port
