# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - mass properties of the moving bodies from the CAD meshes and the BOM materials.
"""Mass properties per moving body (DT2).

Source: parts.json of `d5x-twin convert-cad` (volume, centre of mass and inertia per part for density 1,
reference pose of the STEP export) and densities per part name (materials from the BOM, sheet
'Stueckliste CAD'). Parts whose CAD mesh is not closed (bought parts such as the INDX head or the MGN15H
carriages) have no volume; they get the lumped masses of d5x_machine.json `dynamics.lumped_masses`
(all assumed) placed at the centre of their bounding box.

Bodies of the dynamic model:
  head, arm_<XN> (tube + both joint ends), carriage_<XN>, bed, strut_<X>, slider_<X>.
Without converted CAD the packaged file data/mass_v12.json (same numbers, written by
`d5x-twin mass-props --write`) is used, so the dynamics also work without the STEP files.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import numpy as np

from .bom import DENSITY_RULES as BED_DENSITY_RULES, file_hash

# density g/cm^3 by part name for the head side (first match wins); bed side uses bom.DENSITY_RULES (DT1)
HEAD_DENSITY_RULES = [
    (r"^(Gelenkplatte|Traeger_)", 1.55, "CFK quasiisotrop (UMBAU: Platte 208 g, Traeger 135 g -> 1.55 g/cm3)"),
    (r"^Armrohr_", 1.55, "CFK-Rohr pultrudiert (Dichte wie Platte angenommen)"),
    (r"^(Gabelfuss_|Wagen_|Grundgabel_|Armgabel_)", 2.81, "EN AW-7075 T6 (BOM BG2)"),
    (r"^Klemmplatte_", 2.70, "EN AW-6082 (BOM BG2 pos. 24/25)"),
    (r"^(Armzapfen_|Distanzring_)", 7.90, "1.4305 (BOM BG2 pos. 2/4/5)"),
    (r"^Kreuzstueck_", 7.85, "42CrMo4 (BOM BG2 pos. 23)"),
    (r"^Lager_", 7.80, "Waelzlagerstahl (Lager als Vollring modelliert)"),
    (r"^Schlauchhalter_Kopf", 1.20, "PA-CF gedruckt (Dichte angenommen)"),
    (r"^CPAP_Schlauch_Kopf", 1.20, "Silikon (Dichte angenommen)"),
    (r".*", 7.85, "Stahl (Normteile)"),
]

BODY_GROUPS = ("head", "arm", "carriage", "bed", "strut", "slider")


@dataclass
class Body:
    name: str
    mass: float                  # kg
    com: np.ndarray              # mm, world frame of the reference pose
    inertia: np.ndarray          # kg mm^2 about the COM, world axes of the reference pose
    parts: int = 0
    lumped: list = field(default_factory=list)       # [{"parts", "mass", "assumed"}]

    def to_json(self) -> dict:
        return {"mass": round(self.mass, 5), "com": np.round(self.com, 3).tolist(),
                "inertia": np.round(self.inertia, 2).tolist(), "parts": self.parts, "lumped": self.lumped}

    @staticmethod
    def from_json(name: str, d: dict) -> "Body":
        return Body(name, float(d["mass"]), np.array(d["com"], float), np.array(d["inertia"], float),
                    int(d.get("parts", 0)), list(d.get("lumped", [])))


def body_of(cad_body: str) -> str | None:
    """Dynamic body of a CAD body (arm_tube_XN and arm_end_XN form one arm)."""
    if re.match(r"arm_[ABC][12]$", cad_body):                  # CAD v15: one part per arm
        return cad_body
    if cad_body in ("head", "bed"):
        return cad_body
    m = re.match(r"arm_(tube|end)_([ABC][12])$", cad_body)
    if m:
        return f"arm_{m.group(2)}"
    if re.match(r"(carriage_[ABC][12]|strut_[ABC]|slider_[ABC])$", cad_body):
        return cad_body
    return None


def density_for(body: str, name: str):
    rules = BED_DENSITY_RULES if body in ("bed",) or body.startswith(("strut_", "slider_")) else HEAD_DENSITY_RULES
    for item in rules:
        pat, rho, mat = item[0], item[1], item[2]
        if re.search(pat, name):
            return rho, mat
    return 7.85, "Stahl"


def _box_inertia(m: float, ext) -> np.ndarray:
    a, b, c = (float(x) for x in ext)
    return m / 12.0 * np.diag([b * b + c * c, a * a + c * c, a * a + b * b])


class MassModel:
    """Mass properties of the moving bodies (reference pose)."""

    def __init__(self, bodies: dict[str, Body], source: dict):
        self.bodies = bodies
        self.source = source

    # ------------------------------------------------------------------ construction
    @classmethod
    def from_parts(cls, parts_json: str | Path, machine) -> "MassModel":
        parts_json = Path(parts_json)
        parts = json.loads(parts_json.read_text(encoding="utf-8"))
        acc: dict[str, list] = {}
        open_parts: dict[str, list] = {}
        for p in parts:
            b = body_of(p["body"])
            if b is None:
                continue
            if "com" in p and p.get("volume", -1) > 0:
                if "mass" in p:                      # CAD v15 states the mass of every part
                    if p["mass"] <= 0:
                        continue
                    rho = p["mass"] / (p["volume"] * 1e-6)
                else:
                    rho, mat = density_for(b, p["name"])
                m = p["volume"] * rho * 1e-6
                Ic = np.array(p["inertia_unit_density"], float) * rho * 1e-6
                acc.setdefault(b, []).append((m, np.array(p["com"], float), Ic))
            elif p.get("mass", 0) > 0:               # v15 part with an open mesh: box at its place
                bb = np.array(p["bbox"], float)
                acc.setdefault(b, []).append((p["mass"], (bb[:3] + bb[3:]) / 2, _box_inertia(p["mass"], bb[3:] - bb[:3])))
            else:
                open_parts.setdefault(b, []).append(p)
        by_name = {p["name"]: p for p in parts}
        lumped_log: dict[str, list] = {}
        for lm in machine.dynamics.get("lumped_masses", []):
            body_pat = re.compile("^(" + lm["body"].replace("*", ".*") + ")$")
            if lm.get("at"):
                # mass carried at a named part (e.g. the supply hose share at the hose holder)
                ref = by_name.get(lm["at"])
                if ref is None or "com" not in ref:
                    continue
                b = body_of(ref["body"])
                acc.setdefault(b, []).append((float(lm["mass"]), np.array(ref["com"], float), np.zeros((3, 3))))
                lumped_log.setdefault(b, []).append({"parts": lm["parts"], "mass": lm["mass"], "assumed": bool(lm.get("assumed", True))})
                continue
            pat = re.compile(lm["parts"])
            for b, plist in open_parts.items():
                if not body_pat.match(b):
                    continue
                hit = [p for p in plist if pat.search(p["name"])]
                if not hit:
                    continue
                if lm.get("per_part"):
                    groups = [[p] for p in hit]        # one mass per matching part (e.g. each guide carriage)
                else:
                    groups = [hit]                     # all matching parts of the body share one mass (e.g. INDX head + tool)
                for g in groups:
                    bb = np.array([p["bbox"] for p in g], float)
                    lo, hi = bb[:, :3].min(0), bb[:, 3:].max(0)
                    m = float(lm["mass"])
                    acc.setdefault(b, []).append((m, (lo + hi) / 2, _box_inertia(m, hi - lo)))
                    lumped_log.setdefault(b, []).append({"parts": "+".join(p["name"] for p in g), "mass": m,
                                                         "assumed": bool(lm.get("assumed", True))})
        bodies = {}
        for b, items in acc.items():
            mt = sum(m for m, _, _ in items)
            com = sum(m * c for m, c, _ in items) / mt
            I = np.zeros((3, 3))
            for m, c, Ic in items:
                d = c - com
                I += Ic + m * (d @ d * np.eye(3) - np.outer(d, d))
            bodies[b] = Body(b, mt, com, I, len(items), lumped_log.get(b, []))
        st = parts_json.stat()
        src = {"kind": "cad", "file": str(parts_json), "sha256_16": file_hash(parts_json),
               "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime)),
               "unmodelled_open_parts": sorted({p["name"] for pl in open_parts.values() for p in pl
                                                if not any(p["name"] in x["parts"] for L in lumped_log.values() for x in L)})}
        return cls(bodies, src)

    @classmethod
    def packaged(cls) -> "MassModel":
        p = Path(str(resources.files("d5x_twin") / "data" / "mass_v15.json"))
        d = json.loads(p.read_text(encoding="utf-8"))
        return cls({k: Body.from_json(k, v) for k, v in d["bodies"].items()}, dict(d["source"], kind="packaged"))

    def to_json(self) -> dict:
        return {"source": self.source, "bodies": {k: v.to_json() for k, v in sorted(self.bodies.items())},
                "totals": self.totals()}

    def totals(self) -> dict:
        b = self.bodies

        def s(prefix):
            return round(sum(v.mass for k, v in b.items() if k.startswith(prefix)), 4)

        return {"head_kg": s("head"), "arms_kg": s("arm_"), "carriages_kg": s("carriage_"),
                "head_side_moving_kg": round(s("head") + s("arm_") + s("carriage_"), 4),
                "bed_kg": s("bed"), "struts_kg": s("strut_"), "sliders_kg": s("slider_"),
                "bed_side_moving_kg": round(s("bed") + s("strut_") + s("slider_"), 4)}

    # ------------------------------------------------------------------ variants
    def with_overrides(self, overrides: dict | None) -> "MassModel":
        """Copy with replaced bodies: {name: {"mass", "com", "inertia"}} (missing keys keep their value)."""
        if not overrides:
            return self
        bodies = dict(self.bodies)
        for k, v in overrides.items():
            old = bodies.get(k, Body(k, 0.0, np.zeros(3), np.zeros((3, 3))))
            bodies[k] = Body(k, float(v.get("mass", old.mass)), np.array(v.get("com", old.com), float),
                             np.array(v.get("inertia", old.inertia), float), old.parts, old.lumped)
        return MassModel(bodies, dict(self.source, overrides=sorted(overrides)))


def load_mass_model(machine, cache: str | Path | None = None) -> MassModel:
    """Mass model from the converted CAD (parts.json in the geometry cache) if present, else the packaged one."""
    from .cad_import import default_cache_dir

    p = Path(cache) / "parts.json" if cache else default_cache_dir() / "parts.json"
    if p.exists():
        return MassModel.from_parts(p, machine)
    return MassModel.packaged()
