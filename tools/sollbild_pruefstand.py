# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prüfstand Soll-Bild: druckt Testteile im Phantom-Drucker, holt Kamerabilder (CPU gerendert) und speichert sie.

    python tools/sollbild_pruefstand.py aufnehmen <ordner> [--fehler part_detach|spaghetti] [--ab 30]
    python tools/sollbild_pruefstand.py werten <ordner> [<ordner> ...]

Alles Simulation: Bilder aus dem Twin, keine echte Kamera, keine Messung am Drucker.
"""
from __future__ import annotations

import argparse
import json
import math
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
LAST_LAYER = 55                  # a series print is judged up to this layer


def gcode(parts=PARTS, tool=1) -> str:
    out = ["M82", "G90", "M104 S215", "M140 S60", "G28", f"T{tool}", "M109 S215"]
    for n, (x, y) in parts.items():
        h = SIZE / 2
        poly = json.dumps([[x - h, y - h], [x + h, y - h], [x + h, y + h], [x - h, y + h]]).replace(" ", "")
        out.append(f"EXCLUDE_OBJECT_DEFINE NAME={n} CENTER={x},{y} POLYGON={poly}")
    xs, ys = zip(*parts.values())
    out += [f"PRINT_START PRINT_MIN={min(xs) - SIZE},{min(ys) - SIZE} PRINT_MAX={max(xs) + SIZE},{max(ys) + SIZE}", "G92 E0"]
    e = 0.0
    for k in range(1, int(round(HEIGHT / LAYER)) + 1):
        out += [f";LAYER_CHANGE", f"SET_PRINT_STATS_INFO CURRENT_LAYER={k}", f"G1 Z{k * LAYER:.2f} F3000"]
        for n, (x, y) in parts.items():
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


def upload(port: int, text: str):
    """Sends the file to the printer and starts it."""
    b = "----d5xsollbild"
    body = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="teile.gcode"\r\n\r\n{text}\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="print"\r\n\r\ntrue\r\n--{b}--\r\n').encode()
    call(port, "/server/files/upload", body, f"multipart/form-data; boundary={b}", timeout=120)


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
        upload(a.port, text)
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

def trial_parts(seed: int) -> dict:
    """Three parts at random places, far enough apart and inside the bed."""
    import random

    rg = random.Random(seed)
    while True:
        p = {n: (round(rg.uniform(-85, 85), 1), round(rg.uniform(-85, 85), 1)) for n in PARTS}
        v = list(p.values())
        if all(math.dist(a, b) > SIZE * 1.6 for i, a in enumerate(v) for b in v[i + 1:]):
            return p


def trial(out: Path, seed: int, kind: str, port: int, tempo: float, max_s=1200) -> dict:
    """One print with the live check switched on: does the printer pause, and when?"""
    import random

    rg = random.Random(seed * 7 + 1)
    folder = out / f"{kind}_{seed}"
    folder.mkdir(parents=True, exist_ok=True)
    text = gcode(trial_parts(seed), rg.choice((0, 1, 2, 3)))
    at = rg.randint(16, 24) if kind != "gut" else None
    res = {"seed": seed, "fehler": None if kind == "gut" else kind, "ab": at, "alarm": None, "alarm_schicht": None, "ende": None}
    env = dict(os.environ, D5X_RENDER_SOFTWARE="1", D5X_SOLLBILD="1", D5X_TWIN_DATA=str(folder / "daten"), PYTHONPATH=str(ROOT))
    log = open(folder / "dienst.log", "w", encoding="utf-8")
    srv = subprocess.Popen([sys.executable, "-m", "d5x_soak", "phantom", "--port", str(port), "--time-scale", str(tempo),
                            "--dir", str(folder / "phantom")], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                           creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    try:
        for _ in range(120):
            try:
                call(port, "/phantom/cameras")
                break
            except OSError:
                time.sleep(1)
        raw, _ = call(port, "/phantom/faults")
        off = {k: False for k in json.loads(raw)["state"].get("monitors", {})}
        call(port, "/phantom/faults/config", json.dumps({"monitors": off}).encode())
        if not snapshot(port, "K2", folder / "leer.jpg", tries=40):
            raise OSError("kein Kamerabild")
        upload(port, text)
        injected, end = False, time.time() + max_s
        while time.time() < end:
            time.sleep(0.5)
            layer, state = layer_now(port)
            st = json.loads(call(port, "/phantom/sollbild")[0])
            res.update(bilder=st.get("pictures"), warnungen=st.get("warnings"), programmfehler=st.get("error"))
            if st.get("found"):
                # keep the finding before asking anything else: if that runs into a timeout, it must not get lost
                res.update(alarm=st["found"], alarm_schicht=st.get("found_layer"), eingespielt=injected, letzte_schicht=layer)
                raw, _ = call(port, "/printer/objects/query?pause_resume")
                res["pausiert"] = json.loads(raw)["result"]["status"].get("pause_resume", {}).get("is_paused")
                snapshot(port, "K2", folder / "fund.jpg")
                res["ende"] = "pausiert"
                break
            if at and not injected and layer >= at:
                call(port, "/phantom/faults/inject", json.dumps({"id": kind, "force": True, "delay": 0}).encode())
                injected = res["eingespielt"] = True
            if state in ("complete", "error", "cancelled") or layer >= LAST_LAYER:
                res["ende"] = state
                break
        else:
            res["ende"] = "zeit"
        res["eingespielt"], res["letzte_schicht"] = injected, layer
    except OSError as err:
        res["ende"] = f"abbruch: {err}"
    finally:
        srv.terminate()
        try:
            srv.wait(15)
        except subprocess.TimeoutExpired:
            srv.kill()
    return res


def timed_out(res: dict) -> bool:
    """True when the print did not finish in time or the printer stopped answering before it showed anything.

    A print with a finding or with an injected fault already is a result (hit, false alarm or miss): repeating it
    would replace it and make the measured rates better than they are."""
    if res.get("alarm") or res.get("eingespielt"):
        return False
    end = str(res.get("ende") or "")
    return end == "zeit" or (end.startswith("abbruch") and "timed out" in end)


def trial_again(out: Path, seed: int, kind: str, port: int, tempo: float, repeats: int) -> dict:
    """trial(), repeated after a timeout. Each repeat gets its own folder; the result names the failed attempts."""
    failed = []
    while True:
        res = trial(out / f"wiederholung_{len(failed)}" if failed else out, seed, kind, port, tempo)
        if not timed_out(res) or len(failed) >= repeats:
            break
        failed.append(res["ende"])
        print(time.strftime("%H:%M:%S"), f"{kind}_{seed}: {res['ende']}, noch einmal", flush=True)
    if failed:
        res["vorher"] = failed
    return res


def series(a):
    from concurrent.futures import ThreadPoolExecutor
    from queue import Queue

    out = Path(a.ordner)
    out.mkdir(parents=True, exist_ok=True)
    ports = Queue()
    for i in range(a.parallel):
        ports.put(a.port - i)
    jobs = [(s, k) for s in range(a.start, a.start + a.n) for k in a.arten.split(",")]

    def one(job):
        port = ports.get()
        try:
            res = trial_again(out, job[0], job[1], port, a.tempo, a.wiederholen)
        finally:
            ports.put(port)
        with open(out / "ergebnisse.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
        print(time.strftime("%H:%M:%S"), json.dumps(res, ensure_ascii=False), flush=True)

    with ThreadPoolExecutor(a.parallel) as pool:
        list(pool.map(one, jobs))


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
    s = sub.add_parser("serie", help="viele Drucke mit Soll-Bild am laufenden Drucker")
    s.add_argument("ordner")
    s.add_argument("--n", type=int, default=10, help="Drucke je Art")
    s.add_argument("--start", type=int, default=1)
    s.add_argument("--arten", default="gut,part_detach,spaghetti")
    s.add_argument("--parallel", type=int, default=2)
    s.add_argument("--wiederholen", type=int, default=1, help="Wiederholungen nach einer Zeitüberschreitung")
    s.add_argument("--port", type=int, default=7199)
    s.add_argument("--tempo", type=float, default=2.0, help="2 = etwa ein Bild je 8 s Druckzeit")
    a = ap.parse_args()
    if a.cmd == "serie":
        series(a)
        return
    if a.cmd == "aufnehmen":
        record(a)
        return
    for o in a.ordner:
        res = evaluate(Path(o), a.bilder)
        (Path(o) / "wertung.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        print({k: v for k, v in res.items() if k != "zeilen"})


if __name__ == "__main__":
    main()
