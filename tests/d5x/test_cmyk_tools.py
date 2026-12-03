# D5XSlicer (D5X-TC) - AP12 tests of the Python CMYK tools (pytest).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""Tests of src/d5x/cmyk/tools (no build needed for the first group).

Optional, with a build:
  D5X_CMYK_CLI=<build>/src/d5x/cmyk/Release/d5x_cmyk_cli.exe   -> test models, plans, CLI round trips
  D5X_ORCA_EXE=<build>/src/Release/orca-slicer.exe             -> slices the gradient model and checks
                                                                  that the G-code equals the simulation
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOLS = REPO / "src" / "d5x" / "cmyk" / "tools"
sys.path.insert(0, str(TOOLS))

import cmyk_common as cc  # noqa: E402


def _cli_path():
    p = os.environ.get("D5X_CMYK_CLI")
    if p and Path(p).exists():
        return Path(p)
    for cand in (REPO / "build" / "src" / "d5x" / "cmyk" / "Release" / "d5x_cmyk_cli.exe",
                 REPO / "build" / "src" / "d5x" / "cmyk" / "d5x_cmyk_cli"):
        if cand.exists():
            return cand
    return None


# ---------------------------------------------------------------------------------------------------
def test_box_stl(tmp_path):
    p = tmp_path / "box.stl"
    cc.write_stl(p, cc.box_triangles(1, 2, 3, 11, 7, 18))
    n, mins, maxs = cc.read_stl_bbox(p)
    assert n == 12
    assert mins == pytest.approx([1, 2, 3])
    assert maxs == pytest.approx([11, 7, 18])
    # Outward normals: (b - a) x (c - a) points like the stored normal.
    for normal, a, b, c in cc.box_triangles(0, 0, 0, 1, 2, 3):
        u = [b[i] - a[i] for i in range(3)]
        v = [c[i] - a[i] for i in range(3)]
        cr = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        assert sum(cr[i] * normal[i] for i in range(3)) > 0


def test_colour_helpers():
    assert cc.rgb_to_hex(cc.hex_to_rgb("#12AB9F")) == "#12AB9F"
    lab = cc.srgb_to_lab((1.0, 1.0, 1.0))
    assert lab[0] == pytest.approx(100.0, abs=1e-3)
    g = cc.lab_gradient("#000000", "#FFFFFF", 5)
    assert g[0] == "#000000" and g[-1] == "#FFFFFF" and len(g) == 5
    Ls = [cc.srgb_to_lab(cc.hex_to_rgb(h))[0] for h in g]
    assert all(b > a for a, b in zip(Ls, Ls[1:]))
    # Equal Lab steps
    steps = [b - a for a, b in zip(Ls, Ls[1:])]
    assert max(steps) - min(steps) < 0.5


def test_gcode_stats(tmp_path):
    g = tmp_path / "t.gcode"
    g.write_text("\n".join([
        "; estimated printing time (normal mode) = 1h 2m 3s",
        "PRINT_START BED_TEMP=60 TOOL=0",
        "M83",
        "T0",
        ";LAYER_CHANGE",
        "G1 X1 Y1 E0.5",
        "T2",
        "G1 X2 Y2 E0.5",
        "G1 E-0.8",           # retract only
        "T1",                 # selected but no extrusion on this layer
        ";LAYER_CHANGE",
        "T1",                 # same tool, no change
        "G1 X3 E0.2",
        "T0 ; comment",
        "G1 X4 E0.2",
    ]) + "\n", encoding="utf-8")
    st = cc.gcode_stats(g)
    assert st["total_changes"] == 3
    assert st["layer_count"] == 2
    assert st["per_layer_changes"] == [2, 1]
    assert st["per_layer_tools"] == [[0, 2], [0, 1]]
    assert st["tools_used"] == [0, 1, 2]
    assert st["orca_time_estimate"] == "1h 2m 3s"
    c = cc.cost(st["total_changes"], {"tool_change_s": 14, "prime_wipe_s": 3, "purge_mg_per_change": 13,
                                      "filament_eur_per_kg": 25})
    assert c["total_time_s"] == 51 and c["waste_g"] == pytest.approx(0.039)


def test_gcode_stats_absolute_e(tmp_path):
    g = tmp_path / "a.gcode"
    g.write_text("PRINT_START TOOL=1\nM82\n;LAYER_CHANGE\nG92 E0\nG1 X1 E1.0\nG1 E0.2\nT3\nG1 X2 E0.2\nG1 X3 E0.5\n",
                 encoding="utf-8")
    st = cc.gcode_stats(g)
    assert st["per_layer_tools"] == [[1, 3]]
    assert st["total_changes"] == 1


RES = REPO / "resources" / "d5x" / "cmyk"


def test_default_sets_match_schema():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((RES / "filamentsatz.schema.json").read_text(encoding="utf-8"))
    for name in ("filamentsatz_cmykw_standard.json", "filamentsatz_cmykw_rgb_standard.json"):
        data = json.loads((RES / name).read_text(encoding="utf-8"))
        jsonschema.validate(data, schema)
        tools = [f["tool"] for f in data["filaments"]]
        assert len(tools) == len(set(tools))
        # Defaults are marked as assumptions until the calibration print.
        assert data["model"]["n_assumed"] is True
        assert all(f["td_assumed"] for f in data["filaments"])
        assert data["costs"]["tool_change_s"] == 14.0 and data["costs"]["purge_mg_per_change"] == 13.0


# ---------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def models(tmp_path_factory):
    cli = _cli_path()
    if cli is None:
        pytest.skip("d5x_cmyk_cli not built (set D5X_CMYK_CLI)")
    out = tmp_path_factory.mktemp("ap12_models")
    subprocess.run([sys.executable, str(TOOLS / "make_cmyk_testmodels.py"), "--cli", str(cli), "--out", str(out)],
                   check=True, capture_output=True, text=True)
    return cli, out


def test_gradient_model(models):
    cli, out = models
    d = out / "farbverlauf"
    assemble = json.loads((d / "assemble_list.json").read_text(encoding="utf-8"))
    orca = json.loads((d / "orca_mixed.json").read_text(encoding="utf-8"))
    objs = assemble["plates"][0]["objects"]
    assert len(objs) == 16
    total = cc.PHYSICAL_TOOLS + len(orca["slots"])
    assert len(orca["slots"]) <= 24  # Orca painting limit 32 states incl. 8 tools
    for o in objs:
        assert 1 <= o["filaments"][0] <= total
        assert Path(o["path"]).exists()
    opts = orca["options"]
    assert len(opts["filament_is_mixed"].split(",")) == total
    assert len(opts["filament_mixed_components"].split(";")) == total
    assert len(opts["filament_colour"].split(";")) == total
    # Every mixed slot is used by a band.
    used = {o["filaments"][0] for o in objs}
    assert all(s["filament_id"] in used for s in orca["slots"])
    recipes = json.loads((d / "recipes.json").read_text(encoding="utf-8"))
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.validate(recipes, json.loads((RES / "farbloesung.schema.json").read_text(encoding="utf-8")))
    des = [r["best"]["de00"] for r in recipes["results"]]
    assert max(des) < 10.0
    # Grey ramp (row B) is reproduced closely with K/W.
    assert max(r["best"]["de00"] for r in recipes["results"] if r["name"].startswith("B")) < 2.0


def _ap4_schema():
    """AP4's shared recipe schema: in the repo after the AP4 merge, or given by D5X_AP4_SCHEMA."""
    for cand in (os.environ.get("D5X_AP4_SCHEMA"), REPO / "src" / "d5x" / "color" / "schema" / "mischrezept.schema.json"):
        if cand and Path(cand).exists():
            return json.loads(Path(cand).read_text(encoding="utf-8"))
    return None


def test_ap4_exchange_format(models):
    cli, out = models
    d = out / "farbverlauf"
    mix = json.loads((d / "mix_recipes.json").read_text(encoding="utf-8"))
    orca = json.loads((d / "orca_mixed.json").read_text(encoding="utf-8"))
    assert mix["format"] == "d5x.mix_recipes" and mix["version"] == "0.1" and mix["tool_count"] == 8
    assert mix["prediction"]["model"] == "yule_nielsen"
    # Same slots, same order, same Orca filament ids as orca-config.
    assert [r["orca_filament_id"] for r in mix["recipes"]] == [s["filament_id"] for s in orca["slots"]]
    for r, s in zip(mix["recipes"], orca["slots"]):
        assert " ".join(f"T{c['tool']}:{c['weight']}" for c in r["components"]) == s["recipe"]
        assert len(r["layer_period"]) == sum(c["weight"] for c in r["components"])
    schema = _ap4_schema()
    if schema is None:
        pytest.skip("AP4 schema not available (set D5X_AP4_SCHEMA)")
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.validate(mix, schema)


def test_plan_reduces_changes(models):
    cli, out = models
    res = {}
    for tol in (0, 1, 2):
        p = subprocess.run([str(cli), "plan", "--set", str(out / "filamentsatz.json"), "--input",
                            str(out / "farbverlauf" / "plan_input.json"), "--tolerance", str(tol)],
                           check=True, capture_output=True, text=True)
        res[tol] = json.loads(p.stdout)
    assert res[1]["orca_order_changes"] < res[0]["orca_order_changes"]
    assert res[2]["orca_order_changes"] <= res[1]["orca_order_changes"]
    for tol in (1, 2):
        assert max(s["de00"] for s in res[tol]["slot_colours"]) < 2.0
        assert max(s["max_fraction_error"] for s in res[tol]["slots"]) < 0.02


def test_full_spectrum(models):
    """Full Spectrum palette -> 24 Orca mixed slots; primaries choice is sorted and improves with more tools."""
    cli, out = models
    d = out / "vollspektrum"
    pal = json.loads((d / "recipes.json").read_text(encoding="utf-8"))
    orca = json.loads((d / "orca_mixed.json").read_text(encoding="utf-8"))
    asm = json.loads((d / "assemble_list.json").read_text(encoding="utf-8"))
    assert len(pal["results"]) == len(orca["slots"]) == pal["max_mixed_slots"] == 24
    ids = [o["filaments"][0] for o in asm["plates"][0]["objects"]]
    assert ids == list(range(9, 33))  # OrcaSlicer: at most 32 filaments
    means = []
    for k in (3, 4, 5):
        r = subprocess.run([str(cli), "primaries", "--set", str(out / "filamentsatz.json"), "--targets",
                            str(out / "farbverlauf" / "targets.json"), "--count", str(k)],
                           check=True, capture_output=True, text=True)
        c = json.loads(r.stdout)["choices"]
        assert all(len(x["tools"]) == k for x in c)
        assert [x["mean_de00"] for x in c] == sorted(x["mean_de00"] for x in c)
        means.append(c[0]["mean_de00"])
    assert means == sorted(means, reverse=True)


def test_calibration_files(models):
    cli, out = models
    d = out / "kalibrierung"
    plan = json.loads((d / "kalibrierplan.json").read_text(encoding="utf-8"))
    tpl = json.loads((d / "messwerte_vorlage.json").read_text(encoding="utf-8"))
    assert len(tpl["measurements"]) == len(plan["patches"]) == 56
    # Fit with synthetic measurements = predicted colours of a "true" set -> dE ~ 0.
    true_set = json.loads((out / "filamentsatz.json").read_text(encoding="utf-8"))
    true_set["model"]["n"] = 2.5
    ts = d / "true_set.json"
    ts.write_text(json.dumps(true_set), encoding="utf-8")
    meas = []
    for p in plan["patches"]:
        if p["kind"] != "wall":
            continue
        r = subprocess.run([str(cli), "predict", "--set", str(ts), "--recipe", p["recipe"]["text"]],
                           check=True, capture_output=True, text=True)
        meas.append({"id": p["id"], "color": json.loads(r.stdout)["wall"]})
    mp = d / "m.json"
    mp.write_text(json.dumps({"measurements": meas}), encoding="utf-8")
    r = subprocess.run([str(cli), "calib-fit", "--set", str(out / "filamentsatz.json"), "--plan",
                        str(d / "kalibrierplan.json"), "--measurements", str(mp), "--date", "2026-12-03"],
                       check=True, capture_output=True, text=True)
    fit = json.loads(r.stdout)
    assert fit["n"] == pytest.approx(2.5, abs=0.1)
    assert fit["mean_de00_after"] < 0.5 < fit["mean_de00_before"]


def test_orca_slice_matches_simulation(models, tmp_path):
    orca = os.environ.get("D5X_ORCA_EXE")
    if not orca or not Path(orca).exists():
        pytest.skip("set D5X_ORCA_EXE to run the slicer integration test")
    cli, out = models
    for tol in ("0", "1"):
        sl = tmp_path / f"slice_{tol}"
        subprocess.run([sys.executable, str(TOOLS / "slice_with_orca.py"), "--orca", orca, "--repo", str(REPO),
                        "--model", str(out / "farbverlauf"), "--out", str(sl), "--tolerance", tol],
                       check=True, capture_output=True, text=True, timeout=900)
        st = json.loads((sl / "stats.json").read_text(encoding="utf-8"))["stats"]
        p = subprocess.run([str(cli), "plan", "--set", str(out / "filamentsatz.json"), "--input",
                            str(out / "farbverlauf" / "plan_input.json"), "--tolerance", tol],
                           check=True, capture_output=True, text=True)
        plan = json.loads(p.stdout)
        # A plain Orca build ignores D5X_CMYK_TOLERANCE; then only tolerance 0 can match.
        if tol == "1" and os.environ.get("D5X_ORCA_IS_D5X", "1") != "1":
            continue
        # The tools of each layer must match exactly. Their order inside a layer is chosen by Orca
        # (reorder_extruders_for_minimum_flush_volume); it lies between the optimum and the simple
        # ascending order of the simulation.
        assert plan["total_changes"] <= st["total_changes"] <= plan["orca_order_changes"]
        assert [sorted(t) for t in st["per_layer_tools"]] == [sorted(l["tools"]) for l in plan["layers"]]
