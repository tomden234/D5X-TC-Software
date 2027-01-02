# SPDX-License-Identifier: AGPL-3.0-or-later
"""Messreihe Soll-Bild ohne Echtzeit: viele simulierte Drucke mit Erkennung, so schnell der Rechner die Bilder rechnet.

    python tools/sollbild_reihe.py <ordner> --arten gut,part_detach,spaghetti --start 1000 --n 10 --parallel 3

Der alte Prüfstand (sollbild_pruefstand.py serie) spielt den Druck auf der Uhr ab und wartet auf Bilder. Hier stellt der
Prüfstand den Drucker auf einen Zeitpunkt des Drucks, lässt genau ein Bild rechnen (gleiche Seite, gleicher Zeichen-Code,
phantom_view.html?renderer=takt), gibt es der gleichen Erkennung (sollbild_live.Monitor) und geht zum nächsten Zeitpunkt.
Fehler wachsen mit der Druckzeit. Alles Simulation: keine echte Kamera, keine Messung am Drucker.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import math
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

EVERY_S = 6.0                     # print seconds between two pictures, less when a layer is short: three pictures a layer
CLOSEST_S = 1.5                   # but never closer than this. A real camera delivers more, a check takes 0.1 s
FIRST_LAYER = 9                   # prints with a fault: no pictures before this layer (saves time; good prints are watched from layer 1)
LAST_LAYER = 55                   # a good print is watched up to here
AFTER = 12                        # a print with a fault is watched this many layers after its begin
AFTER_SLOW = {"kein_material": 30, "warp_corner": 20, "nozzle_clog": 20, "under_extrusion": 20, "over_extrusion": 20, "nozzle_blob": 20, "filament_snap": 20,
              "stringing": 20}     # these show little at first
CAMS = ("K2", *os.environ.get("D5X_SOLLBILD_SEITE", "K3").split(","))
WITHIN = 10                       # found within so many layers counts as found
COLOURS = ("#E5731A", "#338CE6", "#D93340", "#40B359", "#8C59CC", "#E6C726", "#1AA6B3", "#737373", "#C2185B", "#8D6E63", "#F2F2F2",
           "#1C1C1C", "#D8B98A", "#2F6B3A")          # the ten of the twin, then white, black, beige (like the plate), dark green


class Browser:
    """One windowless Chrome on the page ?renderer=takt, driven over its debug port (loopback only)."""

    def __init__(self, exe: str, url: str, profile: Path):
        from websockets.sync.client import connect

        profile.mkdir(parents=True, exist_ok=True)
        args = [exe, "--headless=new", f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check", "--mute-audio",
                "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync",
                "--disable-gpu", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
                "--remote-debugging-port=0", "--window-size=400,300", "about:blank"]
        self.proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        port_file = profile / "DevToolsActivePort"
        end = time.time() + 60
        while not (port_file.is_file() and port_file.read_text().strip()):
            if time.time() > end:
                raise OSError("Browser startet nicht")
            time.sleep(0.1)
        port = port_file.read_text().split()[0]
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=10) as r:
            page = next(p for p in json.load(r) if p["type"] == "page")
        self.link = connect(page["webSocketDebuggerUrl"], max_size=None, proxy=None)
        self.ws = self.link.__enter__()
        self.n = 0
        self.call("Page.navigate", url=url)

    def call(self, method: str, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv(timeout=180))
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(m["error"])
                return m["result"]

    def picture(self, cam: str) -> dict | None:
        r = self.call("Runtime.evaluate", expression=f"window.d5x && d5x.takt ? d5x.takt({json.dumps(cam)}) : null", awaitPromise=True, returnByValue=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(json.dumps(r["exceptionDetails"])[:400])
        return r["result"].get("value")

    def close(self):
        try:
            self.link.__exit__(None, None, None)
        finally:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()


def shapes(visual):
    """The twin draws torn filament as a strand at the nozzle while the part goes on growing. Here the part stops growing,
    as it does when nothing comes out any more (torn filament, clogged nozzle): kind 'kein_material' of the bench."""
    def shape(kind: str, inst: dict, running: bool) -> list[dict]:
        if inst["params"].get("nichts_kommt"):
            seg = inst["anchor"].get("seg")
            return [] if seg is None else [{"k": "cut", "seg": seg}]
        return visual(kind, inst, running)

    return shape


def shifted(text: str, layer: int, dx: float, dy: float) -> str:
    """The file as a printer prints it that lost steps at the beginning of `layer`: everything from there on lies beside."""
    out, on = [], False
    for line in text.splitlines():
        on = on or line == f"SET_PRINT_STATS_INFO CURRENT_LAYER={layer}"
        if on and line[:3] in ("G0 ", "G1 "):
            line = re.sub(r"([XY])(-?[\d.]+)", lambda m: f"{m[1]}{float(m[2]) + (dx if m[1] == 'X' else dy):.2f}", line)
        out.append(line)
    return "\n".join(out) + "\n"


class Bench:
    """Phantom printer and browser of one worker; prints one job after the other."""

    def __init__(self, port: int, work: Path):
        import uvicorn

        from d5x_soak import camrender, config, faultfx, phantom
        from d5x_twin.moonraker_mock import _ws_impl

        self.phantom = phantom
        faultfx.visual = shapes(faultfx.visual)
        self.app = phantom.create_app(config.load(None, workdir=str(work)), work / "phantom", 1.0, work / "daten", headless=False)
        self.hub, self.ph, self.feeds = self.app.state.hub, self.app.state.phantom, self.app.state.camera_feeds
        self.pr = self.ph.pr
        self.kin = self.pr.kin
        self.hub.faults.act = lambda *a: None                  # the "damage" of a case must not stop the print: only the detection may
        self.hub.watch = None                                  # no time lapse, no first layer check: they ask for pictures too
        self.cams = {c["id"]: c for c in phantom.camera_list(self.kin.m.raw)}
        self.app.state.model_bytes()
        self.server = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=port, log_level="warning", ws=_ws_impl()))
        threading.Thread(target=self.server.run, daemon=True).start()
        while not self.server.started:
            time.sleep(0.05)
        self.browser = Browser(camrender.browser_exe(), f"http://127.0.0.1:{port}/?renderer=takt", work / "browser")
        end = time.time() + 120
        while self.browser.picture("K2") is None:
            if time.time() > end:
                raise OSError("Seite liefert kein Bild")
            time.sleep(0.3)

    def close(self):
        self.browser.close()
        self.server.should_exit = True
        self.app.state.shutdown()

    def load(self, name: str, text: str, printed: str | None = None):
        """Like Phantom._play up to the first motion, but the clock stands still: the bench moves it.
        printed: what the printer really does, when that is not what the file says."""
        from d5x_soak import timeline

        ph, pr, hub = self.ph, self.pr, self.hub
        ph.store(name, text.encode())
        hub.clear_faults()
        tl = timeline.build(printed or text, pr.kin, None, -1)
        job = {"name": name, "state": "druckt", "findings": [], "progress": 0.0, "key": f"{name}@{time.time():.3f}", "layer": 0}
        colors, types = timeline.filament_info(text)
        extra = {"colors": colors, "types": types, "notes": []}
        ph.timelines.clear()
        ph.timelines[job["key"]] = (tl, tl.pack({**extra, "key": job["key"]}))
        player = timeline.Player(tl, 1e-9)
        with ph.play_lock, pr.lock:
            pr.time_scale = 1e-9
            pr.motions.clear()
            pr.tags.clear()
            pr.player, pr.player_key, pr.paused_at = player, job["key"], None
            pr.print_state, pr.filename, pr.homed_axes = "printing", name, "xyz"
            ph.play = {"job": job, "tl": tl, "player": player, "extra": extra, "key": job["key"], "rev": 0, "parked": None, "pauses": [],
                       "duration": tl.duration}
        hub.part_top = float(tl.path[:, 5].max())
        hub.faults.configure(speed=0, monitors=dict.fromkeys(hub.faults.monitors, False), realism="ideal")
        hub.fault_msg = None
        ph.current = job
        return tl, job

    def unload(self):
        with self.ph.play_lock, self.pr.lock:
            self.ph.play = self.ph.current = None
            self.pr.player = self.pr.player_key = None
            self.pr.print_state = "complete"
        self.hub.clear_faults()

    def run(self, name: str, text: str, kind: str, at: int | None, info: dict, keep: Path | None = None, every: float = EVERY_S,
            to: int = LAST_LAYER, record: bool = False) -> dict:
        """Print one file. kind: 'gut' or a case of the fault catalogue, begun in layer `at`. info: what is special (job_of).
        keep: folder for the pictures; record: only take them, nothing is judged."""
        from d5x_soak.sollbild_live import Monitor

        wall = time.time()
        way = (0.0, 0.0)
        if kind == "versatz":                                  # lost steps: the head believes to be where the file wants it
            rg = random.Random(name)
            size, turn = rg.uniform(3.0, 8.0), rg.uniform(0, 2 * math.pi)
            way = (round(size * math.cos(turn), 2), round(size * math.sin(turn), 2))
        tl, job = self.load(name, text, shifted(text, at, *way) if kind == "versatz" else None)
        player, faults, cam = self.pr.player, self.hub.faults, CAMS[0]
        self.hub.lights["light_chamber"] = info["licht"]
        now = [0.0]
        mon = Monitor(self.hub, self.feeds, self.cams[cam], self.kin, self.ph.gdir, clock=lambda: now[0])
        starts: dict[int, float] = {}
        for s in tl.steps:
            m = re.search(r"Schicht (\d+)", s["label"])
            if m:
                starts.setdefault(int(m.group(1)), float(s["t"]))
        last = min(max(starts), to if at is None else at + AFTER_SLOW.get(kind, AFTER))
        end = starts.get(last + 1, tl.duration)
        res = {"alarm": None, "alarm_schicht": None, "fehler_schicht": None, "warnungen": [], "pausiert": False}
        t, frames, looks, spent, begun = 1.0, 0, [], 0.0, None
        while t < end:
            layer = max((k for k, v in starts.items() if v <= t), default=0)
            dt = t - now[0]
            now[0] = player.t = t
            job["layer"] = layer
            if layer >= info.get("licht_ab", 1e9):
                self.hub.lights["light_chamber"] = info["licht_dann"]
            if kind == "versatz" and begun is None and layer >= at:
                begun, res["fehler_schicht"], res["versatz_mm"] = t, layer, round(math.hypot(*way), 1)
            elif kind not in ("gut", "versatz") and begun is None and layer >= at:
                faults.n = zlib.crc32(name.encode()) % 100000      # the shape of the fault hangs on this number: same print, same fault
                faults.inject("filament_snap" if kind == "kein_material" else kind, self.hub.fault_ctx(), params={"cam": cam} if kind.startswith("cam_") else {"nichts_kommt": True} if kind == "kein_material" else None, force=True, delay=0, seed=at, trigger="now")
                begun, res["fehler_schicht"] = t, layer
            elif faults.items:
                faults.advance(dt, {**self.hub.fault_ctx(), "time_scale": 1.0})
            shot = {}
            for c in CAMS:
                pic = self.browser.picture(c)
                if pic is None:
                    raise OSError("kein Bild")
                shot[c] = base64.b64decode(pic["jpg"])
                if kind == "versatz" and begun is not None:
                    pic["tcp"] = [pic["tcp"][0] - way[0], pic["tcp"][1] - way[1], pic["tcp"][2]]
                self.feeds.tcp[c] = ",".join(f"{v:.2f}" for v in pic["tcp"])
                self.feeds.put(c, shot[c])
            w = time.time()
            if not record:
                mon.step()
            spent += time.time() - w
            frames += 1
            if keep:
                keep.mkdir(parents=True, exist_ok=True)
                for c, data in shot.items():
                    (keep / f"{frames - 1:04d}_{c}.jpg").write_bytes(data)
                looks.append({"file": f"{frames - 1:04d}", "layer": layer, "tcp": pic["tcp"], "tool": self.hub.fault_ctx()["tool"], "t": round(t, 1), "seit": None if begun is None else round(t - begun, 1)})
            if mon.info.get("found"):
                res.update(alarm=mon.info["found"], alarm_schicht=layer, nach_s=None if begun is None else round(t - begun, 1), pausiert=self.hub.paused())
                break
            long = (starts.get(layer + 1, end) - starts[layer]) if layer else every
            t = max(t + min(every, max(CLOSEST_S, long / 3)), 0.0 if at is None else starts.get(min(FIRST_LAYER, at), 0.0))
        res.update(bilder=frames, gewertet=mon.info.get("pictures"), warnungen=mon.info.get("warnings"), programmfehler=mon.info.get("error"),
                   pruef_ms=round(1000 * spent / max(frames, 1)), dauer_s=round(time.time() - wall, 1), letzte_schicht=job["layer"])
        if keep:
            (keep / "teile.gcode").write_text(text, encoding="utf-8")
            (keep / "frames.json").write_text(json.dumps({"cam": cam, "fault": kind, "fault_layer": res["fehler_schicht"], "frames": looks, "ergebnis": res}, ensure_ascii=False), encoding="utf-8")
        self.unload()
        return res


# ------------------------------------------------------------------ test prints
def outline_of(rg: random.Random, size: float) -> list[tuple[float, float]]:
    """Outline of a test part around (0, 0): square, round, L, or a flat bar; turned by any angle."""
    h, form = size / 2, rg.choice(("quadrat", "rund", "l", "leiste"))
    if form == "rund":
        return [(h * math.cos(a * math.pi / 12), h * math.sin(a * math.pi / 12)) for a in range(24)]
    p = {"quadrat": [(-h, -h), (h, -h), (h, h), (-h, h)], "leiste": [(-h, -h / 3), (h, -h / 3), (h, h / 3), (-h, h / 3)],
         "l": [(-h, -h), (h, -h), (h, -h / 4), (-h / 4, -h / 4), (-h / 4, h), (-h, h)]}[form]
    a = rg.uniform(0, math.pi / 2)
    return [(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)) for x, y in p]


def _fill(poly: list, step: float, along_x: bool) -> list[tuple]:
    """Straight infill lines inside the polygon (even-odd), as (start, end)."""
    i, j = (0, 1) if along_x else (1, 0)
    lo, hi = min(p[j] for p in poly), max(p[j] for p in poly)
    out, v, k = [], lo + step / 2, 0
    while v < hi:
        cuts = sorted(a[i] + (v - a[j]) / (b[j] - a[j]) * (b[i] - a[i]) for a, b in zip(poly, poly[1:] + poly[:1]) if (a[j] > v) != (b[j] > v))
        for a, b in zip(cuts[::2], cuts[1::2]):
            if b - a > 1.5:
                ends = [(a + 0.5, v), (b - 0.5, v)]
                ends = ends if along_x else [(q, p) for p, q in ends]
                out.append(tuple(ends if k % 2 == 0 else ends[::-1]))
                k += 1
        v += step
    return out


def wide_print(seed: int, height_layers: int = 75, form: str = "breit") -> tuple[str, dict]:
    """A print that differs in everything the camera sees: number, form, size and place of the parts, filament colour, tool, light.
    form: 'breit'; 'gross' one large part; 'hoch' with layers of 0.6 mm, so that the parts soon stand higher than camera K3."""
    rg = random.Random(f"{form}-{seed}")
    n, parts = rg.choice((1, 2, 3, 3, 4)), []
    if form == "gross":                                               # one large part in the middle, up to nearly the whole plate
        n, size = 1, rg.uniform(120, 290)
        parts.append(((0.0, 0.0), size, outline_of(rg, size)))
    while len(parts) < n:
        size, r = rg.uniform(20, 55), 130.0
        x, y = rg.uniform(-r, r), rg.uniform(-r, r)
        if math.hypot(x, y) + 0.75 * size < 150 and all(math.dist((x, y), q[0]) > 0.75 * (size + q[1]) + 6 for q in parts):
            parts.append(((x, y), size, [(x + a, y + b) for a, b in outline_of(rg, size)]))
    tool, colour, light = rg.choice(range(8)), rg.choice(COLOURS), round(rg.uniform(0.6, 1.0), 2)
    cols = list(COLOURS[:10])
    cols[tool] = colour
    lh = 0.6 if form == "hoch" else 0.2
    out = ["; filament_colour = " + ";".join(cols), "M82", "G90", "M104 S215", "M140 S60", "G28", f"T{tool}", "M109 S215"]
    for i, ((x, y), _, poly) in enumerate(parts):
        out.append(f"EXCLUDE_OBJECT_DEFINE NAME=TEIL_{i} CENTER={x:.1f},{y:.1f} POLYGON={json.dumps([[round(a, 2), round(b, 2)] for a, b in poly]).replace(' ', '')}")
    xs, ys = [p[0] for q in parts for p in q[2]], [p[1] for q in parts for p in q[2]]
    out += [f"PRINT_START PRINT_MIN={min(xs):.1f},{min(ys):.1f} PRINT_MAX={max(xs):.1f},{max(ys):.1f}", "G92 E0"]
    e = 0.0

    def draw(run, speed=6000):
        nonlocal e
        out.append(f"G0 X{run[0][0]:.2f} Y{run[0][1]:.2f} F12000")
        for a, b in zip(run, run[1:]):
            e += 0.035 * math.dist(a, b)
            out.append(f"G1 X{b[0]:.2f} Y{b[1]:.2f} E{e:.4f} F{speed}")

    # printed beside the parts: a skirt line in the first layer, and with two tools a prime tower
    second = rg.choice([t for t in range(8) if t != tool]) if n > 1 and rg.random() < 0.3 else None
    tower = next(((x, y) for x, y in ((rg.uniform(-120, 120), rg.uniform(-120, 120)) for _ in range(500))
                  if math.hypot(x, y) < 130 and all(math.dist((x, y), q[0]) > 0.75 * q[1] + 24 for q in parts)), None)
    second = second if tower else None
    for k in range(1, height_layers + 1):
        out += [";LAYER_CHANGE", f"SET_PRINT_STATS_INFO CURRENT_LAYER={k}", f"G1 Z{k * lh:.2f} F3000"]
        if k == 1:
            f = [(x + (a - x) * (1 + 9 / size), y + (b - y) * (1 + 9 / size)) for (x, y), size, poly in parts[:1] for a, b in poly]
            draw(f + f[:1])
        if second is not None:
            order = list(range(n)) if k % 2 else list(range(n))[::-1]
        for i in (range(n) if second is None else order):
            (cx, cy), size, poly = parts[i]
            if second is not None and i == (n // 2 if k % 2 else n // 2 - 1):
                out.append(f"T{second if i >= n // 2 else tool}")
                x, y = tower
                draw([(x - 8, y - 8), (x + 8, y - 8), (x + 8, y + 8), (x - 8, y + 8), (x - 8, y - 8), (x + 8, y + 8)])
            out.append(f"EXCLUDE_OBJECT_START NAME=TEIL_{i}")
            runs = []
            for inset in (0.25, 0.7):
                f = 1 - 2 * inset / size
                ring = [(cx + (a - cx) * f, cy + (b - cy) * f) for a, b in poly]
                runs.append(ring + ring[:1])
            runs += [list(s) for s in _fill(poly, 3.0, k % 2 == 0)]
            for run in runs:
                draw(run)
            out.append(f"EXCLUDE_OBJECT_END NAME=TEIL_{i}")
    out.append("PRINT_END")
    return "\n".join(out) + "\n", {"teile": n, "farbe": colour, "werkzeug": tool, "zweites": second, "licht": light,
                                       **({"licht_ab": rg.randint(12, 40), "licht_dann": round(rg.uniform(0.5, 1.0), 2)} if rg.random() < 0.3 else {})}


def job_of(seed: int, kind: str, form: str) -> tuple[str, int | None, dict]:
    """(G-code, layer of the fault, what is special). form 'drei': the print of the old series; 'breit', 'gross', 'hoch': see wide_print."""
    import sollbild_pruefstand as old

    rg = random.Random(f"{form}-{seed}-{kind}")
    if form == "drei":
        tool = rg.choice((0, 1, 2, 3))
        text, info = old.gcode(old.trial_parts(seed), tool), {"teile": 3, "farbe": COLOURS[tool], "werkzeug": tool, "licht": 1.0}
    else:
        text, info = wide_print(seed, form=form)
    at = rg.randint(16, 30)
    return text, {"gut": None, "first_layer": 1 + at % 2}.get(kind, at), info


def worker(a, port: int, jobs: list, out: Path, lock):
    work = Path(tempfile.mkdtemp(prefix="sollbild_"))
    bench = None
    try:
        for seed, kind, form in jobs:
            text, at, info = job_of(seed, kind, form)
            res = {"seed": seed, "art": kind, "form": form, **info}
            for attempt in range(2):
                try:
                    bench = bench or Bench(port, work / str(time.time_ns()))
                    keep = out / "bilder" / f"{form}_{kind}_{seed}" if a.bilder or a.nur_aufnehmen else None
                    res.update(bench.run(f"{form}_{kind}_{seed}.gcode", text, kind, at, info, keep, a.takt, a.bis, a.nur_aufnehmen))
                    break
                except Exception as err:                       # one broken print must not end the series; it is written down as such
                    res["abbruch"] = f"{type(err).__name__}: {err}"[:300]
                    if bench:
                        bench.close()
                    bench = None
            with lock, open(out / "ergebnisse.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            print(time.strftime("%H:%M:%S"), json.dumps(res, ensure_ascii=False), flush=True)
    finally:
        if bench:
            bench.close()
        shutil.rmtree(work, ignore_errors=True)


def summary(rows: list[dict]) -> str:
    """Table per kind of fault: found within WITHIN layers, found later, not found, delay; false alarms of the good prints."""
    out = ["| Druckform | Art | Drucke | erkannt (<= %d Schichten) | später | nicht | Verzug Schichten Median / max | Abbruch |" % WITHIN, "|---|---|---|---|---|---|---|---|"]
    for form, kind in sorted({(r["form"], r["art"]) for r in rows}, key=lambda k: (k[0], k[1] != "gut", k[1])):
        q = [r for r in rows if r["form"] == form and r["art"] == kind]
        ok = [r for r in q if "alarm" in r]
        broken = len(q) - len(ok)
        early = [r for r in ok if r["alarm"] and (kind == "gut" or r["fehler_schicht"] is None or r["alarm_schicht"] < r["fehler_schicht"])]
        if kind == "gut":
            out.append(f"| {form} | gut | {len(ok)} | – | – | {len(early)} Fehlalarme | – | {broken} |")
            continue
        late = [r["alarm_schicht"] - r["fehler_schicht"] for r in ok if r["alarm"] and r not in early]
        good = [d for d in late if d <= WITHIN]
        mid = sorted(late)[len(late) // 2] if late else "–"
        out.append(f"| {form} | {kind} | {len(ok)} | {len(good)} | {len(late) - len(good)} | {len(ok) - len(late) - len(early)}"
                   + (f" (+{len(early)} Fehlalarm vor dem Fehler)" if early else "") + f" | {mid} / {max(late) if late else '–'} | {broken} |")
    return "\n".join(out)


def read(out: Path) -> list[dict]:
    f = out / "ergebnisse.jsonl"
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()] if f.is_file() else []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ordner")
    ap.add_argument("--arten", default="gut,part_detach,spaghetti")
    ap.add_argument("--formen", default="drei", help="drei = drei Würfel wie im alten Prüfstand, breit = wechselnde Teile, Farben und Licht, gross = ein großes Teil, hoch = wie breit mit 0,6 mm Schichthöhe")
    ap.add_argument("--farben", help="nur Drucke in diesen Farben, z. B. #D8B98A,#8D6E63 (fast wie die Platte)")
    ap.add_argument("--start", type=int, default=1000)
    ap.add_argument("--n", type=int, default=10, help="Drucke je Art und Form")
    ap.add_argument("--parallel", type=int, default=3)
    ap.add_argument("--port", type=int, default=7300)
    ap.add_argument("--takt", type=float, default=EVERY_S, help="Druck-Sekunden zwischen zwei Bildern")
    ap.add_argument("--bis", type=int, default=LAST_LAYER, help="gute Drucke bis zu dieser Schicht")
    ap.add_argument("--bilder", action="store_true", help="Bilder und Kopflagen behalten")
    ap.add_argument("--nur-aufnehmen", action="store_true", help="Bilder speichern, nichts beurteilen (zum Einstellen)")
    ap.add_argument("--nur-tabelle", action="store_true")
    ap.add_argument("--teil", help=argparse.SUPPRESS)          # i/n: one worker process
    a = ap.parse_args()
    out = Path(a.ordner)
    out.mkdir(parents=True, exist_ok=True)
    done = {(r["seed"], r["art"], r["form"]) for r in read(out)}       # a series that was stopped goes on where it was
    jobs = [j for s in range(a.start, a.start + a.n) for f in a.formen.split(",") for k in a.arten.split(",") if (j := (s, k, f)) not in done]
    if a.farben:
        jobs = [j for j in jobs if job_of(*j)[2]["farbe"] in a.farben.split(",")]
    if a.teil:
        i, n = map(int, a.teil.split("/"))
        worker(a, a.port + i, jobs[i::n], out, threading.Lock())
        return
    if not a.nur_tabelle and jobs:
        # one process per worker: the evaluation is Python and would share one interpreter lock
        env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
        procs = [subprocess.Popen([sys.executable, __file__, *sys.argv[1:], "--teil", f"{i}/{a.parallel}"], env=env) for i in range(a.parallel)]
        for p in procs:
            p.wait()
    text = summary(read(out))
    (out / "tabelle.md").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
