# D5XSlicer (D5X-TC) - images of the 5-axis analysis (AP7 report) from d5x_fiveaxis_cli + digital twin.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
    python make_ap7_images.py --cli <d5x_fiveaxis_cli.exe> --out <folder> [--twin http://127.0.0.1:8765]
                              [--machine resources/d5x/machine/d5x_machine.json]

Creates the sample parts, analyses them (with the twin if given) and writes PNG images plus the
I5 reports (JSON) into <folder>. Needs numpy and matplotlib.
"""
import argparse
import json
import math
import struct
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

# reference palette of the dataviz method (validated categorical / sequential / status steps)
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BED_C, HEAD_C = "#257de0", "#f47230"  # categorical slots 1 and 2
STATUS = {"green": "#0aac23", "yellow": "#fbb315", "red": "#dc3c3d"}
LEVEL_DE = {"green": "grün: machbar", "yellow": "gelb: machbar mit Hinweisen", "red": "rot: nicht machbar (0° + Stützen)"}
SEQ = LinearSegmentedColormap.from_list("seq_blue", ["#eef5fe", "#b6d5f8", "#6aabf1", "#257de0", "#1757ac", "#0e3d7e"])
plt.rcParams.update({"font.size": 9, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.titlecolor": INK, "axes.titlesize": 10})

SAMPLES = ["ledge", "wedge55", "yfork", "mushroom", "ledge_edge", "box"]
TITLE = {"ledge": "Kragarm (90°-Unterseite)", "wedge55": "Keil 55°", "yfork": "Gabel (2 × 60° gegenläufig)",
         "mushroom": "Pilz (60° rundum)", "ledge_edge": "Kragarm am Bettrand (r ≈ 165 mm)", "box": "Würfel (kein Überhang)"}


def load_stl(path):
    data = Path(path).read_bytes()
    n = struct.unpack("<I", data[80:84])[0]
    tri = np.frombuffer(data[84:84 + 50 * n], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    return tri["v"].astype(float)


def rot_tilt(az, tilt):
    a, z = math.radians(tilt), math.radians(az)
    k = np.array([-math.sin(z), math.cos(z), 0.0])
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def run(cli, args):
    r = subprocess.run([str(cli)] + [str(a) for a in args], capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        raise SystemExit(r.stderr)
    return r.stderr.strip()


def style(ax):
    ax.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def draw_mesh3d(ax, tris, angles, thr, title, elev=-22):
    angles = np.array(angles, dtype=float)
    angles[tris[:, :, 2].max(axis=1) < tris[:, :, 2].min() + 0.05] = 0.0  # resting on the plate: no overhang
    cols = SEQ(np.clip(angles / 90.0, 0, 1))
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    light = np.array([-0.4, -0.6, -0.7 if elev < 0 else 0.7])
    light /= np.linalg.norm(light)
    shade = 0.62 + 0.38 * np.abs(n @ light)
    cols[:, :3] *= shade[:, None]
    pc = Poly3DCollection(tris, facecolors=cols, edgecolors=(0, 0, 0, 0.10), linewidths=0.2)
    ax.add_collection3d(pc)
    lo, hi = tris.reshape(-1, 3).min(0), tris.reshape(-1, 3).max(0)
    c, r = (lo + hi) / 2, (hi - lo).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r)
    ax.set_ylim(c[1] - r, c[1] + r)
    ax.set_zlim(0, 2 * r)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=elev, azim=-60)
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    ax.set_zlabel("z [mm]")
    ax.set_title(title)
    for a in (ax.xaxis, ax.yaxis, ax.zaxis):
        a.pane.set_facecolor((1, 1, 1, 0))
        a.pane.set_edgecolor(GRID)


def colorbar(fig, ax, thr):
    sm = plt.cm.ScalarMappable(cmap=SEQ, norm=plt.Normalize(0, 90))
    cb = fig.colorbar(sm, ax=ax, shrink=0.6, pad=0.16)
    cb.set_label("Überhangwinkel [°] (0 = senkrecht, 90 = Decke)")
    cb.ax.yaxis.set_label_position("left")
    cb.ax.axhline(thr, color=INK, lw=1.2)
    cb.ax.text(3.2, thr, f"Grenze {thr:g}°", va="center", fontsize=8, color=INK, transform=cb.ax.get_yaxis_transform())


def plan_panel(ax, rep):
    segs = rep["tilt_plan"]["segments"]
    for s in segs:
        z0, z1 = s["z_from_mm"], s["z_to_mm"]
        bed, head = s["pose"]["bed_tilt_deg"], s["pose"]["P"]
        h = max(z1 - z0, 0.4)
        ax.barh(z0, bed, height=h, align="edge", color=BED_C, edgecolor="white", linewidth=2)
        ax.barh(z0, head, left=bed, height=h, align="edge", color=HEAD_C, edgecolor="white", linewidth=2)
        lvl = s.get("verdict", {}).get("level", "yellow")
        ax.add_patch(plt.Rectangle((-2.4, z0), 1.8, h, color=STATUS[lvl], clip_on=False))
        txt = f"θ {s['build_direction']['theta_deg']:.0f}°  A {s['pose']['A']:.1f} B {s['pose']['B']:.1f} P {s['pose']['P']:.1f} Q {s['pose']['Q']:.0f}"
        if s["supports_needed"]:
            txt += f"\nRest {s['residual_area_mm2']:.0f} mm² → Stützen"
        ax.text(bed + head + 1.5, z0 + h / 2, txt, va="center", fontsize=7.5, color=INK)
    ax.set_xlim(0, 75)
    ax.set_xlabel("Neigung der Aufbaurichtung [°]  (blau Bett, orange Kopf; Streifen links = Urteil je Abschnitt)")
    ax.set_ylabel("Höhe z [mm]")
    ax.set_title("Kippwinkel je Abschnitt (Bett zuerst, R1-F9)")
    ax.tick_params(axis="y", pad=16)
    ax.axvline(30, color=INK2, lw=0.8, ls="--")
    ax.text(30.5, ax.get_ylim()[1] if segs else 1, "Bettgrenze 30°", fontsize=7, color=INK2, va="top")
    style(ax)


def verdict_text(ax, rep):
    f = rep["feasibility"]
    lvl = f["level"]
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0.82), 0.06, 0.12, color=STATUS[lvl], transform=ax.transAxes))
    tw = "mit Twin geprüft" if f["checked_with_twin"] else "nicht mit Twin geprüft"
    ax.text(0.09, 0.88, f"Urteil {LEVEL_DE[lvl]} ({tw})", transform=ax.transAxes, va="center", fontsize=10, color=INK, weight="bold")
    lines = []
    for r in f["reasons"][:7]:
        lines.append(f"[{r['severity']}] {r['code']} ×{r['count']} ({r['detail']})")
    ov = rep["overhang"]
    lines.insert(0, f"Überhang kritisch {ov['area_critical_mm2']:.0f} mm², nach Kippen {ov.get('area_residual_after_tilt_mm2', 0):.0f} mm², "
                    f"{len(rep['tilt_plan']['segments'])} Abschnitte, {rep['tilt_plan']['tilt_changes']} Kippwechsel")
    if f["checked_with_twin"]:
        lines.insert(1, f"Twin {f['twin']['version']} ({f['requests']} Anfragen, {f['duration_s']:.0f} s), Kollision CAD + gedrucktes Teil")
    ax.text(0.0, 0.72, "\n".join(lines), transform=ax.transAxes, va="top", fontsize=7.8, color=INK, family="monospace")


def sample_figure(name, rep, tris, out):
    ov = rep["overhang"]
    fig = plt.figure(figsize=(13.5, 6.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.0, 1.25], height_ratios=[2.2, 1])
    ax3 = fig.add_subplot(gs[:, 0], projection="3d")
    draw_mesh3d(ax3, tris, ov["triangle_angles_deg"], ov["threshold_deg"], f"{TITLE.get(name, name)}: Überhanganalyse")
    colorbar(fig, ax3, ov["threshold_deg"])
    plan_panel(fig.add_subplot(gs[0, 1]), rep)
    verdict_text(fig.add_subplot(gs[1, 1]), rep)
    fig.suptitle(f"AP7 Reiter „5 Achsen“ – {TITLE.get(name, name)}", x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def side_view(ax, tris, seg, kf, span):
    az = seg["pose"]["bed_azimuth_deg"] if seg["pose"]["bed_tilt_deg"] > 1e-6 else seg["pose"]["Q"]
    R = rot_tilt(seg["pose"]["bed_azimuth_deg"], seg["pose"]["bed_tilt_deg"])
    hor = np.array([math.cos(math.radians(az)), math.sin(math.radians(az)), 0.0])

    def proj(p):
        w = np.asarray(p) @ R.T
        return np.stack([w @ hor, w[..., 2]], -1)

    d = np.array(seg["build_direction"]["vector"])
    tcp = np.array(kf["tcp_bed"])
    P = proj(tris)
    below = (tris @ d).max(axis=1) <= d @ tcp
    ax.add_collection(PolyCollection(P[~below], facecolors="#d9d9d9", edgecolors="none"))
    ax.add_collection(PolyCollection(P[below], facecolors="#9dc8f7", edgecolors="none"))
    rb = 0.75 * span
    b = proj(np.array([-rb * hor, rb * hor]))
    ax.plot(b[:, 0], b[:, 1], color=INK2, lw=3, solid_capstyle="butt")
    t = proj(tcp)
    ax_w = R @ d
    a2 = np.array([ax_w @ hor, ax_w[2]])
    a2 /= np.linalg.norm(a2)
    n2 = np.array([-a2[1], a2[0]])
    col = "#9c9c9c" if not kf["checked"] else (STATUS["green"] if kf["ok"] else STATUS["red"])
    body = np.array([t + 6 * a2 + 18 * n2, t + 6 * a2 - 18 * n2, t + 70 * a2 - 18 * n2, t + 70 * a2 + 18 * n2])
    ax.fill(body[:, 0], body[:, 1], color=col, alpha=0.35, lw=0)
    ax.plot(*np.vstack([body, body[:1]]).T, color=col, lw=1.4)
    ax.plot([t[0], (t + 6 * a2)[0]], [t[1], (t + 6 * a2)[1]], color=col, lw=2.5)
    ax.set_aspect("equal")
    ax.set_xlim(-span, span)
    ax.set_ylim(-0.45 * span, 1.6 * span)
    ax.axis("off")
    lab = f"z {kf['z_mm']:.1f}  Abschnitt {kf['segment']}\nA {kf['A']:.1f} B {kf['B']:.1f} P {kf['P']:.1f}"
    if "twin" in kf:
        lab += f"\nTwin: Kopf {kf['twin']['head_tilt_deg']:.1f}°"
    if kf["codes"]:
        lab += "\n" + ", ".join(kf["codes"])
    ax.text(0.02, 0.98, lab, transform=ax.transAxes, va="top", fontsize=7, color=INK)


def filmstrip(name, rep, tris, out):
    kfs = rep["animation"]["keyframes"]
    if len(kfs) > 8:
        idx = np.linspace(0, len(kfs) - 1, 8).round().astype(int)
        kfs = [kfs[i] for i in idx]
    lo, hi = tris.reshape(-1, 3).min(0), tris.reshape(-1, 3).max(0)
    span = max(float((hi - lo).max()), 40.0) * 1.1
    fig, axes = plt.subplots(1, len(kfs), figsize=(2.3 * len(kfs) + 0.5, 3.6))
    axes = np.atleast_1d(axes)
    for ax, kf in zip(axes, kfs):
        side_view(ax, tris, rep["tilt_plan"]["segments"][kf["segment"]], kf, span)
    fig.suptitle(f"Vorschau (Seitenansicht in der Kippebene) – {TITLE.get(name, name)}: Bett grau, Teil (blau = schon gedruckt), "
                 f"Kopf grün = Twin ok, rot = Twin meldet Problem, grau = ungeprüft", x=0.01, ha="left", fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def limits_figure(machine, out):
    m = json.loads(Path(machine).read_text(encoding="utf-8"))
    bands = m["hexapod"]["target_head_tilt"]
    bed_max = m["bed"]["tilt_max"]

    def head(r):
        for i, b in enumerate(bands):
            if (r < b["r_max"]) if i == 0 else (r <= b["r_max"]):
                return b["tilt"]
        return 0.0

    def plate(h):
        return 9 + 21 * h / 24 if h < 24 else 1e9

    r = np.linspace(0, 210, 421)
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    cols = ["#9dc8f7", "#519ced", "#257de0", "#1757ac", "#0e3d7e"]
    for c, h in zip(cols, (0, 8, 16, 30, 150)):
        rw = r + h * math.sin(math.radians(bed_max)) + 28.0
        y = [min(plate(h), bed_max + head(x)) for x in rw]
        ax.step(r, y, where="post", color=c, lw=2, label=f"h = {h} mm")
    ax.axhline(bed_max, color=INK2, lw=0.8, ls="--")
    ax.text(2, bed_max + 1, "Bett allein (30°)", fontsize=8, color=INK2)
    ax.set_xlim(0, 210)
    ax.set_ylim(0, 70)
    ax.set_xlabel("Abstand vom Bettmittelpunkt r [mm] (Bettkoordinaten)")
    ax.set_ylabel("größte Neigung der Aufbaurichtung [°]")
    ax.set_title("Vorprüfung im Slicer: Bett 30° + Kopf nach CAD-Soll (DT1-F9) + INDX-Plattenregel (Annahme);\n"
                 "Weltradius konservativ r + h·sin30° + 28 mm Bettmitten-Wanderung. Das genaue Urteil kommt vom Twin.", fontsize=9)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    style(ax)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def orient_figure(before_rep, after_rep, tris_b, tris_a, out):
    fig = plt.figure(figsize=(11, 4.8))
    for i, (rep, tris, lab) in enumerate(((before_rep, tris_b, "vorher"), (after_rep, tris_a, "nachher (automatisch, normal)"))):
        ax = fig.add_subplot(1, 2, i + 1, projection="3d")
        ov = rep["overhang"]
        draw_mesh3d(ax, tris, ov["triangle_angles_deg"], ov["threshold_deg"],
                    f"Pilz {lab}: kritischer Überhang {ov['area_critical_mm2']:.0f} mm²", elev=-22 if i == 0 else 22)
    o = after_rep["object"]["orientation"]
    fig.suptitle(f"Automatisches Orientieren (E9): Kappe auf die Platte; Score {o['before']['score']:.3f} → {o['after']['score']:.3f}, "
                 f"rückgängig über die inverse Drehung", x=0.01, ha="left", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def overview_figure(reps, out):
    fig, ax = plt.subplots(figsize=(12, 0.32 * len(reps) + 0.8))
    ax.axis("off")
    rows = []
    colours = []
    for name, rep in reps.items():
        f = rep["feasibility"]
        t = rep["tilt_plan"]
        codes = ", ".join(sorted({r["code"] for r in f["reasons"] if r["severity"] != "info"})) or "–"
        rows.append([TITLE.get(name, name), LEVEL_DE[f["level"]], f"{rep['overhang']['area_critical_mm2']:.0f}",
                     f"{rep['overhang'].get('area_residual_after_tilt_mm2', 0):.0f}", str(len(t["segments"])),
                     f"{t['max_bed_tilt_deg']:.0f} / {t['max_head_tilt_deg']:.0f}", codes])
        colours.append(["white", STATUS[f["level"]] + "55", "white", "white", "white", "white", "white"])
    tb = ax.table(cellText=rows, cellColours=colours,
                  colLabels=["Teil", "Urteil", "kritisch mm²", "Rest mm²", "Abschnitte", "Bett/Kopf max °", "Gründe (Warnung/Fehler)"],
                  loc="center", cellLoc="left", colLoc="left")
    tb.auto_set_font_size(False)
    tb.set_fontsize(8)
    tb.scale(1, 1.5)
    for (r, c), cell in tb.get_celld().items():
        cell.set_edgecolor(GRID)
        if r == 0:
            cell.set_text_props(weight="bold", color=INK)
    tb.auto_set_column_width(list(range(7)))
    ax.set_title("Machbarkeitsurteil der Beispielteile (Twin-Prüfung, Qualität 0,5)", loc="left", color=INK)
    fig.savefig(out, dpi=130, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cli", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--twin", default=None)
    ap.add_argument("--machine", default=str(Path(__file__).resolve().parents[4] / "resources" / "d5x" / "machine" / "d5x_machine.json"))
    ap.add_argument("--quality", default="0.5")
    ap.add_argument("--reuse", action="store_true", help="reuse existing reports in <out>/daten (only redraw)")
    a = ap.parse_args()
    a.cli = str(Path(a.cli).resolve())
    out = Path(a.out)
    (out / "daten").mkdir(parents=True, exist_ok=True)
    reps = {}
    for s in SAMPLES:
        stl = out / "daten" / f"{s}.stl"
        js = out / "daten" / f"{s}_i5.json"
        run(a.cli, ["make-sample", s, stl])
        args = ["analyse", stl, "--out", js, "--machine", a.machine, "--with-faces", "--quality", a.quality, "--name", s,
                "--created", "2026-12-03T00:00:00Z"]
        if a.twin:
            args += ["--twin", a.twin]
        if not (a.reuse and js.is_file()):
            print(run(a.cli, args))
        rep = json.loads(js.read_text(encoding="utf-8"))
        reps[s] = rep
        tris = load_stl(stl)
        if s != "box":
            sample_figure(s, rep, tris, out / f"AP7_analyse_{s}.png")
        if s in ("ledge", "yfork", "wedge55"):
            filmstrip(s, rep, tris, out / f"AP7_vorschau_{s}.png")
    # orientation (normal) of the mushroom
    stl = out / "daten" / "mushroom.stl"
    js = out / "daten" / "mushroom_orient_i5.json"
    mesh_after = out / "daten" / "mushroom_oriented.stl"
    if not (a.reuse and js.is_file() and mesh_after.is_file()):
        print(run(a.cli, ["analyse", stl, "--out", js, "--machine", a.machine, "--with-faces", "--orient", "normal", "--save-mesh",
                          mesh_after, "--created", "2026-12-03T00:00:00Z"]))
    orient_figure(reps["mushroom"], json.loads(js.read_text(encoding="utf-8")), load_stl(stl), load_stl(mesh_after),
                  out / "AP7_orientierung_pilz.png")
    limits_figure(a.machine, out / "AP7_grenzen_vorpruefung.png")
    overview_figure(reps, out / "AP7_urteil_uebersicht.png")


if __name__ == "__main__":
    main()
