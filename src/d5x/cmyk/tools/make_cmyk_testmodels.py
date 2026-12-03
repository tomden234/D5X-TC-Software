#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - AP12 test models: colour gradient ("Farbverlauf") and calibration print.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""Creates the AP12 test models as STL parts plus an OrcaSlicer assemble list.

    python make_cmyk_testmodels.py --cli <d5x_cmyk_cli.exe> --out <dir> [--set filamentsatz.json]
                                   [--slider 0.3] [--layer-height 0.1]

Output (<dir>):
  filamentsatz.json                 filament set used (default CMYKW if --set is not given)
  farbverlauf/                      gradient model: 2 rows x 8 bands, 10 x 10 x 15 mm each
     targets.json, recipes.json     target colours and the recipes found by d5x_cmyk_cli solve
     orca_mixed.json                Orca mixed-slot options (d5x_cmyk_cli orca-config)
     mix_recipes.json               the same recipes in AP4's format d5x.mix_recipes 0.1 (export-ap4)
     band_*.stl, assemble_list.json parts and Orca CLI assemble list (one object per row)
     plan_input.json                input for d5x_cmyk_cli plan (all bands on every layer)
  kalibrierung/                     calibration print
     kalibrierplan.json             patches (d5x_cmyk_cli calib-plan)
     patch_*.stl, assemble_list.json, orca_mixed.json
     messwerte_vorlage.json         template for the measured colours (fill in "color")
  vollspektrum/                     "Full Spectrum" swatch card: 24 mixed colours as far apart as possible
     recipes.json, orca_mixed.json, mix_recipes.json, swatch_*.stl, assemble_list.json

Slicing with OrcaSlicer: see slice_with_orca.py. Units mm, bed origin in the bed centre.
"""
import argparse
import json
import shutil
from pathlib import Path

from cmyk_common import PHYSICAL_TOOLS, Cli, box_triangles, lab_gradient, write_stl

BAND_W, BAND_D, BAND_H = 10.0, 10.0, 15.0
FIRST_LAYER_H = 0.2  # slice_with_orca.py slices with initial_layer_print_height 0.2

# Row A: petrol -> orange (the D5X accent colours, ANTWORTEN section 9); row B: grey ramp.
GRADIENTS = [("A", "#00838F", "#F28C28"), ("B", "#202020", "#F0F0F0")]


def filament_id_for(recipe_json, slot_index_of):
    """1-based Orca filament id: physical tool + 1 for pure recipes, mixed slot otherwise."""
    comps = recipe_json["components"]
    if len(comps) == 1:
        return comps[0]["tool"] + 1
    return PHYSICAL_TOOLS + slot_index_of[recipe_json["text"]] + 1


def make_gradient(cli, set_path, out, slider):
    out.mkdir(parents=True, exist_ok=True)
    targets = []
    for row, a, b in GRADIENTS:
        for i, hexc in enumerate(lab_gradient(a, b, 8)):
            targets.append({"name": f"{row}{i + 1}", "color": hexc})
    (out / "targets.json").write_text(json.dumps({"targets": targets}, indent=2), encoding="utf-8")
    recipes = cli.run("solve", "--set", set_path, "--targets", out / "targets.json", "--slider", slider,
                      out=out / "recipes.json")
    orca = cli.run("orca-config", "--set", set_path, "--recipes", out / "recipes.json", out=out / "orca_mixed.json")
    # Same recipes in AP4's shared exchange format (d5x.mix_recipes 0.1, 3MF/colour editor).
    cli.run("export-ap4", "--set", set_path, "--recipes", out / "recipes.json", out=out / "mix_recipes.json")
    slot_index_of = {s["recipe"]: i for i, s in enumerate(orca["slots"])}

    objects, slots_for_plan, regions = [], [], []
    plan_slot_of = {}
    for idx, res in enumerate(recipes["results"]):
        row = res["name"][0]
        i = int(res["name"][1:]) - 1
        y0 = 0.0 if row == "A" else -(BAND_D + 4.0)
        x0 = (i - 4) * BAND_W
        stl = out / f"band_{res['name']}.stl"
        write_stl(stl, box_triangles(0, 0, 0, BAND_W, BAND_D, BAND_H), name=f"band {res['name']}")
        rj = res["best"]["recipe"]
        fid = filament_id_for(rj, slot_index_of)
        objects.append({"path": str(stl.resolve()), "count": 1, "filaments": [fid],
                        "pos_x": [x0], "pos_y": [y0], "pos_z": [0.0],
                        "assemble_index": [1 if row == "A" else 2]})
        if len(rj["components"]) > 1:
            if rj["text"] not in plan_slot_of:
                plan_slot_of[rj["text"]] = len(slots_for_plan)
                slots_for_plan.append(rj["text"])
            regions.append({"slot": plan_slot_of[rj["text"]], "z_from": 0.0, "z_to": BAND_H, "band": res["name"]})
        else:
            regions.append({"tool": rj["components"][0]["tool"], "z_from": 0.0, "z_to": BAND_H, "band": res["name"]})
    assemble = {"plates": [{"plate_name": "AP12 Farbverlauf", "need_arrange": True, "objects": objects}]}
    (out / "assemble_list.json").write_text(json.dumps(assemble, indent=2), encoding="utf-8")
    plan = {"layer_height_mm": recipes_layer_height(set_path), "first_layer_height_mm": FIRST_LAYER_H,
            "height_mm": BAND_H,
            "slots": slots_for_plan, "regions": regions}
    (out / "plan_input.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    return recipes, orca


def recipes_layer_height(set_path):
    return json.loads(Path(set_path).read_text(encoding="utf-8"))["model"]["layer_height_mm"]


def make_calibration(cli, set_path, out):
    out.mkdir(parents=True, exist_ok=True)
    plan = cli.run("calib-plan", "--set", set_path, out=out / "kalibrierplan.json")
    g = plan["geometry"]
    lh = plan["layer_height_mm"]
    # Mixed slots for the wall patches (pure ones print with the physical filament).
    results = []
    for p in plan["patches"]:
        if p["kind"] == "wall":
            results.append({"best": {"recipe": p["recipe"], "predicted": "#808080"}})
    tmp = out / "_wall_recipes.json"
    tmp.write_text(json.dumps({"results": results}), encoding="utf-8")
    orca = cli.run("orca-config", "--set", set_path, "--recipes", tmp, out=out / "orca_mixed.json")
    tmp.unlink()
    slot_index_of = {s["recipe"]: i for i, s in enumerate(orca["slots"])}

    objects, template = [], []
    for n, p in enumerate(plan["patches"]):
        x, y = p["x_mm"], p["y_mm"]
        if p["kind"] == "wall":
            stl = out / f"patch_{p['id']}.stl"
            write_stl(stl, box_triangles(0, 0, 0, g["wall_width_mm"], g["wall_depth_mm"], g["wall_height_mm"]),
                      name=f"patch {p['id']}")
            fid = filament_id_for(p["recipe"], slot_index_of)
            objects.append({"path": str(stl.resolve()), "count": 1, "filaments": [fid],
                            "pos_x": [x - g["wall_width_mm"] / 2], "pos_y": [y - g["wall_depth_mm"] / 2],
                            "pos_z": [0.0], "assemble_index": [100 + n]})
        else:
            s = g["top_size_mm"]
            base_h = g["top_base_height_mm"]
            cap_h = p["cap_layers"] * lh
            base = out / f"patch_{p['id']}_base.stl"
            cap = out / f"patch_{p['id']}_cap.stl"
            write_stl(base, box_triangles(0, 0, 0, s, s, base_h), name=f"patch {p['id']} base")
            write_stl(cap, box_triangles(0, 0, 0, s, s, cap_h), name=f"patch {p['id']} cap")
            objects.append({"path": str(base.resolve()), "count": 1, "filaments": [p["base_tool"] + 1],
                            "pos_x": [x - s / 2], "pos_y": [y - s / 2], "pos_z": [0.0],
                            "assemble_index": [100 + n]})
            objects.append({"path": str(cap.resolve()), "count": 1,
                            "filaments": [p["recipe"]["components"][0]["tool"] + 1],
                            "pos_x": [x - s / 2], "pos_y": [y - s / 2], "pos_z": [base_h],
                            "assemble_index": [100 + n]})
        template.append({"id": p["id"], "label": p["label"], "kind": p["kind"], "row": p["row"], "col": p["col"],
                         "color": None})
    # One plate, positions from the plan (no arrange: the measurement template refers to the grid).
    assemble = {"plates": [{"plate_name": "AP12 Kalibrierung", "need_arrange": False, "objects": objects}]}
    (out / "assemble_list.json").write_text(json.dumps(assemble, indent=2), encoding="utf-8")
    (out / "messwerte_vorlage.json").write_text(
        json.dumps({"set_id": plan["set_id"],
                    "hinweis": "color = gemessene Farbe (sRGB, weissabgeglichen, D65) der Vorderseite (wall) "
                               "bzw. Oberseite (top) als #RRGGBB eintragen",
                    "measurements": template}, indent=2, ensure_ascii=False), encoding="utf-8")
    return plan


def make_full_spectrum(cli, set_path, out):
    """Swatch card of the palette (d5x_cmyk_cli palette): 4 rows x 6 blocks, 12 x 8 x 12 mm."""
    out.mkdir(parents=True, exist_ok=True)
    recipes = cli.run("palette", "--set", set_path, out=out / "recipes.json")
    orca = cli.run("orca-config", "--set", set_path, "--recipes", out / "recipes.json", out=out / "orca_mixed.json")
    cli.run("export-ap4", "--set", set_path, "--recipes", out / "recipes.json", out=out / "mix_recipes.json")
    slot_index_of = {s["recipe"]: i for i, s in enumerate(orca["slots"])}
    objects = []
    for n, r in enumerate(recipes["results"]):
        stl = out / f"swatch_{r['name']}.stl"
        write_stl(stl, box_triangles(0, 0, 0, 12.0, 8.0, 12.0), name=f"swatch {r['name']}")
        objects.append({"path": str(stl.resolve()), "count": 1,
                        "filaments": [filament_id_for(r["best"]["recipe"], slot_index_of)],
                        "pos_x": [(n % 6 - 3) * 16.0], "pos_y": [(1 - n // 6) * 14.0], "pos_z": [0.0],
                        "assemble_index": [200 + n]})
    assemble = {"plates": [{"plate_name": "AP12 Full Spectrum", "need_arrange": True, "objects": objects}]}
    (out / "assemble_list.json").write_text(json.dumps(assemble, indent=2), encoding="utf-8")
    return recipes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cli", required=True, help="path of d5x_cmyk_cli(.exe)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--set", help="filament set JSON (default: built-in CMYKW)")
    ap.add_argument("--slider", type=float, default=0.3, help="Farbtreue (0) <-> wenig Wechsel (1)")
    args = ap.parse_args()

    cli = Cli(args.cli)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    set_path = out / "filamentsatz.json"
    if args.set:
        shutil.copyfile(args.set, set_path)
    else:
        cli.run("default-set", out=set_path)
    recipes, orca = make_gradient(cli, set_path, out / "farbverlauf", args.slider)
    plan = make_calibration(cli, set_path, out / "kalibrierung")
    palette = make_full_spectrum(cli, set_path, out / "vollspektrum")
    print(f"farbverlauf: {len(recipes['results'])} bands, {len(orca['slots'])} mixed slots")
    print(f"kalibrierung: {len(plan['patches'])} patches")
    print(f"vollspektrum: {len(palette['results'])} mixed colours")


if __name__ == "__main__":
    main()
