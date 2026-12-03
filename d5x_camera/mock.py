# SPDX-License-Identifier: AGPL-3.0-or-later
"""Webcam mock (MJPEG and snapshot like Crowsnest/ustreamer) with pictures from the twin renderer."""
from __future__ import annotations

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2

from . import cad, render, targets


def frames(cam="K1", shift=(12.0, -8.0, 15.0), down=2.0, n=3):
    c = cad.nominal(cam)
    R = cad.rotation(c["nominal"]["look"], c["nominal"]["down_deg"] + down)
    c = dict(c, R=R, t=-R @ (c["C"] + shift))
    return [cv2.imencode(".jpg", render.picture(c, targets.load_targets()["boards"], seed=k), [1, 92])[1].tobytes() for k in range(n)]


def serve(port=8768, data: dict | None = None) -> ThreadingHTTPServer:
    data = data or {"K1": frames("K1"), "K2": frames("K2")}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            fr = data["K2" if "webcam2" in self.path else "K1"]
            if "action=snapshot" in self.path:
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(fr[0])))
                self.end_headers()
                self.wfile.write(fr[int(time.time() * 5) % len(fr)])
                return
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.end_headers()
            try:
                for k in range(10000):
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(fr[k % len(fr)]) + fr[k % len(fr)] + b"\r\n")
                    time.sleep(0.2)
            except OSError:
                pass
    s = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s
