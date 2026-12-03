# D5X: tests of the plugin logic without GUI (AP5).
# SPDX-License-Identifier: AGPL-3.0-or-later
import base64
import json
import zipfile

import numpy as np
import pytest

from d5x_segment import i4
from d5x_segment import plugin_logic as pl


def _resp(labels, segments, selected=None, status="ok"):
    lab = np.asarray(labels, dtype="<i4")
    return {"i2_version": "0.1", "status": status, "mode": "click" if selected else "auto", "backend": "cgal_sdf",
            "quality": "fast", "face_count": len(lab), "selected_segment": selected,
            "labels": {"dtype": "int32", "shape": [len(lab)], "data_b64": base64.b64encode(lab.tobytes()).decode()},
            "segments": segments}


def _seg(i, name, src="geometry"):
    return {"id": i, "name": name, "name_source": src, "face_count": 1, "area_mm2": 1.0}


def test_config_defaults_and_sanitising():
    assert pl.effective_config(None) == pl.DEFAULT_CONFIG
    cfg = pl.effective_config(json.dumps({"quality": "high", "device": "cuda", "max_parts": 99, "junk": 1}))
    assert cfg["quality"] == "high" and cfg["device"] == "cuda" and cfg["max_parts"] == pl.DEFAULT_CONFIG["max_parts"]
    assert "junk" not in cfg
    assert pl.effective_config("not json") == pl.DEFAULT_CONFIG


def test_build_request_and_errors():
    mesh = pl.encode_mesh(np.zeros((3, 3)), np.array([[0, 1, 2]]))
    r = pl.build_request(mesh, "click", pl.DEFAULT_CONFIG, clicks=[{"face": 0, "point": [0, 0, 0]}], request_id="x")
    assert r["clicks"] == [{"face": 0, "point": [0.0, 0.0, 0.0], "positive": True}] and r["request_id"] == "x"
    with pytest.raises(pl.PluginError):
        pl.build_request(mesh, "click", pl.DEFAULT_CONFIG)
    with pytest.raises(pl.PluginError):
        pl.build_request(mesh, "paint", pl.DEFAULT_CONFIG)


def test_suggestions_click_rename_tools_and_states():
    parts = pl.PartList(6)
    got = parts.set_suggestions(_resp([1, 1, 2, 2, 3, 3], [_seg(1, "Quader"), _seg(2, "Teil 2", "numbered"),
                                                          _seg(3, "Quader")]))
    assert [p.name for p in got] == ["Quader", "Teil 2", "Quader (2)"]        # unique names
    assert parts.facet_states().tolist() == [0] * 6                           # no tool yet = not painted
    parts.set_tool(1, 0)
    parts.set_tool(2, 7)
    assert parts.facet_states().tolist() == [1, 1, 8, 8, 0, 0]                # T0 -> Extruder1 ... T7 -> 8
    assert parts.used_tools() == [0, 7]
    with pytest.raises(pl.PluginError):
        parts.set_tool(1, 8)                                                  # only T0..T7
    parts.rename(2, "  Hand   rechts ")
    assert parts.parts[2].name == "Hand rechts" and parts.parts[2].name_source == "user"
    with pytest.raises(pl.PluginError):
        parts.rename(2, "   ")
    with pytest.raises(pl.PluginError):
        parts.rename(2, "x" * 65)
    # a click takes faces away from existing parts
    p = parts.add_click_result(_resp([0, 0, 0, 1, 1, 0], [_seg(1, "Zylinder")], selected=1))
    assert p.name == "Zylinder" and parts.assign.tolist() == [1, 1, 2, p.id, p.id, 3]
    parts.merge(1, 3)
    assert 3 not in parts.parts and parts.assign.tolist() == [1, 1, 2, p.id, p.id, 1]
    parts.remove(2)
    assert parts.assign.tolist() == [1, 1, 0, p.id, p.id, 1]
    parts.auto_tools()
    assert all(pp.tool is not None for pp in parts.parts.values())


def test_click_without_selection_and_errors():
    parts = pl.PartList(3)
    assert parts.add_click_result(_resp([0, 0, 0], [], selected=None)) is None
    with pytest.raises(pl.PluginError):
        parts.set_suggestions(_resp([1, 1], [_seg(1, "A")]))                  # other face count
    err = {"i2_version": "0.1", "status": "error", "error": {"code": "busy", "message": "x"}, "face_count": 3}
    with pytest.raises(pl.PluginError, match="busy"):
        parts.set_suggestions(err)
    with pytest.raises(pl.PluginError):
        pl.PartList(0)


def test_i4_entry_roundtrip(tmp_path):
    parts = pl.PartList(5)
    parts.set_suggestions(_resp([1, 1, 2, 2, 0], [_seg(1, "Kopf"), _seg(2, "Hand")]))
    parts.set_tool(2, 3)
    entry = parts.i4_entry(0, "Minifigur", 0, "Minifigur", mesh_sha1="abc")
    doc = i4.make_document([entry])
    assert i4.validate_document(doc) == []
    assert i4.rle_decode(entry["labels_rle"], 5).tolist() == [1, 1, 2, 2, 0]
    src = tmp_path / "in.3mf"
    with zipfile.ZipFile(src, "w") as z:
        z.writestr("3D/3dmodel.model", "<model/>")
        z.writestr("Metadata/model_settings.config", "<config/>")
    dst = tmp_path / "out.3mf"
    i4.write_to_3mf(src, dst, doc)
    assert i4.read_from_3mf(dst) == doc
    with zipfile.ZipFile(dst) as z:
        assert set(z.namelist()) == {"3D/3dmodel.model", "Metadata/model_settings.config", i4.ARCHIVE_PATH}
    i4.write_to_3mf(dst, dst, doc)                                          # replace in place, no duplicate
    with zipfile.ZipFile(dst) as z:
        assert z.namelist().count(i4.ARCHIVE_PATH) == 1
    assert i4.read_from_3mf(src) is None


def test_i4_document_matches_json_schema():
    jsonschema = pytest.importorskip("jsonschema")
    from importlib import resources
    schema = json.loads(resources.files("d5x_segment").joinpath("schemas/i4_segments.schema.json").read_text("utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    parts = pl.PartList(4)
    parts.set_suggestions(_resp([1, 2, 2, 0], [_seg(1, "Kopf"), _seg(2, "Teil 2", "numbered")]))
    parts.set_tool(1, 7)
    doc = i4.make_document([parts.i4_entry(0, "Figur", 0, "Figur", mesh_sha1="0" * 40)])
    jsonschema.validate(doc, schema)


def test_i4_validation_catches_errors():
    good = i4.object_entry(0, "o", 0, "v", np.array([1, 1, 0]), [{"id": 1, "name": "A", "tool": 0}])
    bad_tool = json.loads(json.dumps(good))
    bad_tool["segments"][0]["tool"] = 9
    missing = json.loads(json.dumps(good))
    missing["segments"] = []
    wrong_len = json.loads(json.dumps(good))
    wrong_len["face_count"] = 4
    for o in (bad_tool, missing, wrong_len):
        assert i4.validate_document(i4.make_document([o]))
    with pytest.raises(ValueError):
        i4.object_entry(0, "o", 0, "v", np.array([1]), [{"id": 1, "name": "A", "tool": 8}])
    assert i4.rle_encode(np.array([], dtype=int)) == ""


def test_sidecar_path_is_stable(tmp_path):
    a = pl.sidecar_path(str(tmp_path), "C:/p/x.3mf", "Figur")
    assert a == pl.sidecar_path(str(tmp_path), "C:/p/x.3mf", "Figur")
    assert a != pl.sidecar_path(str(tmp_path), "C:/p/y.3mf", "Figur")
