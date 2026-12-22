#!/usr/bin/env python3
"""DTC (5X) watcher on the printer PC: camera fault detection, phone messages, time-lapse.

Talks only to Moonraker (settings and status in its database, namespace "dtc") and to the cameras
listed there. The detection model is the open Obico "spaghetti" model (obico-server, AGPL-3.0);
it runs here on the CPU, no picture leaves the PC. Phone messages (text only) go through ntfy.sh
and only if a topic is set.

Environment: DTC_MOONRAKER (default http://127.0.0.1:7125), DTC_MODEL, DTC_DATA (~/printer_data),
DTC_CAM_VIA (simulation VM: address of the PC that really serves the cameras).
"""

import io
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
from PIL import Image

# Zeitraffer of the simulation (deploy/d5x/sim/zeitraffer.c): shared file seq, magic, real0, virt0, x
ZEIT_FILE = os.environ.get("D5X_ZEIT", "/dev/shm/d5x_zeit")


def zeit_set(x):
    """New factor, anchored at now so the simulated clock does not jump (same rule as zr_set in zeitraffer.c)."""
    import mmap
    import struct

    with open(ZEIT_FILE, "r+b") as f:
        m = mmap.mmap(f.fileno(), 32)
        try:
            seq, magic, r0, v0, x0 = struct.unpack_from("<IIddd", m, 0)
            if magic != 0x5A524431 or not x0 > 0:
                raise RuntimeError("Zeitraffer-Datei ungueltig")
            r = time.monotonic()
            v = v0 + (r - r0) * x0
            struct.pack_into("<I", m, 0, seq + 1)
            struct.pack_into("<ddd", m, 8, r, v, float(x))
            struct.pack_into("<I", m, 0, seq + 2)
        finally:
            m.close()


def zeit_get():
    import struct

    try:
        with open(ZEIT_FILE, "rb") as f:
            seq, magic, r0, v0, x = struct.unpack("<IIddd", f.read(32))
        return x if magic == 0x5A524431 and x > 0 else None
    except (OSError, struct.error):
        return None


MOONRAKER = os.environ.get("DTC_MOONRAKER", "http://127.0.0.1:7125")
DATA = os.path.expanduser(os.environ.get("DTC_DATA", "~/printer_data"))
MODEL = os.path.expanduser(
    os.environ.get("DTC_MODEL", "~/dtc-watch/model.onnx")
)
CAM_VIA = os.environ.get("DTC_CAM_VIA", "")
VIDEOS = os.path.join(DATA, "zeitraffer")
FRAMES = os.path.join(VIDEOS, ".frames")

DEFAULTS = {
    "detect": True,
    "action": "pause",
    "sens": "mittel",
    "interval": 10,
    "cams": ["K1", "K2", "K3"],
    "ntfy": "",
    "nDone": True,
    "nError": True,
    "nFault": True,
    "nService": True,
    "lapse": True,
    "lapseCam": "K1",
}
LIMIT = {"niedrig": 0.6, "mittel": 0.4, "hoch": 0.25}
BOX_THRESHOLD = 0.08  # same as the Obico server
HITS = 3  # pictures in a row above the limit before anything happens
COOLDOWN = 300.0  # after an alarm: quiet time, so that "resume" is not paused again at once
KEEP_VIDEOS = 20


# --- Moonraker -------------------------------------------------------------
def call(path, body=None, method=None, timeout=15):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        MOONRAKER + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["result"]


def db_get(key, default=None):
    try:
        return call("/server/database/item?namespace=dtc&key=" + key)["value"]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return default
        raise


def db_set(key, value):
    call(
        "/server/database/item",
        {"namespace": "dtc", "key": key, "value": value},
        "POST",
    )


def cameras():
    """{id: snapshot url}; id is the first word of the camera name (K1, K2, ...)."""
    out = {}
    for c in call("/server/webcams/list")["webcams"]:
        url = c.get("snapshot_url") or ""
        if url:
            out[c["name"].split()[0]] = urllib.parse.urljoin(
                "http://127.0.0.1/", url
            )
    return out


def picture(url):
    headers = {}
    parts = urllib.parse.urlsplit(url)
    if CAM_VIA and parts.hostname in ("127.0.0.1", "localhost"):
        headers["Host"] = parts.netloc
        netloc = CAM_VIA + (":%d" % parts.port if parts.port else "")
        url = urllib.parse.urlunsplit(parts._replace(netloc=netloc))
    with urllib.request.urlopen(
        urllib.request.Request(url, headers=headers), timeout=25
    ) as r:
        return r.read()


# --- detection -------------------------------------------------------------
def nms(boxes, confs, limit=0.45):
    order, keep = confs.argsort()[::-1], []
    area = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    while order.size:
        i, rest = order[0], order[1:]
        keep.append(i)
        w = np.maximum(
            0.0,
            np.minimum(boxes[i, 2], boxes[rest, 2])
            - np.maximum(boxes[i, 0], boxes[rest, 0]),
        )
        h = np.maximum(
            0.0,
            np.minimum(boxes[i, 3], boxes[rest, 3])
            - np.maximum(boxes[i, 1], boxes[rest, 1]),
        )
        inter = w * h
        order = rest[inter / (area[i] + area[rest] - inter + 1e-9) <= limit]
    return keep


class Detector:
    def __init__(self, path):
        import onnxruntime

        opt = onnxruntime.SessionOptions()
        opt.intra_op_num_threads = 1  # Klipper must keep its CPU
        self.net = onnxruntime.InferenceSession(
            path, opt, providers=["CPUExecutionProvider"]
        )
        inp = self.net.get_inputs()[0]
        self.name, self.h, self.w = inp.name, inp.shape[2], inp.shape[3]

    # Where the build plate lies in each simulated camera picture (x, y, width, height as fractions).
    # Looked at again, enlarged: a small heap of filament is only a few pixels in the whole picture.
    PLATE = {
        "K1": (0.34, 0.40, 0.34, 0.44),
        "K2": (0.28, 0.60, 0.72, 0.40),
        "K3": (0.08, 0.45, 0.88, 0.32),
    }

    def boxes(self, jpeg, cam=""):
        """[[x1, y1, x2, y2, confidence]] in picture fractions.

        Looks at the whole picture and at the plate region of this camera.
        The strongest view counts."""
        img = Image.open(io.BytesIO(jpeg)).convert("RGB")
        regions = [
            (0.0, 0.0, 1.0, 1.0),
            self.PLATE.get(cam, (0.25, 0.25, 0.5, 0.5)),
        ]  # two views only: CPU is scarce
        views = [self._run(img, *r) for r in regions]
        return max(views, key=lambda v: sum(b[4] for b in v))

    def _run(self, img, x0, y0, sw, sh):
        w, h = img.size
        part = img.crop(
            (int(x0 * w), int(y0 * h), int((x0 + sw) * w), int((y0 + sh) * h))
        )
        data = (
            np.asarray(
                part.resize((self.w, self.h), Image.BILINEAR), np.float32
            ).transpose(2, 0, 1)[None]
            / 255.0
        )
        box, conf = self.net.run(None, {self.name: data})[:2]
        box, conf = box[0, :, 0], conf[0].max(axis=1)
        sel = conf > BOX_THRESHOLD
        box, conf = box[sel], conf[sel]
        return [
            [
                round(float(v), 3)
                for v in box[i] * (sw, sh, sw, sh) + (x0, y0, x0, y0)
            ]
            + [round(float(conf[i]), 3)]
            for i in nms(box, conf)
        ]


# --- messages --------------------------------------------------------------
def notify(cfg, title, text, urgent=False):
    topic = str(cfg.get("ntfy") or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", topic):
        return False
    body = {
        "topic": topic,
        "title": title,
        "message": text,
        "priority": 5 if urgent else 3,
    }
    try:
        urllib.request.urlopen(
            urllib.request.Request(
                "https://ntfy.sh/",
                json.dumps(body).encode(),
                {"Content-Type": "application/json"},
            ),
            timeout=15,
        ).read()
        return True
    except OSError as e:
        print("ntfy:", e, flush=True)
        return False


def service_due():
    """Names of maintenance items whose hours are used up."""
    items = (db_get("wartung") or {}).get("items") or []
    if not items:
        return []
    hours = (
        call("/server/history/totals")["job_totals"]["total_print_time"]
        / 3600.0
    )
    return [
        i["name"]
        for i in items
        if i.get("hours") and hours - i.get("base", 0) >= i["hours"]
    ]


# --- time-lapse ------------------------------------------------------------
class Lapse:
    def __init__(self):
        self.job, self.n, self.layer, self.at = None, 0, None, 0.0
        shutil.rmtree(FRAMES, ignore_errors=True)

    def start(self, name):
        stem = re.sub(
            r"[^A-Za-z0-9_-]+", "_", os.path.splitext(os.path.basename(name))[0]
        )[:60]
        self.job = time.strftime("%Y-%m-%d_%H-%M_") + stem
        self.n, self.layer, self.at = 0, None, 0.0
        shutil.rmtree(FRAMES, ignore_errors=True)
        os.makedirs(FRAMES, exist_ok=True)

    def step(self, url, layer):
        """One picture per new layer, and at least one every 20 s."""
        now = time.time()
        if now - self.at < 2 or (layer == self.layer and now - self.at < 20):
            return
        data = picture(url)
        with open(os.path.join(FRAMES, "%05d.jpg" % self.n), "wb") as f:
            f.write(data)
        self.n, self.layer, self.at = self.n + 1, layer, now

    def finish(self):
        job, self.job = self.job, None
        if not job or self.n < 2:
            return None
        fps = min(25, max(2, self.n // 8))
        out = os.path.join(VIDEOS, job + ".mp4")
        subprocess.run(
            [
                "nice",
                "-n",
                "19",
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-framerate",
                str(fps),
                "-i",
                os.path.join(FRAMES, "%05d.jpg"),
                "-threads",
                "1",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                out,
            ],
            check=True,
        )
        shutil.copy(
            os.path.join(FRAMES, "%05d.jpg" % (self.n - 1)), out[:-4] + ".jpg"
        )
        shutil.rmtree(FRAMES, ignore_errors=True)
        for old in sorted(f for f in os.listdir(VIDEOS) if f.endswith(".mp4"))[
            :-KEEP_VIDEOS
        ]:
            for ext in (".mp4", ".jpg"):
                try:
                    os.remove(os.path.join(VIDEOS, old[:-4] + ext))
                except FileNotFoundError:
                    pass
        return out


# --- main loop -------------------------------------------------------------
class Watch:
    def __init__(self):
        os.makedirs(VIDEOS, exist_ok=True)
        self.detector, self.error = None, ""
        try:
            self.detector = Detector(MODEL)
        except Exception as e:  # no model: messages and time-lapse still work
            self.error = "Modell fehlt: %s" % e
            print(self.error, flush=True)
        self.lapse = Lapse()
        self.state, self.sent = None, ("", 0.0)
        self.cams, self.scores, self.alarm = {}, {}, None
        self.last_check, self.quiet_until, self.checked_at, self.tested_at = (
            0.0,
            0.0,
            None,
            None,
        )

    def judge(self, cfg, urls, acting):
        limit = LIMIT.get(cfg["sens"], 0.4)
        for cid in cfg["cams"]:
            if cid not in urls or not self.detector:
                continue
            try:
                jpeg = picture(urls[cid])
                boxes = self.detector.boxes(jpeg, cid)
            except Exception as e:
                self.cams[cid] = {"error": str(e)[:120], "t": time.time()}
                continue
            p = sum(b[4] for b in boxes)
            s = self.scores.setdefault(cid, {"avg": 0.0, "hits": 0})
            s["avg"] += (p - s["avg"]) * 0.4
            s["hits"] = s["hits"] + 1 if p > limit else 0
            bad = s["hits"] >= HITS and s["avg"] > limit
            self.cams[cid] = {
                "p": min(100, round(p * 100)),
                "boxes": boxes[:8],
                "bad": bad,
                "t": time.time(),
            }
            if (
                acting
                and bad
                and cfg["detect"]
                and time.time() > self.quiet_until
            ):
                self.raise_alarm(cfg, cid, jpeg)

    def raise_alarm(self, cfg, cid, jpeg):
        self.quiet_until = time.time() + COOLDOWN
        with open(os.path.join(VIDEOS, "alarm.jpg"), "wb") as f:
            f.write(jpeg)
        paused = cfg["action"] == "pause"
        self.alarm = {"cam": cid, "t": time.time(), "paused": paused}
        if paused:
            # runs after the current command: a tool change in progress is finished first
            call("/printer/print/pause", method="POST", timeout=900)
        if cfg["nFault"]:
            notify(
                cfg,
                "DTC (5X): Fehler erkannt",
                "Kamera %s sieht einen Fehldruck. %s"
                % (
                    cid,
                    "Druck ist pausiert." if paused else "Bitte nachsehen.",
                ),
                True,
            )

    def tick(self):
        cfg = dict(DEFAULTS, **(db_get("watch") or {}))
        objects = call("/printer/objects/query?print_stats&webhooks")["status"]
        ps, host = objects["print_stats"], objects.get("webhooks") or {}
        state, name = ps.get("state"), ps.get("filename") or ""
        if host.get("state") == "shutdown" and state in (
            "printing",
            "paused",
        ):  # Klipper stopped hard
            state, ps = (
                "error",
                dict(
                    ps,
                    message=(host.get("state_message") or "").partition(
                        chr(10)
                    )[0],
                ),
            )
        old, self.state = self.state, state
        if state != old and old is not None:
            if state == "printing" and old != "paused":
                self.scores, self.alarm, self.quiet_until = {}, None, 0.0
            if state == "complete" and cfg["nDone"]:
                notify(cfg, "DTC (5X): Druck fertig", name)
            if state == "error" and cfg["nError"]:
                notify(
                    cfg,
                    "DTC (5X): Druckfehler",
                    ps.get("message") or name,
                    True,
                )
            if (
                state == "paused"
                and cfg["nError"]
                and time.time() > self.quiet_until
            ):
                notify(cfg, "DTC (5X): Druck pausiert", name)
            if state == "complete" and cfg["nService"]:
                due = service_due()
                if due:
                    notify(cfg, "DTC (5X): Wartung fällig", ", ".join(due))
        urls = cameras()
        if state == "printing" and cfg["lapse"] and cfg["lapseCam"] in urls:
            if not self.lapse.job:
                self.lapse.start(name)
            try:
                self.lapse.step(
                    urls[cfg["lapseCam"]],
                    (ps.get("info") or {}).get("current_layer"),
                )
            except Exception as e:
                print("Zeitraffer:", e, flush=True)
        elif (
            state in ("complete", "cancelled", "error", "standby")
            and self.lapse.job
        ):
            self.lapse.finish()
        # "check now" and "test message" buttons of the web page
        check, test = db_get("watch_check"), db_get("watch_test")
        forced = self.checked_at is not None and (check or 0) != self.checked_at
        self.checked_at = check or 0
        if self.tested_at is not None and (test or 0) != self.tested_at:
            notify(cfg, "DTC (5X)", "Testmeldung: Das Handy ist verbunden.")
        self.tested_at = test or 0
        printing = state == "printing" and ps.get("print_duration", 0) > 20
        due = time.time() - self.last_check >= max(5, float(cfg["interval"]))
        if forced or (cfg["detect"] and printing and due):
            self.last_check = time.time()
            self.judge(cfg, urls, printing)
        status = {
            "model": bool(self.detector),
            "error": self.error,
            "active": bool(cfg["detect"] and printing),
            "cams": self.cams,
            "alarm": self.alarm,
        }
        text = json.dumps(status)
        if (
            text != self.sent[0] or time.time() - self.sent[1] > 8
        ):  # spare the disk: only news and a heartbeat
            self.sent = (text, time.time())
            db_set("watch_status", dict(status, t=time.time()))


# --- instant switches --------------------------------------------------------
# Klipper runs one macro at a time, so a light switch would wait for a calibration. This small local server
# (nginx passes /instant/ to it) talks to Klipper's socket directly and sets the pin at once.
KLIPPY_SOCK = os.path.expanduser(
    os.environ.get("DTC_KLIPPY_SOCK", "~/printer_data/comms/klippy.sock")
)
INSTANT_PORT = 7126


def klippy_request(connection, method, params):
    connection.sendall(
        json.dumps({"id": 1, "method": method, "params": params}).encode()
        + b"\x03"
    )
    buf = bytearray()
    while not buf.endswith(b"\x03"):
        part = connection.recv(4096)
        if not part:
            raise ConnectionError("Klipper closed the request socket")
        buf.extend(part)
    return json.loads(buf[:-1])


def klippy_call(method, params, timeout=5):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(timeout)
        connection.connect(KLIPPY_SOCK)
        return klippy_request(connection, method, params)


def instant_server():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path.startswith(("/abort", "/stop")):
                # /stop ends a running macro and cancels the job (no restart); /abort restarts the host (last resort).
                try:
                    out = klippy_call(
                        "d5x/stop"
                        if self.path.startswith("/stop")
                        else "d5x/abort",
                        {},
                        timeout=3,
                    )
                    if "error" in out:
                        raise RuntimeError(
                            str(out["error"].get("message", out["error"]))
                        )
                    code, body = (
                        200,
                        json.dumps(dict(out.get("result", out), ok=True)),
                    )
                except Exception as e:
                    code, body = 500, json.dumps({"error": str(e)})
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body.encode())
                return
            if self.path.startswith("/skip_start"):
                try:
                    out = klippy_call("d5x/skip_start", {}, timeout=3)
                    if "error" in out:
                        raise RuntimeError(
                            str(out["error"].get("message", out["error"]))
                        )
                    res = out.get("result", {})
                    code, body = (
                        200,
                        json.dumps(dict(res, ok=bool(res.get("skip")))),
                    )
                except Exception as e:
                    code, body = 500, json.dumps({"ok": False, "error": str(e)})
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body.encode())
                return
            if self.path.startswith(("/hold", "/speed")):
                # Pause during the preparations and the simulation speed, both at once (not behind a running macro).
                try:
                    q = urllib.parse.parse_qs(
                        urllib.parse.urlsplit(self.path).query
                    )
                    if self.path.startswith("/hold"):
                        out = klippy_call(
                            "d5x/hold",
                            {"on": int(float(q.get("on", ["1"])[0]))},
                            timeout=3,
                        )
                    else:
                        out = klippy_call(
                            "d5x/speed", {"x": float(q["x"][0])}, timeout=3
                        )
                    if "error" in out:
                        raise RuntimeError(
                            str(out["error"].get("message", out["error"]))
                        )
                    code, body = (
                        200,
                        json.dumps(dict(out.get("result", {}), ok=True)),
                    )
                except Exception as e:
                    code, body = 500, json.dumps({"ok": False, "error": str(e)})
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body.encode())
                return
            if self.path.startswith("/zeit"):
                # Simulation only (Tom 21.12., Issue 43): ONE time factor for the whole simulated printer. The virtual
                # boards and klippy run with deploy/d5x/sim/zeitraffer.so (LD_PRELOAD), whose clock is read from this
                # shared file: x = 5 lets heaters, controller, moves and waits run 5 times as fast, all alike.
                try:
                    q = urllib.parse.parse_qs(
                        urllib.parse.urlsplit(self.path).query
                    )
                    x = max(1.0, min(200.0, float(q.get("x", ["1"])[0])))
                    if not os.path.exists(ZEIT_FILE):
                        raise RuntimeError(
                            "Zeitraffer der Simulation nicht aktiv (zeitraffer.so fehlt)"
                        )
                    zeit_set(x)
                    code, body = 200, json.dumps({"ok": True, "x": x})
                except Exception as e:
                    code, body = 500, json.dumps({"ok": False, "error": str(e)})
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body.encode())
                return
            if self.path.startswith("/heat"):
                # Simulation only ("skip heating" of the twin): factor for the virtual heaters, read by the virtual
                # board from /tmp/d5x_heat_x (sim/gpio.c). Refused on a machine without virtual boards.
                try:
                    q = urllib.parse.parse_qs(
                        urllib.parse.urlsplit(self.path).query
                    )
                    x = float(q.get("x", ["0"])[0])
                    if not os.path.exists("/tmp/klipper_sim_octopus"):
                        raise RuntimeError("no virtual board on this machine")
                    if x > 1.0:
                        with open("/tmp/d5x_heat_x", "w") as f:
                            f.write("%g\n" % min(x, 1000.0))
                    elif os.path.exists("/tmp/d5x_heat_x"):
                        os.remove("/tmp/d5x_heat_x")
                    code, body = (
                        200,
                        json.dumps({"ok": True, "x": x if x > 1.0 else 1.0}),
                    )
                except Exception as e:
                    code, body = 500, json.dumps({"ok": False, "error": str(e)})
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body.encode())
                return
            if self.path.startswith("/d5x/cameras"):
                out = self.camera_stub()
                self.send_response(200 if out else 404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(
                    json.dumps(out or {"error": "unknown camera"}).encode()
                )
                return
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            try:
                name, value = q["name"][0], float(q["value"][0])
                if not re.fullmatch(r"[A-Za-z0-9_]{1,40}", name):
                    raise ValueError("name")
                out = klippy_call("d5x/pin", {"name": name, "value": value})
                code, body = 200, json.dumps(out)
            except Exception as e:
                code, body = 500, json.dumps({"error": str(e)})
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body.encode())

        def camera_stub(self):
            """Camera calibration API of the slicer (/d5x/cameras). The simulated cameras sit exactly at their CAD
            pose, so they count as calibrated. On the real printer the camera service answers instead."""
            names = {"K1": "Übersicht", "K2": "Docks", "K3": "Erste Schicht"}
            path = urllib.parse.urlsplit(self.path).path.rstrip("/")
            msg = "Kamera sitzt am CAD-Platz (Simulation)"

            def cam(c):
                return {
                    "id": c,
                    "role": names[c],
                    "snapshot": "http://127.0.0.1:8766/webcam/%s/snapshot" % c,
                    "stream": "http://127.0.0.1:8766/webcam/%s/stream" % c,
                    "calibrated": True,
                    "time": None,
                    "error_px": 0.0,
                    "summary": msg,
                    "simulated": True,
                }

            parts = path.split("/")
            if len(parts) == 3:
                return {"result": {"cameras": [cam(c) for c in names]}}
            c = parts[3] if len(parts) > 3 else ""
            if c not in names:
                return None
            return {
                "result": {
                    "id": c,
                    "state": "done",
                    "step": "",
                    "progress": 1.0,
                    "waiting": False,
                    "simulated": True,
                    "steps": [],
                    "result": {"summary": msg},
                    "message": msg,
                }
            }

        def do_GET(self):
            if self.path.startswith("/d5x/cameras"):
                out = self.camera_stub()
                self.send_response(200 if out else 404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(
                    json.dumps(out or {"error": "unknown camera"}).encode()
                )
                return
            if self.path.startswith("/posestream"):
                # about 30 head positions a second as text lines "t x y z [tool]" (t: Klipper's clock); the twin reads them
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                try:
                    with socket.socket(
                        socket.AF_UNIX, socket.SOCK_STREAM
                    ) as connection:
                        connection.settimeout(2)
                        connection.connect(KLIPPY_SOCK)
                        while True:
                            t0 = time.monotonic()
                            r = (
                                klippy_request(connection, "d5x/pose", {}).get(
                                    "result"
                                )
                                or {}
                            )
                            if r.get("tcp") and r.get("known", True):
                                line = "%.4f %.3f %.3f %.3f" % (
                                    r["t"],
                                    *r["tcp"],
                                )
                                if r.get("toolpath") is not None:
                                    carried = r.get("tool")
                                    line += " %d %d %d %d" % (
                                        (
                                            carried
                                            if carried is not None
                                            else -2
                                        ),
                                        *r["toolpath"],
                                    )
                                elif r.get("tool") is not None:
                                    line += " %d" % r["tool"]
                                self.wfile.write(line.encode() + b"\n")
                                self.wfile.flush()
                            time.sleep(
                                max(0.0, 0.033 - (time.monotonic() - t0))
                            )
                except (OSError, ValueError):
                    return
            try:
                if not self.path.startswith("/pose"):
                    raise ValueError("unknown")
                out = klippy_call("d5x/pose", {}, timeout=2)
                code, body = 200, json.dumps(out.get("result", out))
            except Exception as e:
                code, body = 500, json.dumps({"error": str(e)})
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *a):
            pass

    ThreadingHTTPServer(("127.0.0.1", INSTANT_PORT), Handler).serve_forever()


def main():
    threading.Thread(target=instant_server, daemon=True).start()
    watch = Watch()
    while True:
        try:
            watch.tick()
        except (
            Exception
        ) as e:  # Moonraker or Klipper restarting: just try again
            print("tick:", repr(e), flush=True)
            time.sleep(5)
        time.sleep(2)


if __name__ == "__main__":
    main()
