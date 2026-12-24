# SPDX-License-Identifier: AGPL-3.0-or-later
"""Nachgestellter Drucker (Moonraker + /instant/posestream) mit bekannter Wahrheit: Maschinenzeit = 1000 + x * (Uhr - t0).

Der Kopf faehrt Kreise einer erzeugten Druckdatei, jede Bahn dauert SEG Maschinensekunden. Stoerungen wie in der VM:
Aussetzer (keine Meldungen), verspaetete Meldungen im Block, Zittern. Steuerung: POST /test/set?x=5&neu=1&pause=1."""
import json
import math
import random
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SEG, R, PER_RING, LAYERS = 0.02, 40.0, 200, 400      # 0,02 s je Bahn (1,26 mm, 63 mm/s), 4 s je Lage


def ring(k):
    a = 2 * math.pi * (k % PER_RING) / PER_RING
    return R * math.cos(a), R * math.sin(a), 0.2 * (k // PER_RING + 1)


def make_gcode():
    out, offs, at = [], [], 0

    def add(line, row=False):
        nonlocal at
        out.append(line)
        at += len(line)
        if row:
            offs.append(at)
    add("; filament_colour = #26A69A;#C32D63\nT0\nM83\n")
    for k in range(PER_RING * LAYERS):
        if k % PER_RING == 0:
            x, y, z = ring(k)
            add("G1 X%.3f Y%.3f Z%.3f\n" % (x, y, z))
        x, y, z = ring(k + 1)
        add("G1 X%.3f Y%.3f E0.05 F3780\n" % (x, y), True)
    return "".join(out).encode(), offs


GCODE, OFFS = make_gcode()


class Source:
    def __init__(self):
        self.lock = threading.Lock()
        self.x, self.base_t, self.base_w = 1.0, 1000.0, time.time()
        self.paused, self.held = False, 0.0
        self.job = 1
        self.start = self.base_t - 30.0          # der Druck laeuft schon 30 s
        self.name = "druck1.gcode"
        self.state = "printing"
        self.stall = [0.0, 0.0]                  # [alle .. s, so lang s]
        self.jitter = 0.0

    def t(self):
        return self.base_t + (time.time() - self.base_w) * self.x

    def set(self, **kw):
        with self.lock:
            t, w = self.t(), time.time()
            self.base_t, self.base_w = t, w
            if "x" in kw:
                self.x = float(kw["x"])
            if "neu" in kw:
                self.job += 1
                self.name = "druck%d.gcode" % self.job
                self.start = t
                self.paused, self.held = False, 0.0
            if "pause" in kw:
                self.paused = bool(int(kw["pause"]))
                if self.paused:
                    self.held = t - self.start
                else:
                    self.start = t - self.held
            if "stall" in kw:
                self.stall = [float(v) for v in kw["stall"].split(",")]
            if "jitter" in kw:
                self.jitter = float(kw["jitter"])

    def elapsed(self, t):
        return self.held if self.paused else max(0.0, t - self.start)

    def at(self, t):
        e = self.elapsed(t) / SEG
        k = min(int(e), PER_RING * LAYERS - 2)
        f = e - k
        a, b = ring(k), ring(k + 1)
        return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2]), k


SRC = Source()


def status():
    t = SRC.t()
    p, k = SRC.at(t)
    el = SRC.elapsed(t)
    return {"webhooks": {"state": "ready", "state_message": ""}, "toolhead": {"homed_axes": "xyz"},
            "print_stats": {"state": "paused" if SRC.paused else SRC.state, "filename": SRC.name, "total_duration": el,
                            "print_duration": el, "info": {}},
            "virtual_sdcard": {"file_position": OFFS[min(k + 100, len(OFFS) - 1)]}, "display_status": {"progress": k / len(OFFS)},
            "motion_report": {"live_position": [*p, 0], "live_velocity": 0 if SRC.paused else 63.0},
            "d5x_kinematics": {"tool": 0, "tool_known": True}, "save_variables": {"variables": {}}, "idle_timeout": {"state": "Printing"}}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json", extra=()):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        u = urllib.parse.urlsplit(self.path)
        if u.path == "/test/set":
            SRC.set(**dict(urllib.parse.parse_qsl(u.query)))
            return self.send(200, b"{}")
        if u.path == "/instant/zeit":            # wie zeitraffer.c: eine Uhr, x-mal so schnell
            SRC.set(x=dict(urllib.parse.parse_qsl(u.query))["x"])
            return self.send(200, b'{"ok": true}')
        self.send(200, b'{"ok": true}') if u.path.startswith("/instant/") else self.send(404, b"{}")

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/printer/objects/query":
            return self.send(200, json.dumps({"result": {"status": status()}}).encode())
        if path.startswith("/server/files/gcodes/"):
            rng = self.headers.get("Range")
            if rng:
                a, b = (int(v) for v in rng[6:].split("-"))
                return self.send(206, GCODE[a:b + 1], "text/plain")
            return self.send(200, GCODE, "text/plain")
        if path == "/test/truth":
            with SRC.lock:
                return self.send(200, json.dumps({"wall": time.time(), "t": SRC.t(), "x": SRC.x}).encode())
        if path == "/instant/posestream":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            rnd, last_stall = random.Random(1), time.time()
            try:
                while True:
                    every, length = SRC.stall
                    if every and time.time() - last_stall > every:
                        time.sleep(length)
                        last_stall = time.time()
                    with SRC.lock:
                        t = SRC.t()
                        p, k = SRC.at(t)
                        line = "%.4f %.3f %.3f %.3f 0 %d %d %d\n" % (t, *p, SRC.job, OFFS[max(0, k - 1)], OFFS[k])
                    if SRC.jitter:
                        time.sleep(rnd.random() * SRC.jitter)
                    self.wfile.write(line.encode())
                    self.wfile.flush()
                    time.sleep(0.033)
            except OSError:
                return
        self.send(404, b"{}")


def serve(port):
    s = ThreadingHTTPServer(("127.0.0.1", port), H)
    s.daemon_threads = True
    s.serve_forever()


if __name__ == "__main__":
    import sys
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 7199)
