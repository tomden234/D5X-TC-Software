# SPDX-License-Identifier: AGPL-3.0-or-later
"""Produces the figures and data of the DT1 report (ERGEBNIS.md):
tilt maps (kinematic and with CAD collision), timing measurements, pose renderings, simulation GIF.
Usage: python tools/make_report_data.py <DT1 result folder>"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from d5x_twin import Kinematics, Reachability, load_machine  # noqa: E402
from d5x_twin.geometry import Scene  # noqa: E402
from d5x_twin.simulate import animate, parse_gcode, simulate  # noqa: E402
from d5x_twin.transforms import EZ, normal_to_ab, rot_tilt  # noqa: E402

OUT = Path(sys.argv[1])
IMG = OUT / "bilder"
IMG.mkdir(exist_ok=True)
kin = Kinematics(load_machine())
data = {}

# ------------------------------------------------------------------ timings
sc = Scene(kin, mode="hull")
R0 = Reachability(kin)
Rc = Reachability(kin, sc)
t = time.time(); [R0.reachable((0, 0, 100)) for _ in range(200)]; data["t_reach_kin_ms"] = (time.time() - t) / 200 * 1e3
sc.distances_default = False
t = time.time(); [Rc.reachable((0, 0, 100), collision=True) for _ in range(100)]; data["t_reach_col_ms"] = (time.time() - t) / 100 * 1e3
sc.distances_default = True
t = time.time(); [Rc.reachable((0, 0, 100), collision=True) for _ in range(20)]; data["t_reach_col_dist_ms"] = (time.time() - t) / 20 * 1e3
data["scene_load_s_hull"] = sc.load_seconds
scf = Scene(kin, mode="full")
data["scene_load_s_full"] = scf.load_seconds
st = kin.state((0, 0, 100))
t = time.time(); [scf.check(st, distances=False) for _ in range(50)]; data["t_col_full_ms"] = (time.time() - t) / 50 * 1e3
t = time.time(); [scf.check(st, distances=True) for _ in range(10)]; data["t_col_full_dist_ms"] = (time.time() - t) / 10 * 1e3
sc.distances_default = False
t = time.time(); res = Rc.reachable_path([(-200, 0, 50), (200, 0, 50)], step=1.0, collision=True); data["t_path_400mm_step1_s"] = time.time() - t
data["path_samples"] = res["samples"]
print("timings", json.dumps(data, indent=1))

# ------------------------------------------------------------------ tilt maps
t = time.time()
tm = R0.tilt_map(radii=(0, 50, 90, 130, 175, 200, 210), heights=(0, 125, 250, 375, 500), az_step=30.0, dir_step=30.0)
data["tilt_map_kin"] = tm
data["t_tilt_map_kin_s"] = time.time() - t
print("kin map", data["t_tilt_map_kin_s"])
t = time.time()
tmc = Rc.tilt_map(radii=(0, 90, 175, 210), heights=(0.3, 30, 250, 500), az_step=45.0, dir_step=45.0, collision=True)
data["tilt_map_col"] = tmc
data["t_tilt_map_col_s"] = time.time() - t
print("col map", data["t_tilt_map_col_s"])

# combined: head tilt + bed tilt (relative tilt tool / bed surface) at the centre, collision with CAD
comb = []
for bt in (0, 15, 30):
    for ht in (0, 15, 30):
        okc = 0
        tot = 0
        for az in range(0, 360, 45):
            a, b = normal_to_ab(rot_tilt(az, bt) @ EZ) if bt else (0.0, 0.0)
            for hz in range(0, 360, 45):
                n = rot_tilt(hz, ht) @ EZ
                for h in (30.0, 150.0):
                    tot += 1
                    okc += Rc.reachable((0, 0, h), n, (a, b), collision=True).ok
        comb.append({"bed_tilt": bt, "head_tilt_rel_bed": ht, "ok_share": okc / tot})
data["combined"] = comb
sc.distances_default = True
(OUT / "analyse_dt1.json").write_text(json.dumps(data, indent=1, default=float), encoding="utf-8")

# ------------------------------------------------------------------ chart: tilt map
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
cols = ["#2F5FB3", "#B07A3B", "#4F7F3A", "#8A3B8F", "#C00000"]
for k, h in enumerate((0, 125, 250, 375, 500)):
    rows = [r for r in tm["rows"] if r["height"] == h]
    axs[0].plot([r["radius"] for r in rows], [r["min"] for r in rows], "-o", color=cols[k], ms=3, label=f"h {h}")
    axs[1].plot([r["radius"] for r in rows], [r["median"] for r in rows], "-o", color=cols[k], ms=3, label=f"h {h}")
rr = np.linspace(0, 210, 211)
for a in axs:
    a.step(rr, [kin.m.target_head_tilt(x) for x in rr], where="post", color="0.3", ls="--", lw=1, label="Soll (kin12)")
    a.axhline(15, color="0.6", ls=":", lw=1, label="Annahme 15 Grad")
    a.set_xlabel("Abstand von der Bettmitte r [mm]")
    a.grid(alpha=0.3)
axs[0].set_title("Kopfneigung in JEDE Richtung (Minimum)")
axs[1].set_title("Kopfneigung, Median ueber die Richtungen")
axs[0].set_ylabel("erreichbare Neigung [Grad]")
axs[1].legend(fontsize=7, ncol=2)
fig.suptitle("D5X-TC DT1: Kopfneigung aus Kinematik (Armwinkel, Gelenkkegel, Wagenhub, Fehlerverstaerkung), Bett flach", fontsize=10)
fig.tight_layout()
fig.savefig(IMG / "DT1_kopfneigung_kinematik.png", dpi=130)
plt.close(fig)

# ------------------------------------------------------------------ pose renderings
def render(state, fname, title, elev=18, azim=-60):
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    meshes = sc.posed_meshes(state, which="hull")
    colors = {"bed": "#2F5FB3", "head": "#B07A3B", "static": "#BBBBBB"}
    fig = plt.figure(figsize=(8, 8))
    ax = fig.add_subplot(projection="3d")
    for name, m in meshes.items():
        if name == "static":
            sel = m.triangles_center
            keep = (np.abs(sel[:, 0]) < 520) & (sel[:, 1] > -480) & (sel[:, 1] < 480) & (sel[:, 2] < 1400) & (sel[:, 2] > -320)
            tris = m.triangles[keep][::3]
            alpha = 0.08
        else:
            tris = m.triangles
            alpha = 0.9
        c = colors.get(name, "#555555" if name.startswith(("arm", "strut")) else "#8E949B")
        ax.add_collection3d(Poly3DCollection(tris, facecolor=c, edgecolor="none", alpha=alpha))
    ax.set_xlim(-500, 500); ax.set_ylim(-500, 500); ax.set_zlim(-350, 1350)
    ax.set_box_aspect((1000, 1000, 1700))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(IMG / fname, dpi=110)
    plt.close(fig)


render(kin.state((0, 0, 150)), "DT1_pose_referenz.png", "Referenzlage (STEP): Duese bei z 150, Bett eben")
a, b = normal_to_ab(rot_tilt(270, 30) @ EZ)
render(kin.state((0, 0, 120), (0, 0, 1), (a, b)), "DT1_pose_bett30_tuer.png", "Bett 30 Grad zur Tuer geneigt, Kopf senkrecht zum Bett (RTCP)")
render(kin.state((0, 0, 120), rot_tilt(90, 35) @ EZ, (0, 0)), "DT1_pose_kopf35.png", "Kopf 35 Grad geneigt (Bettmitte), Bett eben")

# ------------------------------------------------------------------ simulation example
g = (Path(__file__).resolve().parents[1] / "examples" / "beispiel_kippen.gcode").read_text(encoding="utf-8")
sim = simulate(Rc, parse_gcode(g), collision=True)
(OUT / "simulation_beispiel.json").write_text(json.dumps({k: sim[k] for k in ("duration_s", "violations", "ok")} | {"samples": sim["samples"][::5]}, indent=1), encoding="utf-8")
animate(kin, sim, IMG / "DT1_simulation_beispiel.gif", every=max(1, len(sim["samples"]) // 90), fps=12)
print("done", {k: sim[k] for k in ("duration_s", "violations", "ok")})
