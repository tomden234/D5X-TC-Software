# SPDX-License-Identifier: AGPL-3.0-or-later
"""Display meshes of CAD v15 for the device page of the phantom printer.

The collision bodies are too heavy for a smooth page (1.5 million triangles in "static") and the preview bodies too
coarse to look good. Here every part of the parts list is welded, reduced to a face budget by its size, given smooth
normals with sharp edges kept, and sorted into a few materials. Tools are one mesh relative to the nozzle tip: the
page draws it on the head and in every occupied dock. Result: one binary file in the geometry folder.

Layout: uint32 header length, JSON header (padded to 4 bytes), buffers. Per body: pos float32[3 nv],
nrm int8[4 nv], idx uint32[3 nf].
"""
from __future__ import annotations

import json
import math
import re
import struct
from pathlib import Path

import numpy as np

from .cad_import import default_cache_dir
from .geometry import reference_state

VERSION = 9
# material: colour, specular strength, shininess
MATERIALS = {
    "profile": ("#4a4f57", 0.35, 28), "alu": ("#aeb4bc", 0.55, 42), "steel": ("#d3d7dc", 0.85, 70), "dark": ("#2a2d32", 0.18, 14),
    "black": ("#17181b", 0.30, 30), "plastic": ("#565c66", 0.20, 16), "light": ("#c9ced6", 0.20, 18), "orange": ("#e8742c", 0.35, 28),
    "brass": ("#c9a14a", 0.80, 60), "tube": ("#dfe5ea", 0.35, 30), "carbon": ("#222428", 0.55, 55), "green": ("#2e6b4a", 0.15, 12),
    "lamp": ("#fff3d6", 0.00, 4), "glass": ("#9fb4c8", 0.60, 90), "pei": ("#8a7140", 0.30, 22), "silicone": ("#e0533b", 0.15, 10),
    "filament": ("#cccccc", 0.30, 26),
}
# parts list group -> (layer, material); layers can be hidden on the page
GROUPS = {
    "Rahmen": ("frame", "profile"), "Tuerme": ("frame", "alu"), "Verbinder": ("frame", "dark"), "Schrauben": ("frame", "dark"),
    "Antrieb": ("frame", "black"), "Docks": ("docks", "dark"), "Reinigung": ("station", "plastic"), "Kameras": ("docks", "black"),
    "Licht": ("frame", "lamp"), "Filamentbox": ("equipment", "plastic"), "Schaltschrank": ("equipment", "light"),
    "Steuerung": ("equipment", "green"), "Netzteile": ("equipment", "alu"), "Schaltgeraete": ("equipment", "light"),
    "Klemmen": ("equipment", "light"), "Kabel": ("equipment", "black"), "Sensoren": ("equipment", "black"),
    "Kammerheizung": ("equipment", "alu"), "Abluft": ("equipment", "dark"), "CPAP": ("equipment", "black"),
    "Bedienung": ("equipment", "dark"),
    "Waende": ("shell", "glass"), "Innenwand": ("shell", "glass"), "Daemmung": ("shell", "glass"), "Tueren": ("shell", "glass"),
    "Dichtung": ("shell", "glass"),
    # CAD v18
    "ACE": ("equipment", "plastic"), "Haube": ("equipment", "light"), "Filamentweg": ("equipment", "tube"),
    "Filament": ("equipment", "filament"), "Station_XY": ("station", "plastic"),
}
# (name pattern, material) checked before the group material
NAMES = (

    (r"^Schiene_", "steel"), (r"^Dockleiste|^Dockflansch", "alu"), (r"^Filamentschlauch", "tube"), (r"^Fuehrungsbogen", "orange"),
    (r"^Duesenwischer", "silicone"), (r"^Abstreiflippe", "brass"), (r"^Station_Halter", "light"), (r"^Station_", "plastic"),
    (r"^Bettplatte", "alu"), (r"^PEI_Blech", "pei"), (r"^Heizmatte", "orange"), (r"^Daemmung_Bett", "dark"),
    (r"^(Stellschraube|Druckfeder|Anschlagstift)", "steel"), (r"^Kugelachse|Fuehrungswagen|^Riemen(?!klemme)", "steel"),
    (r"^(Gelenkplatte|Kopftraeger|Sattel_|Wagen_|Riemenklemme)", "alu"), (r"^CPAP", "black"), (r"^Schlauch", "black"),
    (r"^Display", "black"), (r"^Not_Halt", "silicone"),
)
SOLO_DIAG = 300.0            # mm: frame parts longer than this are packed one by one (arm index SOLO_BASE + n)
SOLO_BASE = 1000
ON_SHELL = re.compile(r"^(Tablet_|PEI_Blech_Lager|Plattenhalter)")   # mounted on the door and the right wall
SKIP = re.compile(r"^(Feder_|CPAP_Schlauch_Kopf|Kopfleitung_beispielhaft|Werkzeug_T\d|Stiftwerkzeug_S\d|Stift_Einsatz_S\d|Filament_frei|CPAP_Luftschlauch_Arm|Leitung_INDX_Link_Arm|Abstandshalter_Arm|Kabelbinder_Abstandshalter|Silikonband_Abstandshalter|Energiekette_)")


def smooth(V: np.ndarray, F: np.ndarray, crease: float = 38.0):
    """Vertex normals averaged over the faces that meet at less than `crease` degrees; vertices split at sharp edges.
    Returns (V, N, F)."""
    V = np.asarray(V, np.float64)
    F = np.asarray(F, np.int64)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])          # length = 2 x area
    un = fn / np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
    vid = F.ravel()
    fid = np.repeat(np.arange(len(F)), 3)
    order = np.argsort(vid, kind="stable")
    count = np.bincount(vid, minlength=len(V))
    start = np.concatenate([[0], np.cumsum(count)[:-1]])
    per = np.minimum(count[vid], 40)                       # fan centres: 40 neighbours are enough
    a = np.repeat(np.arange(len(vid)), per)
    off = np.arange(per.sum()) - np.repeat(np.cumsum(per) - per, per)
    b = order[start[vid[a]] + off]
    ok = (un[fid[a]] * un[fid[b]]).sum(1) > math.cos(math.radians(crease))
    N = np.stack([np.bincount(a[ok], weights=fn[fid[b[ok]], k], minlength=len(vid)) for k in range(3)], 1)
    L = np.linalg.norm(N, axis=1)
    N = np.where(L[:, None] > 1e-12, N / np.maximum(L, 1e-12)[:, None], un[fid])
    q = np.round(N * 127).astype(np.int64)
    key = (vid << 24) | ((q[:, 0] + 128) << 16) | ((q[:, 1] + 128) << 8) | (q[:, 2] + 128)
    _, first, inv = np.unique(key, return_index=True, return_inverse=True)
    return V[vid[first]].astype(np.float32), q[first].astype(np.int8), inv.reshape(-1, 3).astype(np.uint32)


def reduce(V: np.ndarray, F: np.ndarray, budget: int):
    """Weld the tessellated faces of the part, then reduce to about `budget` triangles."""
    import trimesh

    m = trimesh.Trimesh(V, F, process=False)
    m.merge_vertices(digits_vertex=2)
    V, F = np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.int32)
    if len(F) > budget:
        try:
            import fast_simplification

            v2, f2 = fast_simplification.simplify(V, F, target_reduction=1.0 - budget / len(F))
            if len(f2) >= 4:
                V, F = np.asarray(v2, np.float32), np.asarray(f2, np.int32)
        except Exception:                          # fast-simplification missing: keep the part as it is
            pass
    return V, F


def _budget(diag: float, group: str, name: str) -> int:
    if group == "Schrauben":
        return 0 if diag < 17.0 else 40
    if group in ("Klemmen", "Verbinder"):
        return int(np.clip(diag * 2.0, 40, 220))
    if group == "Kopf":
        return int(np.clip(diag * 45.0, 200, 7000))
    if name.startswith("Dock_T"):
        return int(np.clip(diag * 14.0, 80, 1400))
    if group in V15_SHELL_GROUPS:
        return int(np.clip(diag * 1.0, 60, 900))
    if group == "Filamentbox":
        return int(np.clip(diag * 4.0, 50, 700))
    return int(np.clip(diag * 9.0, 80, 2500))


V15_SHELL_GROUPS = {"Waende", "Innenwand", "Daemmung", "Tueren", "Dichtung"}


class _Collect:
    def __init__(self):
        self.d: dict = {}

    def add(self, key, V, F):
        if len(F):
            self.d.setdefault(key, []).append((V, F))

    def bodies(self):
        for key, items in sorted(self.d.items()):
            offs = np.cumsum([0] + [len(v) for v, _ in items[:-1]])
            V = np.vstack([v for v, _ in items])
            F = np.vstack([f + o for (_, f), o in zip(items, offs)])
            yield key, V, F


def _tool_parts(solids: list, tip) -> list:
    """The solids of the tool on the head, relative to the nozzle tip: (material, V, F, budget). The largest one is
    the tool body and takes the filament colour, the lowest one is the hot end with the brass tip."""
    rel = [(v - np.asarray(tip, np.float32), f) for v, f in solids]
    big = int(np.argmax([np.ptp(v, axis=0).prod() for v, _ in rel]))
    out = []
    for k, (v, f) in enumerate(rel):
        lo = v.min(0)
        if lo[2] < 1.0:
            low = v[f][:, :, 2].mean(1) < 8.0
            out.append(("brass", v, f[low], 500))
            out.append(("steel", v, f[~low], 400))
        elif k == big:
            out.append(("filament", v, f, 2600))
        else:
            out.append(("brass" if np.ptp(v[:, 0]) < 8 and lo[2] < 45 else "dark", v, f, 300))
    return out


def _tube(kin_state, j: int, radius: float, zone: float = 47.0, sections: int = 20):
    """The CFK tube of arm j in the reference pose as a plain cylinder (the tessellated one has 16000 triangles)."""
    import trimesh

    a, b = kin_state.head.Bw[j], kin_state.head.top[j]
    u = (b - a) / np.linalg.norm(b - a)
    m = trimesh.creation.cylinder(radius=radius, segment=np.array([a + zone * u, b - zone * u]), sections=sections)
    return np.asarray(m.vertices, np.float32), np.asarray(m.faces)


def build(cache: str | Path, kin, log=None, cad: str = "v15") -> bytes:
    cache = Path(cache)
    parts = json.loads((cache / "parts.json").read_text(encoding="utf-8"))
    ref = reference_state(kin)
    tip = np.asarray(ref.head.tcp, np.float64)
    col = _Collect()                        # key = (layer, material, arm index)
    by_body: dict = {}
    for p in parts:
        by_body.setdefault(p["body"], []).append(p)
    tool_solids: list = []
    solo = 0
    for body, items in by_body.items():
        if body.startswith("arm_"):
            continue
        fn = cache / "bodies" / f"{body}.npz"
        z = np.load(fn)
        V, F = z["full_v"], z["full_f"]
        counts = [p["triangles"] for p in items]
        if sum(counts) != len(F):
            raise ValueError(f"{body}: parts list and mesh do not match (convert-cad running?)")
        at = 0
        for p in items:
            f = F[at:at + p["triangles"]]
            at += p["triangles"]
            name, group = p["name"], p["group"]
            used = np.unique(f)
            remap = np.full(int(used[-1]) + 1, -1, np.int64)
            remap[used] = np.arange(len(used))
            v, f = V[used], remap[f]
            if name == "Werkzeug_am_Kopf":
                tool_solids.append((v, f))
                continue
            if SKIP.match(name):
                continue
            diag = float(np.linalg.norm(v.max(0) - v.min(0)))
            budget = _budget(diag, group, name)
            if budget == 0:
                continue
            mat = next((m for pat, m in NAMES if re.search(pat, name)), None)
            if body == "head":
                layer, idx = "head", -1
                mat = mat or ("dark" if name == "INDX_Smart_Head" else "alu")
                if name == "INDX_Smart_Head" and diag > 95:
                    mat = "orange" if (v.max(0) - v.min(0))[0] < 25 else "dark"
            elif body.startswith("carriage_"):
                layer, idx = "carriage", kin.m.arm_names.index(body[9:])
                mat = mat or "dark"
            elif body == "bed" or group == "Bett":
                layer, idx = "bed", -1
                mat = mat or "alu"
            else:
                layer, mat0 = GROUPS.get(group, ("equipment", "plastic"))
                idx = -1
                if layer == "frame" and diag > SOLO_DIAG:      # long struts and towers stay single bodies: the page
                    solo += 1                                  # hides the one that covers the head (view "Kopf")
                    idx = SOLO_BASE + solo
                if body == "shell":
                    layer, mat = "shell", "glass"
                elif ON_SHELL.match(name):                     # hidden with the walls, else it hangs in the air
                    layer = "shell"
                mat = mat or mat0
            v2, f2 = reduce(v, f, budget)
            col.add((layer, mat, idx), v2, f2)
        if log:
            log(f"view mesh: {body}")
    for mat, v, f, budget in (_tool_parts(tool_solids, tip) if tool_solids else []):
        if len(f):
            used = np.unique(f)
            remap = np.full(int(used[-1]) + 1, -1, np.int64)
            remap[used] = np.arange(len(used))
            col.add(("tool", mat, -1), *reduce(v[used], remap[f], budget))
    od = float(kin.m.raw["hexapod"].get("arm_tube_diameter", 10.0))
    for j, n in enumerate(kin.m.arm_names):
        col.add(("arm", "carbon", j), *_tube(ref, j, od / 2))
        fn = cache / "bodies" / f"arm_end_{n}.npz"
        if fn.exists():
            z = np.load(fn)
            # Decimation collapses thin socket walls into spikes. The six
            # CAD end meshes are small enough to keep their original faces.
            col.add(("arm", "alu", j), z["full_v"], z["full_f"])
    return pack(col, kin, cad, bool(tool_solids))


def build_stick(kin) -> bytes:
    """Without converted CAD: simple stand-in bodies, so that the page still shows the motion."""
    import trimesh

    from .preview import _stick_bodies

    col = _Collect()
    ref = reference_state(kin)
    for name, (v, f) in _stick_bodies(kin).items():
        if name.startswith("carriage_"):
            col.add(("carriage", "alu", kin.m.arm_names.index(name[9:])), v, f)
        elif name.startswith("arm_"):
            col.add(("arm", "carbon", kin.m.arm_names.index(name[4:])), v, f)
        elif name in ("head", "bed"):
            col.add((name, "dark" if name == "head" else "pei", -1), v, f)
    cone = trimesh.creation.cone(7, 30, sections=20)
    cone.apply_transform(trimesh.transformations.rotation_matrix(math.pi, (1, 0, 0)))
    cone.apply_translation((0, 0, 30))
    col.add(("tool", "filament", -1), np.asarray(cone.vertices, np.float32), np.asarray(cone.faces))
    for t in kin.m.raw["tools"]:
        d = t.get("dock")
        if not d:
            continue
        box = trimesh.creation.box((30, 8, 50))
        box.apply_translation((d["x"], d["y"] - 28, d["z_tip"] + 45))
        col.add(("docks", "dark", -1), np.asarray(box.vertices, np.float32), np.asarray(box.faces))
    pens = kin.m.raw["docks"].get("pens")
    for x in (pens or {}).get("x", []):
        box = trimesh.creation.box((30, 8, 50))
        box.apply_translation((x, pens["y_row"] - 28, pens["z_tip"] + 45))
        col.add(("docks", "dark", -1), np.asarray(box.vertices, np.float32), np.asarray(box.faces))
    del ref
    return pack(col, kin, "stick", True)


def geometry_info(kin) -> dict:
    """What the page needs to move the machine itself (inverse kinematics of the linear delta)."""
    ref = reference_state(kin)
    m = kin.m
    p = m.raw["docks"].get("pens")
    pens = [[x, p["y_row"], p["z_tip"]] for x in p["x"]] if p else []
    return {"P": m.P[:, :2].tolist(), "B": m.B[:, :2].tolist(), "h": m.h, "L": m.L, "arms": list(m.arm_names),
            "refTcp": ref.head.tcp.tolist(), "refZc": ref.head.zc.tolist(), "refBw": ref.head.Bw.tolist(),
            "refArm": ref.head.arm.tolist(), "printR": m.bed_print_r,
            "docks": [[t["dock"]["x"], t["dock"]["y"], t["dock"]["z_tip"]] if "dock" in t else None for t in m.raw["tools"]] + [pens[-1] if pens else None],
            "pens": pens,
            "active": [bool(t.get("active", True)) for t in m.raw["tools"]] + [False],
            "kind": [t.get("kind", "nozzle") for t in m.raw["tools"]] + ["pen"],     # last: the pen, in its place of the pen row or on the head
            "station": (m.raw.get("cleaning_station") or {}).get("path", [])}


def moving_names(kin) -> list:
    return sorted(["head"] + [f"arm_{n}" for n in kin.m.arm_names] +
                  sorted({f"carriage_{n[0]}1" for n in kin.m.arm_names} if kin.m.shared_carriage else {f"carriage_{n}" for n in kin.m.arm_names}))


def pack(col: _Collect, kin, cad: str, tool: bool) -> bytes:
    heads, bufs, at, tris = [], [], 0, 0
    for (layer, mat, idx), V, F in col.bodies():
        v, n, f = smooth(V, F)
        n4 = np.zeros((len(n), 4), np.int8)
        n4[:, :3] = n
        blob = v.astype("<f4").tobytes() + n4.tobytes() + f.astype("<u4").tobytes()
        heads.append({"layer": layer, "mat": mat, "arm": idx, "nv": len(v), "nf": len(f), "at": at})
        bufs.append(blob)
        at += len(blob)
        tris += len(f)
    h = json.dumps({"version": VERSION, "cad": cad, "tool": tool, "triangles": tris, "materials": MATERIALS,
                    "kin": geometry_info(kin), "bodies": heads}, separators=(",", ":")).encode("utf-8")
    h += b" " * (-(len(h) + 4) % 4)
    return b"".join([struct.pack("<I", len(h)), h, *bufs])


LIGHT_VERSION = 2
LIGHT_NEAR = 0.25         # share of the triangles the light model keeps of the head, the tool, the arms and the carriages
LIGHT_FAR = 0.08          # ... and of everything that stands still (frame, docks, equipment, walls)
LIGHT_NEAR_LAYERS = ("head", "tool", "arm", "carriage")


def _cluster(V: np.ndarray, F: np.ndarray, budget: int):
    """Vertex clustering: the vertices of a grid cell become one, triangles that collapse are dropped. Coarser than
    reduce(), but it gets every body down, also one made of many small separate parts (screws, clamps)."""
    lo = V.min(axis=0)
    size = float((V.max(axis=0) - lo).max()) or 1.0
    best = (V, F)
    for cells in (192, 128, 96, 64, 48, 32, 24, 16, 12, 8, 6, 4):
        q = np.floor((V - lo) / (size / cells)).astype(np.int64)
        key = (q[:, 0] * 1024 + q[:, 1]) * 1024 + q[:, 2]
        uniq, inv = np.unique(key, return_inverse=True)
        inv = inv.reshape(-1)
        count = np.bincount(inv, minlength=len(uniq)).astype(np.float64)
        P = np.stack([np.bincount(inv, V[:, k].astype(np.float64), len(uniq)) / count for k in range(3)], axis=1).astype(np.float32)
        f = inv[F]
        f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
        _, first = np.unique(np.sort(f, axis=1), axis=0, return_index=True)       # the same triangle only once
        f = f[np.sort(first)].astype(np.int32)
        if len(f) >= 4:
            best = (P, f)
        if len(f) <= budget:
            break
    return best


def light(data: bytes) -> bytes:
    """The packed display model with about a tenth of its triangles, same layout and same bodies.

    For computers that draw the page without a graphics card (software rendering): there the time of a picture
    grows with the number of triangles (measured 2026-12-20 on 4 cores: 384 000 triangles 3 pictures a second),
    and the page asks for this model instead. Every body is welded and reduced on its own, so layers, materials,
    arm numbers and the single frame bodies of the view "Kopf" stay as they are.

    What the eye follows (head, tool, arms, carriages) is only reduced by edge collapse and keeps its shape. What
    stands still is reduced much further, by vertex clustering where the edge collapse stops early. The tool comes
    twice: layer "tool" for the one on the head, layer "toolfar" (coarse) for the seven in their docks.
    """
    head = header(data)
    base = 4 + struct.unpack_from("<I", data)[0]
    heads, bufs, at, tris = [], [], 0, 0

    def add(b, V, F, layer=None):
        nonlocal at, tris
        v, n, f = smooth(V, F)
        n4 = np.zeros((len(n), 4), np.int8)
        n4[:, :3] = n
        blob = v.astype("<f4").tobytes() + n4.tobytes() + f.astype("<u4").tobytes()
        heads.append({**b, "layer": layer or b["layer"], "nv": len(v), "nf": len(f), "at": at})
        bufs.append(blob)
        at += len(blob)
        tris += len(f)

    def far(V, F, share):
        budget = max(24, int(len(F) * share))
        V, F = reduce(V, F, budget)
        return _cluster(V, F, budget) if len(F) > budget * 1.3 else (V, F)      # many separate parts: the edge collapse stops early

    for b in head["bodies"]:
        o = base + b["at"]
        V = np.frombuffer(data, "<f4", 3 * b["nv"], o).reshape(-1, 3)
        F = np.frombuffer(data, "<u4", 3 * b["nf"], o + 16 * b["nv"]).reshape(-1, 3).astype(np.int32)
        if b["layer"] in LIGHT_NEAR_LAYERS:
            add(b, *reduce(V, F, max(24, int(len(F) * LIGHT_NEAR))))
            if b["layer"] == "tool":
                add(b, *far(V, F, 0.12), layer="toolfar")
        else:
            add(b, *far(V, F, LIGHT_FAR))
    h = json.dumps({**head, "triangles": tris, "light": True, "full_triangles": head.get("triangles"), "bodies": heads},
                   separators=(",", ":")).encode("utf-8")
    h += b" " * (-(len(h) + 4) % 4)
    return b"".join([struct.pack("<I", len(h)), h, *bufs])


def load_light(kin, cache: str | Path | None = None, rebuild: bool = False) -> bytes:
    """light(load()), kept in a file of its own beside the full model."""
    full = load(kin, cache, rebuild)
    head = header(full)
    if head.get("cad") == "stick":
        return full
    fn = (Path(cache) if cache else default_cache_dir()) / f"view_{head['cad']}_{VERSION}_light{LIGHT_VERSION}.bin"
    src = fn.with_name(f"view_{head['cad']}_{VERSION}.bin")
    if not rebuild and fn.exists() and src.exists() and fn.stat().st_mtime >= src.stat().st_mtime:
        return fn.read_bytes()
    data = light(full)
    try:
        fn.write_bytes(data)
    except OSError:
        pass
    return data


def load(kin, cache: str | Path | None = None, rebuild: bool = False) -> bytes:
    """The packed display model, from the cache file if it still fits the converted CAD."""
    cache = Path(cache) if cache else default_cache_dir()
    report = cache / "report.json"
    if not (cache / "bodies").exists() or not report.exists() or not (cache / "parts.json").exists():
        return build_stick(kin)
    cad = json.loads(report.read_text(encoding="utf-8")).get("cad")
    if cad not in ("v15", "v18", "v20", "v21", "v23", "v24", "v25"):
        return build_stick(kin)
    fn = cache / f"view_{cad}_{VERSION}.bin"
    machine_file = Path(__file__).parent / "data" / "d5x_machine.json"       # docks etc. are in the header
    fresh = report.stat().st_mtime if not machine_file.is_file() else max(report.stat().st_mtime, machine_file.stat().st_mtime)
    if not rebuild and fn.exists() and fn.stat().st_mtime >= fresh:
        return fn.read_bytes()
    try:
        data = build(cache, kin, cad=cad)
    except (OSError, ValueError, KeyError):
        return fn.read_bytes() if fn.exists() else build_stick(kin)
    try:
        fn.write_bytes(data)
    except OSError:
        pass
    return data


def header(data: bytes) -> dict:
    n = struct.unpack_from("<I", data)[0]
    return json.loads(data[4:4 + n].decode("utf-8"))
