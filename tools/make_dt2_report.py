# SPDX-License-Identifier: AGPL-3.0-or-later
"""Produces the figures and data of the DT2 report (ERGEBNIS.md): example preview, dynamics of the example,
comparison with the CAD study DYNAMIK_v12, motor limits over the bed, bed load with payload.
Usage: python tools/make_dt2_report.py <DT2 result folder>"""
import copy
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from d5x_twin import Kinematics, Reachability, load_machine  # noqa: E402
from d5x_twin import study as S  # noqa: E402
from d5x_twin.dynamics import G, Dynamics, run  # noqa: E402
from d5x_twin.geometry import Scene, body_transforms, reference_state  # noqa: E402
from d5x_twin.planner import plan  # noqa: E402
from d5x_twin.preview import build_html, preview_meshes  # noqa: E402
from d5x_twin.cad_import import default_cache_dir  # noqa: E402
from d5x_twin.simulate import parse_gcode, simulate  # noqa: E402
from d5x_twin.transforms import EZ, normal_to_ab, rot_tilt  # noqa: E402

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(sys.argv[1])
IMG = OUT / "bilder"
IMG.mkdir(parents=True, exist_ok=True)
ROOT = Path(__file__).resolve().parents[1]
# reference palette of the dataviz method (light mode), ink colours for text
C = {"blue": "#2a78d6", "orange": "#eb6834", "aqua": "#1baf7a", "yellow": "#eda100", "magenta": "#e87ba4",
     "green": "#008300", "ink": "#0b0b0b", "ink2": "#52514e", "grid": "#e6e4df", "surface": "#fcfcfb", "gray": "#9a978f"}
plt.rcParams.update({"figure.facecolor": C["surface"], "axes.facecolor": C["surface"], "axes.edgecolor": C["gray"],
                     "axes.labelcolor": C["ink2"], "xtick.color": C["ink2"], "ytick.color": C["ink2"], "axes.grid": True,
                     "grid.color": C["grid"], "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
                     "font.size": 10, "axes.titlesize": 11, "axes.titlecolor": C["ink"], "legend.frameon": False,
                     "lines.linewidth": 2.0, "axes.axisbelow": True})
T0 = time.time()
kin = Kinematics(load_machine())
dyn = Dynamics(kin)                                   # CAD mass model if converted, else packaged
data = {"mass_source": dyn.mass.source.get("kind"), "masses": dyn.mass.totals(),
        "bodies": {k: {"mass": round(b.mass, 4), "com": np.round(b.com, 1).tolist()} for k, b in sorted(dyn.mass.bodies.items())},
        "drives": {"delta": {k: v for k, v in dyn.delta.items()}, "bed": {k: (v if v is not None else None) for k, v in dyn.bed.items()}},
        "arm_buckling_N": dyn.arm_buckling_N}
print("mass model", data["masses"], flush=True)


def log(msg):
    print(f"[{time.time() - T0:6.1f} s] {msg}", flush=True)


# ====================================================================== 1. example: simulation, dynamics, preview
gc = (ROOT / "examples" / "beispiel_dt2.gcode").read_text(encoding="utf-8")
path = parse_gcode(gc)
sc = Scene(kin, mode="hull")
sc.distances_default = False
sim = simulate(Reachability(kin, sc), path, collision=True, opts={"dt": 0.05})
log(f"simulation {sim['duration_s']} s, {sim['violations']}")
sim_trap = simulate(Reachability(kin), path, opts={"planner": "trapezoid", "dt": 0.05})
dres = run(kin, path, {"dt": 0.02}, dyn)
log(f"dynamics {dres['violations']}")
out_html = build_html(kin, sim, OUT / "vorschau_beispiel.html", dyn=dres, max_frames=400,
                      title="D5X-TC Vorschau – Beispiel DT2")
log(f"preview {out_html.stat().st_size / 1e6:.1f} MB")
data["example"] = {"gcode": "examples/beispiel_dt2.gcode", "duration_klipper_s": sim["duration_s"],
                   "duration_trapezoid_s": sim_trap["duration_s"], "kinematic_violations": sim["violations"],
                   "dynamic_violations": dres["violations"], "peaks": dres["peaks"],
                   "first_problem": next(({"t": s["t"], "line": s["line"], "reasons": s["reasons"]} for s in sim["samples"] if s["reasons"]), None),
                   "preview_MB": round(out_html.stat().st_size / 1e6, 2)}
(OUT / "dynamik_beispiel.json").write_bytes(json.dumps({k: v for k, v in dres.items() if k != "samples"}, indent=1,
                                                         ensure_ascii=False, default=float).encode("utf-8"))

# sections of the example (comment lines "; 1) ..." in the G-code) -> time spans for the figures
sec_lines = [(i + 1, ln[2:3]) for i, ln in enumerate(gc.splitlines()) if ln[:2] == "; " and ln[2:3].isdigit() and ln[3:4] == ")"]


def section_spans(samples):
    spans = []
    for k, (l0, name) in enumerate(sec_lines):
        l1 = sec_lines[k + 1][0] if k + 1 < len(sec_lines) else 10 ** 9
        ts = [s["t"] for s in samples if s.get("line") and l0 < s["line"] < l1]
        if ts:
            spans.append((name, min(ts), max(ts)))
    return spans


def mark_sections(axes, spans):
    for k, (name, a, b) in enumerate(spans):
        for ax_ in axes:
            if k % 2:
                ax_.axvspan(a, b, color="#f1efe9", lw=0, zorder=0)
        axes[0].text((a + b) / 2, 1.02, name, transform=axes[0].get_xaxis_transform(), ha="center", va="bottom",
                     color=C["ink2"], fontsize=9)


SPANS = section_spans(sim["samples"])
ok_mask = np.array([s["ok"] or set(s["reasons"]) <= {"carriage_speed", "slider_speed"} for s in sim["samples"]])

# --- figure: planner
t = np.array([s["t"] for s in sim["samples"]])
fig, ax = plt.subplots(3, 1, figsize=(10, 7.6), sharex=True)
mark_sections(ax, SPANS)
ax[0].plot(t, [s["speed"] if s["phase"] != "rest" else 0 for s in sim["samples"]], color=C["blue"])
ax[0].set_ylabel("Bahntempo\n[mm/s bzw. °/s]")
ax[0].set_title("Zeitplanung wie Klipper – Beispiel DT2 (Lookahead, Ecken mit 5 mm/s, Kippgrenzen)", loc="left", pad=18)
cv = np.array([s.get("carriage_v", [np.nan] * 6) for s in sim["samples"]], float)
cv[~ok_mask] = np.nan                                   # unreachable samples (section 6) are not drawn
ax[1].plot(t, np.nanmax(np.abs(cv), axis=1), color=C["orange"])
ax[1].set_ylabel("Wagen, größter\nBetrag [mm/s]")
sv = np.array([s.get("slider_v", [np.nan] * 3) for s in sim["samples"]], float)
sv[~ok_mask] = np.nan
for i, (X, col) in enumerate(zip("ABC", (C["blue"], C["orange"], C["aqua"]))):
    ax[2].plot(t, sv[:, i], color=col, label=f"Schlitten {X}", lw=1.6)
ax[2].set_ylabel("Bettschlitten\n[mm/s]")
ax[2].set_xlabel("Zeit [s]")
ax[2].legend(loc="upper left", ncol=3)
fig.text(0.99, 0.005, "Abschnitte 1–6 wie im G-Code; Abschnitt 6 ist absichtlich unerreichbar (dort nicht gezeichnet). "
         f"Dauer {sim['duration_s']:.1f} s (DT1-Trapezmodell mit Halt an jedem Punkt: {sim_trap['duration_s']:.1f} s)",
         ha="right", color=C["ink2"], fontsize=8.5)
fig.tight_layout()
fig.savefig(IMG / "DT2_planer_zeitverlauf.png", dpi=130)
plt.close(fig)

# --- figure: forces of the example
rows = [r for r in dres["samples"] if "head" in r]
allrows = dres["samples"]
td = np.array([r["t"] for r in allrows])


def series(get, n):
    """Time series over all samples; unreachable samples (no dynamics) become NaN gaps."""
    return np.array([get(r) if "head" in r else [np.nan] * n for r in allrows], float)


tc = series(lambda r: r["head"]["arm_tension_carriage"], 6)
te = series(lambda r: r["head"]["arm_tension_effector"], 6)
allf = np.hstack([tc, te])
fig, ax = plt.subplots(4, 1, figsize=(10, 9.6), sharex=True)
mark_sections(ax, SPANS)
ax[0].fill_between(td, np.nanmin(allf, 1), np.nanmax(allf, 1), color=C["blue"], alpha=0.25, lw=0, label="Spanne der 12 Armgelenke")
ax[0].plot(td, np.nanmax(allf, 1), color=C["blue"], lw=1.2)
ax[0].plot(td, np.nanmin(allf, 1), color=C["blue"], lw=1.2)
ax[0].axhline(0, color=C["gray"], lw=0.8)
ax[0].set_ylabel("Armkraft [N]\n+ Zug / − Druck")
ax[0].legend(loc="upper left")
ax[0].set_title("Inverse Dynamik – Beispiel DT2 (CFK-Kopf, Massen aus CAD und Stückliste)", loc="left", pad=18)
bf = series(lambda r: r["head"]["belt_force"], 6)
ax[1].fill_between(td, np.nanmin(bf, 1), np.nanmax(bf, 1), color=C["orange"], alpha=0.25, lw=0, label="Spanne der 6 Wagen")
ax[1].plot(td, np.nanmax(bf, 1), color=C["orange"], lw=1.2)
ax[1].plot(td, np.nanmin(bf, 1), color=C["orange"], lw=1.2)
ax[1].axhline(0, color=C["gray"], lw=0.8)
ax[1].set_ylabel("Riemenkraft\nam Wagen [N]")
ax[1].legend(loc="upper left")
ud = np.nanmax(series(lambda r: r["head"]["utilisation"], 6), axis=1)
ub = np.nanmax(series(lambda r: r["bed"]["utilisation"], 3), axis=1)
ax[2].plot(td, ud, color=C["orange"], label="Delta-Motor (größter von 6)")
ax[2].plot(td, ub, color=C["blue"], label="Bettmotor (größter von 3)")
ax[2].axhline(1.0, color=C["ink2"], lw=1, ls=":")
ax[2].text(td[-1], 1.0, " Grenze (Sicherheit 2)", va="bottom", ha="right", color=C["ink2"], fontsize=9)
ax[2].set_ylabel("Auslastung\nMoment × 2 / verfügbar")
ax[2].set_ylim(0, 1.15)
ax[2].legend(loc="upper left", ncol=2)
sf = series(lambda r: r["bed"]["screw_force"], 3)
for i, (X, col) in enumerate(zip("ABC", (C["blue"], C["orange"], C["aqua"]))):
    ax[3].plot(td, sf[:, i], color=col, lw=1.4, label=f"Spindel {X}")
ax[3].set_ylabel("Spindelkraft [N]")
ax[3].set_xlabel("Zeit [s]")
ax[3].legend(loc="upper left", ncol=3)
fig.tight_layout()
fig.savefig(IMG / "DT2_kraefte_beispiel.png", dpi=130)
plt.close(fig)
log("example figures")

# ====================================================================== 2. comparison with DYNAMIK_v12
G210, G105 = S.grid(210.0), S.grid(105.0)
d12, info12 = S.dyn12_setup(dyn)


def metrics(d, label, motor=True):
    m = {"label": label}
    v = S.arm_load_study(d, G210)
    ti = S.arm_load_study(d, G210, kin.m.target_head_tilt)
    c = S.arm_load_study(d, [(0.0, 0.0, 0.3)])
    m.update(rest_vertical_N=v["rest_max_N"], rest_centre_N=c["rest_max_N"], rest_tilted_N=ti["rest_max_N"],
             compression_rest_vertical_N=v["rest_min_N"], compression_rest_tilted_N=ti["rest_min_N"],
             per_ms2_vertical_N=v["per_ms2_N"], per_ms2_tilted_N=ti["per_ms2_N"],
             per_N_vertical=v["per_N_nozzle"], per_N_tilted=ti["per_N_nozzle"])
    if motor:
        pre = S._pre(d, G210, S.DIRS)
        m["ratio_max_all"] = max(float(np.abs(k.q["zc"][1]).max()) for k in pre)
        m["a_max_v50"] = S.accel_limit(d, G210, 50.0, pre=pre)
        m["v_max_a10000"] = S.speed_limit(d, G210, 10000.0, pre=pre)
        m["v_max_a3000"] = S.speed_limit(d, G210, 3000.0, pre=pre)
    log(f"metrics {label}: " + ", ".join(f"{k}={v:.2f}" for k, v in m.items() if isinstance(v, float)))
    return m


cmp = {"dynamik_v12_report": {"label": "DYNAMIK_v12 (Bericht)", "rest_vertical_N": 11.1, "rest_centre_N": 4.9, "rest_tilted_N": 18.6,
                              "per_ms2_vertical_N": 2.1, "per_ms2_tilted_N": 2.5, "per_N_vertical": 1.8, "per_N_tilted": 2.4,
                              "ratio_mid": 0.85, "ratio_max_all": 1.48, "a_max_v50": 18700.0, "head_kg": 1.57, "carriage_kg": 0.385}}
cmp["twin_dyn12_assumptions"] = metrics(d12, "Twin mit den Annahmen von DYNAMIK_v12")
cmp["twin_dyn12_assumptions"]["ratio_mid"] = S.transmission_ratio(d12, G105)
cmp["twin_dyn12_assumptions"].update(head_kg=info12["m_eff"], carriage_kg=info12["m_car"])
cur = metrics(dyn, "Twin Stand 0112 (CFK-Kopf, AT3 z22, Massen aus CAD)")
cur.update(head_kg=data["masses"]["head_kg"], arms_kg=data["masses"]["arms_kg"],
           carriage_kg=dyn.mass.bodies["carriage_A1"].mass, ratio_mid=S.transmission_ratio(dyn, G105))
cmp["twin_cad_0112"] = cur
# same CAD masses, motor data as assumed in DYNAMIK_v12 for the 60 mm motor (3.3 mH, 120 g cm^2)
dm = copy.copy(dyn)
dm.delta = dict(dyn.delta, n_corner=48.0 / (2 * 3.3e-3 * 2.0 * 200), J=120e-7 + kin.m.dynamics["delta"]["pulley_inertia"])
pre = S._pre(dm, G210, S.DIRS)
cmp["twin_cad_0112_dyn12_motor"] = {"label": "Twin Stand 0112, Motordaten wie DYNAMIK_v12 (3,3 mH, 120 g cm²)",
                                    "a_max_v50": S.accel_limit(dm, G210, 50.0, pre=pre),
                                    "v_max_a10000": S.speed_limit(dm, G210, 10000.0, pre=pre)}
log("comparison done")
data["comparison_dynamik_v12"] = cmp

# --- figure: comparison
keys = [("rest_vertical_N", "Armzug in Ruhe\nKopf senkrecht [N]"), ("rest_tilted_N", "Armzug in Ruhe\nKopf geneigt [N]"),
        ("per_ms2_tilted_N", "Zuwachs je m/s²\n(geneigt) [N]"), ("per_N_tilted", "Zuwachs je N an der\nDüse (geneigt) [N]"),
        ("a_max_v50", "größte Beschleunigung\nbei 50 mm/s [mm/s²]")]
series = [("dynamik_v12_report", C["gray"], "DYNAMIK_v12 (Bericht, Alu-Kopf 1,57 kg, GT2)"),
          ("twin_dyn12_assumptions", C["blue"], "Twin mit denselben Annahmen (Nachrechnung)"),
          ("twin_cad_0112", C["orange"], "Twin Stand 0112 (CFK-Kopf, AT3, CAD-Massen)")]
fig, ax = plt.subplots(1, len(keys), figsize=(13, 4.2))
for a, (k, title) in zip(ax, keys):
    vals = [cmp[s][k] for s, _, _ in series]
    bars = a.bar(range(3), vals, color=[c for _, c, _ in series], width=0.72, edgecolor=C["surface"], linewidth=2)
    for b, v in zip(bars, vals):
        a.text(b.get_x() + b.get_width() / 2, v, f"{v:,.0f}".replace(",", ".") if v > 100 else f"{v:.1f}".replace(".", ","),
               ha="center", va="bottom", color=C["ink"], fontsize=9)
    a.set_title(title, fontsize=10)
    a.set_xticks([])
    a.grid(axis="x", visible=False)
    a.set_ylim(0, max(vals) * 1.18)
fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for _, c, _ in series], labels=[t for _, _, t in series],
           loc="lower center", ncol=3)
fig.suptitle("Vergleich mit der CAD-Studie DYNAMIK_v12 (Lagen über Ø 420, z 0,3 / 250 / 500)", x=0.01, ha="left", color=C["ink"])
fig.tight_layout(rect=(0, 0.08, 1, 0.95))
fig.savefig(IMG / "DT2_vergleich_dynamik_v12.png", dpi=130)
plt.close(fig)

# --- figure: acceleration limit over the bed (current design)
mp = []
for z in (0.3, 500.0):
    pts = [(x, y, z) for (x, y, zz) in S.grid(210.0, zs=(z,), step=17.5)]
    for p in pts:
        mp.append((p[0], p[1], z, S.accel_limit(dyn, [p], 50.0)))
mp = np.array(mp)
fig, ax = plt.subplots(1, 2, figsize=(11, 5))
vmin, vmax = mp[:, 3].min() / 1000, mp[:, 3].max() / 1000
for a, z in zip(ax, (0.3, 500.0)):
    q = mp[mp[:, 2] == z]
    sc_ = a.scatter(q[:, 0], q[:, 1], c=q[:, 3] / 1000, cmap="Blues_r", vmin=vmin, vmax=vmax, s=46, edgecolor=C["surface"], linewidth=0.6)
    a.set_aspect("equal")
    a.set_title(f"Düsenhöhe z = {z:g} mm (kleinster Wert {q[:, 3].min() / 1000:.1f})", fontsize=10)
    a.set_xlabel("x [mm]")
    a.set_ylabel("y [mm]")
    circ = np.linspace(0, 2 * math.pi, 200)
    a.plot(210 * np.cos(circ), 210 * np.sin(circ), color=C["gray"], lw=1)
cb = fig.colorbar(sc_, ax=ax, shrink=0.85)
cb.set_label("größte Beschleunigung bei 50 mm/s [m/s²]\n(Motor 83 Ncm an 48 V, Sicherheit 2, ungünstigste Richtung)")
fig.suptitle("Motorgrenze des Delta-Antriebs über dem Bett – Stand 0112 (CFK-Kopf, AT3 z22)", x=0.01, ha="left", color=C["ink"])
fig.savefig(IMG / "DT2_motorgrenze_bett.png", dpi=130, bbox_inches="tight")
plt.close(fig)
data["accel_limit_map"] = {"min_mm_s2": float(mp[:, 3].min()), "max_mm_s2": float(mp[:, 3].max()),
                           "min_z0": float(mp[mp[:, 2] == 0.3, 3].min()), "min_z500": float(mp[mp[:, 2] == 500.0, 3].min())}
log("motor map")

# ====================================================================== 3. bed: tilt dynamics with payload
tilts = []
for az in range(0, 360, 45):
    a, b = normal_to_ab(rot_tilt(az, 30.0) @ EZ)
    tilts.append((a, b))


def bed_peak(payload_kg, com, d=dyn, rate=None, acc=None):
    """Largest bed motor utilisation and screw force for tilting 0 -> 30 deg -> 0 in 8 directions (planner limits)."""
    opts = {}
    if rate:
        opts.update(tilt_rate_max=rate, tilt_accel_max=acc)
    umax, fmax = 0.0, 0.0
    pl_ = {"mass": payload_kg, "com_bed": list(com)} if payload_kg > 0 else None
    for a, b in tilts:
        pth = [{"p": [0, 0, 10], "bed": [0, 0]}, {"p": [0, 0, 10], "bed": [a, b]}, {"p": [0, 0, 10], "bed": [0, 0]}]
        pl = plan(pth, kin, opts)
        for smp in pl.samples(0.1, both_sides=True):
            r = d.at(lambda s, k=smp.move: pl.config(k, s), smp.s, smp.sd, smp.sdd, 3, payload=pl_, parts=("bed",))
            umax = max(umax, float(r["bed"]["utilisation"].max()))
            fmax = max(fmax, float(np.abs(r["bed"]["screw_force"]).max()))
    return umax, fmax


bed_rows = []
for h in (0.0, 100.0, 250.0):
    for rr in (0.0, 150.0):
        lo, hi = 0.0, 60.0
        if bed_peak(hi, (rr, 0, h))[0] <= 1.0:
            bed_rows.append({"com_height": h, "com_radius": rr, "max_payload_kg": ">60"})
            continue
        for _ in range(12):
            mid = 0.5 * (lo + hi)
            if bed_peak(mid, (rr, 0, h))[0] <= 1.0:
                lo = mid
            else:
                hi = mid
        bed_rows.append({"com_height": h, "com_radius": rr, "max_payload_kg": round(lo, 1)})
        log(f"payload h {h} r {rr}: {lo:.1f} kg")
u0, f0 = bed_peak(0.0, (0, 0, 0))
data["bed"] = {"tilt_move": "0 -> 30 deg -> 0 in 8 directions, planner limits (tilt rate/accel from I1 dynamics.planner)",
               "no_payload_utilisation": u0, "no_payload_screw_force_N": f0, "payload_limit_dynamic": bed_rows,
               "static_rest_flat": {k: np.round(v, 3).tolist() for k, v in dyn.static((0, 0, 10))["bed"].items()
                                    if k in ("screw_force", "strut_force", "utilisation")}}
masses = np.linspace(0, 30, 13)
fig, ax = plt.subplots(figsize=(8.5, 4.6))
for (rr, h), col, lab in (((0.0, 100.0), C["blue"], "Schwerpunkt Mitte, h 100 mm"), ((150.0, 100.0), C["orange"], "Schwerpunkt r 150, h 100 mm"),
                          ((150.0, 250.0), C["aqua"], "Schwerpunkt r 150, h 250 mm")):
    us = [bed_peak(m, (rr, 0, h))[0] for m in masses]
    ax.plot(masses, us, color=col, label=lab, marker="o", ms=4)
ax.axhline(1.0, color=C["ink2"], lw=1, ls=":")
ax.text(masses[-1], 0.98, "Grenze (Sicherheit 2)", ha="right", va="top", color=C["ink2"], fontsize=9)
ax.set_xlabel("Zuladung auf dem Bett [kg]")
ax.set_ylabel("größte Auslastung Bettmotor")
ax.set_title("Bett kippt 0 → 30° → 0 (8 Richtungen, 8 °/s, 80 °/s²) – Bettmotor 45 Ncm (Platzhalter)", loc="left", fontsize=10)
ax.legend(loc="upper left")
fig.tight_layout()
fig.savefig(IMG / "DT2_bett_zuladung.png", dpi=130)
plt.close(fig)
log("bed")

# ====================================================================== 4. pose render with arm forces
last_ok_line = sec_lines[-1][0] if sec_lines else 10 ** 9            # section 6 is intentionally unreachable
cand = [r for r in rows if r.get("line") is not None and r["line"] < last_ok_line]
row = max(cand, key=lambda r: max(r["head"]["utilisation"]))
smp = min(sim["samples"], key=lambda s: abs(s["t"] - row["t"]))
st = kin.state(row["point_bed"], smp.get("normal_bed", (0, 0, 1)), tuple(row["bed_angles"]), smp.get("tool", 3))
meshes = preview_meshes(default_cache_dir()) if (default_cache_dir() / "bodies").exists() else None
if meshes:
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    ref = reference_state(kin)
    T = body_transforms(ref, st, kin.m.arm_names)
    fig = plt.figure(figsize=(8, 8.5))
    ax = fig.add_subplot(projection="3d")
    ft = np.array(row["head"]["arm_tension_carriage"])
    lim_f = max(1.0, float(np.abs(ft).max()))
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("d", [C["blue"], "#d9d7d2", C["orange"]])
    light = np.array([0.4, -0.6, 0.7]) / np.linalg.norm([0.4, -0.6, 0.7])
    polys, cols = [], []
    for name, (V, F) in meshes.items():
        if name == "static":
            continue
        key = name.replace("arm_", "arm_tube_") if name.startswith("arm_") else name
        R, tt = T[key]
        W = V.astype(float) @ R.T + tt
        if name.startswith("arm_"):
            j = kin.m.arm_names.index(name[4:])
            base = np.array(cmap(0.5 + 0.5 * ft[j] / lim_f)[:3])
        else:
            base = np.array(matplotlib.colors.to_rgb({"head": "#b07a3b", "bed": "#5b6670", "carriage": "#8a94a0",
                                                      "slider": "#9aa3ad", "strut": "#8c6239"}[name.split("_")[0]]))
        tri = W[F]
        nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        shade = 0.55 + 0.45 * np.abs(nrm @ light)                     # two-sided Lambert shading
        polys.append(tri)
        cols.append(np.clip(base[None, :] * shade[:, None], 0, 1))
    pc = Poly3DCollection(np.vstack(polys), facecolors=np.vstack(cols), edgecolor="none")
    ax.add_collection3d(pc)
    ax.set_xlim(-450, 450); ax.set_ylim(-450, 450); ax.set_zlim(-250, 1100)
    ax.set_box_aspect((900, 900, 1350))
    ax.view_init(elev=14, azim=-62)
    ax.set_xlabel("x"); ax.set_ylabel("y"); ax.set_zlabel("z")
    sm = matplotlib.cm.ScalarMappable(cmap=cmap, norm=matplotlib.colors.Normalize(-lim_f, lim_f))
    cb = fig.colorbar(sm, ax=ax, shrink=0.5, pad=0.08)
    cb.set_label("Armkraft am Wagengelenk [N]  (+ Zug, − Druck)")
    ax.set_title(f"Lage mit der größten Motorauslastung im Beispiel, Abschnitte 1–5 (t = {row['t']:.2f} s, Zeile {row['line']})\n"
                 f"Auslastung {max(row['head']['utilisation']):.2f}, Bahntempo {row['v']:.0f}, Beschleunigung {row['a']:.0f}",
                 fontsize=10, loc="left")
    fig.tight_layout()
    fig.savefig(IMG / "DT2_pose_spitzenlast.png", dpi=120)
    plt.close(fig)
    log("pose render")

(OUT / "dt2_report_data.json").write_bytes(json.dumps(data, indent=1, ensure_ascii=False, default=float).encode("utf-8"))
log("done")
