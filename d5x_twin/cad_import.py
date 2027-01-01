# SPDX-License-Identifier: AGPL-3.0-or-later
# DTC digital twin - reproducible conversion of the CAD (STEP) into meshes per moving body.
"""STEP -> meshes, grouped by kinematic body.

Every leaf part of the STEP assemblies is tessellated (OpenCascade via cadquery-ocp), assigned to a
body by name rules (BODY RULES below) and stored twice:
- full: the tessellated part (exact up to the linear deflection),
- hull: the convex hull of the part (always contains the part, so collision checks with it can only be
  stricter, never looser). Very concave parts whose hull would fill large empty space (e.g. a frame
  ring) keep their full mesh in the hull set ("hull_fallback"), which is exact, not looser.

The STEP files are exported in the reference pose (cad7.POSES['ref']): nozzle of tool T4 (index 3) at
(0, 0, 150), head vertical, bed flat. convert() checks this and writes the result to the report.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

import numpy as np

BG_FILES = {
    "BG1": "D5X-TC_v12_BG1_Rahmen_Tuerme.step",
    "BG2": "D5X-TC_v12_BG2_Kopf_Wagen_Docks.step",
    "BG3": "D5X-TC_v12_BG3_Filamentbox.step",
    "BG4a": "D5X-TC_v12_BG4a_Bett.step",
    "BG4b": "D5X-TC_v12_BG4b_Kammer_Variante_A_Seiten_klar.step",
    "BG4c": "D5X-TC_v12_BG4c_Schaltschrank_Filter_Heizung.step",
    "BG5": "D5X-TC_v12_BG5_Kabel_Fuehler_Bedienung.step",
}

# parts that the CAD models only in the reference pose (UEBERGABE_v12: "nur in der Grundstellung modelliert")
EXCLUDE = re.compile(r"Kopfversorgung|CPAP_Schlauch_Kopfraum|Schutzschlauch_Bett$|Schlauchverschraubung_Bett|^PTFE_|^Zugseil_|^Luftschlauch")


V15_STEP = "D5X-TC_v15_Modell_mit_Werkstoffen.step"
V15_PARTS_CSV = "D5X-TC_v15_Teileliste_Werkstoffe.csv"
# groups of CAD v15 that form the chamber skin: kept as an own body so that views can hide them
V15_SHELL = {"Waende", "Innenwand", "Daemmung", "Tueren", "Dichtung"}
# zone at both arm ends (joint cups, springs sit 45 mm from the ball centres) that touches by design
V15_END_ZONE = 48.0


# v25: hoses, cables and the drag chain that move with arm pair C / carriage C, drawn in the reference pose only
V25_MOVING = re.compile(r"CPAP_Luftschlauch_Arm|Leitung_INDX_Link_Arm|Abstandshalter_Arm|Kabelbinder_Abstandshalter|Silikonband_Abstandshalter|Energiekette_")


def classify_v15(group: str, name: str) -> str:
    """Body of a part of CAD v15 (one STEP with named parts; groups as in the parts list)."""
    if name == "CPAP_Schlauch_Kopf" or name.startswith(("Feder_", "Kopfleitung", "Filament_frei")) or V25_MOVING.match(name):     # v18: free filament to the head     # flexible / modelled in the reference pose only
        return "excluded"
    if group == "Kopf":
        return "head"
    if re.match(r"Schraube_(Kopftraeger|Sattel|Gelenkplatte)", name):
        return "head"
    if re.match(r"Schraube_(Wagen|Riemenklemme)_[ABC]", name):
        return "carriage_" + re.search(r"_(?:Wagen|Riemenklemme|Fuehrungswagen)_([ABC])", name).group(1) + "1"
    if group == "Wagen":
        m = re.search(r"_([ABC])[12]?(_|$)", name)
        return "carriage_" + m.group(1) + "1"                        # one carriage per tower, booked on arm ..1
    if group == "Arme":
        m = re.match(r"Arm_([ABC][12])$", name)
        return "arm_" + m.group(1) if m else "excluded"
    if group == "Bett":
        return "excluded" if re.match(r"(Stellschraube|Druckfeder)_", name) else "bed"
    if group in V15_SHELL:
        return "shell"
    return "static"


def v15_part_table(csv_path: str | Path) -> dict:
    """name -> (group, mass kg) from the parts list that the CAD writes next to the STEP."""
    import csv

    out = {}
    with open(csv_path, encoding="utf-8-sig", newline="") as fh:
        for row in list(csv.reader(fh, delimiter=";"))[1:]:
            if len(row) > 6 and row[1]:                  # a designation may contain ";": mass is second to last
                out[row[1]] = (row[0], float(row[-2].replace(".", "").replace(",", ".") or 0.0))
    return out


def find_v15(step_dir: str | Path):
    """(step file, parts list) if `step_dir` holds a CAD v15 export, else None."""
    d = Path(step_dir)
    step = d / V15_STEP
    for csv_path in (d / V15_PARTS_CSV, d.parent / V15_PARTS_CSV):
        if step.exists() and csv_path.exists():
            return step, csv_path
    return None


def _split_arm(mesh, A, B):
    """(tube mesh, ends mesh) of an arm: triangles closer than V15_END_ZONE to a joint centre are the ends."""
    import trimesh

    u = (B - A) / np.linalg.norm(B - A)
    L = float(np.linalg.norm(B - A))
    v = mesh.vertices
    s = (v - A) @ u
    inner = (s > V15_END_ZONE) & (s < L - V15_END_ZONE)
    tube = inner[mesh.faces].all(axis=1)
    if not tube.any() or tube.all():          # a plain tube has long triangles: cut it at the zone borders
        for d_ in (V15_END_ZONE, L - V15_END_ZONE):
            v2, f2 = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, 20.0, max_iter=12)
            mesh = trimesh.Trimesh(v2, f2, process=True)
            break
        v = mesh.vertices
        s = (v - A) @ u
        inner = (s > V15_END_ZONE) & (s < L - V15_END_ZONE)
        tube = inner[mesh.faces].all(axis=1)
    return (trimesh.Trimesh(v, mesh.faces[tube], process=True), trimesh.Trimesh(v, mesh.faces[~tube], process=True))


V18_PARTS_CSV = "DTC-5X_v18_Teileliste_Werkstoffe.csv"
# CAD v18 and newer (v20, 11.12.2026) come as one STEP per assembly group (same world frame), parts list
# Listen/DTC-5X_<version>_Teileliste_Werkstoffe.csv. Left out for the twin: the six screw groups
# (1330 screws, nuts, slot nuts; viewmesh drops them anyway and they add nothing to the collision bodies).
GROUP_CAD_VERSIONS = ("v25", "v24", "v23", "v21", "v20", "v18")          # newest first
V18_SKIP_FILES = re.compile(r"_Schrauben_\d")
# groups with dense maker models (INDX docks and parked tools, filament spools): tessellated coarser
V18_COARSE = {"Docks", "Filament", "Filamentweg", "ACE", "Verbinder"}


def find_v18(step_dir: str | Path, version: str | None = None):
    """(list of STEP or STEP.xz per group, parts list) if `step_dir` is (or holds) a CAD export per group
    (v20 or v18, or only `version`), else None."""
    hit = find_group_cad(step_dir, version)
    return hit[1:] if hit else None


def find_group_cad(step_dir: str | Path, version: str | None = None):
    """(version, files, parts list) of the newest CAD export per group at `step_dir`, else None."""
    d = Path(step_dir)
    for v in ((version,) if version else GROUP_CAD_VERSIONS):
        if v in ("v25", "v24", "v23"):
            for base in (d, d.parent, d.parent.parent):
                csv_path = base / "Listen" / f"DTC-5X_{v}_Teileliste_Werkstoffe.csv"
                files = sorted((base / "STEP" / "step_teile").glob(f"DTC-5X_{v}_*.step"))
                if files and csv_path.is_file():
                    n = 35 if v == "v25" else 36
                    if len(files) != n:
                        raise ValueError(f"{v.upper()}: {len(files)} von {n} STEP-Paketen vorhanden")
                    return v, files, csv_path
            continue
        if v == "v21":
            # Use only the complete Bau 7 export, not the older sheets under the v21 parent.
            for base in (d, d.parent, d.parent.parent):
                root = base if base.name == "Bau7_Messprotokoll_1512" else base / "Bau7_Messprotokoll_1512"
                csv_path = root / "Listen" / "DTC-5X_v21_Teileliste_Werkstoffe.csv"
                files = sorted((root / "STEP" / "step_teile").glob("DTC-5X_v21_*.step"))
                if files and csv_path.is_file():
                    if len(files) != 37:
                        raise ValueError(f"V21 Bau 7: {len(files)} von 37 STEP-Paketen vorhanden")
                    return v, files, csv_path
            continue
        csv_name = f"DTC-5X_{v}_Teileliste_Werkstoffe.csv"
        for root in (d, d.parent, d.parent.parent):
            grp = root / "STEP" / "je_Baugruppe" if (root / "STEP").exists() else root / "je_Baugruppe"
            if not grp.exists() and root.name == "je_Baugruppe":
                grp = root
            csv_path = next((p for p in (root / "Listen" / csv_name, root.parent / "Listen" / csv_name) if p.exists()), None)
            if grp.exists() and csv_path:
                files = sorted(p for p in grp.iterdir() if p.name.endswith((".step", ".step.xz")) and f"_{v}_" in p.name)
                if files:
                    return v, files, csv_path
    return None


def _v18_parts(files, tmp: Path, log=print):
    """(group, name, shape) of every part of the group STEPs, one file at a time (an .xz is unpacked to `tmp`
    and deleted after reading, so at most one unpacked file is on disk)."""
    import lzma
    import shutil

    for f in files:
        if V18_SKIP_FILES.search(f.name):
            log(f"skip {f.name}")
            continue
        path = f
        if f.name.endswith(".xz"):
            path = tmp / f.name[:-3]
            with lzma.open(f) as src, open(path, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
        try:
            parts = read_step_parts(str(path))
        finally:
            if path != f:
                path.unlink(missing_ok=True)
        log(f"{f.name}: {len(parts)} parts")
        yield from parts


def convert_v18(step_dir: str | Path, cache: str | Path | None = None, lin: float = 0.5, machine=None, log=print,
                version: str | None = None) -> dict:
    """CAD v18/v20 (STEP per group): same bodies, parts list and report as convert_v15, coarser tessellation."""
    import tempfile

    found = find_group_cad(step_dir, version)
    if not found:
        raise FileNotFoundError(f"CAD {version or '/'.join(GROUP_CAD_VERSIONS)} (STEP/je_Baugruppe and Listen/DTC-5X_*_Teileliste_Werkstoffe.csv) not found at {step_dir}")
    cad, files, csv_path = found
    cache = Path(cache) if cache else default_cache_dir(cad)
    with tempfile.TemporaryDirectory(prefix=f"d5x_{cad}_") as tmp:
        return convert_v15(step_dir, cache, lin=lin, machine=machine, log=log,
                           _source=(cad, files, csv_path, _v18_parts(files, Path(tmp), log)))


def convert_v15(step_dir: str | Path, cache: str | Path | None = None, lin: float = 0.4, machine=None, log=print,
                _source=None) -> dict:
    """Like convert(), for CAD v15. Moving masses come from the parts list (`mass` on each part)."""
    import trimesh

    from .kinematics import Kinematics
    from .machine import load_machine

    t_all = time.time()
    if _source:
        cad, step_files, csv_path, part_iter = _source
        step = step_files[0]
    else:
        found = find_v15(step_dir)
        if not found:
            raise FileNotFoundError(f"{V15_STEP} and {V15_PARTS_CSV} not found in {step_dir}")
        step, csv_path = found
        cad, step_files, part_iter = "v15", [step], None
    cache = Path(cache) if cache else default_cache_dir()
    (cache / "bodies").mkdir(parents=True, exist_ok=True)
    for old in list((cache / "bodies").glob("*.npz")) + list(cache.glob("preview*.npz")):
        old.unlink()
    m = machine or load_machine()
    kin = Kinematics(m)
    ref = m.geometry.get("reference_pose", {"tcp": [0, 0, 150]})
    hk = kin.hexa.ik(ref["tcp"])
    table = v15_part_table(csv_path)
    if part_iter is None:
        log(f"reading {step.name} ...")
        parts = read_step_parts(str(step))
        log(f"{len(parts)} parts read, {time.time() - t_all:.0f} s")
    else:
        parts = part_iter
    n_parts = 0
    bodies: dict[str, dict] = {}
    meta_list, unknown = [], []

    def add(body, mesh, keep_exact):
        if len(mesh.faces) == 0:
            return True
        hull_ok, hv, hf = True, None, None
        if not keep_exact:
            try:
                h = mesh.convex_hull
                vol = abs(mesh.volume) if mesh.is_volume else float(np.prod(mesh.extents))
                if float(mesh.extents.max()) > 300.0 and h.volume > max(4.0 * vol, vol + 5.0e5):
                    hull_ok = False
                else:
                    hv, hf = h.vertices, h.faces
            except Exception:
                hull_ok = False
        if hv is None:
            hv, hf, hull_ok = mesh.vertices, mesh.faces, False
        b = bodies.setdefault(body, {"fv": [], "ff": [], "hv": [], "hf": [], "nf": 0, "nh": 0, "parts": 0})
        b["fv"].append(mesh.vertices); b["ff"].append(mesh.faces + b["nf"]); b["nf"] += len(mesh.vertices)
        b["hv"].append(hv); b["hf"].append(hf + b["nh"]); b["nh"] += len(hv)
        b["parts"] += 1
        return hull_ok

    for k, (group, name, shp) in enumerate(parts):
        n_parts += 1
        # a part made of several solids is a sub-assembly with numbered leaves: its name is then in the path
        cand = [name, re.sub(r"_\d+$", "", name)] + group.split("/")[::-1]
        key = next((c for c in cand if c in table), name)
        if key not in table:
            unknown.append(f"{group}/{name}")
        grp, mass = table.get(key, (group.split("/")[-1], 0.0))
        body = classify_v15(grp, key)
        small = grp == "Schrauben" or bool(re.search(r"Schraube_|Mutter|Nutenstein", key))
        if cad in GROUP_CAD_VERSIONS and grp in V18_COARSE and not small:      # dense maker models far from the print: coarse
            v, f = tessellate(shp, 1.2, 0.7)
        else:
            v, f = tessellate(shp, 1.5 if small else lin, 0.9 if small else 0.35)
        if len(f) == 0:
            continue
        mesh = trimesh.Trimesh(v, f, process=True)
        meta = {"bg": cad, "group": grp, "name": key, "body": body, "triangles": int(len(mesh.faces)),
                "bbox": np.round(np.r_[mesh.bounds[0], mesh.bounds[1]], 2).tolist(), "mass": mass,
                "volume": round(float(abs(mesh.volume)) if mesh.is_volume else -1.0, 1)}
        if mesh.is_volume and abs(mesh.volume) > 1e-3:
            mp = mesh.mass_properties
            meta["com"] = np.round(mp["center_mass"], 3).tolist()
            meta["inertia_unit_density"] = np.round(mp["inertia"], 1).tolist()
        if body.startswith("arm_"):
            n = body[4:]
            j = m.arm_names.index(n)
            tube, ends = _split_arm(mesh, hk.Bw[j], hk.top[j])
            add(f"arm_tube_{n}", tube, True)
            meta["hull"] = add(f"arm_end_{n}", ends, True)
        else:
            meta["hull"] = add(body, mesh, body == "head")
        meta_list.append(meta)
        if k % 400 == 399:
            log(f"  {k + 1} parts, {time.time() - t_all:.0f} s")
    summary = {}
    for name, b in bodies.items():
        fv, ff = np.vstack(b["fv"]), np.vstack(b["ff"])
        hv, hf = np.vstack(b["hv"]), np.vstack(b["hf"])
        np.savez_compressed(cache / "bodies" / f"{name}.npz", full_v=fv.astype(np.float32), full_f=ff.astype(np.int32),
                            hull_v=hv.astype(np.float32), hull_f=hf.astype(np.int32))
        summary[name] = {"parts": b["parts"], "full_triangles": int(len(ff)), "hull_triangles": int(len(hf))}
    # the parts list gives one mass per part: split it over the solids of a multi-solid part by volume
    by_name: dict[str, list] = {}
    for x in meta_list:
        by_name.setdefault(x["name"], []).append(x)
    for group_ in by_name.values():
        if len(group_) > 1:
            total = sum(max(x["volume"], 0.0) for x in group_)
            if total > 0:
                mass = group_[0]["mass"]
                for x in group_:
                    x["mass"] = round(mass * max(x["volume"], 0.0) / total, 6)
    st = step.stat()
    report = {"cad": cad, "step_dir": str(step_dir), "linear_deflection": lin, "bodies": summary, "unknown_parts": unknown[:50],
              "files": {cad: {"file": step.name if len(step_files) == 1 else f"{len(step_files)} STEP files ({step.parent})",
                              "size": sum(p.stat().st_size for p in step_files),
                              "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime)), "parts": n_parts}},
              "reference_carriage_z": hk.zc.round(3).tolist()}
    tool = [p for p in meta_list if p["name"] == "Werkzeug_am_Kopf"]
    if tool:
        bbs = np.array([p["bbox"] for p in tool])
        bb = np.r_[bbs[:, :3].min(0), bbs[:, 3:].max(0)]
        report["reference_check"] = {"tool": tool[0]["name"], "nozzle_tip_z": bb[2], "tool_centre_xy": [(bb[0] + bb[3]) / 2, (bb[1] + bb[4]) / 2], "expected_tcp": ref["tcp"]}
    sheet = [p for p in meta_list if p["name"] == "PEI_Blech"]
    if sheet:
        report["print_surface_z"] = sheet[0]["bbox"][5]
    for X in "ABC":                                  # where the carriage balls really are, against the kinematics
        ball = [p for p in meta_list if p["name"] == f"Kugelachse_Wagen_{X}"]
        if ball:
            bb = np.array(ball[0]["bbox"])
            idx = [m.arm_names.index(X + "1"), m.arm_names.index(X + "2")]
            report.setdefault("carriage_check", {})[X] = {"cad": ((bb[:3] + bb[3:]) / 2).round(2).tolist(),
                                                          "kinematics": hk.top[idx].mean(0).round(2).tolist()}
    report["seconds"] = round(time.time() - t_all, 1)
    (cache / "parts.json").write_text(json.dumps(meta_list, indent=1, ensure_ascii=False), encoding="utf-8")
    (cache / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return report


CAD_VERSIONS = ("v25", "v24", "v23", "v21", "v20", "v18", "v15")          # newest first: the twin uses the newest converted CAD


def default_cache_dir(version: str | None = None) -> Path:
    """D5X_TWIN_CACHE, else the folder d5x-twin-cache beside the repository if it holds a converted CAD,
    else %LOCALAPPDATA%. A packaged (MSIX) app redirects its writes there into a private folder, so a cache
    converted from such an app is invisible to the service that Windows or the slicer starts.
    Without `version`: the newest of geometry/v21, v20, v18, v15 that is converted (D5X_TWIN_CAD=v18 or v15 forces an older one)."""
    base = os.environ.get("D5X_TWIN_CACHE")
    if not base:
        beside = Path(__file__).resolve().parents[2] / "d5x-twin-cache"
        if any((beside / "geometry" / v / "report.json").exists() for v in CAD_VERSIONS):
            base = beside
        else:
            base = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~/.cache")), "d5x_twin")
    if version is None:
        version = os.environ.get("D5X_TWIN_CAD") or next(
            (v for v in CAD_VERSIONS if (Path(base) / "geometry" / v / "report.json").exists()), "v15")
    return Path(base) / "geometry" / version


def classify(bg: str, group: str, name: str) -> str:
    """Body of a part. Arm/carriage parts without an index get '?' and are resolved by position."""
    if EXCLUDE.search(name) or EXCLUDE.search(group):
        return "excluded"
    if bg == "BG2":
        m = re.search(r"_([ABC][12])_(oben|unten)", name)
        if group == "Kopf":
            return "head"
        if group == "Docks":
            return "static"
        if group == "Wagen" or re.match(r"(Grundgabel|Stift_Grundgabel|Schraube_Grundgabel)_", name):
            return "carriage_" + re.search(r"_([ABC])", name).group(1) + "?"
        if group == "Arme":
            if name.startswith("Armrohr_"):
                return "arm_tube_" + name.split("_")[1][0] + "?"
            if m:
                return "arm_end_" + m.group(1)
        if group == "Schrauben":
            if "Dock" in name:
                return "static"
            if re.search(r"INDX|Traeger|Schlauchhalter", name):
                return "head"
            mm = re.search(r"(Klemmplatte|Wagen)_([ABC])", name)
            if mm:
                return "carriage_" + mm.group(2) + "?"
        return "static"
    if bg == "BG4a":
        if group == "Bett":
            return "bed"
        t = re.search(r"_([ABC])(_|$)", name)
        if t:
            X = t.group(1)
            if re.match(r"(Kreuzstueck|Lager_686|Sicherungsring_13)", name):
                return "bed"
            if re.match(r"(Strebe|Strebengabel|Lager_688|Distanzring|Sicherungsring_16|Schraube_Drehzapfen)", name):
                return "strut_" + X
            if re.match(r"(Bettschlitten|Fuehrungswagen_Bett|Mutter_SFU|Gelenkstift|Schraube_Bettschlitten|Schraube_Mutter)", name):
                return "slider_" + X
        return "static"
    return "static"


def _walk(st, lab, path, loc, out):
    from OCP.TDF import TDF_Label
    from OCP.OCP.collections import Sequence_TDF_Label as Seq
    from OCP.TDataStd import TDataStd_Name
    from OCP.XCAFDoc import XCAFDoc_ShapeTool

    def nm(l):
        n = TDataStd_Name()
        return n.Get().ToExtString() if l.FindAttribute(TDataStd_Name.GetID_s(), n) else "?"

    tgt = lab
    if XCAFDoc_ShapeTool.IsReference_s(lab):
        tgt = TDF_Label()
        XCAFDoc_ShapeTool.GetReferredShape_s(lab, tgt)
        loc = loc.Multiplied(XCAFDoc_ShapeTool.GetLocation_s(lab))
    if XCAFDoc_ShapeTool.IsAssembly_s(tgt):
        c = Seq()
        XCAFDoc_ShapeTool.GetComponents_s(tgt, c)
        for i in range(1, c.Length() + 1):
            _walk(st, c.Value(i), path + [nm(tgt)], loc, out)
    else:
        shp = XCAFDoc_ShapeTool.GetShape_s(tgt).Moved(loc)
        out.append(("/".join(path[1:]), nm(lab), shp))


def read_step_parts(path: str):
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopLoc import TopLoc_Location
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    from OCP.OCP.collections import Sequence_TDF_Label as Seq

    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    r = STEPCAFControl_Reader()
    r.SetNameMode(True)
    if r.ReadFile(str(path)) != 1:      # IFSelect_RetDone
        raise RuntimeError(f"cannot read {path}")
    r.Transfer(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    fs = Seq()
    st.GetFreeShapes(fs)
    out = []
    for i in range(1, fs.Length() + 1):
        _walk(st, fs.Value(i), [], TopLoc_Location(), out)
    return out


def tessellate(shape, lin: float, ang: float = 0.35):
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS

    BRepMesh_IncrementalMesh(shape, lin, False, ang, True)
    V, F, off = [], [], 0
    exp = TopExp_Explorer(shape, TopAbs_FACE)
    while exp.More():
        face = TopoDS.Face(exp.Current()) if hasattr(TopoDS, "Face") else TopoDS.Face_s(exp.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is not None:
            tr = loc.Transformation()
            n = tri.NbNodes()
            pts = np.empty((n, 3))
            for i in range(1, n + 1):
                p = tri.Node(i).Transformed(tr)
                pts[i - 1] = (p.X(), p.Y(), p.Z())
            m = tri.NbTriangles()
            ff = np.empty((m, 3), dtype=np.int64)
            for i in range(1, m + 1):
                ff[i - 1] = tri.Triangle(i).Get()
            ff -= 1
            if face.Orientation() == TopAbs_REVERSED:
                ff = ff[:, ::-1]
            V.append(pts)
            F.append(ff + off)
            off += n
        exp.Next()
    if not V:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)
    return np.vstack(V), np.vstack(F)


def convert(step_dir: str | Path, cache: str | Path | None = None, files: dict | None = None, lin: float = 0.3,
            machine=None, log=print) -> dict:
    """Convert the STEP files into body meshes in `cache`. Returns the report dict (also saved as report.json)."""
    import trimesh

    from .kinematics import Kinematics
    from .machine import load_machine

    if find_v18(step_dir):
        return convert_v18(step_dir, cache, machine=machine, log=log)
    if find_v15(step_dir):
        return convert_v15(step_dir, cache, machine=machine, log=log)
    t_all = time.time()
    step_dir = Path(step_dir)
    cache = Path(cache) if cache else default_cache_dir()
    (cache / "bodies").mkdir(parents=True, exist_ok=True)
    m = machine or load_machine()
    kin = Kinematics(m)
    ref = m.geometry.get("reference_pose", {"tcp": [0, 0, 150]})
    hk = kin.hexa.ik(ref["tcp"])
    car_xy = {n: kin.hexa.P[j, :2] for j, n in enumerate(m.arm_names)}
    files = files or BG_FILES
    bodies: dict[str, dict] = {}
    parts_meta = []
    report = {"step_dir": str(step_dir), "files": {}, "linear_deflection": lin}
    for bg, fn in files.items():
        p = step_dir / fn
        st = os.stat(p)
        t0 = time.time()
        parts = read_step_parts(str(p))
        report["files"][bg] = {"file": fn, "size": st.st_size, "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime)), "parts": len(parts)}
        for group, name, shp in parts:
            v, f = tessellate(shp, lin)
            if len(f) == 0:
                continue
            body = classify(bg, group, name)
            c = v.mean(0)
            if body.endswith("?"):           # resolve the arm index by position (closest carriage joint)
                stem, X = body[:-2], body[-2]
                j = min((X + "1", X + "2"), key=lambda n: float(np.linalg.norm(c[:2] - car_xy[n])))
                body = stem + "_" + j if not stem.endswith("_") else stem + j
            mesh = trimesh.Trimesh(v, f, process=True)
            hull_ok, hv, hf = True, None, None
            try:
                h = mesh.convex_hull
                vol = abs(mesh.volume) if mesh.is_volume else float(np.prod(mesh.extents))
                ext = float(mesh.extents.max())
                if ext > 300.0 and h.volume > max(4.0 * vol, vol + 5.0e5):
                    hull_ok = False           # hull would fill a large empty space -> keep exact mesh
                else:
                    hv, hf = h.vertices, h.faces
            except Exception:
                hull_ok = False
            if hv is None:
                hv, hf = mesh.vertices, mesh.faces
            b = bodies.setdefault(body, {"fv": [], "ff": [], "hv": [], "hf": [], "nf": 0, "nh": 0, "parts": 0})
            b["fv"].append(mesh.vertices); b["ff"].append(mesh.faces + b["nf"]); b["nf"] += len(mesh.vertices)
            b["hv"].append(hv); b["hf"].append(hf + b["nh"]); b["nh"] += len(hv)
            b["parts"] += 1
            meta = {"bg": bg, "group": group, "name": name, "body": body, "triangles": int(len(mesh.faces)),
                    "bbox": np.round(np.r_[mesh.bounds[0], mesh.bounds[1]], 2).tolist(),
                    "volume": round(float(abs(mesh.volume)) if mesh.is_volume else -1.0, 1), "hull": hull_ok}
            if mesh.is_volume:            # mass properties for density 1 (mm^3, mm, mm^5) -> bom.py applies densities
                mp = mesh.mass_properties
                meta["com"] = np.round(mp["center_mass"], 3).tolist()
                meta["inertia_unit_density"] = np.round(mp["inertia"], 1).tolist()
            parts_meta.append(meta)
        report["files"][bg]["seconds"] = round(time.time() - t0, 1)
        log(f"{bg}: {len(parts)} parts, {time.time() - t0:.1f} s")
    summary = {}
    for name, b in bodies.items():
        fv, ff = np.vstack(b["fv"]), np.vstack(b["ff"])
        hv, hf = np.vstack(b["hv"]), np.vstack(b["hf"])
        np.savez_compressed(cache / "bodies" / f"{name}.npz", full_v=fv.astype(np.float32), full_f=ff.astype(np.int32),
                            hull_v=hv.astype(np.float32), hull_f=hf.astype(np.int32))
        summary[name] = {"parts": b["parts"], "full_triangles": int(len(ff)), "hull_triangles": int(len(hf))}
    # reference pose check: lowest point of the tool on the head = nozzle tip
    tool = [p for p in parts_meta if p["body"] == "head" and p["name"].startswith("Werkzeug_T")]
    if tool:
        bb = np.array(tool[0]["bbox"])
        report["reference_check"] = {"tool": tool[0]["name"], "nozzle_tip_z": bb[2], "tool_centre_xy": [(bb[0] + bb[3]) / 2, (bb[1] + bb[4]) / 2],
                                     "expected_tcp": ref["tcp"]}
    sheet = [p for p in parts_meta if p["name"] == "Federstahlblech_PEI"]
    if sheet:
        report["print_surface_z"] = sheet[0]["bbox"][5]
    report["reference_carriage_z"] = hk.zc.round(3).tolist()
    report["bodies"] = summary
    report["seconds"] = round(time.time() - t_all, 1)
    (cache / "parts.json").write_text(json.dumps(parts_meta, indent=1, ensure_ascii=False), encoding="utf-8")
    (cache / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return report
