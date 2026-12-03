# D5XSlicer (D5X-TC) - integration test of the 5-axis module against the digital twin service.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Runs d5x_fiveaxis_cli on the sample parts against a running `d5x-twin serve` and checks the
I5 reports (schema + expected verdicts).

    set D5X_FIVEAXIS_CLI=<build>\\Release\\d5x_fiveaxis_cli.exe      (default: build_fiveaxis\\Release)
    set D5X_TWIN_URL=http://127.0.0.1:8765                              (optional: use a running twin)
    set D5X_TWIN_EXE=C:\\dev\\venvs\\d5x\\Scripts\\d5x-twin.exe         (optional: start one, else `d5x-twin` on PATH)
    python -m pytest -p no:cacheprovider src/d5x/fiveaxis/tests/test_twin_integration.py

Needs the Python packages pytest and jsonschema; the twin needs its converted CAD geometry
(`d5x-twin convert-cad`). Tests are skipped if the CLI or the twin are not available.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
SCHEMA = REPO / "resources" / "d5x" / "i5" / "analysis_report.schema.json"
I1 = REPO / "resources" / "d5x" / "machine" / "d5x_machine.json"


def _cli():
    env = os.environ.get("D5X_FIVEAXIS_CLI")
    cands = [Path(env)] if env else []
    cands += [REPO / "build_fiveaxis" / "Release" / "d5x_fiveaxis_cli.exe", REPO / "build" / "src" / "d5x" / "fiveaxis" / "Release" / "d5x_fiveaxis_cli.exe",
              REPO / "build_fiveaxis" / "d5x_fiveaxis_cli"]
    for c in cands:
        if c.is_file():
            return c
    return None


def _health(url, timeout=1.0):
    try:
        with urllib.request.urlopen(url + "/health", timeout=timeout) as r:
            return json.loads(r.read().decode()).get("ok", False)
    except Exception:
        return False


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def cli():
    c = _cli()
    if c is None:
        pytest.skip("d5x_fiveaxis_cli not built (set D5X_FIVEAXIS_CLI)")
    return c


@pytest.fixture(scope="session")
def twin_url():
    url = os.environ.get("D5X_TWIN_URL")
    if url:
        if not _health(url):
            pytest.skip(f"twin at {url} not reachable")
        yield url
        return
    exe = os.environ.get("D5X_TWIN_EXE") or shutil.which("d5x-twin")
    if not exe:
        pytest.skip("d5x-twin not found (set D5X_TWIN_EXE or D5X_TWIN_URL)")
    port = _free_port()
    url = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen([exe, "serve", "--port", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            if _health(url):
                break
            if proc.poll() is not None:
                pytest.skip("d5x-twin serve exited")
            time.sleep(0.5)
        else:
            pytest.skip("d5x-twin serve did not start")
        yield url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture(scope="session")
def validator():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(schema)


def analyse(cli, tmp_path, sample, *args):
    stl = tmp_path / f"{sample}.stl"
    out = tmp_path / f"{sample}.json"
    subprocess.run([str(cli), "make-sample", sample, str(stl)], check=True, timeout=60)
    r = subprocess.run([str(cli), "analyse", str(stl), "--out", str(out), "--machine", str(I1), "--quality", "0.3", *args],
                       capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def check_schema(validator, rep):
    errs = sorted(validator.iter_errors(rep), key=lambda e: list(e.path))
    assert not errs, [(list(e.path), e.message) for e in errs[:5]]


def codes(rep):
    return {r["code"] for r in rep["feasibility"]["reasons"]}


def test_without_twin_is_at_most_yellow(cli, tmp_path, validator):
    port = _free_port()  # nothing listens there
    rep = analyse(cli, tmp_path, "box", "--twin", f"http://127.0.0.1:{port}")
    check_schema(validator, rep)
    assert rep["feasibility"]["level"] == "yellow"
    assert rep["feasibility"]["checked_with_twin"] is False
    assert "twin_unavailable" in codes(rep)


def test_box_is_green(cli, tmp_path, twin_url, validator):
    rep = analyse(cli, tmp_path, "box", "--twin", twin_url)
    check_schema(validator, rep)
    assert rep["feasibility"]["checked_with_twin"] is True
    assert rep["feasibility"]["level"] == "green"
    segs = rep["tilt_plan"]["segments"]
    assert len(segs) == 1 and segs[0]["build_direction"]["theta_deg"] == 0


def test_ledge_tilts_and_twin_confirms(cli, tmp_path, twin_url, validator):
    rep = analyse(cli, tmp_path, "ledge", "--twin", twin_url)
    check_schema(validator, rep)
    last = rep["tilt_plan"]["segments"][-1]
    assert last["build_direction"]["theta_deg"] >= 45.0
    assert abs(last["pose"]["bed_tilt_deg"] - 30.0) < 1e-6
    assert last["pose"]["P"] >= 15.0 - 1e-6
    assert not last["supports_needed"]
    assert rep["feasibility"]["level"] in ("green", "yellow")
    # exact pose from the twin agrees with the nominal head tilt (parasitic yaw of the 3-PRS bed is small)
    kf = [k for k in rep["animation"]["keyframes"] if k["segment"] == last["id"] and "twin" in k]
    assert kf, "no exact pose from the twin"
    for k in kf:
        assert abs(k["twin"]["head_tilt_deg"] - k["P"]) < 2.0


def test_ledge_at_the_edge_cannot_use_the_head(cli, tmp_path, twin_url, validator):
    rep = analyse(cli, tmp_path, "ledge_edge", "--twin", twin_url)
    check_schema(validator, rep)
    assert all(s["pose"]["P"] == 0 for s in rep["tilt_plan"]["segments"])
    assert rep["overhang"]["area_residual_after_tilt_mm2"] > 100
    assert rep["feasibility"]["level"] in ("yellow", "red")
    assert "overhang_residual" in codes(rep)


def test_low_part_with_large_tilt_collides_and_falls_back(cli, tmp_path, twin_url, validator):
    # Y fork: top segment needs bed 30 + head 9 deg at z 25..30 - the twin reports head/bed collision
    rep = analyse(cli, tmp_path, "yfork", "--twin", twin_url)
    check_schema(validator, rep)
    red = [s for s in rep["tilt_plan"]["segments"] if s["verdict"]["level"] == "red"]
    for s in red:
        assert s["verdict"]["fallback"] == "supports_at_0deg"
        assert any(r["source"] == "twin" for r in s["verdict"]["reasons"])
    if rep["feasibility"]["level"] == "red":
        assert "collision" in codes(rep) or any(r["source"] == "twin" for r in rep["feasibility"]["reasons"])


def test_no_tilt_option(cli, tmp_path, validator):
    rep = analyse(cli, tmp_path, "ledge", "--no-tilt", "--no-supports")
    check_schema(validator, rep)
    assert rep["settings"]["tilt_enabled"] is False
    assert all(s["build_direction"]["theta_deg"] == 0 for s in rep["tilt_plan"]["segments"])
    assert rep["feasibility"]["level"] == "red"
    assert "overhang_unresolved" in codes(rep)


def test_orientation_in_report(cli, tmp_path, validator):
    rep = analyse(cli, tmp_path, "mushroom", "--orient", "normal")
    check_schema(validator, rep)
    o = rep["object"]["orientation"]
    assert o["mode"] == "normal" and o["applied"] is True
    assert o["after"]["overhang_area_mm2"] < 1.0 < o["before"]["overhang_area_mm2"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-p", "no:cacheprovider", "-v"]))
