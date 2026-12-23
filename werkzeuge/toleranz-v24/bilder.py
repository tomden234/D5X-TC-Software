# Copyright (C) 2026 Hendrik Schuster, Tom Denner
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bilder zu toleranz_v24.py (matplotlib)."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import toleranz_v24 as T

FARBE = ["#257de0", "#f47230", "#00b894"]
TEXT, LEISE, LINIE = "#191919", "#666666", "#e3e3e3"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": TEXT, "axes.labelcolor": LEISE,
                     "xtick.color": LEISE, "ytick.color": LEISE, "axes.edgecolor": LINIE, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titleweight": "bold", "axes.titlelocation": "left"})
KOMMA = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.1f}".replace(".", ","))


def titel(fig, t, u):
    fig.text(0.02, 0.975, t, fontsize=13, weight="bold", va="top")
    fig.text(0.02, 0.925, u, fontsize=10, color=LEISE, va="top")


def masse(E, ziel):
    z = sorted((q for q in E["zeilen"]), key=lambda q: q["wirkung"]["voll"]["xy"] * 100 + q["wirkung"]["keine"]["xy"])
    y = np.arange(len(z))
    fig, ax = plt.subplots(figsize=(10, 8.4))
    fig.subplots_adjust(left=0.47, right=0.95, top=0.84, bottom=0.07)
    for k, name, dy, c in (("keine", "vor dem Kalibrieren", 0.19, FARBE[0]), ("voll", "nach voller Kalibrierung", -0.19, FARBE[1])):
        w = [q["wirkung"][k]["xy"] for q in z]
        ax.barh(y + dy, w, height=0.34, color=c, label=name)
        for yy, v in zip(y + dy, w):
            ax.text(v + 0.008, yy, T.f2(v), va="center", fontsize=8, color=LEISE)
    ax.set_yticks(y, [f"{q['name']}  ({q['ueblich_text']})" for q in z], color=TEXT, fontsize=8.5)
    ax.tick_params(length=0)
    ax.set_ylim(-0.7, len(z) - 0.3)
    ax.xaxis.set_major_formatter(KOMMA)
    ax.set_xlabel("größter Lagefehler seitlich im Druckraum, mm")
    ax.grid(axis="x", color=LINIE, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False)
    titel(fig, "Was die Kalibrierung nicht wegnimmt", "Je Zeile weicht nur dieses eine Maß ab, in Klammern um wie viel. Gerechnet, nichts gemessen.")
    fig.savefig(ziel, dpi=150)
    plt.close(fig)


def aufwaermen(E, T_max, ziel):
    a = E["aufwaermen"]
    fig, ax = plt.subplots(figsize=(9, 5))
    fig.subplots_adjust(left=0.08, right=0.84, top=0.83, bottom=0.12)
    namen = dict(CFK="CFK-Arme", Stahl="Stahl-Arme", Alu="Alu-Arme")
    for k, c in zip(("CFK", "Alu", "Stahl"), FARBE):
        ax.plot(a["zeit"], a[k], color=c, lw=2, solid_capstyle="round")
        ax.plot(a["zeit"][-1], a[k][-1], "o", ms=8, color=c, mec="white", mew=2, clip_on=False)
        ax.text(a["zeit"][-1] + 6, a[k][-1], f"{namen[k]} {T.f2(a[k][-1])}", va="center", fontsize=9)
    ax.axhline(0, color=LEISE, lw=0.8)
    ax.set_xlim(0, 240)
    ax.set_xticks(range(0, 241, 30))
    ax.yaxis.set_major_formatter(KOMMA)
    ax.set_xlabel("Minuten nach dem Einschalten der Kammerheizung")
    ax.set_ylabel("Düse höher (+) oder tiefer (−), mm")
    ax.grid(axis="y", color=LINIE, lw=0.8)
    ax.tick_params(length=0)
    titel(fig, "Der Turm wird viel später warm als die Arme",
          f"Höhe der Düse über der Bettmitte beim Aufheizen von 20 auf {T_max} °C. Zeitkonstanten geschätzt.")
    fig.savefig(ziel, dpi=150)
    plt.close(fig)


def turm(E, M, A, ziel):
    W, dT = A["werkstoffe"], max(A["kammer"]) - 20.0
    fig, ax = plt.subplots(figsize=(7, 6.4))
    fig.subplots_adjust(left=0.12, right=0.95, top=0.76, bottom=0.1)
    for (name, kw), c in zip((("ohne Halt am Mittelring", dict(k_ring=0.0)), ("mit Mittelring (Rechenwert)", dict(k_ring=2000.0)),
                              ("dazu Schiene gleitend, nur mittlere Schraube fest", dict(k_ring=2000.0, schrauben=T.gleitend(W, W["schiene_gleitend"]["vorspannung"] * W["schiene_gleitend"]["mu"])))), FARBE):
        lin, _ = T.biegelinie(M.m, W, dT, **kw)
        z, w = lin[0]
        ax.plot(w, z, color=c, lw=2, label=f"{name}: {T.f2(np.abs(w).max())} mm")
    ax.axvline(0, color=LEISE, lw=0.8)
    ax.axhline(M.m["mittelring_z"], color=LEISE, lw=1.5, dashes=(6, 4))
    ax.text(0.45, M.m["mittelring_z"] + 10, f"Mittelring, z {M.m['mittelring_z']}", ha="left", fontsize=9, color=LEISE)
    ax.xaxis.set_major_formatter(KOMMA)
    ax.set_xlabel("Turm biegt sich vom Bett weg, mm")
    ax.set_ylabel("Höhe z, mm")
    ax.grid(axis="x", color=LINIE, lw=0.8)
    ax.tick_params(length=0)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), frameon=False)
    titel(fig, "Stahlschiene auf Aluprofil biegt den Turm", f"Kammer {max(A['kammer'])} °C, Schiene mit M5 im Abstand 60, blau und orange fest angezogen.")
    fig.savefig(ziel, dpi=150)
    plt.close(fig)


def alle(E, M, A, ordner):
    masse(E, os.path.join(ordner, "01_wirkung_je_mass.png"))
    aufwaermen(E, max(A["kammer"]), os.path.join(ordner, "02_aufwaermen.png"))
    turm(E, M, A, os.path.join(ordner, "03_turm_biegt_sich.png"))
