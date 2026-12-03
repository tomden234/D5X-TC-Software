#!/usr/bin/env python3
# D5X: validates the AP4 JSON formats against their schemas. License: AGPL-3.0.
#
#   python validate_schemas.py <demo_out_dir>
#
# Needs jsonschema. Checks the schemas themselves, their examples and the files d5x_color_demo wrote.
import json
import os
import sys

import jsonschema

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_DIR = os.path.join(HERE, "..", "schema")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    demo = sys.argv[1]
    recipes = load(os.path.join(SCHEMA_DIR, "mischrezept.schema.json"))
    toolmap = load(os.path.join(SCHEMA_DIR, "werkzeugzuordnung.schema.json"))
    for s in (recipes, toolmap):
        jsonschema.Draft202012Validator.check_schema(s)
    vr = jsonschema.Draft202012Validator(recipes)
    vt = jsonschema.Draft202012Validator(toolmap)
    for ex in recipes.get("examples", []):
        vr.validate(ex)
    vr.validate(load(os.path.join(demo, "mix_recipes_example.json")))
    vr.validate(load(os.path.join(demo, "gradient_vase.json"))["recipes"])
    vt.validate(load(os.path.join(demo, "tool_map_example.json")))
    with open(os.path.join(demo, "tool_map_gcode_comment.txt"), encoding="utf-8") as f:
        line = f.readline().strip()
    prefix = "; d5x_tool_map = "
    assert line.startswith(prefix), line[:40]
    vt.validate(json.loads(line[len(prefix):]))
    # Negative checks: the validators must reject broken documents.
    bad = load(os.path.join(demo, "mix_recipes_example.json"))
    bad["recipes"][0]["components"][0]["tool"] = 8
    assert not vr.is_valid(bad)
    bad = load(os.path.join(demo, "tool_map_example.json"))
    del bad["tools"][0]["color"]
    assert not vt.is_valid(bad)
    print("OK: 2 schemas, examples, demo files and the G-code comment are valid; broken documents rejected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
