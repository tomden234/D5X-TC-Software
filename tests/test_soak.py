# SPDX-License-Identifier: AGPL-3.0-or-later
"""DT3: guards, generator, signatures, stop criteria, injection, learning, reports and a three round smoke test."""
import json
import subprocess
import time
from pathlib import Path

import numpy as np
import pytest

from d5x_soak import checks, config, engine, jobs, library, report, slicer, store, tune
from d5x_soak.firmware import find_gcc

needs_gcc = pytest.mark.skipif(find_gcc() is None, reason="gcc")


@pytest.fixture
def cfg(tmp_path):
    return config.load(workdir=str(tmp_path / "w"), bundle_dir="", hours=0.1)


@pytest.fixture(scope="module")
def chk(tmp_path_factory):
    if find_gcc() is None:
        pytest.skip("gcc")
    return checks.Checker(config.load(), tmp_path_factory.mktemp("fw"))


# ---------------------------------------------------------------- guards
def test_mode_and_address_guard(tmp_path, monkeypatch):
    for over in ({"mode": "printer"}, {"moonraker_url": "x"}, {"twin": "http://192.168.1.5:7125"}, {"stage": 3}, {"hours": 100}):
        with pytest.raises(config.GuardError):
            config.load(**over)
    f = tmp_path / "c.toml"
    f.write_text('[slicer]\nprinter_host = "127.0.0.1"\n')
    with pytest.raises(config.GuardError):
        config.load(f)
    monkeypatch.setenv("D5X_MOONRAKER_URL", "http://127.0.0.1:7125")
    with pytest.raises(config.GuardError):
        config.load()


def test_no_module_talks_to_moonraker():
    for f in Path(config.__file__).parent.glob("*.py"):
        t = f.read_text(encoding="utf-8")
        if f.name != "klipper_view.py":
            assert "klipper_view" not in t, f
        assert "d5x_twin.live" not in t and "import requests" not in t and "urllib.request" not in t and "httpx" not in t, f


def test_only_downwards_and_never_safety():
    tune.check_proposal({}, {"max_accel": 2000})
    for bad in ({"max_accel": 25000}, {"clearance": 1.0}, {"cone_eff": 60}, {"chamber_temp_max": 70}, {"max_accel": 1}, {"unknown": 1}):
        with pytest.raises(config.GuardError):
            tune.check_proposal({}, bad)
    with pytest.raises(config.GuardError):
        config.inside(Path("C:/a"), Path("C:/a/../b"))


# ---------------------------------------------------------------- generator and parser
def test_generator_reproducible_and_inside():
    a = [jobs.spec(7, r) for r in range(60)]
    assert a == [jobs.spec(7, r) for r in range(60)] and a != [jobs.spec(8, r) for r in range(60)]
    kinds = {j["kind"] for j in a}
    assert kinds >= {"box", "multitool"} and "knee" not in kinds     # I1 1.2 does not tilt
    for j in a:
        if j["kind"] in ("knee", "cmyk"):
            continue
        m = jobs.meshes(j)
        v = np.concatenate([x.vertices for x in m])
        assert abs(v[:, 2].min()) < 1e-6 and np.hypot(v[:, 0] + j["pos"][0], v[:, 1] + j["pos"][1]).max() < 200


def test_parser_modes():
    p = checks.parse_i3("PRINT_START TOOL=2\nG90\nM83\nG1 X1 Y2 Z3 A9 E1 F600\nT2\nT4\nD5X_PRIME_STATION TOOL=4 MM3=1\nD5X_TILT ON\nG1 A5 P10 Q90 E.5\nD5X_TILT OFF\nG1 X2\n")
    assert p.pose[0].tolist() == [1, 2, 3, 0, 0, 0, 0] and p.pose[1][3] == 5 and p.pose[2][3] == 0
    assert p.e_total == pytest.approx(1.5) and p.tool.tolist() == [2, 4, 4] and p.f[0] == 10 and p.stations == 1 and not p.bad
    assert checks.parse_i3("G1 Xnan Y1\nG99\n").bad


def test_signature_stable():
    f = checks.Finding("reach", "arm_angle", "r150-z0-t20", "x")
    assert f.signature("knee") == "reach-arm-angle-r150-z0-t20-knee"


# ---------------------------------------------------------------- stop criteria
def test_stop_criteria(cfg, tmp_path):
    s = {"end_t": 1e12, "last_results": [], "after_fix": {}}
    go = lambda **k: store.stop_reason(cfg, {**s, **k}, tmp_path, k.pop("disk", 100), k.pop("mem", 20))  # noqa: E731
    assert go() is None
    assert "Zeit" in go(end_t=0)
    assert "Fehlerrate" in go(last_results=[True] * 11 + [False] * 9)
    assert go(last_results=[True] * 10 + [False] * 10) is None
    assert "3-mal" in go(after_fix={"x": 3})
    assert "Fehlerinjektion" in go(injection={"rate": 0.9, "missed": ["a"]})
    assert "Gute" in go(injection={"rate": 1, "rejected": ["a"]})
    assert "Regressionsfall" in go(regression={"lost": ["a"]})
    assert "ausfall" in go(service_failures=5).lower() or "fällt" in go(service_failures=5)
    assert "Speicherplatz" in store.stop_reason(cfg, s, tmp_path, 5, 20)
    assert "Arbeitsspeicher" in store.stop_reason(cfg, s, tmp_path, 100, 1)
    assert "Modus" in store.stop_reason(dict(cfg, mode="x"), s, tmp_path, 100, 20)
    (tmp_path / "STOP").touch()
    assert "STOP" in go()


# ---------------------------------------------------------------- twin, firmware, learning
def test_injection_complete(chk):
    if chk.scene is None:
        pytest.skip("CAD geometry not converted")
    r = library.injection(chk)
    assert r["rate"] == 1.0 and not r["missed"] and not r["rejected"], r


def test_lenient_twin_is_caught(chk, tmp_path):
    """A softened limit must make the injection or the regression fail."""
    reg = library.Regression(tmp_path)
    g = library.BAD["kopf_zu_steil"][0]
    prog = checks.parse_i3(g)
    f = next(x for x in chk.run(prog, full=True)[0] if x.kind == "reach")
    assert reg.add(f.signature("knee"), {"kind": "knee"}, f, g) and not reg.add(f.signature("knee"), {}, f, g)
    assert reg.replay(chk) == {"cases": 1, "lost": []}
    old = chk.m.cone_eff, chk.m.cone_car, chk.m.theta_max, chk.m.amp_max, chk.m.zc_min, chk.m.zc_max, chk.m.head_tilt_enabled
    try:
        chk.m.cone_eff = chk.m.cone_car = chk.m.theta_max = 89.9
        chk.m.head_tilt_enabled = True                    # I1 1.2 refuses any head tilt; soften that as well
        chk.m.amp_max, chk.m.zc_min, chk.m.zc_max = 1e9, -1e9, 1e9
        assert reg.replay(chk)["lost"]
        assert any(x.kind == "firmware_limit" for x in chk.run(prog, full=True)[0])       # the firmware still refuses
    finally:
        chk.m.cone_eff, chk.m.cone_car, chk.m.theta_max, chk.m.amp_max, chk.m.zc_min, chk.m.zc_max, chk.m.head_tilt_enabled = old


def fake_slice(cfg, j, out):
    out.mkdir(parents=True, exist_ok=True)
    g = out / "x.gcode"
    g.write_text(library._sq(0.3) if j["round"] != 1 else library.GOOD["kippen_mitte"][0], encoding="utf-8")
    return {"gcode": str(g), "rc": 0, "timeout": False, "seconds": 0.1, "volume": None, "log": "", "fallback": False}


@needs_gcc
def test_smoke_three_rounds_with_demo_fault(tmp_path, monkeypatch):
    monkeypatch.setattr(slicer, "slice_job", fake_slice)
    cfg = config.load(workdir=str(tmp_path / "w"), bundle_dir=str(tmp_path / "b"), hours=1)
    cfg["check"].update(twin_poses=8, collision_poses=2)
    s = engine.Soak(cfg, demo_fault=True, max_rounds=3).main()
    w = tmp_path / "w"
    assert s["round"] == 3 and s["stop_reason"] == "3 Runden erreicht" and not (w / "run.lock").exists()
    ev = store.Store(w).events("last")
    err = [e for e in ev if e["typ"] == "fehler"]
    assert any(e["art"] == "reach" and e["demo"] and e["regression"] for e in err)
    dyn = next(e for e in err if e["art"] == "dynamics")
    assert library.Regression(w / "regression").names()
    if engine.Path(engine.__file__).resolve().parents[1].joinpath(".git").exists():
        assert dyn["aktion"]["branch"].startswith("auto/") and list((tmp_path / "b").glob("*.bundle"))
        g = subprocess.run(["git", "branch", "-a"], cwd=w / "repo", capture_output=True, text=True).stdout
        assert dyn["aktion"]["branch"] in g
        assert subprocess.run(["git", "remote"], cwd=w / "repo", capture_output=True, text=True).stdout.strip() == ""
    for f in ("PROTOKOLL.md", "PROTOKOLL.html", "BERICHT.md", "ZWISCHENBERICHT.md", "heartbeat.json", "live.json"):
        assert (w / f).exists(), f
    txt = (w / "PROTOKOLL.md").read_text(encoding="utf-8")
    assert dyn["signatur"] in txt and "Seed 1, Runde 3" in txt and "Demo-Fehler" in txt
    (w / "AUFSICHT.md").write_text(f"PRUEFUNG {dyn['signatur']}: geprüft von Claude\n", encoding="utf-8")
    assert "geprüft von Claude" in str(report.collect(store.Store(w))["rows"])


def test_service(tmp_path):
    from fastapi.testclient import TestClient

    from d5x_soak.service import create_app

    cfg = config.load(workdir=str(tmp_path))
    c = TestClient(create_app(cfg))
    st = store.Store(tmp_path)
    assert c.get("/").status_code == 200 and c.get("/api/state").json()["running"] is False
    st.log("start", run="r")
    st.log("fehler", run="r", signatur="s", text="t", zeit2=1)
    st.write("state.json", {"run": "r", "round": 4})
    d = c.get("/api/state").json()
    assert d["state"]["round"] == 4 and d["errors"][0]["signatur"] == "s"
    assert c.post("/api/stop").status_code == 403
    assert c.post("/api/stop", headers={"X-D5X": "1", "host": "evil.example"}).status_code == 403
    assert c.post("/api/pause", headers={"X-D5X": "1"}).json()["paused"] and c.get("/api/state").json()["paused"]
    assert c.post("/api/stop", headers={"X-D5X": "1"}).json()["ok"] and (tmp_path / "STOP").exists()
    assert c.get("/files/protokoll.jsonl").status_code == 404
    assert json.loads(json.dumps(d)) and time.time() - d["now"] < 60
