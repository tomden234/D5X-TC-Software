"""Kleiner Slicer nur für Twin-Bilder: Majora-Maske (Toms Testdatei, object_10) mit den bemalten Farben.
Je Lage: 2 Wände je Farbe (Farbe aus der bemalten Dreiecksfläche), 10 % Linien-Infill in Grundfarbe. Kein echter Slicer-Ersatz."""
import re, sys, math, numpy as np, trimesh, shapely
from shapely.geometry import Polygon, MultiPolygon, LineString
from shapely.ops import unary_union
SRC = "/home/user/dl/majora/x/3D/Objects/object_10.model"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/user/optik/maske.gcode"
LH = 0.25; ZMAX = float(sys.argv[2]) if len(sys.argv) > 2 else 1e9; SCALE = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
txt = open(SRC).read()
V = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', txt), float)
tri = re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"([^/]*)/>', txt)
F = np.array([t[:3] for t in tri], int)
def state(attr):
    m = re.search(r'paint_color="([0-9A-F]+)"', attr)
    if not m: return 0
    s = m.group(1); n = int(s[-1], 16)
    if n & 3: return 0                      # geteiltes Dreieck: Grundfarbe (vereinfacht)
    st = n >> 2
    return st if st < 3 else 3 + int(s[-2], 16)
C = np.array([state(t[3]) for t in tri]); del txt
C[C == 0] = 1
mesh = trimesh.Trimesh(V * SCALE, F, process=False)
mesh.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2, [1, 0, 0]))   # Maske liegt (Gesicht nach oben)
mesh.apply_translation([-mesh.bounds[:, 0].mean(), -mesh.bounds[:, 1].mean(), -mesh.bounds[0, 2]])
print("Dreiecke", len(F), "Größe", mesh.extents.round(1), "Farben", np.bincount(C), flush=True)
TOOL = {1: 1, 2: 2, 3: 3, 4: 6, 5: 7, 6: 8, 7: 0, 8: 9}
cols = ['#3A3A3A', '#FFFF00', '#FFFFFF', '#6A00D5', '#FF0000', '#00FF06', '#FF8000', '#0000FF']
tcol = ["#888888"] * 10
for k, t in TOOL.items(): tcol[t] = cols[k - 1]
zs = np.arange(LH, min(mesh.bounds[1, 2], ZMAX), LH)
o = open(OUT, "w"); w = o.write
w("; Twin-Testbild Maske\n; filament_colour = " + ";".join(tcol) + "\nG90\nM83\n")
b = mesh.bounds
w(f"EXCLUDE_OBJECT_DEFINE NAME=maske CENTER=0,0 POLYGON=[[{b[0,0]:.0f},{b[0,1]:.0f}],[{b[1,0]:.0f},{b[0,1]:.0f}],[{b[1,0]:.0f},{b[1,1]:.0f}],[{b[0,0]:.0f},{b[1,1]:.0f}]]\n")
w("PRINT_START TOOL=1 BED=60 HOTEND=220\n")
cur = 1; tcs = 0; rows = 0
E = 0.5 * LH / (1.75 ** 2 * math.pi / 4)        # mm Filament je mm Weg
secs = mesh.section_multiplane([0, 0, 0], [0, 0, 1], list(zs))
REG = []
for sec in secs:
    ps = [p for p in sec.polygons_full if p.area > 0.5] if sec is not None else []
    REG.append(unary_union(ps).buffer(0) if ps else Polygon())
print("Bereiche fertig", flush=True)
def solid_at(L):        # Flächen, über oder unter denen innerhalb von 3 Lagen nichts liegt: voll füllen (Ober-/Unterseite)
    r = REG[L]; a = r; b = r
    for k in range(1, 4):
        a = a.intersection(REG[L + k]) if L + k < len(REG) else Polygon()
        b = b.intersection(REG[L - k]) if L - k >= 0 else Polygon()
    return r.difference(a.intersection(b)).buffer(-1.0).buffer(0)
for L, (z, sec) in enumerate(zip(zs, secs)):
    if sec is None: continue
    w(f";LAYER_CHANGE\n;Z:{z:.2f}\nG1 Z{z:.2f} F600\nEXCLUDE_OBJECT_START NAME=maske\n")
    polys = [p for p in sec.polygons_full if p.area > 0.5]
    if not polys: w("EXCLUDE_OBJECT_END NAME=maske\n"); continue
    # Farbe je Randpunkt: nächste geschnittene Fläche
    _, _, fid = trimesh.proximity.closest_point(mesh, np.c_[np.vstack([np.array(p.exterior.coords) for p in polys]), np.full(sum(len(p.exterior.coords) for p in polys), z)]) if False else (None, None, None)
    paths = {}   # tool -> list of coordinate lists
    region = unary_union(polys)
    for k in range(2):
        ring = region.buffer(-0.25 - 0.5 * k, join_style=2)
        geoms = ring.geoms if hasattr(ring, "geoms") else [ring]
        for g in geoms:
            if g.is_empty: continue
            for r in [g.exterior] + list(g.interiors):
                pts = np.array(r.coords)
                if len(pts) < 3: continue
                pts3 = np.c_[pts, np.full(len(pts), z)]
                _, _, tri_id = trimesh.proximity.closest_point(mesh, pts3[::max(1, len(pts3)//400)]) if False else (0, 0, 0)
                paths.setdefault(None, []).append(pts)
    # Farbe der Wände je Punkt aus nächstem Dreieck (schnell über Abfrage der Dreiecks-Schwerpunkte dieser Höhe)
    band = np.abs(mesh.triangles_center[:, 2] - z) < 1.0
    cid = np.flatnonzero(band)
    from scipy.spatial import cKDTree
    kd = cKDTree(mesh.triangles_center[cid, :2]) if len(cid) else None
    bytool = {}
    for pts in paths.get(None, []):
        t = np.array([TOOL[C[cid[i]]] for i in kd.query(pts)[1]]) if kd is not None else np.full(len(pts), 1)
        s = 0
        for i in range(1, len(pts) + 1):
            if i == len(pts) or t[i] != t[s]:
                if i - s >= 2: bytool.setdefault(int(t[s]), []).append(pts[s:i + (1 if i < len(pts) else 0)])
                s = i
    # Infill 10 % Linien, wechselnde Richtung, Grundfarbe
    inner = region.buffer(-1.0)
    solid = solid_at(L)
    if not solid.is_empty:
        inner = inner.difference(solid)
        ang = -45 if L % 2 else 45; ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang)); R = 200; k = 0
        for d in np.arange(-R, R, 0.5):
            ln = LineString([(d * ca - R * sa, d * sa + R * ca), (d * ca + R * sa, d * sa - R * ca)]).intersection(solid)
            for g in (ln.geoms if hasattr(ln, "geoms") else [ln]):
                if g.length > 0.3:
                    c = np.array(g.coords); k += 1
                    if k % 2: c = c[::-1]
                    m = max(2, int(math.hypot(*(c[-1] - c[0])) / 0.5) + 1)
                    pts = c[0] + (c[-1] - c[0]) * np.linspace(0, 1, m)[:, None]
                    t = np.array([TOOL[C[cid[i]]] for i in kd.query(pts)[1]]) if kd is not None else np.full(m, 1)
                    st = 0
                    for i in range(1, m + 1):
                        if i == m or t[i] != t[st]:
                            seg = pts[st:min(m, i + 1)]
                            if len(seg) >= 2: bytool.setdefault(int(t[st]), []).append(np.array([seg[0], seg[-1]]))
                            st = i
    if not inner.is_empty:
        ang = 45 if L % 2 else -45; ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        R = 200
        for d in np.arange(-R, R, 5.0):
            ln = LineString([(d * ca - R * sa, d * sa + R * ca), (d * ca + R * sa, d * sa - R * ca)]).intersection(inner)
            for g in (ln.geoms if hasattr(ln, "geoms") else [ln]):
                if g.length > 1: bytool.setdefault(1, []).append(np.array(g.coords))
    order = sorted(bytool, key=lambda t: (t != cur, t))
    for t in order:
        if t != cur: w(f"T{t}\nD5X_PRIME_STATION TOOL={t} MM3=20\n"); cur = t; tcs += 1
        for pts in bytool[t]:
            w(f"G1 X{pts[0,0]:.3f} Y{pts[0,1]:.3f} F18000\n")
            for p0, p1 in zip(pts[:-1], pts[1:]):
                w(f"G1 X{p1[0]:.3f} Y{p1[1]:.3f} E{E*math.hypot(*(p1-p0)):.4f} F6000\n"); rows += 1
    w("EXCLUDE_OBJECT_END NAME=maske\n")
    if L % 40 == 0: print("Lage", L, "z", round(z, 2), "Linien", rows, "Wechsel", tcs, flush=True)
w("PRINT_END\n"); o.close()
print(OUT, "Lagen", len(zs), "Linien", rows, "Wechsel", tcs)
