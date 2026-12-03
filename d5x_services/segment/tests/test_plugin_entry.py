# D5X: the plugin entry file driven by a fake `orca` module (no OrcaSlicer, no GUI).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Loads plugin/d5x_teile_erkennen.py with a stand-in for OrcaSlicer's embedded `orca` module
and plays the messages the HTML page would send: ready -> load -> auto -> tools -> apply.
The segmentation runs in a real child process (cgal_sdf, quality fast)."""
import importlib.util
import json
import sys
import time
import types
from pathlib import Path

import numpy as np
import pytest

from conftest import box_mesh

ROOT = Path(__file__).resolve().parents[1]


class FakeWindow:
    def __init__(self, **kw):
        self.kw = kw
        self.posts = []
        self.open = True

    def post(self, msg):
        self.posts.append(json.loads(json.dumps(msg)))   # must be JSON-able like the real bridge

    def is_open(self):
        return self.open

    def close(self):
        self.open = False

    def wait_for(self, command, start=0, timeout=120):
        end = time.time() + timeout
        while time.time() < end:
            for m in self.posts[start:]:
                if m.get("command") == command:
                    return m
                if m.get("command") == "error":
                    raise AssertionError(m["message"])
            time.sleep(0.05)
        raise AssertionError(f"no {command!r} message; got {[m.get('command') for m in self.posts]}")


def make_fake_orca(tmp_path, mesh, with_d5x=True):
    orca = types.ModuleType("orca")
    applied = {}

    class Base:
        def get_config(self):
            return json.dumps({"quality": "fast", "backend": "cgal_sdf", "prepare_on_open": False})

    class Res:
        @staticmethod
        def success(msg=""):
            return ("ok", msg)

    class Mesh_:
        def vertices(self):
            return mesh.vertices.astype(np.float32)

        def triangles(self):
            return mesh.faces.astype(np.int32)

    class Vol:
        name = "Wuerfel"

        def is_model_part(self):
            return True

        def facets_count(self):
            return mesh.face_count

        def mesh(self):
            return Mesh_()

    class Obj:
        name = "Wuerfel"

        def volume_count(self):
            return 1

        def volume(self, i):
            return Vol()

    class Model:
        def object_count(self):
            return 1

        def object(self, i):
            return Obj()

    windows = []
    ui = types.SimpleNamespace(create_window=lambda **kw: windows.append(FakeWindow(**kw)) or windows[-1])
    host = types.SimpleNamespace(
        ui=ui, model=lambda: Model(),
        preset_bundle=lambda: types.SimpleNamespace(full_config_value=lambda k: "#FF0000;#00FF00"),
        plugin=types.SimpleNamespace(storage=lambda: str(tmp_path)),
        plater=lambda: types.SimpleNamespace(project_path=lambda: str(tmp_path / "p.3mf")))
    if with_d5x:
        def apply(o, v, states, keep, name):
            applied.update(object=o, volume=v, states=list(states), keep=keep, name=name)
            return {"triangles": len(states), "painted": sum(1 for s in states if s > 0), "cleared": 0, "kept": 0}
        host.d5x = types.SimpleNamespace(api_version=lambda: 1, selected_object=lambda: None,
                                         apply_segment_labels=apply)
    orca.host = host
    orca.script = types.SimpleNamespace(ScriptPluginCapabilityBase=Base)
    orca.ExecutionResult = Res
    orca.base = object
    orca.plugin = lambda cls: cls
    orca.register_capability = lambda cls: None
    return orca, windows, applied


@pytest.fixture
def plugin(tmp_path, monkeypatch):
    def load(with_d5x=True):
        mesh = box_mesh((10, 10, 10))
        orca, windows, applied = make_fake_orca(tmp_path, mesh, with_d5x)
        monkeypatch.setitem(sys.modules, "orca", orca)
        monkeypatch.setenv("D5X_SEGMENT_PYTHON", sys.executable)
        monkeypatch.setenv("D5X_SEGMENT_HOME", str(tmp_path / "home"))
        spec = importlib.util.spec_from_file_location("d5x_teile_erkennen", ROOT / "plugin" / "d5x_teile_erkennen.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        cap = mod.TeileErkennen()
        return mod, cap, windows, applied
    return load


def test_page_is_self_contained(plugin):
    mod, *_ = plugin()
    page = mod.PAGE
    assert "orca.onMessage" in page and "orca.postMessage" in page
    assert "http://" not in page and "https://" not in page and "<script src" not in page


def test_full_flow_auto_tools_apply(plugin, tmp_path):
    mod, cap, windows, applied = plugin()
    assert cap.execute()[0] == "ok"
    win = windows[-1]
    try:
        cap.on_message({"command": "ready"})
        init = win.wait_for("init")
        assert init["objects"][0]["object"] == 0 and init["config"]["quality"] == "fast"
        assert init["colors"][:2] == ["#FF0000", "#00FF00"] and len(init["colors"]) == 8
        cap.on_message({"command": "load", "object": 0, "volume": 0})
        mesh_msg = win.wait_for("mesh")
        assert len(mesh_msg["faces"]) > 0
        n = len(win.posts)
        cap.on_message({"command": "auto"})
        parts = win.wait_for("parts", start=n)
        assert parts["parts"] and "assign" in parts
        cap.on_message({"command": "rename", "id": parts["parts"][0]["id"], "name": "Gehäuse"})
        cap.on_message({"command": "auto_tools"})
        n = len(win.posts)
        cap.on_message({"command": "apply"})
        done = win.wait_for("done", start=n)
        assert "Bemalung übernommen" in done["message"]
        assert len(applied["states"]) == 12 and set(applied["states"]) <= set(range(0, 9))
        assert any(s > 0 for s in applied["states"])
        sidecars = list((tmp_path / "parts").glob("*.json"))          # names kept until I4 is in C++
        assert len(sidecars) == 1
        entry = json.loads(sidecars[0].read_text(encoding="utf-8"))
        assert "Gehäuse" in [s["name"] for s in entry["segments"]]
    finally:
        cap.on_close()


def test_apply_without_d5x_build_explains(plugin):
    mod, cap, windows, applied = plugin(with_d5x=False)
    cap.execute()
    win = windows[-1]
    try:
        cap.on_message({"command": "ready"})
        init = win.wait_for("init")
        assert "kein D5X-Build" in init["message"]
        cap.on_message({"command": "load", "object": 0, "volume": 0})
        win.wait_for("mesh")
        n = len(win.posts)
        cap.on_message({"command": "auto"})
        win.wait_for("parts", start=n)
        cap.on_message({"command": "auto_tools"})
        n = len(win.posts)
        cap.on_message({"command": "apply"})
        msgs = win.posts[n:]
        assert msgs and msgs[-1]["command"] == "error" and "D5X-Build" in msgs[-1]["message"]
    finally:
        cap.on_close()
