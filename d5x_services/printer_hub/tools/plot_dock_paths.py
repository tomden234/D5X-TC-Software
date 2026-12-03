# SPDX-License-Identifier: AGPL-3.0-or-later
# D5XSlicer (D5X-TC) - printer hub (AP2): picture of the twin checks along the anteach moves.
"""python plot_dock_paths.py <d5x_hub_cli.exe> <output.png>

Starts the Moonraker mock and the real twin service on 127.0.0.1, lets the C++ hub core (d5x_hub_cli) move
to docks T0, T3, T7 (approach, seat, retract) and plan a move to a purge position that is out of reach, and
draws every twin sample with its class (ok / outside the print volume / dock contact / blocked).
"""
from __future__ import annotations

import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from d5x_moonraker_mock import MockServer  # noqa: E402

COLOURS = {"ok": "#2e9d5b", "outside_volume": "#0f7c80", "dock_contact": "#e2711d", "blocked": "#d1242f", "twin_unavailable": "#888888"}
LABELS = {"ok": "Zwilling ok", "outside_volume": "nur außerhalb Bauraum (Service)", "dock_contact": "Dockkontakt in Dockzone",
          "blocked": "gesperrt", "twin_unavailable": "Zwilling nicht erreichbar"}


def start_twin():
    import uvicorn
    from d5x_twin.service import create_app

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(create_app(), log_level="warning"))
    th = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    th.start()
    while not server.started:
        time.sleep(0.05)
    return server, th, f"http://127.0.0.1:{sock.getsockname()[1]}"


def main(cli: str, out: str):
    server, th, twin = start_twin()
    samples = []
    with MockServer(time_scale=500.0) as mock:
        def run(*args):
            p = subprocess.run([cli, "--printer", mock.url, "--twin", twin, *map(str, args)], capture_output=True, text=True, encoding="utf-8")
            return p.returncode, json.loads(p.stdout)

        for t in (0, 3, 7):
            for goal in ("approach", "seat", "retract"):
                code, rep = run("move", f"dock_t{t}", goal)
                assert code == 0, rep
                samples += rep["sample_list"]
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "a.json"
            run("set-nominal", "purge", 0, -380, 30, f)
            code, rep = run("plan", "purge", "approach", f)
            assert code == 2
            samples += rep["sample_list"]
            blocked_reason = rep["problems"][0]
    server.should_exit = True

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 6.4), dpi=130, gridspec_kw={"width_ratios": [1.15, 1]})
    for ax in (a1, a2):
        ax.set_facecolor("#fbfbfa")
        ax.grid(alpha=0.25)
    import math

    a1.add_patch(plt.Circle((0, 0), 210, fill=False, ec="#999", ls="--"))
    a1.text(0, 0, "Druckbereich Ø 420", ha="center", va="center", color="#999", fontsize=9)
    for t in range(8):
        a1.plot(-175 + 50 * t, -311.5, "s", ms=9, mfc="white", mec="#444")
        a1.text(-175 + 50 * t, -333, f"T{t}", ha="center", fontsize=8)
    for cls in COLOURS:
        pts = [s["point"] for s in samples if s["class"] == cls]
        if not pts:
            continue
        a1.scatter([p[0] for p in pts], [p[1] for p in pts], s=14, c=COLOURS[cls], label=f"{LABELS[cls]} ({len(pts)})", zorder=3)
        a2.scatter([p[1] for p in pts], [p[2] for p in pts], s=14, c=COLOURS[cls], zorder=3)
    a1.set_aspect("equal")
    a1.set_xlabel("X Welt (mm)")
    a1.set_ylabel("Y Welt (mm)")
    a1.set_title("Draufsicht: Prüfpunkte alle 10 mm (Docks T0, T3, T7; unerreichbares Ziel)")
    a1.legend(loc="upper right", fontsize=8)
    a2.axhline(500, color="#999", ls="--", lw=0.8)
    a2.text(-80, 505, "Bauraumhöhe 500", color="#999", fontsize=8)
    a2.set_xlabel("Y Welt (mm)")
    a2.set_ylabel("Z Welt (mm)")
    a2.set_title("Seitenansicht Y–Z")
    fig.suptitle("AP2 – Zwillingsprüfung jeder Anteach-Bewegung (C++-Kern gegen d5x-twin serve und Moonraker-Mock)", fontsize=12, fontweight="bold")
    fig.text(0.01, 0.01, "Gesperrt (rot): " + blocked_reason[:150] + " … – nichts gesendet.", fontsize=8, color="#d1242f")
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(out)
    print("written", out, len(samples), "samples")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
