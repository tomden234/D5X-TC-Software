"""Kleine Zeichenbibliothek v3 (A3 quer, mm): Blatt mit Schriftfeld, Ansichten mit Maler-Algorithmus, Masse, Tabellen."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle, Circle, FancyArrowPatch
from scipy.spatial import ConvexHull

W, H = 420.0, 297.0
plt.rcParams["font.family"] = "DejaVu Sans"
PH = (0, (7, 2, 1.5, 2))     # Phantomlinie
DS = (0, (4, 1.6))           # Strichlinie


class Sheet:
    def __init__(self, title, number, scale, no, total, subtitle="", status="Entwurf v3 – zur Rückmeldung", date="2026-11-29"):
        self.fig = plt.figure(figsize=(W / 25.4, H / 25.4))
        self.ax = ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect("equal"); ax.axis("off")
        ax.add_patch(Rectangle((10, 10), W - 20, H - 20, fill=False, lw=0.8))
        x0, y0, w, h = W - 10 - 150, 10, 150, 26
        ax.add_patch(Rectangle((x0, y0), w, h, fc="white", ec="k", lw=0.6, zorder=90))
        for xx in (x0 + 96, x0 + 122):
            ax.plot([xx, xx], [y0, y0 + h], color="k", lw=0.3, zorder=91)
        ax.plot([x0, x0 + w], [y0 + 13, y0 + 13], color="k", lw=0.3, zorder=91)
        T = lambda x, y, s, fs=5.5, **k: ax.text(x, y, s, fontsize=fs, zorder=92, va="center", **k)
        T(x0 + 2, y0 + 21.5, title, 9.0, fontweight="bold")
        T(x0 + 2, y0 + 16, subtitle, 4.6, color="0.25")
        T(x0 + 2, y0 + 8.5, "D5X-TC v3  |  Hexapod-Delta-Toolchanger (INDX mittig, Infinity Bed 3-PRS)", 5.0)
        T(x0 + 2, y0 + 3.5, status, 5.0, color="#C00000")
        T(x0 + 98, y0 + 19.5, number, 6.5, fontweight="bold"); T(x0 + 98, y0 + 15, "Maßstab " + scale, 4.8)
        T(x0 + 98, y0 + 8.5, date, 5.0); T(x0 + 98, y0 + 3.5, "Maße in mm", 4.6)
        T(x0 + 124, y0 + 19.5, f"Blatt {no} / {total}", 6.5, fontweight="bold"); T(x0 + 124, y0 + 6.5, "A3", 9, color="0.5")
        self.no = no

    def text(self, x, y, s, fs=5.0, bold=False, color="k", ha="left", va="center", rot=0, z=60):
        return self.ax.text(x, y, s, fontsize=fs, fontweight="bold" if bold else "normal", color=color, ha=ha, va=va,
                            rotation=rot, zorder=z)

    def table(self, x, y, colw, rows, header=None, fs=4.6, rh=3.8, bold_first=False, align=None, fills=None):
        ax = self.ax; wt = sum(colw); yy = y
        allrows = ([header] if header else []) + list(rows)
        for i, r in enumerate(allrows):
            hd = header is not None and i == 0
            nl = max(str(c).count("\n") for c in r) + 1
            hh = rh * nl
            fc = "#D9E2F3" if hd else (fills[i - (1 if header else 0)] if fills else "white")
            ax.add_patch(Rectangle((x, yy - hh), wt, hh, fc=fc or "white", ec="0.45", lw=0.25, zorder=50))
            xx = x
            for j, c in enumerate(r):
                al = (align[j] if align else "left")
                tx = xx + 1.0 if al == "left" else xx + colw[j] - 1.0
                ax.text(tx, yy - hh / 2, str(c), fontsize=fs, ha=al, va="center", zorder=51, linespacing=1.15,
                        fontweight="bold" if (hd or (bold_first and j == 0)) else "normal")
                if j:
                    ax.plot([xx, xx], [yy - hh, yy], color="0.6", lw=0.2, zorder=51)
                xx += colw[j]
            yy -= hh
        return yy

    def note(self, x, y, lines, title=None, fs=4.6, lh=3.3, color="k"):
        if title:
            self.text(x, y, title, fs + 1.4, bold=True); y -= lh * 1.5
        for ln in lines:
            self.text(x, y, ln, fs, color=color); y -= lh
        return y

    def save(self, pdf, png=None):
        pdf.savefig(self.fig)
        if png:
            self.fig.savefig(png, dpi=110)
        plt.close(self.fig)


class View:
    """Orthogonale Ansicht.  front: (x, z) Blick nach +Y | left: (-y, z) Blick nach +X | top: (x, y) Blick nach -Z."""
    def __init__(self, sheet, origin, k, proj, label=None, label_xy=None, clip=None):
        self.s, self.ax, self.o, self.k, self.proj = sheet, sheet.ax, np.asarray(origin, float), k, proj
        self.clip = Rectangle((clip[0], clip[1]), clip[2] - clip[0], clip[3] - clip[1], transform=sheet.ax.transData) if clip else None
        if label:
            sheet.text(label_xy[0], label_xy[1], label, 6.6, bold=True)

    def uv(self, P):
        P = np.atleast_2d(np.asarray(P, float))
        if P.shape[1] == 2:
            return P
        if self.proj == "front": return P[:, [0, 2]]
        if self.proj == "left": return np.column_stack([-P[:, 1], P[:, 2]])
        return P[:, [0, 1]]

    def depth(self, P):
        P = np.atleast_2d(P)
        if self.proj == "front": return -P[:, 1].mean()       # groesseres y = weiter weg -> zuerst
        if self.proj == "left": return -P[:, 0].mean()
        return P[:, 2].mean()

    def p2(self, P):
        return self.o + self.uv(P)[0] * self.k

    def P2(self, P):
        return self.o + self.uv(P) * self.k

    def _add(self, patch):
        self.ax.add_patch(patch)
        if self.clip is not None: patch.set_clip_path(self.clip)
        return patch

    def poly(self, P, fc="white", ec="k", lw=0.3, ls="-", z=20, alpha=1.0, hull=True, close=True):
        Q = self.P2(P)
        if hull and len(Q) > 3:
            try: Q = Q[ConvexHull(Q).vertices]
            except Exception: pass
        return self._add(Polygon(Q, closed=close, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z, alpha=alpha, joinstyle="round"))

    def line(self, P, color="k", lw=0.4, ls="-", z=40):
        Q = self.P2(P)
        ln, = self.ax.plot(Q[:, 0], Q[:, 1], color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="round")
        if self.clip is not None: ln.set_clip_path(self.clip)
        return ln

    def circle(self, c, r, fc="none", ec="k", lw=0.3, ls="-", z=40):
        return self._add(Circle(self.p2(c), r * self.k, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))

    def cross(self, c, r=3.0, z=45):
        c = self.uv(c)[0]
        self.line([(c[0] - r, c[1]), (c[0] + r, c[1])], lw=0.25, z=z); self.line([(c[0], c[1] - r), (c[0], c[1] + r)], lw=0.25, z=z)

    def scene(self, items, flt=None, z0=10, mono=None, lw=None, phantom=False):
        its = [it for it in items if (flt is None or flt(it))]
        its.sort(key=lambda it: self.depth(it["pts"]))
        for n, it in enumerate(its):
            z = z0 + n * 0.01
            if it["kind"] == "line":
                self.line(it["pts"], color=("0.45" if phantom else it.get("color", "k")), lw=it.get("lw", 0.6) * (0.6 if phantom else 1),
                          ls=PH if phantom else it.get("ls", "-"), z=z)
            else:
                fc = "none" if phantom else (mono or it.get("fc", "white"))
                self.poly(it["pts"], fc=fc, ec="0.45" if phantom else it.get("ec", "k"), lw=lw or it.get("lw", 0.25),
                          ls=PH if phantom else "-", z=z, alpha=it.get("alpha", 1.0))

    def label(self, P, s, fs=4.4, dx=0.0, dy=0.0, color="k", ha="center", va="center", bold=False, rot=0):
        q = self.p2(P)
        t = self.s.text(q[0] + dx, q[1] + dy, s, fs, bold=bold, color=color, ha=ha, va=va, rot=rot, z=70)
        return t

    def leader(self, P, dx, dy, s, fs=4.3, color="k", bold=False):
        q = self.p2(P)
        self.ax.annotate(s, xy=q, xytext=(q[0] + dx, q[1] + dy), fontsize=fs, color=color, zorder=72, va="center",
                         fontweight="bold" if bold else "normal", ha="left" if dx >= 0 else "right",
                         arrowprops=dict(arrowstyle="-|>", lw=0.3, color=color, mutation_scale=4, shrinkA=0.5, shrinkB=0))

    def dim(self, A, B, off, orient="h", text=None, fs=4.4, color="k", suffix=""):
        a, b = self.p2(A), self.p2(B)
        if orient == "h":
            y = (max(a[1], b[1]) + off) if off > 0 else (min(a[1], b[1]) + off)
            p, q = (a[0], y), (b[0], y)
            ext = [((a[0], a[1]), (a[0], y + np.sign(off))), ((b[0], b[1]), (b[0], y + np.sign(off)))]
            val = abs(b[0] - a[0]) / self.k
            tp, rot, ha, va = ((a[0] + b[0]) / 2, y + 0.6), 0, "center", "bottom"
        else:
            x = (max(a[0], b[0]) + off) if off > 0 else (min(a[0], b[0]) + off)
            p, q = (x, a[1]), (x, b[1])
            ext = [((a[0], a[1]), (x + np.sign(off), a[1])), ((b[0], b[1]), (x + np.sign(off), b[1]))]
            val = abs(b[1] - a[1]) / self.k
            tp, rot, ha, va = (x - 0.6, (a[1] + b[1]) / 2), 90, "right", "center"
        for e0, e1 in ext:
            self.ax.plot([e0[0], e1[0]], [e0[1], e1[1]], color=color, lw=0.18, zorder=65)
        self.ax.add_patch(FancyArrowPatch(p, q, arrowstyle="<|-|>", mutation_scale=3.2, lw=0.25, color=color, zorder=66, shrinkA=0, shrinkB=0))
        s = text if text is not None else (f"{val:.0f}" if abs(val - round(val)) < 0.05 else f"{val:.1f}".replace(".", ","))
        self.ax.text(tp[0], tp[1], s + suffix, fontsize=fs, ha=ha, va=va, rotation=rot, color=color, zorder=67,
                     bbox=dict(fc="white", ec="none", pad=0.15, alpha=0.8))

    def zlevel(self, z, u0, u1, txt, fs=4.2, color="0.3", side="right"):
        self.line([(u0, z), (u1, z)], color=color, lw=0.25, ls=PH, z=64)
        if side == "right": self.label((u1, z), " " + txt, fs=fs, ha="left", color=color)
        else: self.label((u0, z), txt + " ", fs=fs, ha="right", color=color)

    def balloon(self, P, dx, dy, n, fs=5.0, color="#C00000"):
        q = self.p2(P); c = (q[0] + dx, q[1] + dy)
        self.ax.plot([q[0], c[0]], [q[1], c[1]], color=color, lw=0.3, zorder=74)
        self.ax.add_patch(Circle(q, 0.5, fc=color, ec="none", zorder=75))
        self.ax.add_patch(Circle(c, 2.6, fc="white", ec=color, lw=0.5, zorder=75))
        self.ax.text(c[0], c[1], str(n), fontsize=fs, ha="center", va="center", zorder=76, color=color, fontweight="bold")
