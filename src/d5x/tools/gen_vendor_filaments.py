#!/usr/bin/env python3
"""Make the filament profiles of other vendors (Bambu Lab, Prusa) usable on the D5X-TC.

Why only "Generic" showed up: a vendor's filament presets are bound to its own printers
(compatible_printers), and a preset can inherit only from its own vendor or from
OrcaFilamentLibrary. So the Bambu and Prusa filaments are never offered for the D5X-TC.

This script copies one preset per filament (not per Bambu/Prusa printer and nozzle) into
resources/profiles/D5X/filament as "<filament> @D5X-TC", with the whole inheritance chain
flattened (inherits and include resolved), compatible_printers set to the D5X-TC, and registers
them in D5X.json (filament_list) and in the D5X-TC model (default_materials).

Run from the repository root:  python src/d5x/tools/gen_vendor_filaments.py
The script is repeatable: files and list entries it made earlier (marked by the key
"d5x_derived_from") are replaced, nothing else is touched.

License: AGPL-3.0-or-later (D5X-TC project)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "resources" / "profiles"
OUT = ROOT / "D5X" / "filament"
PRINTERS = ["D5X-TC 0.4 nozzle", "D5X-TC Mixed nozzles"]
MARK = "d5x_derived_from"

# which printer's variant of a filament to take (first match wins; none: the first one found)
PREFER = {
    "BBL": ["@BBL X1C", "@BBL P1S", "@BBL A1", "@BBL H2D"],
    "Prusa": ["@Prusa CORE One", "@Prusa MK4S", "@Prusa MK4", "@Prusa MK3.5"],
}
SKIP = {"BBL": ["Generic "], "Prusa": ["Generic "]}       # D5X-TC has its own Generic profiles


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class Vendor:
    def __init__(self, name: str):
        self.name = name
        self.files: dict[str, Path] = {}
        for base in (ROOT / "OrcaFilamentLibrary" / "filament", ROOT / name / "filament"):   # the vendor wins
            for p in base.rglob("*.json"):
                try:
                    self.files[load(p)["name"]] = p
                except (ValueError, KeyError):
                    pass
        self.cache: dict[str, dict] = {}

    def resolve(self, name: str) -> dict:
        """The preset with its parents and includes applied (inherits, then include, then its own values)."""
        if name in self.cache:
            return self.cache[name]
        j = load(self.files[name])
        out: dict = {}
        if j.get("inherits"):
            out = dict(self.resolve(j["inherits"]))
        for inc in j.get("include", []) or []:
            out = merge(out, self.resolve(inc))
        out = merge(out, {k: v for k, v in j.items() if k not in ("inherits", "include")})
        self.cache[name] = out
        return out


def merge(base: dict, over: dict) -> dict:
    """over on top of base; in lists "nil" means: keep the value of the parent at that position."""
    out = dict(base)
    for k, v in over.items():
        old = out.get(k)
        if isinstance(v, list) and isinstance(old, list) and "nil" in v:
            v = [old[i] if x == "nil" and i < len(old) else x for i, x in enumerate(v)]
        out[k] = v
    return out


def pick(vendor: str, names: list[str]) -> str:
    for tag in PREFER[vendor]:
        for n in names:
            if n.endswith(tag):
                return n
    plain = [n for n in names if not re.search(r"\s\d\.\d+(\snozzle)?$|HF\d?\.\d|\sHF\b", n)]
    return (plain or names)[0]


def library_ids() -> set[str]:
    """filament_id of all library presets (the library is offered to every printer, so also to the D5X-TC): a second preset with
    the same id would make the matching of a spool ambiguous (the profile validator refuses that)."""
    ids = set()
    for p in (ROOT / "OrcaFilamentLibrary" / "filament").rglob("*.json"):
        try:
            j = load(p)
        except ValueError:
            continue
        if j.get("filament_id"):
            ids.add(j["filament_id"])
    return ids


def derive(vendor: str) -> list[tuple[str, dict]]:
    v = Vendor(vendor)
    taken = library_ids()
    groups: dict[str, list[str]] = {}
    for name, path in v.files.items():
        if not str(path).startswith(str(ROOT / vendor)):
            continue
        j = load(path)
        if j.get("instantiation") != "true" or not j.get("compatible_printers"):
            continue
        base = name.split(" @")[0]
        if base.startswith("fdm_") or any(base.startswith(s) for s in SKIP[vendor]):
            continue
        groups.setdefault(base, []).append(name)
    result = []
    for base in sorted(groups):
        src = pick(vendor, sorted(groups[base]))
        r = v.resolve(src)
        r = {k: x for k, x in r.items() if k not in ("inherits", "include", "compatible_printers_condition", "renamed_from")}
        base = base.replace("/", "-")                # no path separator in a preset name
        r.update({"type": "filament", "name": f"{base} @D5X-TC", "from": "system", "instantiation": "true",
                  "compatible_printers": PRINTERS, MARK: src})
        if "filament_id" not in r:
            print(f"  skipped {src}: no filament_id", file=sys.stderr)
            continue
        if r["filament_id"] in taken:
            print(f"  skipped {src}: the library already offers it", file=sys.stderr)
            continue
        result.append((base, r))
    return result


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for p in OUT.glob("*.json"):                     # earlier run of this script
        try:
            if MARK in load(p):
                p.unlink()
        except ValueError:
            pass
    made: list[str] = []
    for vendor in ("BBL", "Prusa"):
        items = derive(vendor)
        for base, r in items:
            (OUT / f"{r['name']}.json").write_text(json.dumps(r, indent="\t", ensure_ascii=False) + "\n", encoding="utf-8")
            made.append(r["name"])
        print(f"{vendor}: {len(items)} filaments")
    index = ROOT / "D5X.json"
    j = load(index)
    own = [e for e in j["filament_list"] if e["name"].startswith("Generic ")]
    j["filament_list"] = own + [{"name": n, "sub_path": f"filament/{n}.json"} for n in made]
    index.write_text(json.dumps(j, indent="\t", ensure_ascii=False) + "\n", encoding="utf-8")
    model = ROOT / "D5X" / "machine" / "D5X-TC.json"
    m = load(model)
    generic = [x for x in m["default_materials"].split(";") if x.startswith("Generic ")]
    m["default_materials"] = ";".join(generic + made)
    model.write_text(json.dumps(m, indent="\t", ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(made)} profiles written to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
