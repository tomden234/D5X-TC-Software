# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - reproducible conversion of the CAD (STEP) into meshes per moving body.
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
EXCLUDE = re.compile(r"Kopfversorgung|CPAP_Schlauch_Kopfraum|Schutzschlauch_Bett$|Schlauchverschraubung_Bett")


def default_cache_dir() -> Path:
    base = os.environ.get("D5X_TWIN_CACHE") or os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~/.cache")), "d5x_twin")
    return Path(base) / "geometry" / "v12"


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
