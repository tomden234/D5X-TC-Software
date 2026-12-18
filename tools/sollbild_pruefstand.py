# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prüfstand Soll-Bild: druckt Testteile im Phantom-Drucker, holt Kamerabilder (CPU gerendert) und speichert sie.

    python tools/sollbild_pruefstand.py aufnehmen <ordner> [--fehler part_detach|spaghetti] [--ab 30]
    python tools/sollbild_pruefstand.py werten <ordner> [<ordner> ...]

Alles Simulation: Bilder aus dem Twin, keine echte Kamera, keine Messung am Drucker.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PARTS = {"TEIL_A": (-60.0, -20.0), "TEIL_B": (25.0, 30.0), "TEIL_C": (30.0, -70.0)}
SIZE, HEIGHT, LAYER = 34.0, 18.0, 0.2


def gcode() -> str:
    out = ["M82", "G90", "M104 S215", "M140 S60", "G28", "T1", "M109 S215"]
    for n, (x, y) in PARTS.items():
        h = SIZE / 2
        poly = json.dumps([[x - h, y - h], [x + h, y - h], [x + h, y + h], [x - h, y + h]]).replace(" ", "")
        out.append(f"EXCLUDE_OBJECT_DEFINE NAME={n} CENTER={x},{y} POLYGON={poly}")
    out += [f"PRINT_START PRINT_MIN=-80,-90 PRINT_MAX=50,50", "G92 E0"]
    e = 0.0
    for k in range(1, int(round(HEIGHT / LAYER)) + 1):
        out += [f";LAYER_CHANGE", f"SET_PRINT_STATS_INFO CURRENT_LAYER={k}", f"G1 Z{k * LAYER:.2f} F3000"]
        for n, (x, y) in PARTS.items():
            out.append(f"EXCLUDE_OBJECT_START NAME={n}")

            def go(px, py, ex=True):
                nonlocal e
                if ex:
                    e += 0.6
                    out.append(f"G1 X{px:.2f} Y{py:.2f} E{e:.3f} F9000")
                else:
                    out.append(f"G0 X{px:.2f} Y{py:.2f} F12000")

            for inset in (0.2, 0.65, 1.1):
                h = SIZE / 2 - inset
                go(x - h, y - h, False)
                for px, py in ((h, -h), (h, h), (-h, h), (-h, -h)):
                    go(x + px, y + py)
            h = SIZE / 2 - 1.5
            for i in range(int(2 * h / 3) + 1):
                go(x - h + i * 3, y - h if i % 2 == 0 else y + h, i > 0)
                go(x - h + i * 3, y + h if i % 2 == 0 else y - h)
            out.append(f"EXCLUDE_OBJECT_END NAME={n}")
    out += ["PRINT_END"]
    return "\n".join(out) + "\n"


def call(port: int, path: str, data: bytes | None = None, ctype="application/json", timeout=30):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers={"Content-Type": ctype} if data else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers


def layer_now(port: int) -> tuple[int, str]:
    raw, _ = call(port, "/printer/objects/query?print_stats")
    ps = json.loads(raw)["result"]["status"]["print_stats"]
    return int((ps.get("info") or {}).get("current_layer") or 0), ps.get("state", "")


def record(a):
    out = Path(a.ordner)
    out.mkdir(parents=True, exist_ok=True)
    text = gcode()
    (out / "teile.gcode").write_text(text, encoding="utf-8")
    env = dict(os.environ, D5X_RENDER_SOFTWARE="1", D5X_TWIN_DATA=str(out / "daten"), PYTHONPATH=str(ROOT))
    log = open(out / "dienst.log", "w", encoding="utf-8")
    srv = subprocess.Popen([sys.executable, "-m", "d5x_soak", "phantom", "--port", str(a.port), "--time-scale", str(a.tempo),
                            "--dir", str(out / "phantom")], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                           creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    try:
        for _ in range(120):
            try:
                call(a.port, "/phantom/cameras")
                break
            except OSError:
                time.sleep(1)
        # the simulated sensors of the twin must not pause the test print
        raw, _ = call(a.port, "/phantom/faults")
        off = {k: False for k in json.loads(raw)["state"].get("monitors", {})}
        call(a.port, "/phantom/faults/config", json.dumps({"monitors": off}).encode())
        # empty plate first (reference of the foreign-filament check)
        snapshot(a.port, a.cam, out / "leer.jpg", tries=40)
        b = "----d5xsollbild"
        body = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="teile.gcode"\r\n\r\n{text}\r\n'
                f'--{b}\r\nContent-Disposition: form-data; name="print"\r\n\r\ntrue\r\n--{b}--\r\n').encode()
        call(a.port, "/server/files/upload", body, f"multipart/form-data; boundary={b}", timeout=120)
        frames, injected, last = [], False, -1
        end = time.time() + a.max_s
        while time.time() < end:
            layer, state = layer_now(a.port)
            if state in ("complete", "error", "cancelled") or layer >= a.bis:
                break
            if a.fehler and not injected and layer >= a.ab:
                r, _ = call(a.port, "/phantom/faults/inject", json.dumps({"id": a.fehler, "force": True, "delay": 0}).encode())
                injected, fault_at = True, layer
                print("Fehler eingespielt in Schicht", layer, r.decode()[:200], flush=True)
            if layer >= 1 and layer >= last + a.alle:
                name = f"{len(frames):04d}.jpg"
                tcp = snapshot(a.port, a.cam, out / name)
                if tcp:
                    faults, _ = call(a.port, "/phantom/faults")
                    frames.append({"file": name, "layer": layer, "tcp": tcp, "faults": [{k: x.get(k) for k in ("id", "state", "progress")} for x in json.loads(faults)["state"].get("active", [])]})
                    last = layer
                    (out / "frames.json").write_text(json.dumps({"cam": a.cam, "fault": a.fehler, "fault_layer": a.ab if a.fehler else None,
                                                                 "frames": frames}), encoding="utf-8")
                    print("Bild", name, "Schicht", layer, flush=True)
            time.sleep(0.2)
    finally:
        srv.terminate()
        try:
            srv.wait(15)
        except subprocess.TimeoutExpired:
            srv.kill()


def snapshot(port, cam, path: Path, tries=1):
    """-> head position drawn in the picture ([x, y, z]), or None without a picture."""
    for _ in range(tries):
        try:
            data, head = call(port, f"/phantom/camera/{cam}.jpg?wait=15")
            path.write_bytes(data)
            return [float(v) for v in (head.get("X-D5X-Tcp") or "").split(",") if v]
        except OSError as err:
            print("kein Bild:", err, flush=True)
            time.sleep(2)
    return None


def evaluate(folder: Path, debug=False) -> dict:
    import numpy as np
    from PIL import Image

    from d5x_soak import sollbild as sb
    from d5x_soak.phantom import camera_list
    from d5x_twin import Kinematics, load_machine

    meta = json.loads((folder / "frames.json").read_text(encoding="utf-8"))
    parts = sb.parse_gcode((folder / "teile.gcode").read_text(encoding="utf-8"))
    kin = Kinematics(load_machine())
    cam = sb.Camera(next(c for c in camera_list(kin.m.raw) if c["id"] == meta["cam"]), (1280, 720))
    hull = json.loads((ROOT / "d5x_soak" / "firmware" / "head_hull_v15.json").read_text(encoding="utf-8"))["points"]
    hexa = getattr(kin, "hexapod", None)
    if hexa is None:
        from d5x_twin.kinematics import Hexapod
        hexa = Hexapod(kin.m)

    def load(name):
        return np.array(Image.open(folder / name).convert("RGB").resize((cam.w, cam.h), Image.BILINEAR))

    empty, bed = load("leer.jpg"), sb.bed_mask(cam)
    outlines, foreign = sb.PartMonitor(), sb.ForeignMonitor()
    soll, soll_layer, rows = {}, None, []
    for f in meta["frames"]:
        rgb, layer = load(f["file"]), f["layer"] - 1          # the layer that is being printed is not complete yet
        if layer < 1:
            continue
        if layer != soll_layer:
            soll, soll_layer = sb.expected(cam, parts, layer), layer
        k = hexa.ik(f["tcp"])
        hidden = sb.head_mask(cam, hull, f["tcp"], arms=list(zip(k.Bw, k.top)))
        allowed = sb.grow(np.logical_or.reduce([m for m, _ in soll.values()]), 8)
        new = outlines.add(rgb, soll, hidden, layer)
        px = foreign.add(sb.foreign_mask(rgb, empty, allowed, hidden, bed), hidden)
        near = sb.grow(sb.edges(rgb), 2)
        scores = {n: sb.outline_score(near, line, hidden) for n, (_, line) in soll.items()}
        rows.append({"file": f["file"], "layer": layer, "scores": {n: None if s is None else round(s, 2) for n, s in scores.items()},
                     "part_alarm": sorted(new), "foreign_px": px})
        if debug:
            show = rgb.copy()
            show[hidden] = show[hidden] // 2
            for _, line in soll.values():
                show[line & ~hidden] = (255, 0, 0)
            Image.fromarray(show).save(folder / ("soll_" + f["file"]))
    first_alarm = next((r["layer"] for r in rows if r["part_alarm"] or r["foreign_px"]), None)
    return {"ordner": folder.name, "fehler": meta["fault"], "fehler_ab": meta["fault_layer"], "bilder": len(rows),
            "erster_alarm_schicht": first_alarm, "zeilen": rows}

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("aufnehmen")
    r.add_argument("ordner")
    r.add_argument("--fehler")
    r.add_argument("--ab", type=int, default=30, help="Fehler ab dieser Schicht")
    r.add_argument("--bis", type=int, default=90)
    r.add_argument("--alle", type=int, default=2, help="ein Bild alle n Schichten")
    r.add_argument("--cam", default="K2")
    r.add_argument("--port", type=int, default=7199)
    r.add_argument("--tempo", type=float, default=8.0)
    r.add_argument("--max-s", type=float, default=900)
    w = sub.add_parser("werten")
    w.add_argument("ordner", nargs="+")
    w.add_argument("--bilder", action="store_true", help="Soll-Umriss und Kopf-Maske als Bilder speichern")
    a = ap.parse_args()
    if a.cmd == "aufnehmen":
        record(a)
        return
    for o in a.ordner:
        res = evaluate(Path(o), a.bilder)
        (Path(o) / "wertung.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        print({k: v for k, v in res.items() if k != "zeilen"})


if __name__ == "__main__":
    main()
