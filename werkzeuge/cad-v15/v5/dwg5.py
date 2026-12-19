"""Zeichenhelfer v5: A3-Blatt, Ansichten aus dem CAD-Zwilling (gerendert) mit Vektor-Bemassung."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from v3.dwg3 import View, PH, DS, W, H
from . import rend5 as rend4

PX_PER_MM = 9.0


class Sheet:
    def __init__(self, title, number, scale, no, total, subtitle="", status="Entwurf v5 – zur Rückmeldung", date="2026-11-29"):
        self.fig = plt.figure(figsize=(W / 25.4, H / 25.4))
        self.ax = ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect("equal"); ax.axis("off")
        ax.add_patch(Rectangle((10, 10), W - 20, H - 20, fill=False, lw=0.8, zorder=95))
        x0, y0, w, h = W - 10 - 150, 10, 150, 26
        ax.add_patch(Rectangle((x0, y0), w, h, fc="white", ec="k", lw=0.6, zorder=90))
        for xx in (x0 + 96, x0 + 122): ax.plot([xx, xx], [y0, y0 + h], color="k", lw=0.3, zorder=91)
        ax.plot([x0, x0 + w], [y0 + 13, y0 + 13], color="k", lw=0.3, zorder=91)
        T = lambda x, y, s, fs=5.5, **k: ax.text(x, y, s, fontsize=fs, zorder=92, va="center", **k)
        T(x0 + 2, y0 + 21.5, title, 9.0, fontweight="bold"); T(x0 + 2, y0 + 16, subtitle, 4.4, color="0.25")
        T(x0 + 2, y0 + 8.5, "D5X-TC v5  |  Hexapod-Delta-Toolchanger, Dreieck zentriert, freie Schlauchbögen", 5.0)
        T(x0 + 2, y0 + 3.5, status, 5.0, color="#C00000")
        T(x0 + 98, y0 + 19.5, number, 6.5, fontweight="bold"); T(x0 + 98, y0 + 15, "Maßstab " + scale, 4.6)
        T(x0 + 98, y0 + 8.5, date, 5.0); T(x0 + 98, y0 + 3.5, "Maße in mm", 4.6)
        T(x0 + 124, y0 + 19.5, f"Blatt {no} / {total}", 6.5, fontweight="bold"); T(x0 + 124, y0 + 6.5, "A3", 9, color="0.5")

    def text(self, x, y, s, fs=5.0, bold=False, color="k", ha="left", va="center", rot=0, z=60):
        return self.ax.text(x, y, s, fontsize=fs, fontweight="bold" if bold else "normal", color=color, ha=ha, va=va, rotation=rot, zorder=z)

    def table(self, x, y, colw, rows, header=None, fs=4.6, rh=3.8, bold_first=False, align=None, fills=None):
        ax = self.ax; wt = sum(colw); yy = y
        allrows = ([header] if header else []) + list(rows)
        for i, r in enumerate(allrows):
            hd = header is not None and i == 0
            hh = rh * (max(str(c).count("\n") for c in r) + 1)
            fc = "#D9E2F3" if hd else (fills[i - (1 if header else 0)] if fills else "white")
            ax.add_patch(Rectangle((x, yy - hh), wt, hh, fc=fc or "white", ec="0.45", lw=0.25, zorder=50))
            xx = x
            for j, c in enumerate(r):
                al = (align[j] if align else "left")
                ax.text(xx + 1.0 if al == "left" else xx + colw[j] - 1.0, yy - hh / 2, str(c), fontsize=fs, ha=al, va="center", zorder=51, linespacing=1.15,
                        fontweight="bold" if (hd or (bold_first and j == 0)) else "normal")
                if j: ax.plot([xx, xx], [yy - hh, yy], color="0.6", lw=0.2, zorder=51)
                xx += colw[j]
            yy -= hh
        return yy

    def note(self, x, y, lines, title=None, fs=4.6, lh=3.3, color="k"):
        if title: self.text(x, y, title, fs + 1.4, bold=True); y -= lh * 1.5
        for ln in lines: self.text(x, y, ln, fs, color=color); y -= lh
        return y

    def save(self, pdf, png=None):
        pdf.savefig(self.fig, dpi=230)
        if png: self.fig.savefig(png, dpi=105)
        plt.close(self.fig)


class View4(View):
    """Ansicht mit beliebiger Projektion (Matrix: Zeilen u, v, Tiefe)."""
    def __init__(self, sheet, origin, k, proj, label=None, label_xy=None):
        self.Pm = rend4.PROJ[proj] if isinstance(proj, str) else np.asarray(proj, float)
        super().__init__(sheet, origin, k, "top", label, label_xy)

    def uv(self, P):
        P = np.atleast_2d(np.asarray(P, float))
        if P.shape[1] == 2: return P
        return P @ self.Pm[:2].T

    def render(self, parts, bounds, flt=None, clip=1e9, mono=None, z=5, wide=1, alpha=1.0):
        """bounds (u0, u1, v0, v1) in Modell-mm um den Ansichts-Ursprung."""
        img = rend4.render(parts, self.Pm, bounds, PX_PER_MM * self.k, flt, clip, mono, wide=wide)
        u0, u1, v0, v1 = bounds
        self.ax.imshow(img, extent=(self.o[0] + u0 * self.k, self.o[0] + u1 * self.k, self.o[1] + v0 * self.k, self.o[1] + v1 * self.k), zorder=z, interpolation="none", alpha=alpha)
        self.ax.set_xlim(0, W); self.ax.set_ylim(0, H)
        return img
