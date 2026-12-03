# SPDX-License-Identifier: AGPL-3.0-or-later
# D5XSlicer (D5X-TC) - printer hub (AP2): draws the flow diagrams for the AP2 report (PNG, matplotlib).
"""python make_diagram.py <output folder>  ->  AP2_ablauf_bewegung.png, AP2_architektur.png"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

PETROL = "#0f7c80"
ORANGE = "#e2711d"
GREY = "#5b6266"
BG = "#f7f6f3"


def box(ax, x, y, w, h, text, fc="white", ec=PETROL, bold=False, size=10):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec, lw=1.6))
    ax.text(x, y, text, ha="center", va="center", fontsize=size, fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, x0, y0, x1, y1, text="", color=GREY):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=14, color=color, lw=1.4))
    if text:
        ax.text((x0 + x1) / 2 + 0.08, (y0 + y1) / 2, text, fontsize=8.5, color=color, va="center")


def flow(out: Path):
    fig, ax = plt.subplots(figsize=(13, 8.2), dpi=130)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 8.2)
    ax.axis("off")
    ax.text(0.3, 7.85, "AP2 – Jede Bewegung des Anteach-Assistenten (SafeMotion)", fontsize=15, fontweight="bold", color="#222")
    ax.text(0.3, 7.5, "Nichts wird gesendet, wenn ein Schritt scheitert. Kein Heizen, kein Extrudieren, kein G28/T0–T7/Kippen durch den Assistenten.",
            fontsize=9.5, color=GREY)
    steps = [
        (1.7, 6.5, "Knopf: Anfahren / Andocken /\nZurückziehen / Tippen"),
        (1.7, 5.2, "1. Druckerzustand frisch abfragen\n(REST /printer/objects/query)"),
        (1.7, 3.9, "2. Regeln: Klipper bereit · kein Druck ·\nTrockenlauf AN · Heizungen 0 ·\nreferenziert · Kippen aus · A=B=P=0"),
        (1.7, 2.4, "3. Bahn planen (Weltkoordinaten,\nBett geparkt): Docks radial (R1-F8),\nsonst über dem Punkt absenken"),
        (5.6, 2.4, "4. Zwilling: Ziel + alle 10 mm\nPOST /reachable, collision: true\n(d5x-twin serve, 127.0.0.1)"),
        (5.6, 3.9, "Einstufung je Prüfpunkt:\nok · nur build_volume (Service) ·\nDockkontakt nur in Zone des Docks"),
        (5.6, 5.4, "5. Skript: SET_VELOCITY_LIMIT 20 mm/s,\n200 mm/s² · G90 · G1 X Y Z F · M400 ·\nalte Grenzen zurück"),
        (5.6, 6.6, "6. Weiße Liste prüft jede Zeile\n(kein E, keine Winkel, keine Heizung)"),
        (9.6, 6.6, "7. Zustand erneut abfragen:\nRegeln + Position unverändert?"),
        (9.6, 5.2, "8. Senden: POST /printer/gcode/script\n(Moonraker → Klipper D5X, Trockenlauf)"),
        (9.6, 3.9, "Position übernehmen →\nd5x_anteach.json (sofort gespeichert)\n+ Zwillingsprüfung des Punkts"),
        (9.6, 2.4, "Speichern: SAVE_VARIABLE\nd5x_dock_t<N>_*, d5x_prime_*,\nd5x_wipe_*, d5x_tool_offset_t<N>_*"),
    ]
    for i, (x, y, t) in enumerate(steps):
        box(ax, x, y, 3.3, 1.05, t, fc="white" if i not in (7, 9) else "#e8f3f3", size=9)
    arrow(ax, 1.7, 5.97, 1.7, 5.73)
    arrow(ax, 1.7, 4.67, 1.7, 4.43)
    arrow(ax, 1.7, 3.37, 1.7, 2.93)
    arrow(ax, 3.35, 2.4, 3.95, 2.4)
    arrow(ax, 5.6, 2.93, 5.6, 3.37)
    arrow(ax, 5.6, 4.43, 5.6, 4.87)
    arrow(ax, 5.6, 5.93, 5.6, 6.07)
    arrow(ax, 7.25, 6.6, 7.95, 6.6)
    arrow(ax, 9.6, 6.07, 9.6, 5.73)
    arrow(ax, 9.6, 4.67, 9.6, 4.43)
    arrow(ax, 9.6, 3.37, 9.6, 2.93)
    # refusal: every check box has a "no" exit; drawn as tags so that no line crosses a box
    box(ax, 12.15, 4.55, 1.5, 2.2, "ABGELEHNT\n\nnichts\ngesendet,\nGrund im\nProtokoll", fc="#fdeee4", ec=ORANGE, bold=True, size=9)
    for (x, y) in [(1.7, 3.9), (5.6, 3.9), (5.6, 6.6), (9.6, 6.6)]:
        ax.text(x + 1.05, y - 0.66, "nein → abgelehnt", fontsize=7.5, color=ORANGE, ha="left", va="center", fontweight="bold")
    arrow(ax, 11.25, 6.4, 11.6, 5.6, color=ORANGE)
    ax.text(0.3, 0.9, "Dockkontakt: Die Szene des Zwillings enthält die geparkten Werkzeuge. Beim langsamen Andocken/Zurückziehen/Tippen am Dock"
            " gilt eine Kollision nur dann als zulässig,\nwenn alle Kontaktpunkte Kopf/Düse gegen die feste Szene in der Zone genau dieses Docks liegen"
            " (±25 mm quer, −40/+30 mm radial, −10/+60 mm Höhe). Alles andere sperrt (AP2-F6).", fontsize=8.5, color=GREY)
    fig.savefig(out / "AP2_ablauf_bewegung.png", facecolor=BG, bbox_inches="tight")
    plt.close(fig)


def architecture(out: Path):
    fig, ax = plt.subplots(figsize=(13, 6.6), dpi=130)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 6.6)
    ax.axis("off")
    ax.text(0.3, 6.25, "AP2 – Aufbau der Druckerzentrale", fontsize=15, fontweight="bold", color="#222")
    # laptop
    ax.add_patch(FancyBboxPatch((0.3, 0.4), 7.4, 5.5, boxstyle="round,pad=0.02,rounding_size=0.1", fc="#eef2f2", ec=GREY, lw=1))
    ax.text(0.5, 5.6, "Laptop (Tom/Hendrik): D5XSlicer", fontsize=10.5, fontweight="bold", color=GREY)
    box(ax, 2.2, 4.75, 3.2, 0.95, "Reiter „Druckerzentrale“\nStatus · Temperaturen · 2 Kameras ·\nDruckauftrag", size=9)
    box(ax, 5.6, 4.75, 3.2, 0.95, "Anteach-Assistent (9 Schritte)\nDocks T0–T7 · Abfall · Wischer ·\nWerkzeugversätze", size=9)
    box(ax, 2.2, 3.15, 3.2, 1.1, "d5x_printer_hub (ohne wx)\nMoonrakerClient · StatusStream (WS) ·\nStatusModel · TwinClient", size=9)
    box(ax, 5.6, 3.15, 3.0, 1.1, "SafeMotion (Regeln, Zwilling,\nweiße Liste) · AnteachData\n(d5x_anteach.json, SAVE_VARIABLE)", size=9)
    box(ax, 2.2, 1.35, 3.2, 1.1, "Orca wiederverwendet:\nMoonraker-PrintHost (Upload+Start),\nsend_gcode_legacy, Verbindungsdialog,\nReiter „Gerät“ (Mainsail)", fc="#f4f4f4", ec=GREY, size=8.5)
    box(ax, 5.6, 1.35, 3.2, 1.1, "Digitaler Zwilling\nd5x-twin serve · 127.0.0.1:8765\nPOST /reachable (collision: true)", fc="#e8f3f3", size=9)
    arrow(ax, 2.2, 4.27, 2.2, 3.7)
    arrow(ax, 5.6, 4.27, 5.6, 3.7)
    arrow(ax, 3.8, 3.15, 4.0, 3.15)
    arrow(ax, 5.6, 2.6, 5.6, 1.9)
    arrow(ax, 2.2, 2.6, 2.2, 1.9)
    # printer PC
    ax.add_patch(FancyBboxPatch((8.3, 0.4), 4.4, 5.5, boxstyle="round,pad=0.02,rounding_size=0.1", fc="#fbf3ec", ec=GREY, lw=1))
    ax.text(8.5, 5.6, "Drucker: Intel-Mini-PC (R1-F2)", fontsize=10.5, fontweight="bold", color=GREY)
    box(ax, 10.5, 4.75, 3.8, 0.95, "Moonraker (REST + WebSocket)\nfeste Adresse im LAN (H4), kein Fernzugriff (H5)", ec=ORANGE, size=9)
    box(ax, 10.5, 3.45, 3.8, 0.95, "Klipper/Kalico D5X (AP9)\nd5x_kinematics · D5X_DRY_RUN · save_variables", ec=ORANGE, size=9)
    box(ax, 10.5, 2.15, 3.8, 0.95, "Kameras K1 Rückwand, K2 rechte Wand\nWebcam-Liste → MJPEG/WebRTC", ec=ORANGE, size=9)
    box(ax, 10.5, 0.95, 3.8, 0.7, "Obico lokal (beide Kameras), Mainsail (Display)", ec=ORANGE, size=9)
    arrow(ax, 7.4, 3.45, 8.6, 3.45, color=PETROL)
    ax.text(7.45, 3.75, "LAN", fontsize=8.5, color=PETROL)
    arrow(ax, 10.5, 4.27, 10.5, 3.93)
    ax.text(8.0, 2.85, "REST,\nWebSocket,\nKamera-\nstreams", fontsize=7.5, color=PETROL, ha="center")
    fig.savefig(out / "AP2_architektur.png", facecolor=BG, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    flow(out)
    architecture(out)
    print("written", out)
