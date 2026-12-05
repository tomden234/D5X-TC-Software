# SPDX-License-Identifier: AGPL-3.0-or-later
"""Print preview: one self-contained HTML file (plotly.js inline), with CAD bodies or stick model."""
import base64
import json
import re

import numpy as np
import pytest
import trimesh

from d5x_twin import Kinematics, Reachability, load_machine
from d5x_twin.dynamics import Dynamics, run
from d5x_twin.massprops import MassModel
from d5x_twin.preview import build_data, build_html
from d5x_twin.simulate import parse_gcode, simulate

GCODE = "G1 X0 Y0 Z5 F6000\nG1 X60 Y0 F3000\nG1 X60 Y60 A10\nG1 X250 Y0\n"


def _data(html: str) -> dict:
    m = re.search(r"const D = (\{.*?\});\nfunction dec", html, re.S)
    return json.loads(m.group(1))


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


@pytest.fixture(scope="module")
def sim(kin):
    return simulate(Reachability(kin), parse_gcode(GCODE), opts={"dt": 0.1})


def test_preview_stick_model(kin, sim, tmp_path):
    dyn = run(kin, parse_gcode(GCODE), {"dt": 0.1}, Dynamics(kin, masses=MassModel.packaged()))
    out = build_html(kin, sim, tmp_path / "v.html", dyn=dyn, cache=tmp_path / "no_cad", max_frames=40)
    html = out.read_text(encoding="utf-8")
    assert '<script src="http' not in html and "plotly.js v" in html             # library embedded -> works offline
    d = _data(html)
    assert d["cad"] is False and d["nframes"] == 40 and d["chart"] is not None
    frames = np.frombuffer(base64.b64decode(d["frames"]), np.float32)
    assert frames.size == 40 * len(d["moving"]) * 12
    assert any(m["k"] == 2 for m in d["markers"])                         # unreachable end of the path is marked
    assert max(d["path_status"]) == 2


def test_preview_with_cad_bodies(kin, sim, tmp_path):
    cache = tmp_path / "geo"
    (cache / "bodies").mkdir(parents=True)
    for name, ext, pos in (("head", (40, 40, 60), (0, 0, 190)), ("bed", (440, 440, 8), (0, 0, -4)), ("static", (20, 800, 1200), (480, 0, 400)),
                           ("carriage_A1", (30, 30, 30), (-300, -150, 800)), ("arm_tube_A1", (10, 10, 400), (-150, -50, 500))):
        m = trimesh.creation.box(ext)
        m.apply_translation(pos)
        np.savez(cache / "bodies" / f"{name}.npz", full_v=m.vertices, full_f=m.faces, hull_v=m.vertices, hull_f=m.faces)
    out = build_html(kin, sim, tmp_path / "cad.html", cache=cache, max_frames=10)
    d = _data(out.read_text(encoding="utf-8"))
    # head_* = the Bondtech INDX drawn instead of the V12 head when its mesh is on this machine (d5x_twin/indx.py)
    assert d["cad"] is True and {b["name"] for b in d["bodies"] if not b["name"].startswith("head_")} == {"head", "bed", "static", "carriage_A1", "arm_A1"}
    from d5x_twin import indx
    if indx.load() is not None:
        extra = [b for b in d["bodies"] if b["name"].startswith("head_")]
        assert any(b["name"] == "head_traeger" for b in extra) and len(extra) >= 2 and all(b["moving"] for b in extra)
    assert [b["name"] for b in d["bodies"]][0] == "static" and not d["bodies"][0]["moving"]
    assert (cache / "preview_meshes_v1.npz").exists()                     # decimated meshes are cached


def test_preview_v15_keeps_its_own_head_and_fixed_shell(kin, sim, tmp_path):
    """From V15 on the converted head is the INDX toolhead, and walls and door are a fixed body of their own."""
    cache = tmp_path / "geo15"
    (cache / "bodies").mkdir(parents=True)
    (cache / "report.json").write_text('{"cad": "v15"}', encoding="utf-8")
    for name in ("head", "bed", "static", "shell", "carriage_A1", "arm_tube_A1"):
        m = trimesh.creation.box((60, 60, 60))
        np.savez(cache / "bodies" / f"{name}.npz", full_v=m.vertices, full_f=m.faces, hull_v=m.vertices, hull_f=m.faces)
    d = build_data(kin, sim, None, cache, 5)
    assert [b["name"] for b in d["bodies"]][:2] == ["static", "shell"]
    assert [b["moving"] for b in d["bodies"]][:2] == [False, False] and not {"static", "shell"} & set(d["moving"])
    assert [b["name"] for b in d["bodies"] if b["name"].startswith("head")] == ["head"]
