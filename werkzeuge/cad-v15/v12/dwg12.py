"""D5X-TC v12 - Zeichenhelfer: A3-Blatt (Schriftfeld v12), Ansichten aus dem CAD (gerendert) mit Vektor-Bemassung, Bohrtabellen aus der Geometrie."""
import math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from OCP.BRepAdaptor import BRepAdaptor_Surface
from v3.dwg3 import W, H, PH, DS
from v5 import dwg5 as D5
from v5 import rend5 as R

class Sheet(D5.Sheet):
    def __init__(self, title, number, scale, no, total, subtitle="", line="D5X-TC v12  |  Baugruppe 1: Rahmen und Türme", status="Fertigungsstand v12 – zur Prüfung", date="2026-12-01"):
        self.fig = plt.figure(figsize=(W / 25.4, H / 25.4)); self.ax = ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect("equal"); ax.axis("off")
        ax.add_patch(Rectangle((10, 10), W - 20, H - 20, fill=False, lw=0.8, zorder=95))
        x0, y0, w, h = W - 10 - 150, 10, 150, 26
        ax.add_patch(Rectangle((x0, y0), w, h, fc="white", ec="k", lw=0.6, zorder=90))
        for xx in (x0 + 96, x0 + 122): ax.plot([xx, xx], [y0, y0 + h], color="k", lw=0.3, zorder=91)
        ax.plot([x0, x0 + w], [y0 + 13, y0 + 13], color="k", lw=0.3, zorder=91)
        T = lambda x, y, s, fs=5.5, **k: ax.text(x, y, s, fontsize=fs, zorder=92, va="center", **k)
        T(x0 + 2, y0 + 21.5, title, 8.6, fontweight="bold"); T(x0 + 2, y0 + 16, subtitle, 4.4, color="0.25")
        T(x0 + 2, y0 + 8.5, line, 5.0); T(x0 + 2, y0 + 3.5, status, 5.0, color="#C00000")
        T(x0 + 98, y0 + 19.5, number, 6.5, fontweight="bold"); T(x0 + 98, y0 + 15, "Maßstab " + scale, 4.6)
        T(x0 + 98, y0 + 8.5, date, 5.0); T(x0 + 98, y0 + 3.5, "Maße in mm", 4.6)
        T(x0 + 124, y0 + 19.5, f"Blatt {no} / {total}", 6.5, fontweight="bold"); T(x0 + 124, y0 + 6.5, "A3", 9, color="0.5")

def PM(u, v):
    u = np.asarray(u, float); v = np.asarray(v, float); return np.array([u, v, np.cross(u, v)])
def view(sheet, cx, cy, k, pm, ref, hu, hv, parts, flt=None, label=None, clip=1e9, mono=None, wide=1):
    """Ansicht um den Weltpunkt ref (liegt bei (cx, cy) auf dem Blatt), halbe Ausdehnung hu / hv in Modell-mm.  -> View4"""
    Pm = R.PROJ[pm] if isinstance(pm, str) else np.asarray(pm, float); r = Pm[:2] @ np.asarray(ref, float)
    V = D5.View4(sheet, (cx - r[0] * k, cy - r[1] * k), k, Pm)
    hu = hu if isinstance(hu, tuple) else (-hu, hu); hv = hv if isinstance(hv, tuple) else (-hv, hv)
    V.render(parts, (r[0] + hu[0], r[0] + hu[1], r[1] + hv[0], r[1] + hv[1]), flt, clip, mono, wide=wide)
    if label: sheet.text(cx + hu[0] * k, cy + hv[1] * k + 4.0, label, 6.2, bold=True)
    return V
def single(shape, col="#B9C4D0", fine=True):
    p = dict(name="teil", shape=shape, col=col, alpha=1.0)
    if fine: p["mesh"] = R._mesh_shape(shape, 0.04, 0.12)
    return [p]
def holes(shape, axis=2, tol=1e-3):
    """Bohrungen mit Achse parallel zur Koordinatenachse `axis` -> sortierte Liste (a, b, d) in den beiden anderen Koordinaten."""
    out = {}
    for f in shape.Faces():
        if f.geomType() != "CYLINDER": continue
        c = BRepAdaptor_Surface(f.wrapped).Cylinder(); d = c.Axis().Direction(); dv = (d.X(), d.Y(), d.Z())
        if abs(abs(dv[axis]) - 1.0) > tol: continue
        l = c.Location(); q = [l.X(), l.Y(), l.Z()]; ab = [q[i] for i in range(3) if i != axis]
        k = (round(ab[0], 2), round(ab[1], 2)); out[k] = max(out.get(k, 0.0), round(2 * c.Radius(), 2))
    return sorted(((a, b, d) for (a, b), d in out.items()), key=lambda t: (t[2], t[1], t[0]))
def fmt(v): return f"{v:.1f}".replace(".", ",").replace(",0", "") if abs(v - round(v)) > 0.04 else f"{round(v):d}"
def hole_marks(V, H3, to3, fs=3.4, start=1, color="#C00000", dx=1.2, dy=1.2):
    """Nummerierte Marken an den Bohrungen (H3 = Liste (a, b, d); to3(a, b) -> Weltpunkt)."""
    for i, (a, b, d) in enumerate(H3):
        q = V.p2(to3(a, b)); V.ax.add_patch(Circle(q, max(d / 2 * V.k, 0.35), fc="none", ec=color, lw=0.3, zorder=70)); V.ax.text(q[0] + dx, q[1] + dy, str(start + i), fontsize=fs, color=color, zorder=71)
def hole_table(sheet, x, y, H3, start=1, cols=1, names=("X", "Y"), fs=3.7, rh=3.0, note=None):
    n = len(H3); per = int(math.ceil(n / cols)); yy = y
    for c in range(cols):
        rows = [(start + i, fmt(H3[i][0]), fmt(H3[i][1]), "Ø " + fmt(H3[i][2]) + (note(H3[i][2]) if note else "")) for i in range(c * per, min(n, (c + 1) * per))]
        yy = min(yy, sheet.table(x + c * 46.5, y, (7, 12, 12, 15), rows, header=("Nr.", names[0], names[1], "Bohrung"), fs=fs, rh=rh, align=("right", "right", "right", "left")))
    return yy
def extent_dims(V, lo, hi, off=6.0, fs=4.2):
    """Gesamtmasse einer Ansicht aus zwei Weltpunkten (unten links / oben rechts in der Ansicht)."""
    a = V.uv(lo)[0]; b = V.uv(hi)[0]
    V.dim((a[0], a[1]), (b[0], a[1]), -off, "h", fs=fs); V.dim((b[0], a[1]), (b[0], b[1]), off, "v", fs=fs)
