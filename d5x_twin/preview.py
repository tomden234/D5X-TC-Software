# SPDX-License-Identifier: AGPL-3.0-or-later
# DTC digital twin - interactive 3D print preview as one self-contained HTML file (DT2).
"""Print preview.

One HTML file that opens in any current browser without installation or internet: plotly.js (MIT) is
embedded, the CAD bodies are embedded once (decimated meshes, reference pose) and every animation frame
only carries the rigid transforms of the moving bodies (computed with the same function as the collision
check, geometry.body_transforms). The browser applies the transforms, so the file stays small.

Shown: CAD bodies (head, arms, carriages, bed, struts, sliders, frame/chamber transparent), the toolpath
fixed to the bed (green ok, orange limit, red unreachable/collision), markers at limit violations, the
current nozzle position, a time slider with play/pause, an info panel and - if the dynamics was computed -
the motor utilisation over time. Without converted CAD the machine is drawn as a stick model.

Live mode (service): with `live_url` the page polls GET /live/state?transforms=1 and shows the twin in the
pose reported by the printer.
"""
from __future__ import annotations

import base64
import json
import math
from pathlib import Path

import numpy as np

from .geometry import body_transforms, reference_state

PREVIEW_CACHE = "preview_meshes_v1.npz"
# face budget per preview body (decimated from the full CAD meshes)
BUDGET = {"head": 6000, "arm": 400, "carriage": 700, "bed": 4000, "slider": 900, "strut": 400, "static": 30000, "shell": 3000}
COLORS = {"head": "#B07A3B", "arm": "#3A3A3A", "carriage": "#7D8A99", "bed": "#5B6670", "slider": "#9AA3AD",
          "strut": "#8C6239", "static": "#C9C2B8", "shell": "#C9C2B8"}
# the machine that does not move: frame/chamber contents and, from V15 on, walls and door; drawn see-through
FIXED = ("static", "shell")


def _group(name: str) -> str:
    return name.split("_")[0]


def _b64(a: np.ndarray, dtype) -> str:
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode("ascii")


def preview_meshes(cache: str | Path, budget: dict | None = None, rebuild: bool = False) -> dict:
    """Decimated meshes per preview body (reference pose): {name: (V float32, F int32)}; cached in the geometry folder."""
    cache = Path(cache)
    budget = dict(BUDGET, **(budget or {}))
    key = json.dumps([budget, 3], sort_keys=True)
    fn = cache / PREVIEW_CACHE
    if fn.exists() and not rebuild:
        z = np.load(fn, allow_pickle=False)
        if str(z["key"]) == key:
            names = [str(x) for x in z["names"]]
            return {n: (z[f"v_{n}"], z[f"f_{n}"]) for n in names}
    import trimesh

    raw: dict[str, list] = {}
    for p in sorted((cache / "bodies").glob("*.npz")):
        name = p.stem
        if name == "excluded":
            continue
        z = np.load(p)
        tgt = name.replace("arm_tube_", "arm_").replace("arm_end_", "arm_")
        # the tessellated B-rep faces of the full meshes keep their boundaries during decimation; the static
        # context (2000+ parts) therefore uses the convex hulls per part (closed meshes) without small parts
        kind = "hull" if name in FIXED else "full"
        v, f = z[f"{kind}_v"].astype(np.float64), z[f"{kind}_f"].astype(np.int64)
        if name.startswith("arm_"):             # rod and ball joints are convex; their B-rep faces would not decimate
            hull = trimesh.convex.convex_hull(v)
            v, f = np.asarray(hull.vertices), np.asarray(hull.faces)
        raw.setdefault(tgt, []).append((v, f))
    out = {}
    for name, items in raw.items():
        V = np.vstack([v for v, _ in items])
        offs = np.cumsum([0] + [len(v) for v, _ in items[:-1]])
        F = np.vstack([f + o for (_, f), o in zip(items, offs)])
        mesh = trimesh.Trimesh(V, F, process=True)
        if name in FIXED:
            try:
                comps = mesh.split(only_watertight=False)
            except Exception:                                  # networkx missing: keep the context in one piece
                comps = [mesh]
            keep = [c for c in comps if float(np.linalg.norm(c.extents)) > 40.0]
            if keep:
                mesh = trimesh.util.concatenate(keep)
        n = int(budget.get(_group(name), 2000))
        if len(mesh.faces) > n:
            try:
                mesh = mesh.simplify_quadric_decimation(face_count=n)
            except Exception:                                  # fast-simplification missing: keep a face subset
                idx = np.linspace(0, len(mesh.faces) - 1, n).astype(int)
                mesh = trimesh.Trimesh(mesh.vertices, mesh.faces[idx], process=True)
        out[name] = (np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.int32))
    try:
        np.savez_compressed(fn, key=np.array(key), names=np.array(sorted(out)),
                            **{f"v_{k}": v for k, (v, f) in out.items()}, **{f"f_{k}": f for k, (v, f) in out.items()})
    except OSError:
        pass
    return out


def _head_has_indx(cache: Path) -> bool:
    """From V15 on the converted head already is the INDX toolhead: nothing has to be swapped in."""
    try:
        return json.loads((cache / "report.json").read_text(encoding="utf-8")).get("cad") in ("v15", "v18", "v20", "v21", "v23", "v24", "v25")
    except (OSError, ValueError):
        return False


def _stick_bodies(kin) -> dict:
    """Simple stand-in meshes when no CAD is converted: discs for head and bed, boxes for carriages/sliders."""
    import trimesh

    ref = reference_state(kin)
    out = {}
    head = trimesh.creation.cylinder(radius=70, height=40, sections=24)
    head.apply_translation(ref.head.tcp + [0, 40, 200])
    noz = trimesh.creation.cone(8, 30, sections=16)
    noz.apply_transform(trimesh.transformations.rotation_matrix(math.pi, (1, 0, 0)))
    noz.apply_translation(ref.head.tcp + [0, 0, 30])
    out["head"] = trimesh.util.concatenate([head, noz])
    bed = trimesh.creation.cylinder(radius=kin.m.bed_print_r + 10, height=8, sections=48)
    bed.apply_translation((0, 0, -4))
    out["bed"] = bed
    for j, n in enumerate(kin.m.arm_names):
        b = trimesh.creation.box((40, 40, 60))
        b.apply_translation(ref.head.top[j])
        out[f"carriage_{n}"] = b
        a, c = ref.head.Bw[j], ref.head.top[j]
        cyl = trimesh.creation.cylinder(radius=5, segment=np.array([a, c]), sections=8)
        out[f"arm_{n}"] = cyl
    for i, X in enumerate("ABC"):
        b = trimesh.creation.box((50, 50, 80))
        b.apply_translation(ref.bed.pivot[i])
        out[f"slider_{X}"] = b
        s = trimesh.creation.cylinder(radius=8, segment=np.array([ref.bed.pivot[i], ref.bed.star[i]]), sections=8)
        out[f"strut_{X}"] = s
    return {k: (np.asarray(v.vertices, np.float32), np.asarray(v.faces, np.int32)) for k, v in out.items()}


def _frame_transforms(kin, ref, names, sample) -> np.ndarray:
    st = kin.state(sample["point_bed"], sample.get("normal_bed", (0, 0, 1)), tuple(sample["bed"]), int(sample.get("tool", 3)))
    T = body_transforms(ref, st, kin.m.arm_names)
    out = np.zeros((len(names), 12), np.float32)
    for k, n in enumerate(names):
        key = n.replace("arm_", "arm_tube_") if n.startswith("arm_") else ("head" if n.startswith("head_") else n)
        R, t = T.get(key, (np.eye(3), np.zeros(3)))
        out[k, :9] = R.reshape(-1)
        out[k, 9:] = t
    return out, st


def live_transforms(kin, ref, names, st) -> list:
    T = body_transforms(ref, st, kin.m.arm_names)
    out = []
    for n in names:
        key = n.replace("arm_", "arm_tube_") if n.startswith("arm_") else ("head" if n.startswith("head_") else n)
        R, t = T.get(key, (np.eye(3), np.zeros(3)))
        out.append(np.r_[R.reshape(-1), t].round(5).tolist())
    return out


def _status(reasons) -> int:
    """0 ok, 1 limit (speed/motor/forces), 2 unreachable or collision."""
    if not reasons:
        return 0
    soft = {"carriage_speed", "slider_speed", "motor_delta", "motor_bed", "belt_force", "arm_buckling"}
    return 1 if all(r in soft for r in reasons) else 2


def build_data(kin, sim: dict, dyn: dict | None = None, cache: str | Path | None = None, max_frames: int = 300,
               title: str = "DTC (5X) Vorschau", live_url: str | None = None, budget: dict | None = None,
               indx: bool = True) -> dict:
    from .cad_import import default_cache_dir

    cache = Path(cache) if cache else default_cache_dir()
    if (cache / "bodies").exists():
        meshes = preview_meshes(cache, budget)
        cad = True
    else:
        meshes = _stick_bodies(kin)
        cad = False
    ref = reference_state(kin)
    colors: dict = {}
    if cad and indx and "head" in meshes and not _head_has_indx(cache):
        # Bondtech INDX instead of the V12 head (only the effector of the V12 head stays), see d5x_twin/indx.py
        from .indx import assembly

        meshes = dict(meshes)
        for n, v, f, c in assembly(*meshes.pop("head"), ref.head.tcp):
            meshes[n] = (v, f)
            if c:
                colors[n] = c
    names = sorted(n for n in meshes if n not in FIXED)
    order = [n for n in FIXED if n in meshes] + names
    S = sim["samples"]
    if not S:
        raise ValueError("simulation has no samples")
    idx = np.unique(np.linspace(0, len(S) - 1, min(max_frames, len(S))).round().astype(int))
    frames_T, info = [], []
    for i in idx:
        s = S[i]
        T, st = _frame_transforms(kin, ref, names, s)
        frames_T.append(T)
        info.append({"t": s["t"], "line": s.get("line"), "bed": s["bed"], "tilt": s.get("head_tilt"), "v": s.get("speed"),
                     "ok": s["ok"], "r": s["reasons"], "tcp": np.round(st.tcp_world, 2).tolist(), "p": np.round(s["point_bed"], 2).tolist()})
    path_pts = np.array([s["point_bed"] for s in S], float)
    path_status = [_status(s["reasons"]) for s in S]
    markers = []
    for s in S:
        if s["reasons"]:
            markers.append({"p": np.round(s["point_bed"], 2).tolist(), "t": s["t"], "r": sorted(set(s["reasons"])), "k": _status(s["reasons"])})
    chart = None
    if dyn and isinstance(dyn.get("samples"), list):
        rows = [r for r in dyn["samples"] if "head" in r]
        chart = {"t": [r["t"] for r in rows],
                 "delta": [round(max(r["head"]["utilisation"]), 4) for r in rows],
                 "bed": [round(max(r["bed"]["utilisation"]), 4) if "bed" in r else 0.0 for r in rows],
                 "arm_min": [round(min(r["head"]["arm_tension_carriage"] + r["head"]["arm_tension_effector"]), 3) for r in rows],
                 "arm_max": [round(max(r["head"]["arm_tension_carriage"] + r["head"]["arm_tension_effector"]), 3) for r in rows]}
        for r in dyn["samples"]:
            codes = [c for c in r.get("reasons", []) if c in ("motor_delta", "motor_bed", "belt_force", "arm_buckling")]
            if codes and r.get("point_bed"):
                markers.append({"p": r["point_bed"], "t": r["t"], "r": codes, "k": 1})
    bodies = []
    for n in order:
        V, F = meshes[n]
        g = _group(n)
        bodies.append({"name": n, "group": g, "color": colors.get(n) or COLORS.get(g, "#888888"), "opacity": {"static": 0.13, "shell": 0.05}.get(g, 1.0),
                       "moving": n not in FIXED, "v": _b64(V, np.float32), "f": _b64(F, np.int32)})
    return {"title": title, "cad": cad, "bodies": bodies, "moving": names, "frames": _b64(np.array(frames_T), np.float32),
            "nframes": len(idx), "info": info, "path": _b64(path_pts, np.float32), "path_status": path_status,
            "markers": markers[:2000], "chart": chart, "duration": sim.get("duration_s"), "violations": sim.get("violations"),
            "dyn_violations": (dyn or {}).get("violations"), "live_url": live_url,
            "print_r": kin.m.bed_print_r, "view_box": _view_box(kin)}


def _view_box(kin) -> list:
    """Axis ranges around towers, carriage stroke and bed drive (mm); parts outside are clipped."""
    r = max(float(t.get("axis_radius", 400.0)) for t in kin.m.raw["towers"]) + 120.0
    return [-r, r, -r, r, min(-300.0, kin.m.bed_stroke[0] - 300.0), kin.m.zc_max + 150.0]


def build_html(kin, sim: dict, out_path: str | Path, dyn: dict | None = None, cache=None, max_frames: int = 300,
               title: str = "DTC (5X) Vorschau", live_url: str | None = None, budget: dict | None = None) -> Path:
    data = build_data(kin, sim, dyn, cache, max_frames, title, live_url, budget)
    html = render(data)
    out = Path(out_path)
    out.write_bytes(html.encode("utf-8"))
    return out


def plotly_js() -> tuple[str, bool]:
    try:
        from plotly.offline import get_plotlyjs

        return get_plotlyjs(), True
    except Exception:              # plotly not installed: fall back to the CDN (needs internet)
        return "", False


def render(data: dict) -> str:
    js, inline = plotly_js()
    lib = f"<script>{js}</script>" if inline else '<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>'
    payload = json.dumps(data, separators=(",", ":"))
    return TEMPLATE.replace("%%TITLE%%", data["title"]).replace("%%PLOTLY%%", lib).replace("%%DATA%%", payload)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%%TITLE%%</title>
%%PLOTLY%%
<style>
:root { --bg:#f7f3ee; --panel:#fffdf9; --ink:#2b2622; --muted:#7a7068; --bronze:#b07a3b; --ok:#2e8b57; --warn:#e08a1e; --bad:#c62828; --line:#e4dcd2; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font:14px/1.4 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
header { display:flex; align-items:baseline; gap:16px; padding:10px 16px; border-bottom:1px solid var(--line); background:var(--panel); flex-wrap:wrap; }
header h1 { font-size:17px; margin:0; color:var(--bronze); font-weight:650; }
header .sub { color:var(--muted); font-size:13px; }
main { display:grid; grid-template-columns:minmax(0,1fr) 320px; gap:12px; padding:12px 16px; }
#view { height:68vh; min-height:420px; background:var(--panel); border:1px solid var(--line); border-radius:8px; }
#chart { height:200px; background:var(--panel); border:1px solid var(--line); border-radius:8px; margin-top:12px; }
aside { background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:12px; }
aside h2 { font-size:13px; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); margin:14px 0 6px; }
aside h2:first-child { margin-top:0; }
table { width:100%; border-collapse:collapse; font-variant-numeric:tabular-nums; }
td { padding:3px 0; border-bottom:1px solid var(--line); vertical-align:top; }
td:first-child { color:var(--muted); width:46%; }
.controls { display:flex; gap:10px; align-items:center; padding:10px 16px 0; flex-wrap:wrap; }
.controls input[type=range] { flex:1; min-width:200px; accent-color:var(--bronze); }
button, select { font:inherit; border:1px solid var(--line); background:#fff; border-radius:6px; padding:5px 12px; cursor:pointer; }
button.primary { background:var(--bronze); color:#fff; border-color:var(--bronze); }
.pill { display:inline-block; padding:1px 8px; border-radius:10px; font-size:12px; color:#fff; }
.ok { background:var(--ok); } .warn { background:var(--warn); } .bad { background:var(--bad); }
label { color:var(--muted); font-size:13px; user-select:none; }
.legend span { display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:4px; vertical-align:middle; }
footer { color:var(--muted); font-size:12px; padding:4px 16px 14px; }
@media (max-width:900px) { main { grid-template-columns:1fr; } #view { height:56vh; } }
body.embed header, body.embed .controls, body.embed aside, body.embed footer, body.embed #chart { display:none !important; }
body.embed { margin:0; overflow:hidden; }
body.embed main { display:block; padding:0; }
body.embed #view { height:100vh; min-height:0; border:0; border-radius:0; }
</style>
</head>
<body>
<header><h1>%%TITLE%%</h1><span class="sub" id="sub"></span></header>
<div class="controls">
  <button class="primary" id="play">Abspielen</button>
  <input type="range" id="slider" min="0" max="0" value="0" step="1" aria-label="Zeit">
  <span id="tlabel" style="font-variant-numeric:tabular-nums;min-width:110px"></span>
  <select id="speed" aria-label="Tempo"><option value="0.25">0,25x</option><option value="1" selected>1x</option><option value="4">4x</option><option value="16">16x</option></select>
  <label><input type="checkbox" id="showStatic" checked> Rahmen/Kammer</label>
  <label><input type="checkbox" id="showPath" checked> Bahn</label>
  <button id="live" style="display:none">Live</button>
</div>
<main>
  <section><div id="view"></div><div id="chart"></div></section>
  <aside>
    <h2>Zustand</h2>
    <table id="state"></table>
    <h2>Bahn</h2>
    <div class="legend"><span style="background:var(--ok)"></span>erreichbar &nbsp; <span style="background:var(--warn)"></span>Grenze (Tempo, Motor, Kraft) &nbsp; <span style="background:var(--bad)"></span>unerreichbar / Kollision</div>
    <h2>Zusammenfassung</h2>
    <table id="summary"></table>
  </aside>
</main>
<footer>DTC (5X) Digital Twin (DT2), AGPL-3.0. Bahn in Bettkoordinaten, bewegt sich mit dem Bett. Maße in mm.</footer>
<script>
const D = %%DATA%%;
function dec(b64, T) { const s = atob(b64); const u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return new T(u.buffer); }
const bodies = D.bodies.map(b => { const v = dec(b.v, Float32Array), f = dec(b.f, Int32Array); return Object.assign({}, b, {V: v, F: f}); });
const frames = dec(D.frames, Float32Array);
const path = dec(D.path, Float32Array);
const NB = D.moving.length;
const statusColor = ['#2e8b57', '#e08a1e', '#c62828'];
const traces = [];
const movingIdx = [];
bodies.forEach((b, k) => {
  const n = b.V.length / 3, x = new Float32Array(n), y = new Float32Array(n), z = new Float32Array(n);
  for (let i = 0; i < n; i++) { x[i] = b.V[3*i]; y[i] = b.V[3*i+1]; z[i] = b.V[3*i+2]; }
  const m = b.F.length / 3, I = new Int32Array(m), J = new Int32Array(m), K = new Int32Array(m);
  for (let i = 0; i < m; i++) { I[i] = b.F[3*i]; J[i] = b.F[3*i+1]; K[i] = b.F[3*i+2]; }
  traces.push({type:'mesh3d', name:b.name, x:x, y:y, z:z, i:I, j:J, k:K, color:b.color, opacity:b.opacity, flatshading:true,
    lighting:{ambient:0.55, diffuse:0.8, specular:0.15, roughness:0.7, fresnel:0.1}, hoverinfo:'name', showscale:false});
  if (b.moving) movingIdx.push(k);
});
const iPath = traces.length;
traces.push({type:'scatter3d', mode:'lines', name:'Bahn', x:[], y:[], z:[], line:{width:4, color:D.path_status.map(s => statusColor[s])}, hoverinfo:'skip'});
const iMark = traces.length;
traces.push({type:'scatter3d', mode:'markers', name:'Grenzen', x:[], y:[], z:[], marker:{size:4, symbol:'x', color:D.markers.map(m => statusColor[m.k])},
  text:D.markers.map(m => 't=' + m.t.toFixed(2) + ' s: ' + m.r.join(', ')), hoverinfo:'text'});
const iTcp = traces.length;
traces.push({type:'scatter3d', mode:'markers', name:'Düse', x:[0], y:[0], z:[0], marker:{size:5, color:'#b07a3b', line:{color:'#2b2622', width:1}}, hoverinfo:'name'});
const R = D.view_box, ext = [R[1] - R[0], R[3] - R[2], R[5] - R[4]], em = Math.max.apply(null, ext);
const ax = (t, a, b) => ({title:t, range:[a, b], backgroundcolor:'#fffdf9', gridcolor:'#e4dcd2', zerolinecolor:'#d8cfc4'});
const layout = {margin:{l:0, r:0, t:0, b:0}, paper_bgcolor:'rgba(0,0,0,0)', showlegend:false, uirevision:'keep',
  scene:{aspectmode:'manual', aspectratio:{x:ext[0] / em, y:ext[1] / em, z:ext[2] / em}, bgcolor:'#fffdf9',
    camera:{eye:{x:0.95, y:-1.25, z:0.35}, center:{x:0, y:0, z:-0.12}},
    xaxis:ax('x', R[0], R[1]), yaxis:ax('y', R[2], R[3]), zaxis:ax('z', R[4], R[5])}};
Plotly.newPlot('view', traces, layout, {responsive:true, displaylogo:false});

function applyT(T) {   // T: array of NB*12 numbers (R row-major, t)
  const xs = [], ys = [], zs = [];
  movingIdx.forEach((k, q) => {
    const b = bodies[k], o = q * 12, n = b.V.length / 3;
    const r = T.slice(o, o + 12);
    const x = new Float32Array(n), y = new Float32Array(n), z = new Float32Array(n);
    for (let i = 0; i < n; i++) { const a = b.V[3*i], bb = b.V[3*i+1], c = b.V[3*i+2];
      x[i] = r[0]*a + r[1]*bb + r[2]*c + r[9]; y[i] = r[3]*a + r[4]*bb + r[5]*c + r[10]; z[i] = r[6]*a + r[7]*bb + r[8]*c + r[11]; }
    xs.push(x); ys.push(y); zs.push(z);
  });
  const kb = D.moving.indexOf('bed'), r = T.slice(kb * 12, kb * 12 + 12);
  const tf = (p) => [r[0]*p[0] + r[1]*p[1] + r[2]*p[2] + r[9], r[3]*p[0] + r[4]*p[1] + r[5]*p[2] + r[10], r[6]*p[0] + r[7]*p[1] + r[8]*p[2] + r[11]];
  const np = path.length / 3, px = new Float32Array(np), py = new Float32Array(np), pz = new Float32Array(np);
  for (let i = 0; i < np; i++) { const w = tf([path[3*i], path[3*i+1], path[3*i+2]]); px[i] = w[0]; py[i] = w[1]; pz[i] = w[2]; }
  const mx = [], my = [], mz = [];
  D.markers.forEach(m => { const w = tf(m.p); mx.push(w[0]); my.push(w[1]); mz.push(w[2]); });
  const show = document.getElementById('showPath').checked;
  xs.push(show ? px : []); ys.push(show ? py : []); zs.push(show ? pz : []);
  xs.push(show ? mx : []); ys.push(show ? my : []); zs.push(show ? mz : []);
  return {x:xs, y:ys, z:zs, idx:movingIdx.concat([iPath, iMark])};
}
let cur = 0, playing = null, liveTimer = null;
const fmt = (v, d) => (v === null || v === undefined) ? '–' : Number(v).toFixed(d);
function pill(ok, r) { if (ok) return '<span class="pill ok">ok</span>'; const k = r.every(x => ['carriage_speed','slider_speed','motor_delta','motor_bed','belt_force','arm_buckling'].includes(x)) ? 'warn' : 'bad'; return '<span class="pill ' + k + '">' + r.join(', ') + '</span>'; }
function showInfo(f) {
  const rows = [['Zeit', fmt(f.t, 3) + ' s'], ['G-Code-Zeile', f.line ?? '–'], ['Status', pill(f.ok, f.r)], ['Bahntempo', fmt(f.v, 1)],
    ['Bettwinkel a / b', fmt(f.bed[0], 2) + '° / ' + fmt(f.bed[1], 2) + '°'], ['Kopfneigung', fmt(f.tilt, 2) + '°'],
    ['Düse (Bett)', f.p.map(v => fmt(v, 1)).join(' / ')], ['Düse (Welt)', f.tcp.map(v => fmt(v, 1)).join(' / ')]];
  document.getElementById('state').innerHTML = rows.map(r => '<tr><td>' + r[0] + '</td><td>' + r[1] + '</td></tr>').join('');
  document.getElementById('tlabel').textContent = 't = ' + fmt(f.t, 2) + ' / ' + fmt(D.duration, 2) + ' s';
}
function show(i) {
  cur = i;
  const T = frames.subarray(i * NB * 12, (i + 1) * NB * 12);
  const u = applyT(Array.from(T));
  const f = D.info[i];
  u.x.push([f.tcp[0]]); u.y.push([f.tcp[1]]); u.z.push([f.tcp[2]]); u.idx.push(iTcp);
  Plotly.restyle('view', {x:u.x, y:u.y, z:u.z}, u.idx);
  showInfo(f);
  if (D.chart) Plotly.relayout('chart', {'shapes[0].x0': f.t, 'shapes[0].x1': f.t});
}
const slider = document.getElementById('slider');
slider.max = D.nframes - 1;
slider.addEventListener('input', () => show(+slider.value));
document.getElementById('play').addEventListener('click', () => {
  const btn = document.getElementById('play');
  if (playing) { clearInterval(playing); playing = null; btn.textContent = 'Abspielen'; return; }
  btn.textContent = 'Pause';
  let t0 = performance.now(), tStart = D.info[cur].t;
  if (cur >= D.nframes - 1) { cur = 0; tStart = 0; }
  playing = setInterval(() => {
    const sp = +document.getElementById('speed').value, t = tStart + (performance.now() - t0) / 1000 * sp;
    let i = cur; while (i < D.nframes - 1 && D.info[i + 1].t <= t) i++;
    if (i !== cur) { slider.value = i; show(i); }
    if (i >= D.nframes - 1) { clearInterval(playing); playing = null; btn.textContent = 'Abspielen'; }
  }, 60);
});
document.getElementById('showStatic').addEventListener('change', e => {
  const k = bodies.map((b, i) => b.moving ? -1 : i).filter(i => i >= 0); if (k.length) Plotly.restyle('view', {visible: e.target.checked}, k); });
document.getElementById('showPath').addEventListener('change', () => show(cur));
const v = D.violations || {}, dv = D.dyn_violations || {};
const sumRows = [['Dauer', fmt(D.duration, 2) + ' s'], ['CAD-Geometrie', D.cad ? 'ja (vereinfacht)' : 'nein (Strichmodell)'], ['Bilder', D.nframes]];
Object.keys(v).forEach(k => sumRows.push(['Kinematik: ' + k, v[k]]));
Object.keys(dv).forEach(k => sumRows.push(['Dynamik: ' + k, dv[k]]));
document.getElementById('summary').innerHTML = sumRows.map(r => '<tr><td>' + r[0] + '</td><td>' + r[1] + '</td></tr>').join('');
document.getElementById('sub').textContent = (D.cad ? 'CAD-Körper' : 'Strichmodell') + ' · ' + D.nframes + ' Bilder · ' + fmt(D.duration, 1) + ' s';
if (D.chart) {
  const c = D.chart;
  Plotly.newPlot('chart', [
    {x:c.t, y:c.delta, name:'Motor Delta (max. von 6)', mode:'lines', line:{color:'#b07a3b', width:2}},
    {x:c.t, y:c.bed, name:'Motor Bett (max. von 3)', mode:'lines', line:{color:'#5b6670', width:2}}],
    {margin:{l:50, r:10, t:10, b:35}, paper_bgcolor:'rgba(0,0,0,0)', plot_bgcolor:'#fffdf9', legend:{orientation:'h', y:1.15},
     yaxis:{title:'Auslastung (x Sicherheit)', rangemode:'tozero', gridcolor:'#e4dcd2'}, xaxis:{title:'t [s]', gridcolor:'#e4dcd2'},
     shapes:[{type:'line', x0:0, x1:0, yref:'paper', y0:0, y1:1, line:{color:'#2b2622', width:1}},
             {type:'line', xref:'paper', x0:0, x1:1, y0:1, y1:1, line:{color:'#c62828', width:1, dash:'dot'}}]},
    {responsive:true, displaylogo:false});
  document.getElementById('chart').on('plotly_click', ev => { const t = ev.points[0].x; let i = 0; while (i < D.nframes - 1 && D.info[i + 1].t <= t) i++; slider.value = i; show(i); });
} else { document.getElementById('chart').style.display = 'none'; }
if (D.live_url) {
  const btn = document.getElementById('live'); btn.style.display = '';
  btn.addEventListener('click', () => {
    if (liveTimer) { clearInterval(liveTimer); liveTimer = null; btn.textContent = 'Live'; btn.classList.remove('primary'); return; }
    btn.textContent = 'Live (an)'; btn.classList.add('primary');
    liveTimer = setInterval(async () => {
      try {
        const r = await fetch(D.live_url, {cache:'no-store'}); const s = await r.json();
        if (!s.connected || !s.transforms) { document.getElementById('sub').textContent = 'Live: nicht verbunden'; return; }
        const u = applyT(s.transforms.flat());
        u.x.push([s.twin.tcp_world[0]]); u.y.push([s.twin.tcp_world[1]]); u.z.push([s.twin.tcp_world[2]]); u.idx.push(iTcp);
        Plotly.restyle('view', {x:u.x, y:u.y, z:u.z}, u.idx);
        showInfo({t:s.eventtime || 0, line:null, ok:s.twin.ok, r:s.twin.reasons, v:null, bed:s.twin.bed_angles, tilt:s.twin.head_tilt, p:s.twin.point_bed, tcp:s.twin.tcp_world});
        document.getElementById('sub').textContent = 'Live: ' + (s.printer.state || '?') + ' · Quelle ' + s.source;
      } catch (e) { document.getElementById('sub').textContent = 'Live: Fehler ' + e; }
    }, 250);
  });
  btn.click();   // follow the printer without a click
  // inside the web interface of the printer (camera box): only the 3D view
  if (window.self !== window.top) document.body.classList.add('embed');
}
show(0);
// keep the WebGL canvas in step with its box (first layout pass, panel resizes, display scaling changes)
const fit = () => { Plotly.Plots.resize('view'); if (D.chart) Plotly.Plots.resize('chart'); };
window.addEventListener('load', fit);
setTimeout(fit, 300);
if (window.ResizeObserver) new ResizeObserver(fit).observe(document.getElementById('view'));
</script>
</body>
</html>
"""
