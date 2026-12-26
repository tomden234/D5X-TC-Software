# SPDX-License-Identifier: AGPL-3.0-or-later
"""3D twin and the simulated cameras K1..K4, following a real Klipper through Moonraker (simulation VM).

Same page, model and camera renderer as the phantom printer; the motion comes from Klipper. Binds to 127.0.0.1.
Pause, resume and stop on the page are passed on to Moonraker; nothing else is written to the printer.

    python -m d5x_twin.klipper_view --port 8766 --moonraker http://127.0.0.1:7125
"""
from __future__ import annotations

import argparse
import os
import asyncio
import bisect
import json
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, StreamingResponse

from d5x_soak import camrender, faultfx
from d5x_soak.phantom import VIEW, CameraFeeds, camera_list, default_data_dir

VM_DIR = r"C:/dev/vm/d5x-klipper-vm"

OBJECTS = ("webhooks", "toolhead", "print_stats", "idle_timeout", "virtual_sdcard", "display_status", "motion_report", "exclude_object", "d5x_kinematics", "d5x_instant",
           "save_variables", "extruder", "heater_bed", "heater_generic chamber", "heater_generic bed_outer", "output_pin light_chamber",
           "output_pin light_station", "output_pin light_cam_k1", "output_pin light_cam_k2")


PAPER_TOOL = 9   # not a tool: the colour slot of the sheet of paper
PEN_Z = 0.3      # ink line height above the bed (on the sheet of paper)
PAPER_Z = 0.05   # the sheet of paper: parallel thin lines of tool 4 (white), laid first so they show from the start
PAPER_MARGIN = 12.0
BED_R = 205.0



# The printer clock as the twin sees it (24.12., Tom: the picture jumped and ran too fast right after loading). Rate and
# "now" are worked out HERE, from the times at which the motor samples arrive; before, the page measured the rate from
# the arrival of its own requests, and those come late while the page is still loading the model and the job.
RATE_WINDOW, RATE_MIN_SPAN, NOW_WINDOW = 3.0, 1.0, 1.5     # s


def clock_add(history: list, mono: float, t: float) -> None:
    """Keeps (arrival, machine time) of the last RATE_WINDOW seconds."""
    history.append((mono, t))
    while len(history) > 2 and mono - history[0][0] > RATE_WINDOW:
        history.pop(0)


def clock_rate(history: list, nominal: float) -> float:
    """Machine seconds per real second. nominal = the playback factor that was set (Zeitraffer), else 1: it counts while
    there is less than a second of samples and while the measurement is within 15 % of it, so that 1x is exactly 1x."""
    if len(history) < 2 or history[-1][0] - history[0][0] < RATE_MIN_SPAN:
        return nominal
    measured = (history[-1][1] - history[0][1]) / (history[-1][0] - history[0][0])
    if abs(measured - nominal) <= 0.15 * nominal:
        return nominal
    return min(200.0, max(0.2, measured))


def clock_now(history: list, mono: float, rate: float) -> float:
    """Machine time now, from the samples that came with little delay (80 % of the predictions lie below)."""
    guesses = sorted(t + rate * (mono - m) for m, t in history if history[-1][0] - m <= NOW_WINDOW)
    return guesses[int(0.8 * (len(guesses) - 1))]


_REST: dict = {}


def smooth_rest(name, progress: float, used: float) -> float:
    """Remaining print time that counts down evenly. The slicer's M73 progress comes in whole percent, so
    used / progress - used jumps at each new percent; here it is taken only when the percent changes and then counted down."""
    if not progress or progress <= 0.02:
        _REST.clear()
        return 0.0
    if _REST.get("key") != (name, progress) or used < _REST.get("used", 0.0):
        _REST.update(key=(name, progress), used=used, rest=used / progress - used)
    return max(_REST["rest"] - (used - _REST["used"]), 0.0)


_CUM: dict = {}


def skipped_share(rows, seg: int, excluded) -> float:
    """A9 (Tom 22.12.): share of the path still ahead that belongs to skipped parts (0..1). The slicer's M73 progress
    still counts the skipped parts, so the remaining time is cut by this share right away instead of later."""
    if not excluded or rows is None or not len(rows):
        return 0.0
    if _CUM.get("id") is not rows:
        seglen = np.hypot(rows[:, 3] - rows[:, 0], rows[:, 4] - rows[:, 1]).astype(np.float64)
        _CUM.update(id=rows, cum=np.concatenate(([0.0], np.cumsum(seglen))))
    cum = _CUM["cum"]
    start = max(0, seg + 1)
    ahead = cum[-1] - cum[min(start, len(cum) - 1)]
    if ahead <= 0:
        return 0.0
    skip = 0.0
    for ob in excluded:
        for a, b in ob.get("ranges", []):
            a, b = max(a, start), min(b, len(cum) - 1)
            if b > a:
                skip += cum[b] - cum[a]
    return min(1.0, skip / ahead)


# Big jobs load in parts (Tom 21.12.: "Zeitleiste und alles sofort, in Teilen"). The first FIRST_PART bytes of a file
# are read at once in the server (0.2-0.5 s for 2 MB), so the page shows the first lines and the start of the coloured
# bar right away; the whole file is read in a separate process, so the twin keeps answering while a 50 MB file takes
# 5-12 s (before, both jobs ran in threads of the server and held its pages and the head positions back).
FIRST_PART = 2_000_000
PART_MARK = "#teil"
_POOL: dict = {}


def first_part(text: str) -> str | None:
    """The first ~FIRST_PART bytes up to a line end, or None when the file is small enough to read at once."""
    if len(text) <= 2 * FIRST_PART:
        return None
    return text[:text.rfind("\n", 0, FIRST_PART) + 1]


def _pool():
    """One worker pool for the whole-file jobs (spawn: the same on Windows and Linux). None: no pool, run in a thread."""
    if "pool" not in _POOL:
        try:
            import concurrent.futures
            import multiprocessing
            _POOL["pool"] = concurrent.futures.ProcessPoolExecutor(max_workers=2, mp_context=multiprocessing.get_context("spawn"))
        except (OSError, ImportError, NotImplementedError):
            _POOL["pool"] = None
    return _POOL["pool"]


def in_worker(fn, *args):
    """fn(*args) in the worker pool; in the calling thread when there is none or it broke."""
    pool = _pool()
    if pool is not None:
        try:
            return pool.submit(fn, *args).result()
        except Exception as e:  # noqa: BLE001 - a broken pool (killed worker): do it here, once
            if type(e).__name__ != "BrokenProcessPool":
                raise
            _POOL["pool"] = None
    return fn(*args)


def _fetch_text(url: str, name: str) -> str:
    with urllib.request.urlopen(url + "/server/files/gcodes/" + urllib.parse.quote(name), timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def worker_toolpath(url: str, name: str):
    """In the worker: whole toolpath of a file (rows, offsets, colours, object ranges)."""
    ranges: dict = {}
    rows, offsets, colours = parse_toolpath(_fetch_text(url, name), ranges)
    return rows, offsets, colours, ranges


_KIN: dict = {}


def worker_timeline(url: str, name: str):
    """In the worker: whole timeline of a file and its filament colours/types."""
    from d5x_soak import laden, timeline
    if "kin" not in _KIN:
        from d5x_twin import Kinematics, load_machine
        _KIN["kin"] = Kinematics(load_machine())
    with urllib.request.urlopen(url + "/server/files/gcodes/" + urllib.parse.quote(name), timeout=60) as r:
        g = laden.Gcode(r.read())
    tl = laden.build(g, _KIN["kin"])        # same result as timeline.build, far less time and memory (big files)
    colors, types = timeline.filament_info(g.rest)
    return tl, colors, types


def parse_toolpath(text: str, object_ranges=None):
    """(float32 rows x0 y0 z0 x1 y1 z1 index tool, byte offset of every row, filament colours)."""
    pos, e, tool, rel_e, rows, offsets, at = [0.0, 0.0, 0.0], 0.0, 0, False, [], [], 0
    colours = None
    object_name, object_start = None, 0
    pen_down, pen_rows = False, 0      # pen plot (tab Zeichnen): moves with PEN_DOWN draw ink lines of the pen (tool 8)
    for line in text.splitlines(keepends=True):
        at += len(line.encode("utf-8"))
        if line.startswith("; filament_colour ="):
            colours = [c for c in re.findall(r"#[0-9A-Fa-f]{6}", line)]
        code = line.split(";", 1)[0].split()
        if not code:
            continue
        cmd = code[0].upper()
        if object_ranges is not None and cmd in ("EXCLUDE_OBJECT_START", "EXCLUDE_OBJECT_END"):
            if object_name and object_start < len(rows):
                object_ranges.setdefault(object_name, []).append((object_start, len(rows)))
            object_name = code[1][5:].upper() if cmd == "EXCLUDE_OBJECT_START" and len(code) > 1 and code[1].upper().startswith("NAME=") else None
            object_start = len(rows)
        elif cmd in ("M82", "M83"):
            rel_e = cmd == "M83"
        elif re.fullmatch(r"T[0-9]", cmd):
            tool = int(cmd[1])
        elif cmd in ("D5X_PLOT_START", "DX_PLOT_START"):
            tool, pen_down, pos[2] = 8, False, 3.0
        elif cmd == "PEN_DOWN":
            pen_down, pos[2] = True, PEN_Z
        elif cmd in ("PEN_UP", "D5X_PLOT_ENDE", "DX_PLOT_ENDE"):
            pen_down, pos[2] = False, 3.0
        elif cmd in ("G92", "G0", "G1"):
            word = {}
            for w in code[1:]:
                try:
                    word[w[0].upper()] = float(w[1:])
                except ValueError:
                    pass
            if cmd == "G92":
                e = word.get("E", e)
                continue
            new = [word.get(a, pos[i]) for i, a in enumerate("XYZ")]
            if pen_down:
                if new[:2] != pos[:2]:
                    rows.append((*pos[:2], PEN_Z, *new[:2], PEN_Z, len(rows), 8))
                    offsets.append(at)
                    pen_rows += 1
                pos = [new[0], new[1], PEN_Z]
                continue
            de = 0.0
            if "E" in word:
                de = word["E"] if rel_e else word["E"] - e
                e = e + de
            if de > 0 and new[:2] != pos[:2]:
                rows.append((*pos, *new, len(rows), tool))
                offsets.append(at)
            pos = new
    if object_ranges is not None and object_name and object_start < len(rows):
        object_ranges.setdefault(object_name, []).append((object_start, len(rows)))
    if pen_rows:
        if object_ranges is not None:
            object_ranges.clear()
        # a sheet of paper under the drawing: bounding box plus margin, cut at the bed circle, as parallel rows
        pen = np.asarray(rows, np.float32).reshape(-1, 8)
        x0, x1 = float(min(pen[:, 0].min(), pen[:, 3].min())) - PAPER_MARGIN, float(max(pen[:, 0].max(), pen[:, 3].max())) + PAPER_MARGIN
        y0, y1 = float(min(pen[:, 1].min(), pen[:, 4].min())) - PAPER_MARGIN, float(max(pen[:, 1].max(), pen[:, 4].max())) + PAPER_MARGIN
        paper = []
        for y in np.arange(max(y0, -BED_R + 1), min(y1, BED_R - 1), 0.4):
            half = float(np.sqrt(max(BED_R * BED_R - y * y, 0.0)))
            xa, xb = max(x0, -half), min(x1, half)
            if xb - xa > 1.0:
                paper.append((xa, y, PAPER_Z, xb, y, PAPER_Z, 0, PAPER_TOOL))
        rows = paper + list(rows)
        offsets = [0] * len(paper) + offsets
        rows = [(*r[:6], i, r[7]) for i, r in enumerate(rows)]
    if pen_rows:                                 # nozzles 0..7, then the pen (8) and the sheet of paper (9)
        colours = (list(colours or []) + ["#224496", "#C32D63", "#26A69A", "#26A69A", "#26A69A", "#26A69A", "#26A69A", "#26A69A"][len(colours or []):])[:8]
        colours += ["#1A237E", "#F4F1E8"]
    # byte offsets as one int64 array: a 200 MB file has 6 million rows, as a Python list that alone was ~220 MB (A1)
    return np.asarray(rows, np.float32).reshape(-1, 8), np.asarray(offsets, np.int64), colours


# Klipper's messages in plain German for the twin's status line (what the printer is doing right now)
GERMAN = [
    (r"D5X calibration: tower (\d) alone", "Kalibrieren: Turm {0} tastet oben an den Endschalter"),
    (r"D5X calibration: tower (\d): switch", "Kalibrieren: Turm {0} gemessen"),
    (r"D5X calibration: all three towers", "Kalibrieren: alle drei Türme zusammen nach oben"),
    (r"D5X calibration: (top calibrated|towers differ)", "Kalibrieren: oben fertig gemessen"),
    (r"D5X calibration: circle round", "Kalibrieren: fährt einmal um die Druckplatte"),
    (r"D5X calibration: circle finished", "Kalibrieren: Kreis fertig, gleich Bett-Höhe"),
    (r"D5X calibration: (bed touched|nozzle on the bed)", "Kalibrieren: Bett-Höhe gemessen"),
    (r"probe at ([-\d.]+),([-\d.]+)", "Bett-Mesh: tastet bei X {0}, Y {1}"),
    (r"D5X calibration: bed mesh measured", "Bett-Mesh gemessen und gespeichert"),
    (r"D5X calibration finished", "Kalibrieren fertig"),
    (r"D5X tool T(\d) active", "Werkzeug T{0} aufgenommen"),
    (r"D5X start (\d)/(\d): (.*)", "Schritt {0}/{1}: {2}"),
    (r"D5X start fertig: (.*)", "Start fertig: {0}"),
]


UMLAUT = (("Tuerme", "Türme"), ("faehrt", "fährt"), ("Duese", "Düse"), ("Hoehe", "Höhe"), ("zurueck", "zurück"))


def german(msg):
    for pat, rep in GERMAN:
        m = re.search(pat, msg)
        if m:
            msg = rep.format(*[str(int(round(float(g)))) if re.fullmatch(r"-?[\d.]+", g) else g for g in m.groups()])
            break
    else:
        msg = re.sub(r"^D5X:? ?", "", msg)[:110]
    for a, b in UMLAUT:
        msg = msg.replace(a, b)
    return re.sub(r"(\d) C\b", r"\1 °C", msg)


class Klipper:
    def __init__(self, url: str):
        self.url = url.rstrip("/")
        self.lock = threading.Lock()
        self.status: dict = {}
        self.at = 0.0
        self.print_revision = 0
        self.jobs: dict[str, tuple] = {}      # file name -> toolpath
        self.partial: set[str] = set()        # files of which jobs holds only the first part so far
        self.loading: set[str] = set()        # files being fetched and parsed right now (one worker per file)
        self.load_lock = threading.Lock()

    def get(self, path: str, timeout: float = 4.0) -> bytes:
        with urllib.request.urlopen(self.url + path, timeout=timeout) as r:
            return r.read()

    def file_head(self, name: str) -> tuple[str, bool]:
        """(text, whole): the first FIRST_PART bytes of a print file up to a line end, or the whole file when it is not
        bigger than 2 * FIRST_PART. Asks Moonraker for a byte range, so a 50 MB file is not fetched twice."""
        path = "/server/files/gcodes/" + urllib.parse.quote(name)
        try:
            req = urllib.request.Request(self.url + path, headers={"Range": "bytes=0-%d" % (2 * FIRST_PART - 1)})
            with urllib.request.urlopen(req, timeout=60) as r:
                data, partial = r.read(), r.status == 206
        except OSError:         # no byte ranges on the way: the whole file
            data, partial = self.get(path, timeout=60), False
        if not partial or len(data) < 2 * FIRST_PART:
            if partial:     # range answered but the file is that short: it is all there
                return data.decode("utf-8", "replace"), True
            text = data.decode("utf-8", "replace")
            head = first_part(text)
            return (text, True) if head is None else (head, False)
        cut = data.rfind(b"\n", 0, FIRST_PART) + 1
        return data[:cut].decode("utf-8", "replace"), False

    def post(self, path: str):
        urllib.request.urlopen(urllib.request.Request(self.url + path, method="POST", data=b""), timeout=60).read()

    def _query(self) -> dict:
        q = "&".join(urllib.parse.quote(o) for o in OBJECTS)
        return json.loads(self.get("/printer/objects/query?" + q))["result"]["status"]

    def _poller(self):
        # Klippy in the VM answers object queries in 0.25..2.7 s (VirtualBox on Hyper-V); a page request
        # must never wait for that, so one thread keeps the latest status and the pages read it at once
        while True:
            try:
                st = self._query()
                with self.lock:
                    old = self.status.get("print_stats") or {}
                    new = st.get("print_stats") or {}
                    name = new.get("filename")
                    if name and new.get("state") == "printing":
                        new_run = (old.get("state") not in ("printing", "paused")
                                   or old.get("filename") != name
                                   or new.get("total_duration", 0) + 1 < old.get("total_duration", 0))
                        if new_run:
                            self.print_revision += 1
                            self.jobs = {}
                    self.status, self.at = st, time.time()
            except (OSError, ValueError, KeyError):
                time.sleep(1.0)
            time.sleep(0.05)

    def state(self) -> dict:
        with self.lock:
            if not self.__dict__.get("_started"):
                self._started = True
                threading.Thread(target=self._poller, daemon=True).start()
            st, at = self.status, self.at
        if not st or time.time() - at > 6.0:
            st = self._query()      # nothing fresh: ask directly (raises OSError if Klipper is away)
            with self.lock:
                self.status, self.at = st, time.time()
        return st

    def toolpath(self, name: str):
        with self.lock:
            cached = self.jobs.get(name)
            revision = self.print_revision
        if cached is not None:
            return cached
        head, whole = self.file_head(name)
        if whole:
            object_ranges = {}
            rows, offsets, colours = parse_toolpath(head, object_ranges)
            path = (rows, offsets, colours, object_ranges)
        else:
            object_ranges = {}
            rows, offsets, colours = parse_toolpath(head, object_ranges)
            with self.lock:                     # the first part at once, marked as part
                if self.print_revision == revision:
                    self.jobs = {name: (rows, offsets, colours, object_ranges)}
                    self.partial = {name}
            path = in_worker(worker_toolpath, self.url, name)
        with self.lock:
            if self.print_revision == revision:
                self.jobs = {name: path}
                self.partial = set()
        return path

    def toolpath_async(self, name: str):
        """Starts loading a toolpath once. The page asks about 30 times a second; before this every ask started another
        thread that fetched and parsed the whole G-code, so a long job filled the memory with copies (27 GB seen)."""
        with self.load_lock:
            if name in self.loading or (name in self.jobs and name not in self.partial):
                return
            self.loading.add(name)

        def work():
            try:
                self.toolpath(name)
            except Exception as e:  # noqa: BLE001 - A1: any failure (also of the worker process) must not end in a
                # reload storm that shows only the first part of the file again and again
                print("Twin: toolpath of %s not loaded: %s" % (name, e), flush=True)
                time.sleep(10.0)
            finally:
                with self.load_lock:
                    self.loading.discard(name)
        threading.Thread(target=work, daemon=True).start()


def is_windows() -> bool:
    return os.name == "nt"


HEAT_X_MAX = 5.0  # fastest virtual heaters while the print is played faster than 1x


def heat_factor_for(gaps, playback_x):
    """Simulation only: factor for the virtual heaters (see heat_watch). gaps = target - temperature of each heated part.

    One factor for all: the part closest to its target decides, or a bed sitting at 55 degrees would swing while the
    nozzle is still far away (seen: bed at 70 during a pause). A part hotter than its target is left out: faster cooling
    does not help, the controller's D term switches the heater on against it (measured: bed 93 -> 55 stays at 88 with
    factor 20). Within 2 K of the target real time.

    Tom 21.12.: at 5x the heating has to run 5x as well (before, the ladder below gave M109 100 s instead of 108 s at
    1x). With playback faster than 1x the heaters now run at the playback factor, capped at HEAT_X_MAX: the virtual
    board speeds up only a heater that drives hard (klipper deploy/d5x/sim/gpio.c), above 5x the settling takes longer
    again (cloud sim: M109 S220 5x 31 s, 20x 88 s, 1x 108 s). "Skip heating" at 1x keeps the ladder."""
    devs = [abs(g) for g in gaps if g > -2.0]
    if playback_x > 1.0:
        # every heater still far away counts: a bed already at 60 C must not hold back the nozzle (before: the bed at its
        # target set the factor to 0, so 5x never heated faster). Needs the new virtual board (klipper PR 48), which
        # keeps a heater near its target in real time; with the old board the bed would swing.
        return min(playback_x, HEAT_X_MAX) if devs and max(devs) > 2 else 0.0
    if not devs:
        return 0.0
    dev = min(devs)
    return 20.0 if dev > 30 else 6.0 if dev > 12 else 2.0 if dev > 2 else 0.0

def create_app(moonraker: str, data_dir: Path, port: int):
    from d5x_twin import Kinematics, load_machine, viewmesh

    kin = Kinematics(load_machine())
    klipper = Klipper(moonraker)
    cams = camera_list(kin.m.raw)
    # K4 watches the tool dock from its left end along the row (assumption of the camera hand-over, exact place from CAD later);
    # only the Klipper twin adds it here; the fault catalogue lets K4 see the dock faults (dock_ooze, tc_dock_miss, tc_wrong_tool)
    if not any(c["id"] == "K4" for c in cams):      # machine file has K4 since 09.12.; a second one made the picture jump between two places
        cams.append({"id": "K4", "role": "Werkzeugbahnhof", "lens": "Arducam B0201", "pos": [0.0, -150.0, 330.0],
                     "target": [0.0, -281.5, 500.0], "hfov": 85.0, "k": 0.08, "size": [1920, 1080]})
    extra = os.environ.get("D5X_CAM_EXTRA")        # test aid: more camera poses (proposal pictures), a JSON list like camera_list()
    if extra and Path(extra).exists():
        cams.extend(json.loads(Path(extra).read_text(encoding="utf-8")))
    ids = {c["id"] for c in cams}
    feeds = CameraFeeds()
    renderer = camrender.Renderer(feeds, data_dir / "kamera-renderer-klipper")
    renderer.url = f"http://127.0.0.1:{port}/"
    model: dict = {}
    test: dict = {}                       # "test spaghetti": shapes drawn into the pictures, nothing else
    page = VIEW.read_text(encoding="utf-8")
    app = FastAPI(title="DTC (5X) Digitaler Zwilling")
    app.router.on_shutdown.append(renderer.close)

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        host = (request.headers.get("host") or "").rsplit(":", 1)[0]
        if host not in ("127.0.0.1", "localhost", "testserver"):
            return Response("nur lokal", status_code=403)
        if request.method == "POST":
            origin = request.headers.get("origin")
            if origin and urllib.parse.urlsplit(origin).netloc != request.headers.get("host"):
                return Response("fremde Seite", status_code=403)
        response = await call_next(request)
        # Mainsail reads the camera pictures with fetch() from another port: allow exactly its addresses
        origin = request.headers.get("origin")
        if request.url.path.startswith("/webcam/") and origin and urllib.parse.urlsplit(origin).hostname in ("127.0.0.1", "localhost"):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
        return response

    def drop_jobs():
        # A1: the toolpath of the running job is the one thing the page needs; dropping it only made the twin load the
        # file again and show the small first part meanwhile. Only a job that is no longer printed is dropped.
        ps = (klipper.status.get("print_stats") or {})
        keep = ps.get("filename") if ps.get("state") in ("printing", "paused") else None
        with klipper.lock:
            klipper.jobs = {k: v for k, v in klipper.jobs.items() if k == keep}
    app.state.caches = [drop_jobs]

    @app.get("/", response_class=HTMLResponse)
    def index():
        return page

    @app.get("/ansicht/modell")
    def ansicht_modell(detail: str = ""):
        key = "light" if detail == "leicht" else "d"        # leicht: fewer triangles, for pages without a graphics card
        if key not in model:
            model[key] = viewmesh.load_light(kin) if key == "light" else viewmesh.load(kin)
        return Response(model[key], media_type="application/octet-stream", headers={"Cache-Control": "no-store"})

    # Head position about 30 times a second from the motor step history (printer side: /instant/posestream),
    # so the twin moves smoothly and also follows single tower moves (calibration). Kept for 2 seconds.
    poses = {"s": [], "clock": [], "last": None, "generation": 0}
    fast = {"x": 1.0, "base": None}     # time factor of the simulation

    def pose_reader():
        while True:
            try:
                with urllib.request.urlopen(klipper.url + "/instant/posestream", timeout=10) as r:
                    for raw in r:
                        parts = raw.split()
                        if len(parts) not in (4, 5, 8):
                            continue
                        t, x, y, z = (float(v) for v in parts[:4])
                        sample_tool = int(parts[4]) if len(parts) >= 5 and parts[4] != b"-2" else None
                        toolpath_clock = tuple(map(int, parts[5:])) if len(parts) == 8 else None
                        # The firmware includes only referenced motor samples. They
                        # can be valid during G28, before homed_axes becomes xyz.
                        if not np.isfinite((t, x, y, z)).all() or z < -1.0:
                            continue
                        s = poses["s"]
                        if s and t <= s[-1][0]:
                            if s[-1][0] - t <= 0.25:
                                continue
                            s = poses["s"] = []
                            poses["clock"] = []
                            poses["generation"] += 1
                        clock_add(poses["clock"], time.monotonic(), t)
                        s.append((t, x, y, z, sample_tool, toolpath_clock))
                        poses["last"] = (time.monotonic(), s[-1])
                        while s and s[0][0] < t - max(20.0, 4.0 * fast["x"]):  # at least 4 real seconds at any factor
                            s.pop(0)
            except (OSError, ValueError):
                pass
            time.sleep(0.1)

    threading.Thread(target=pose_reader, daemon=True).start()

    @app.get("/phantom/pose")
    def pose(since: float = 0.0):
        s, history = list(poses["s"]), list(poses["clock"])
        generation = poses["generation"]
        if not s or not history:
            return {"now": None, "s": [], "generation": generation}
        rate = clock_rate(history, fast["x"] if fast.get("zeit") else 1.0)
        now = clock_now(history, time.monotonic(), rate)
        s = [p for p in s if p[0] > since]      # only what the page does not have yet
        jobs = klipper.jobs
        job = next(iter(jobs), None)
        if job in jobs:
            offsets = jobs[job][1]
            s = [(*p[:5], [p[5][0], bisect.bisect_right(offsets, p[5][1]) - 1,
                           bisect.bisect_right(offsets, p[5][2]) - 1 if p[5][2] else -1])
                 if p[5] is not None else p for p in s]
        else:
            s = [p[:5] for p in s]
        return {"now": now, "rate": rate, "s": s, "generation": generation, "key": job}

    # Fast replay of a print file (1x..100x) in the twin only: Klipper and the printer are not touched.
    rep: dict = {}

    def rep_t() -> float:
        if rep.get("paused"):
            return rep["t"]
        return min(rep["tl"].duration, rep["t"] + (time.time() - rep["wall"]) * rep["x"])

    def rep_mark(**kw):
        rep.update(t=rep_t(), wall=time.time(), epoch=rep.get("epoch", 0) + 1, **kw)

    def rep_status() -> dict:
        tl, t = rep["tl"], rep_t()
        done = t >= tl.duration and not rep.get("part")
        at = tl.at(t)
        step = at.get("step") or {}
        m = re.search(r"Schicht (\d+)/(\d+)", step.get("label", "") if isinstance(step, dict) else "")
        prog = t / tl.duration if tl.duration else 1.0
        return {"follow": False, "replay": True, "from_live": bool(rep.get("from_live")), "state": "complete" if done else "printing", "paused": rep["paused"],
                "halted": rep["paused"], "manual": False, "time_scale": rep["x"], "play_rate": rep["x"], "t": t,
                "duration": tl.duration, "epoch": rep["epoch"], "key": rep["key"], "tool": at["tool"],
                "phase_label": "Wiedergabe %g×" % rep["x"],
                "activity": (step.get("label", "") if isinstance(step, dict) else "") or "Wiedergabe",
                "progress": prog, "remaining_s": (tl.duration - t) / rep["x"], "layer": int(m.group(1)) if m else None,
                "layers": int(m.group(2)) if m else None, "klippy": "ready", "message": "", "speed": float(np.linalg.norm(at["v"])),
                "faults": {"visuals": test.get("v", []), "cam": {}, "n": int(bool(test))}, "light": 1.0, "temps": [], "skip_start": False,
                "headless_cams": True, "cams_wanted": feeds.wanted(), "cams_full": feeds.full(),
                "job": {"name": rep["name"] + " (Wiedergabe, nur im Twin)", "state": "fertig" if done else "spielt",
                        "findings": [], "checked": True}, "jobs": []}

    def part_info(name: str) -> dict:
        """Marks the first part of a big file: the page shows the slicer's total time and that the rest is still loading."""
        try:
            meta = json.loads(klipper.get("/server/files/metadata?filename=" + urllib.parse.quote(name)))["result"]
            return {"part": True, "total": meta.get("estimated_time") or 0}
        except (OSError, ValueError, KeyError):
            return {"part": True, "total": 0}

    def whole_timeline(name: str):
        """worker_timeline, tried twice (a big file in a busy PC can fail once)."""
        try:
            return in_worker(worker_timeline, klipper.url, name)
        except Exception:       # noqa: BLE001
            return in_worker(worker_timeline, klipper.url, name)

    # The coloured bar of the running job (Tom 2026-12-20: also live, with jumping). Built once per file in the background.
    livetl: dict = {}

    def livetl_for(name: str):
        """Timeline of the job that Klipper prints, or None while it is still being built."""
        if not name:
            return None
        if livetl.get("name") == name and livetl.get("revision") == klipper.print_revision:
            return livetl if livetl.get("tl") is not None else None
        livetl.clear()          # A1: also a new upload under the same name (new run) gets a new bar
        livetl.update(name=name, tl=None, revision=klipper.print_revision)

        def build():
            from d5x_soak import timeline
            try:
                head, whole = klipper.file_head(name)
                text = head if whole else None
                if not whole:                   # the start of the bar at once, the rest from the worker
                    tl = timeline.build(head, kin)
                    colors, types = timeline.filament_info(head)
                    key = "live:%s:%d%s" % (name, int(time.time() * 1000), PART_MARK)
                    info = part_info(name)
                    data = tl.pack({"colors": colors, "types": types, "key": key, "notes": list(timeline.SEQUENCE_NOTES), **info})
                    if livetl.get("name") != name:
                        return
                    livetl.update(tl=tl, key=key, data=data, colors=colors, types=types, part=True, total=info["total"])
                    try:
                        tl, colors, types = whole_timeline(name)
                    except Exception:       # the page says that the rest is missing, the first part stays
                        if livetl.get("name") == name:
                            key += "-fehlt" + PART_MARK
                            livetl.update(key=key, data=livetl["tl"].pack({"colors": colors, "types": types, "key": key,
                                          "notes": list(timeline.SEQUENCE_NOTES), **info, "failed": True}))
                        raise
                else:
                    tl = timeline.build(text, kin)
                    colors, types = timeline.filament_info(text)
                key = "live:%s:%d" % (name, int(time.time() * 1000))
                data = tl.pack({"colors": colors, "types": types, "key": key, "notes": list(timeline.SEQUENCE_NOTES)})
                if livetl.get("name") == name:
                    livetl.update(tl=tl, key=key, data=data, colors=colors, types=types, part=False)
            except Exception as e:                      # a file the timeline cannot read: no bar, the print is not touched
                if livetl.get("name") == name:
                    livetl.update(error=str(e)[:120])
        threading.Thread(target=build, daemon=True).start()
        return None

    @app.post("/phantom/replay")
    def replay(name: str = "", x: float = 20.0):
        """Plays a print file from Moonraker in the twin; without a name the current or last file."""
        from d5x_soak import timeline
        if not name:
            name = ((klipper.state().get("print_stats") or {}).get("filename") or "")
        if not name:
            try:
                files = json.loads(klipper.get("/server/files/list?root=gcodes"))["result"]
                name = max(files, key=lambda f: f.get("modified", 0))["path"] if files else ""
            except (OSError, ValueError, KeyError):
                name = ""
        if not name:
            raise HTTPException(404, "keine Druckdatei gefunden")
        text = klipper.get("/server/files/gcodes/" + urllib.parse.quote(name), timeout=60).decode("utf-8", "replace")
        head = first_part(text)
        tl = timeline.build(head if head is not None else text, kin)
        colors, types = timeline.filament_info(head if head is not None else text)
        del text
        key = "wiedergabe:%s:%d" % (name, int(time.time() * 1000)) + (PART_MARK if head is not None else "")
        info = part_info(name) if head is not None else {}
        data = tl.pack({"colors": colors, "types": types, "key": key, "notes": list(timeline.SEQUENCE_NOTES), **info})
        rep.clear()
        rep.update(name=name, key=key, tl=tl, data=data, x=max(1.0, min(200.0, x)), t=0.0, wall=time.time(), paused=False, epoch=1,
                   part=head is not None)
        if head is not None:            # playback starts with the first part; the whole file follows from the worker
            first_key = key

            def rest():
                try:
                    full, colors2, types2 = whole_timeline(name)
                except Exception:       # noqa: BLE001 - the first part keeps playing, the page says so
                    if rep.get("key") == first_key:
                        key2 = "wiedergabe:%s:fehlt" % name + PART_MARK
                        rep.update(key=key2, data=tl.pack({"colors": colors, "types": types, "key": key2,
                                   "notes": list(timeline.SEQUENCE_NOTES), **info, "failed": True}))
                    return
                if rep.get("key") != first_key:
                    return
                key2 = "wiedergabe:%s:%d" % (name, int(time.time() * 1000))
                data2 = full.pack({"colors": colors2, "types": types2, "key": key2, "notes": list(timeline.SEQUENCE_NOTES)})
                rep_mark()
                rep.update(key=key2, tl=full, data=data2, part=False)
            threading.Thread(target=rest, daemon=True).start()
        return {"ok": True, "name": name, "duration_s": round(tl.duration, 1), "part": head is not None}

    @app.post("/phantom/replay/stop")
    def replay_stop():
        rep.clear()
        return {"ok": True}

    def gcode(script: str):
        klipper.post("/printer/gcode/script?script=" + urllib.parse.quote(script))

    # A7 (Tom 22.12.): light in twin, app and printer hub from ONE source, Klipper's four light outputs
    # (d5x_lights.cfg). Main switch = macro LICHT (all on, scene normal) / LICHT WERT=0; one channel = LICHT KANAL=.. WERT=..
    LIGHT_PINS = {"station": "light_station", "k1": "light_cam_k1", "k2": "light_cam_k2", "kammer": "light_chamber"}
    LIGHT_ON = {"station": 0.2, "k1": 0.2, "k2": 0.2, "kammer": 0.6}     # brightness of scene "normal" (DX_LIGHT_SCENE)

    def lights_of(st) -> dict:
        return {k: (st.get("output_pin " + pin) or {}).get("value") for k, pin in LIGHT_PINS.items()}

    @app.post("/phantom/licht")
    def light(kanal: str = ""):
        """Toggles the light: without kanal all four (main switch), otherwise one channel."""
        now = lights_of(klipper.state())
        if kanal and kanal not in LIGHT_PINS:
            raise HTTPException(422, "Kanal unbekannt: station, k1, k2 oder kammer")
        if kanal:
            on = (now.get(kanal) or 0) > 0
            script = "LICHT KANAL=%s WERT=%s" % (kanal, 0 if on else LIGHT_ON[kanal])
        else:
            on = any((v or 0) > 0 for v in now.values())
            script = "LICHT WERT=0" if on else "LICHT"
        threading.Thread(target=lambda: gcode(script), daemon=True).start()   # in a print it waits in Klipper's queue
        return {"ok": True, "gcode": script}

    def instant(path: str):
        """Printer side switches that do not wait in Klipper's G-code queue (/instant/..., dtc_watch). None: not there
        (older printer side) or refused."""
        for attempt in (0, 1):          # a busy PC may need a second try; the answer itself takes milliseconds
            try:
                req = urllib.request.Request(klipper.url + "/instant/" + path, method="POST", data=b"")
                with urllib.request.urlopen(req, timeout=4) as r:
                    out = json.loads(r.read())
                return out if out.get("ok") else None
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
            except (OSError, ValueError):
                pass
        return None

    def later(job):
        """Runs a Klipper request that may wait behind a running macro without holding the page's click."""
        def run():
            try:
                job()
            except OSError as e:
                heatctl.update(error="Klipper: %s" % str(e)[:100], error_at=time.time())
            finally:
                pending.pop("pause", None)
        threading.Thread(target=run, daemon=True).start()

    pending = {}
    recovering = {}

    def live_speed(x: float):
        """Simulation only: the running print is played faster (speed factor plus higher velocity and acceleration limits
        of the virtual machine, and faster virtual heaters). 1x restores the saved limits. Only for a Klipper on this PC.
        Set at once through /instant/speed; on an older printer side by G-code, which waits behind a running macro."""
        if urllib.parse.urlsplit(klipper.url).hostname not in ("127.0.0.1", "localhost"):
            raise HTTPException(403, "Tempo nur für den simulierten Drucker auf diesem PC")
        x = max(1.0, min(200.0, x))
        changed = x != fast["x"]
        fast["x"] = x
        # Tom 21.12. (Issue 43): 5x makes only the time 5x faster. With the Zeitraffer of the simulation (klipper
        # deploy/d5x/sim/zeitraffer.c) the virtual boards and Klipper run on one clock X times as fast: heaters,
        # controller, moves, waits alike, no speed factor, no heater factor. Older printer side: the old way below.
        if instant("zeit?x=%g" % x) is not None:
            if not fast.get("zeit"):
                fast["zeit"] = True
                instant("speed?x=1")         # a speed factor left from before the Zeitraffer
            heat_fast(0.0)
            if changed:
                poses["clock"] = []          # the samples of the old factor say nothing about the new one
            return {"ok": True, "time_scale": x, "zeitraffer": True}
        fast["zeit"] = False
        if instant("speed?x=%g" % x) is None:
            try:
                th = (klipper.state().get("toolhead") or {})
            except OSError as e:
                raise HTTPException(502, "Klipper: %s" % e)
            if fast["base"] is None:
                fast["base"] = (float(th.get("max_velocity", 300.0)), float(th.get("max_accel", 3000.0)))
            v, a = fast["base"]
            if x <= 1.0:
                fast["base"] = None
            later(lambda: gcode("M220 S%d\nSET_VELOCITY_LIMIT VELOCITY=%g ACCEL=%g" % (int(x * 100), v * x, a * x)))
        if x > 1.0:
            heat_skip(0.0)       # heaters follow the governor, never the playback factor itself
        return {"ok": True, "time_scale": x}

    @app.post("/phantom/speed")
    def speed(x: float):
        if not rep:
            return live_speed(x)
        rep_mark(x=max(1.0, min(200.0, x)))
        return {"ok": True}

    @app.post("/phantom/seek")
    def seek(t: float | None = None, to: str = ""):
        if not rep:
            # Live: a click on the bar shows that place of the job in the twin (replay from there). The printer itself
            # goes on printing; "Zurück zum Drucker" shows it again.
            lt = livetl if livetl.get("tl") is not None else None
            if lt is None or t is None:
                raise HTTPException(409, "Zeitleiste des Auftrags ist noch nicht fertig")
            key = "wiedergabe:%s:%d" % (lt["name"], int(time.time()))
            from d5x_soak import timeline
            data = lt["tl"].pack({"colors": lt["colors"], "types": lt["types"], "key": key, "notes": list(timeline.SEQUENCE_NOTES)})
            rep.clear()
            rep.update(name=lt["name"], key=key, tl=lt["tl"], data=data, x=max(1.0, fast["x"]), t=0.0, wall=time.time(),
                       paused=False, epoch=1, from_live=True)
        tl = rep["tl"]
        if to == "print":
            t = tl.start_end
        elif to == "change":
            now = rep_t()
            t = next((s["t"] for s in tl.steps if s.get("phase") == "change" and s["t"] > now + 0.5), now)
        rep_mark()
        rep["t"] = max(0.0, min(tl.duration, t or 0.0))
        return {"ok": True}

    @app.get("/phantom/timeline")
    def timeline_bin(key: str):
        if rep and key == rep["key"]:
            return Response(rep["data"], media_type="application/octet-stream")
        if livetl.get("tl") is not None and key == livetl.get("key"):
            return Response(livetl["data"], media_type="application/octet-stream")
        raise HTTPException(404, "keine Zeitleiste")

    started_at = time.time()

    def why_not_connected() -> dict:
        """Why the twin has no printer yet, for the page's connection badge. While the simulation is starting (the twin
        server is young, or tools\\klipper_start.ps1 has just started the VM: file tools/.sim_startet) it says so instead
        of "keine Verbindung"."""
        marker = Path(__file__).resolve().parents[1] / "tools" / ".sim_startet"
        try:
            since = time.time() - marker.stat().st_mtime
        except OSError:
            since = time.time() - started_at
        where = urllib.parse.urlsplit(klipper.url).netloc
        if since < 180:
            return {"connected": False, "starting": True, "why": "Simulation startet (seit %d s), Drucker %s antwortet noch nicht" % (since, where)}
        return {"connected": False, "starting": False, "why": "Drucker %s antwortet nicht (läuft die Simulation?)" % where}

    @app.get("/phantom/live")
    def live():
        if rep:
            return rep_status()
        try:
            st = klipper.state()
        except OSError:
            # Moonraker answers but Klipper is stopped (crash, error): the page still gets a status with the recover button
            try:
                info = json.loads(klipper.get("/printer/info", timeout=3.0))["result"]
                st = {"webhooks": {"state": info.get("state", "shutdown"), "state_message": info.get("state_message", "")}}
            except (OSError, ValueError, KeyError):
                raise HTTPException(503, json.dumps(why_not_connected(), ensure_ascii=False))
        ps, dk = st.get("print_stats") or {}, st.get("d5x_kinematics") or {}
        sv = (st.get("save_variables") or {}).get("variables") or {}
        mr = st.get("motion_report") or {}
        state, name = ps.get("state", "standby"), ps.get("filename") or ""
        # tcp_world reports the queued toolhead target, which can be several
        # moves ahead of the executed position seen by Klipper's motion report.
        live_position = mr.get("live_position")
        tcp = live_position[:3] if live_position is not None else None
        tool_known = "tool" in dk and bool(dk.get("tool_known", True))
        tool = -1 if not tool_known or int(sv.get("dx_tool_docked", 0)) == 1 else int(dk["tool"])
        key, seg, colours, excluded = None, -1, None, []
        path = klipper.jobs.get(name)
        if name and path is not None and state in ("printing", "paused", "complete", "cancelled"):
            _, offsets, colours, object_ranges = path
            key = name + PART_MARK if name in klipper.partial else name
            if key != name:
                klipper.toolpath_async(name)
            pos = (st.get("virtual_sdcard") or {}).get("file_position", 0)
            seg = bisect.bisect_right(offsets, pos) - 1
            objects = st.get("exclude_object") or {}
            cuts = objects.get("excluded_at", {})
            printed = objects.get("printed_height", {})
            for obj in objects.get("excluded_objects", []):
                cut = bisect.bisect_right(offsets, cuts[obj]) if obj in cuts else 0
                done = printed.get(obj, 0.0)
                excluded.append({"name": obj, "from": cut,
                                 "height": None if obj in cuts else done,
                                 "ranges": object_ranges.get(obj, [])})
        elif name and state in ("printing", "paused", "complete"):
            klipper.toolpath_async(name)
        if state == "printing":
            hidden["name"] = None
        elif name and hidden["name"] == name:
            key, seg, colours, excluded = None, -1, None, []
        job_kind = ""
        if key and len(path[0]):
            job_kind = "plot" if bool((path[0][:, 7] == 8).any()) else "print"
        heat = [("extruder", "T%d" % tool if tool >= 0 else "", tool if tool >= 0 else None), ("heater_bed", "Bett", None),
                ("heater_generic chamber", "Kammer", None)]
        temps = [{"name": k, "label": lab, "tool": t, "active": k == "extruder" and tool >= 0,
                  "temperature": st[k].get("temperature", 0.0), "target": st[k].get("target", 0.0)}
                 for k, lab, t in heat if k in st]
        progress = (st.get("display_status") or {}).get("progress", 0.0)
        used = ps.get("print_duration") or 0.0
        info = ps.get("info") or {}
        ready = (st.get("webhooks") or {}).get("state")
        homed = (st.get("toolhead") or {}).get("homed_axes") or ""
        referenced = ready == "ready" and all(axis in homed for axis in "xyz")
        last_motor = poses["last"]
        fresh_motor = last_motor is not None and time.monotonic() - last_motor[0] < 0.6
        if not referenced:
            tcp = list(last_motor[1][1:4]) if ready == "ready" and fresh_motor else None
        held_tcp = list(last_motor[1][1:4]) if last_motor is not None else None
        if not tool_known and last_motor is not None and last_motor[1][4] is not None:
            tool = last_motor[1][4]
        # what the printer is doing right now, in words (the twin shows it instead of a bare "printing")
        ex, bd = st.get("extruder") or {}, st.get("heater_bed") or {}
        ex_cold = ex.get("target", 0) > 0 and ex.get("temperature", 0) < ex["target"] - 2.5
        bd_cold = bd.get("target", 0) > 0 and bd.get("temperature", 0) < bd["target"] - 1.0
        moving = (mr.get("live_velocity") or 0) > 1.0
        heat_txt = ("Düse heizt auf %d° (jetzt %d°)" % (ex["target"], ex["temperature"]) if ex_cold else
                    "Bett heizt auf %d° (jetzt %d°)" % (bd["target"], bd["temperature"]) if bd_cold else "")
        if state == "paused":
            phase, activity = "Pause", "Druck ist pausiert"
        elif state == "printing" and info.get("dtc_phase"):
            phase = "Druckende"
            step = info["dtc_phase"]
            messages = {"lift": "Kopf hebt vom Druckteil ab",
                        "filament_retract": "Fährt zur Station und zieht das Filament zurück",
                        "park": "Fährt in Parkposition",
                        "dock": "Legt die Düse im Dock ab"}
            if step == "filament_cool" and ex.get("target", 0) > 0:
                target, current = ex["target"], ex.get("temperature", 0)
                verb = "kühlt auf" if current > target + 1 else "wartet auf"
                activity = "Düse %s %.0f °C (jetzt %.0f °C)" % (verb, target, current)
            else:
                activity = messages.get(step, "Bereitet den Filamentrückzug vor")
        elif (state == "printing" and tool == 8 and path is not None and len(path[0])
              and seg >= int((path[0][:, 7] == PAPER_TOOL).sum())):
            # pen plot (tab Zeichnen): no extrusion, so print_duration stays 0; the pen draws ink lines
            arr = path[0]
            pap = int((arr[:, 7] == PAPER_TOOL).sum())          # the sheet of paper is laid first, it is not a drawn line
            n_rows = len(arr) - pap
            ink = seg - pap if seg >= 0 else seg
            phase = "Zeichnen"
            activity = "Stift zeichnet" + (", Linienst\u00fcck %d/%d" % (max(ink, 0) + 1, n_rows) if seg >= 0 else "") if moving else "Stift: kurze Pause im Ablauf"
        elif state == "printing" and used < 1.0:
            # the start macro says each step (D5X start n/7); the facts next to it come from Klipper's state,
            # so the line never claims what has already happened
            phase = "Vorbereitung"
            parts, step = [], ""
            try:
                msgs = json.loads(klipper.get("/server/gcode_store?count=60"))["result"]["gcode_store"]
                start = [m for m in msgs if "D5X start" in m["message"]]
                if start:
                    step = german(re.sub(r"^(echo: |// )", "", start[-1]["message"]).splitlines()[0])
                    since = start[-1]["time"]
                    other = [m for m in msgs if m["time"] > since and re.match(r"(echo: |// )(D5X|probe at)", m["message"])
                             and "D5X start" not in m["message"] and "POSE_CHECK" not in m["message"]]
                    if other and time.time() - other[-1]["time"] < 20:
                        step += " · " + german(re.sub(r"^(echo: |// )", "", other[-1]["message"]).splitlines()[0])
            except (OSError, ValueError, KeyError):
                pass
            parts.append(step or ("Start-Makro läuft" + (", Kopf fährt" if moving else "")))
            if heat_txt:
                parts.append(heat_txt)
            parts.append("Kopf trägt T%d" % tool if tool >= 0 else "Kopf leer")
            activity = " · ".join(parts)
        elif state == "printing":
            phase = "Drucken"
            activity = (("Wartet: " + heat_txt) if heat_txt else
                        "Druckt" + (", Lage %s/%s" % (info.get("current_layer"), info.get("total_layer")) if info.get("total_layer") else "") if moving
                        else "Kurze Pause im Ablauf (Werkzeugwechsel oder Warten)")
        elif state == "complete" and not moving:
            phase, activity = "Fertig", ""
        elif (st.get("idle_timeout") or {}).get("state") == "Printing":
            # a macro runs outside a print (calibration, tool change, wipe ...): Klipper does one thing at a time
            phase = "Aktion"
            activity = "Klipper führt gerade eine Aktion aus"
            try:
                msgs = json.loads(klipper.get("/server/gcode_store?count=40"))["result"]["gcode_store"]
                last = [m["message"] for m in msgs if re.match(r"(echo: |// )(D5X|probe at)", m["message"])
                        and "POSE_CHECK" not in m["message"] and time.time() - m["time"] < 120]
                if last:
                    activity = german(re.sub(r"^(echo: |// )", "", last[-1]).splitlines()[0])
            except (OSError, ValueError, KeyError):
                pass
        else:
            phase, activity = "", ""
        if ready == "ready" and not referenced:
            phase = "Referenzfahrt" if moving else "Unreferenziert"
            activity = "G28 referenziert den Kopf" if moving else "Referenzfahrt erforderlich (G28)"
        if heatctl.get("error") and time.time() - heatctl.get("error_at", 0.0) < 30:
            activity = (activity + " · " if activity else "") + heatctl["error"]
        if opts["skip_start"] and state == "printing" and heat_txt:
            heat_skip()         # option "Aufheizen immer überspringen": the virtual heaters warm up fast in every print
        hold = bool((st.get("d5x_instant") or {}).get("hold"))
        if hold:
            activity = "Angehalten (Pause mitten im Ablauf, Heizung bleibt an)" + (" · " + activity if activity else "")
        asked = state == "printing" and not hold and time.time() - pending.get("pause", 0.0) < 120
        # coloured bar of the job: where the printer is on it (start sequence by its share of the time, then by progress)
        lt = livetl_for(name) if state in ("printing", "paused") else (livetl if livetl.get("tl") is not None and livetl.get("name") == name else None)
        bar = {}
        if lt is not None:
            ltl = lt["tl"]
            span = max(ltl.duration, lt.get("total") or 0) if lt.get("part") else ltl.duration
            if lt.get("part"):                  # only the first part of the file so far: by the time spent
                spent = float((st.get("print_stats") or {}).get("total_duration") or 0.0) * max(1.0, fast["x"])
                at_t = min(0.97 * span, spent)
            elif phase == "Vorbereitung" or not progress:
                spent = float((st.get("print_stats") or {}).get("total_duration") or 0.0) * max(1.0, fast["x"])
                at_t = min(0.97 * ltl.start_end, spent)
            else:
                at_t = ltl.start_end + min(1.0, progress) * (ltl.duration - ltl.start_end)
            bar = {"tl_key": lt["key"], "tl_t": round(at_t, 1), "tl_duration": span, "tl_part": bool(lt.get("part"))}
        return {**bar, "follow": True, "phase_label": phase, "activity": activity, "state": "printing" if state == "paused" else state, "paused": state == "paused" or hold,
                "pause_asked": asked, "halted": state == "paused" or hold, "manual": False, "time_scale": fast["x"], "tool": tool, "t": 0, "duration": 0,
                "key": key, "revision": klipper.print_revision, "seg": seg, "colors": colours, "excluded": excluded, "job_kind": job_kind, "can_clear": bool(key) and state != "printing", "sheet": sheet.get("pose"), "tcp": tcp, "held_tcp": held_tcp,
                "tool_known": tool_known, "referenced": referenced, "speed": mr.get("live_velocity", 0.0),
                "progress": progress, "remaining_s": None if phase == "Druckende" else smooth_rest(name, progress, used) * (1.0 - skipped_share(path[0] if path else None, seg, excluded)),
                "layer": info.get("current_layer"), "layers": info.get("total_layer"),
                "klippy": ready, "printer_url": urllib.parse.urlsplit(klipper.url).netloc, "message": (st.get("webhooks") or {}).get("state_message", ""),
                "faults": {"visuals": test.get("v", []), "cam": {}, "n": int(bool(test))}, "light": (st.get("output_pin light_chamber") or {}).get("value"), "lights": lights_of(st), "temps": temps, "skip_start": opts["skip_start"],
                "headless_cams": True, "cams_wanted": feeds.wanted(), "cams_full": feeds.full(),
                "job": {"name": name, "state": state, "findings": [], "checked": True} if name else None, "jobs": []}

    @app.get("/phantom/toolpath")
    def toolpath(key: str):
        if rep and key == rep["key"]:
            return Response(rep["tl"].path.tobytes(), media_type="application/octet-stream")
        path = klipper.jobs.get(key[:-len(PART_MARK)] if key.endswith(PART_MARK) else key)
        if path is None:
            raise HTTPException(404, "kein Ablauf zu diesem Auftrag")
        return Response(path[0].tobytes(), media_type="application/octet-stream")

    heatctl = {"until": 0.0}
    HEATERS = ("extruder", "heater_bed", "heater_generic bed_outer", "heater_generic chamber")
    opts = {"skip_start": False}

    @app.post("/phantom/options")
    def options(skip_start: bool):
        """The page's switch "Aufheizen immer überspringen" (the phantom printer has the same address)."""
        opts["skip_start"] = bool(skip_start)
        return {"result": "ok", "skip_start": opts["skip_start"]}
    # "DIN-A4-Blatt platzieren" (Tom, Issue 17 Punkt 10): a person lays a sheet of paper on the bed, never exactly
    # where the drawing expects it. The twin shows it (and keeps its true pose here), so the slicer's alignment via the
    # cameras can be tried and checked against the truth. Pose: centre x/y in mm, rotation in degrees.
    sheet = {"pose": None}

    @app.get("/phantom/sheet")
    def sheet_get():
        return {"sheet": sheet["pose"]}

    @app.post("/phantom/sheet")
    def sheet_set(action: str = "place", x: float | None = None, y: float | None = None, deg: float | None = None):
        if action == "remove":
            sheet["pose"] = None
            return {"ok": True, "sheet": None}
        ps = klipper.state().get("print_stats") or {}
        if ps.get("state") == "printing":
            raise HTTPException(409, "Waehrend des Auftrags wird kein Blatt hingelegt")
        import random
        rnd = random.Random()
        pose = {"x": rnd.uniform(-15.0, 15.0) if x is None else float(x), "y": rnd.uniform(-15.0, 15.0) if y is None else float(y),
                "deg": rnd.uniform(-12.0, 12.0) if deg is None else float(deg), "w": 210.0, "h": 297.0}
        # the sheet must lie on the bed: every corner inside the print circle
        import math
        a = math.radians(pose["deg"])
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx = pose["x"] + math.cos(a) * sx * 105.0 - math.sin(a) * sy * 148.5
                cy = pose["y"] + math.sin(a) * sx * 105.0 + math.cos(a) * sy * 148.5
                if math.hypot(cx, cy) > BED_R:
                    raise HTTPException(422, "Blatt laege ueber den Bettrand hinaus")
        sheet["pose"] = {k: round(v, 2) for k, v in pose.items()}
        return {"ok": True, "sheet": sheet["pose"]}

    hidden = {"name": None}      # "Platte leeren": the finished job of this file is taken off the plate (print or drawing + paper)

    @app.post("/phantom/platte_leeren")
    def platte_leeren():
        ps = klipper.state().get("print_stats") or {}
        if ps.get("state") == "printing":
            raise HTTPException(409, "Erst den Auftrag stoppen")
        hidden["name"] = ps.get("filename") or None
        return {"ok": True, "entfernt": hidden["name"]}

    def heat_fast(factor: float):
        """Simulation only: lets the virtual heaters warm up faster (factor file read by the virtual board).
        First through the printer's own address (/instant/heat, no SSH needed), then by SSH into the VM as before.
        A failure is kept and shown on the page instead of being swallowed."""
        factor = factor if factor > 1 else 0.0
        try:
            req = urllib.request.Request(klipper.url + "/instant/heat?x=%g" % factor, method="POST", data=b"")
            with urllib.request.urlopen(req, timeout=5) as r:
                if json.loads(r.read()).get("ok"):
                    heatctl.pop("error", None)
                    return True
        except (OSError, ValueError):
            pass
        cmd = "echo %g > /tmp/d5x_heat_x" % factor if factor > 1 else "rm -f /tmp/d5x_heat_x"
        why = "SSH zur Simulations-VM fehlt"
        try:
            done = subprocess.run(["ssh", "-F", "ssh_config", "-o", "BatchMode=yes", "default", cmd], cwd=VM_DIR, timeout=20,
                                  capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if done.returncode == 0:
                heatctl.pop("error", None)
                return True
            why = (done.stderr or b"").decode("utf-8", "replace").strip().splitlines()[-1:] or ["SSH-Fehler %d" % done.returncode]
            why = why[0][:120]
        except (OSError, subprocess.SubprocessError) as e:
            why = "%s" % (e.__class__.__name__,)
        if factor > 1:
            heatctl.update(error="Aufheizen überspringen geht nicht (%s)" % why, error_at=time.time())
        return False

    def heat_watch():
        """Simulation only: governs the factor of the virtual heaters. While every heated part is far from its target
        they run fast; as soon as one is close, real time,
        so Klipper's controller does not overshoot. Active for 3 minutes after "skip heating" and for as long as the
        print is played faster than 1x. (Before, the playback factor itself was the heater factor: at 20x and 100x the
        bed swung up to 100 degrees.) One thread for the life of the server; the factor is written again every 5 s."""
        cur, sent = 0.0, 0.0
        while True:
            time.sleep(0.4)
            want = 0.0
            if time.time() < heatctl["until"] or (fast["x"] > 1.0 and not fast.get("zeit")):
                try:
                    st = klipper.state()
                except OSError:
                    continue
                gaps = [st[k]["target"] - st[k].get("temperature", 0) for k in HEATERS if (st.get(k) or {}).get("target", 0) > 0]
                want = heat_factor_for(gaps, fast["x"])
                if fast.get("zeit") and fast["x"] > 1.0:
                    want = 0.0          # one clock for all (Zeitraffer): no extra factor for the heaters
            if want != cur or (want and time.time() - sent > 5):
                if heat_fast(want) or not want:
                    cur, sent = want, time.time()

    def heat_skip(seconds: float = 180.0):
        heatctl["until"] = max(heatctl["until"], time.time() + seconds)
        if not heatctl.get("on"):
            heatctl["on"] = True
            threading.Thread(target=heat_watch, daemon=True).start()

    def forward(what: str):
        # Pause and stop wait for the running macro (tool change, calibration, wipe) in Klipper, but heating must not
        # be waited for: the virtual heaters then warm up fast so the wait is over soon.
        if what in ("pause", "cancel"):
            heat_skip()
        try:
            if what == "cancel":
                # A macro that is running (heating, homing, calibration) holds Klipper's G-code lock and the normal stop
                # waits behind it. The printer side ends that macro at once (/instant/stop: heaters off, waits interrupted,
                # then CANCEL_PRINT). On an older printer side: normal cancel, and after 8 s a host restart.
                if (instant("stop") or {}).get("stop"):
                    return {"ok": True, "instant": True}
                try:
                    urllib.request.urlopen(urllib.request.Request(klipper.url + "/printer/print/cancel", method="POST", data=b""), timeout=8).read()
                except (OSError, TimeoutError):
                    threading.Thread(target=lambda: klipper.post("/printer/restart"), daemon=True).start()   # answers only when Klipper is back
                    return {"ok": True, "restart": True}
            elif what == "pause":
                # While a long command runs (start macro, tool change, wiping) the normal pause waits until it is through. The printer
                # side holds the head at once instead. Otherwise the normal pause, without holding the click.
                if (instant("hold?on=1") or {}).get("hold"):
                    return {"ok": True, "hold": True}
                pending["pause"] = time.time()
                later(lambda: klipper.post("/printer/print/pause"))
            elif what == "resume":
                held = instant("hold?on=0")
                try:
                    paused = (klipper.state().get("print_stats") or {}).get("state") == "paused"
                except OSError:
                    paused = held is None
                if paused:
                    later(lambda: klipper.post("/printer/print/resume"))
            else:
                klipper.post("/printer/print/" + what)
        except OSError as e:
            raise HTTPException(502, str(e))
        return {"ok": True}

    @app.post("/phantom/recover")
    def recover():
        """After a crash or an error ("Probe triggered prior to movement", nozzle in the plate): clears the error so the printer
        can be homed and used again. A stopped Klipper (shutdown) is restarted, a failed job is reset. Answers at once: the
        work runs in the background, and a second click while Klipper restarts does not start a second restart."""
        try:
            info = json.loads(klipper.get("/printer/info"))["result"]
        except OSError as e:
            if time.time() - recovering.get("restart", 0.0) < 25:
                return {"ok": True, "what": "restarting"}
            raise HTTPException(502, "Klipper: %s" % e)
        if info.get("state") != "ready":
            if time.time() - recovering.get("restart", 0.0) < 25:
                return {"ok": True, "what": "restarting"}
            recovering["restart"] = time.time()
            threading.Thread(target=lambda: klipper.post("/printer/firmware_restart"), daemon=True).start()
            return {"ok": True, "what": "restart"}

        def reset():
            try:
                running = (klipper.state().get("print_stats") or {}).get("state") in ("printing", "paused")
            except OSError:
                running = False
            if running:              # a macro still runs: end it, or the reset would wait behind it
                instant("stop")
                time.sleep(0.6)
            gcode("SDCARD_RESET_FILE\nCLEAR_PAUSE\nRESPOND MSG=\"D5X: Fehler quittiert, bitte neu referenzieren\"")
        later(reset)
        hidden["name"] = None
        return {"ok": True, "what": "reset"}

    @app.post("/phantom/heatskip")
    def heatskip():
        """"Alles überspringen" (Tom 2026-12-20): heaters fast, and while the start macro runs its remaining steps are left
        out (printer side /instant/skip_start): the print begins from where the head is."""
        heat_skip()
        out = instant("skip_start")
        return {"ok": True, "start_skipped": bool(out and out.get("skip"))}

    @app.post("/phantom/pause")
    def pause():
        if rep:
            rep_mark(paused=True)
            return {"ok": True}
        return forward("pause")

    @app.post("/phantom/resume")
    def resume():
        if rep:
            if rep_t() >= rep["tl"].duration:
                rep_mark()
                rep["t"] = 0.0
            rep_mark(paused=False)
            return {"ok": True}
        return forward("resume")

    @app.post("/phantom/stop")
    def stop():
        if rep:
            rep.clear()
            return {"ok": True}
        return forward("cancel")

    @app.post("/test/spaghetti")
    def test_spaghetti(an: int = 1, x: float = 0.0, y: float = 0.0):
        """Draws a heap of loose filament on the plate, to try out the fault detection."""
        test.clear()
        if an:
            inst = {"iid": 7, "anchor": {"part": [x, y, 0.3], "top": 8.0, "tool": 0, "tcp": [x, y, 8.0]}, "frozen_end": True}
            test["v"] = faultfx.spaghetti(inst, 1.0)
        return {"ok": True, "an": bool(test)}

    @app.get("/phantom/cameras")
    def cameras():
        return cams

    @app.post("/phantom/camera/{cid}/frame")
    async def camera_put(cid: str, request: Request):
        data = await request.body()
        if cid not in ids or not data.startswith(b"\xff\xd8"):
            raise HTTPException(400, "kein Bild dieser Kamera")
        feeds.put(cid, data)
        return {"ok": True}

    @app.post("/phantom/camera/{cid}/raw")
    async def camera_raw(cid: str, request: Request, w: int, h: int):
        """Raw RGBA picture from the renderer page; the JPEG is coded here (side by side on several cores)."""
        data = await request.body()
        if cid not in ids or w <= 0 or h <= 0 or len(data) != w * h * 4:
            raise HTTPException(400, "kein Bild dieser Kamera")
        import cv2
        import numpy as np

        def code():
            img = cv2.cvtColor(np.frombuffer(data, np.uint8).reshape(h, w, 4), cv2.COLOR_RGBA2BGR)
            ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
            return jpg.tobytes() if ok else None
        jpg = await asyncio.get_running_loop().run_in_executor(None, code)
        if jpg is None:
            raise HTTPException(500, "Kodierung fehlgeschlagen")
        feeds.put(cid, jpg)
        return {"ok": True}

    @app.get("/webcam/{cid}/snapshot")
    async def snapshot(cid: str, wait: float = 5.0, neu: int = 0):
        """neu=1 (C1, Tom 22.12.): only a picture rendered after this request, so a sheet just laid down is in it."""
        if cid not in ids:
            raise HTTPException(404, "unbekannte Kamera")
        feeds.want()
        feeds.want_full()
        now = time.time()
        end = now + min(max(wait, 0.0), 20.0)
        after = now + 0.6 if neu else 0.0     # the renderer page reads the twin state about twice a second

        def ok():
            f = feeds.fresh(cid)
            return f if f and f[1] >= after else None
        while not ok() and time.time() < end:
            await asyncio.sleep(0.05)
            feeds.want()
        f = ok()
        if not f:
            raise HTTPException(503, "noch kein Bild: " + (renderer.error or "der Kamera-Renderer startet"))
        return Response(f[0], media_type="image/jpeg", headers={"Cache-Control": "no-store", "X-D5X-Simulation": "1"})

    @app.get("/webcam/{cid}/stream")
    async def stream(cid: str, request: Request):
        if cid not in ids:
            raise HTTPException(404, "unbekannte Kamera")
        feeds.want()

        async def gen():
            n, last = -1, time.time()
            while time.time() - last < 90.0 and not await request.is_disconnected():
                feeds.want()
                f = feeds.fresh(cid)
                if f is None or f[2] == n:
                    await asyncio.sleep(0.01)
                    continue
                n, last = f[2], time.time()
                yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(f[0])).encode() + b"\r\n\r\n" + f[0] + b"\r\n"

        return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame", headers={"Cache-Control": "no-store"})

    # Phone app "DTC Control" from this address, talking to the SAME printer as the slicer and this page (the Klipper this
    # view follows), so it can be tested on the PC without any setting: http://127.0.0.1:<port>/dtc/
    # Folder of the app: D5X_APP_DIR, else ..\d5x-jetzt\handy-app beside this repository.
    app_dir = os.environ.get("D5X_APP_DIR", "") or str(Path(__file__).resolve().parents[2] / "d5x-jetzt" / "handy-app")
    has_app = (Path(app_dir) / "index.html").is_file()

    @app.get("/dtc/verbindung.json")
    def app_connection():
        if not has_app:
            raise HTTPException(404, "Handy-App nicht gefunden (D5X_APP_DIR)")
        return {"base": klipper.url, "quelle": "twin"}

    @app.get("/phantom/app")
    def app_there():
        return {"ok": has_app, "url": "/dtc/" if has_app else None, "drucker": klipper.url, "fenster": is_windows()}

    # Tom 21.12.: the link "Handy-App öffnen" opened a popup in the profile of the twin window (wrong size, sometimes
    # black). On Windows it now starts the same script as the start menu and the slicer: tools/handy_app.ps1 (own Edge
    # profile, 412 x 915 measured and set after start). Elsewhere the page opens the popup as before.
    @app.post("/phantom/app/fenster")
    def app_window():
        script = Path(__file__).resolve().parents[1] / "tools" / "handy_app.ps1"
        if not has_app or not is_windows() or not script.is_file():
            return {"ok": False, "why": "kein Windows oder Skript fehlt: Fenster im Browser"}
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(script)],
                         creationflags=flags, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
        return {"ok": True}

    if has_app:
        from starlette.staticfiles import StaticFiles
        app.mount("/dtc", StaticFiles(directory=app_dir, html=True), name="dtc_app")

    return app


MEMORY_WARN_MB = 3000.0       # above this the caches are dropped
MEMORY_LIMIT_MB = 6000.0      # above this the twin restarts itself (a leak must never take the machine's memory again)


def process_mb() -> float:
    """Resident memory of this process in MB (0 if it cannot be read)."""
    try:
        import psutil
        return psutil.Process().memory_info().rss / 1048576.0
    except ImportError:
        pass
    try:
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        c = Counters()
        c.cb = ctypes.sizeof(c)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        k32.K32GetProcessMemoryInfo.restype = wintypes.BOOL
        if not k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return 0.0
        return c.WorkingSetSize / 1048576.0
    except (OSError, AttributeError, ImportError):
        return 0.0


def memory_guard(app, argv, warn_mb: float = MEMORY_WARN_MB, limit_mb: float = MEMORY_LIMIT_MB, every_s: float = 10.0):
    """Watches the memory of the twin: drops the caches above warn_mb, restarts the process above limit_mb."""
    def watch():
        while True:
            time.sleep(every_s)
            mb = process_mb()
            if mb > limit_mb:
                print("Twin: %.0f MB memory, over the limit of %.0f MB: restarting." % (mb, limit_mb), flush=True)
                os.execv(sys.executable, [sys.executable, "-m", "d5x_twin.klipper_view"] + list(argv))
            if mb > warn_mb:
                print("Twin: %.0f MB memory, dropping caches." % mb, flush=True)
                for drop in getattr(app.state, "caches", []):
                    drop()
                import gc
                gc.collect()
    threading.Thread(target=watch, daemon=True).start()


def main(argv=None):
    import uvicorn

    p = argparse.ArgumentParser(prog="d5x_twin.klipper_view")
    p.add_argument("--port", type=int, default=8766)
    p.add_argument("--moonraker", default="http://127.0.0.1:7125")
    a = p.parse_args(argv)
    app = create_app(a.moonraker, default_data_dir(), a.port)
    memory_guard(app, argv if argv is not None else sys.argv[1:])
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
