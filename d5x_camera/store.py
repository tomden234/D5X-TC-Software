# SPDX-License-Identifier: AGPL-3.0-or-later
"""d5x_cameras.json (measured poses) and the configuration fragments (text only, never written to the printer)."""
from __future__ import annotations

import ipaddress
import json
import socket
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import cv2
import numpy as np

MAX = 20_000_000


def check_url(url: str) -> str:
    """Cameras live in the own network: only http(s) to loopback or private addresses."""
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname or u.username:
        raise ValueError("Nur http- oder https-Adressen ohne Zugangsdaten")
    try:
        ips = {ipaddress.ip_address(i[4][0].split("%")[0]) for i in socket.getaddrinfo(u.hostname, None)}
    except OSError:
        raise ValueError("Adresse nicht gefunden") from None
    if not ips or not all(i.is_private or i.is_loopback or i.is_link_local for i in ips):
        raise ValueError("Nur Kameras im eigenen Netz sind erlaubt")
    return url


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPEN = urllib.request.build_opener(_NoRedirect, urllib.request.ProxyHandler({}))


def grab(url: str, timeout=5.0) -> np.ndarray:
    """One picture from a snapshot or MJPEG address."""
    with OPEN.open(check_url(url), timeout=timeout) as r:
        buf = b""
        while len(buf) < MAX:
            c = r.read1(65536)
            if not c:
                break
            buf += c
            a = buf.find(b"\xff\xd8")
            b = buf.find(b"\xff\xd9", a + 2) if a >= 0 else -1
            if b > 0:
                img = cv2.imdecode(np.frombuffer(buf[a:b + 2], np.uint8), cv2.IMREAD_COLOR)
                if img is not None:
                    return img
                buf = buf[b + 2:]
    raise ValueError("kein JPEG-Bild erhalten")


def tolist(x):
    if isinstance(x, dict):
        return {k: tolist(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [tolist(v) for v in x]
    if isinstance(x, np.ndarray):
        return x.tolist()
    return x.item() if isinstance(x, np.generic) else x


class Cameras:
    def __init__(self, path):
        self.path = Path(path)
        self.d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {"schema": "d5x_cameras 0.1 (Wunsch an I1: Abschnitt cameras)", "cameras": {}}

    def put(self, cam: str, **kw):
        self.d["cameras"].setdefault(cam, {}).update(tolist(kw), updated=datetime.now().astimezone().isoformat(timespec="seconds"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.d, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    def get(self, cam: str) -> dict:
        return self.d["cameras"].get(cam, {})


UVC = {"brightness": (-64, 64), "contrast": (0, 64), "white_balance_temperature": (2800, 6500), "focus_absolute": (0, 1023)}


def fragments(cam: str, s: dict) -> dict:
    """crowsnest.conf and moonraker-obico.cfg text for one camera. Tom copies it; nothing is sent."""
    size, fps = s.get("resolution", "1920x1080"), int(s.get("fps", 15))
    if size not in ("1280x720", "1920x1080", "2560x1440", "3840x2160") or not 1 <= fps <= 30:
        raise ValueError("Auflösung oder Bildrate nicht zulässig")
    ctl = []
    for k, (lo, hi) in UVC.items():
        if s.get(k) is not None:
            v = int(s[k])
            if not lo <= v <= hi:
                raise ValueError(f"{k}: {lo} bis {hi}")
            ctl.append(f"{k}={v}")
    if s.get("focus_absolute") is not None:
        ctl.insert(0, "focus_automatic_continuous=0")
    if s.get("white_balance_temperature") is not None:
        ctl.insert(0, "white_balance_automatic=0")
    n = 1 if cam == "K1" else 2
    crow = (f"[cam {cam.lower()}]\nmode: ustreamer\nport: {8079 + n}\ndevice: /dev/v4l/by-id/HIER-DIE-KAMERA-{cam}-EINTRAGEN\nresolution: {size}\nmax_fps: {fps}\n"
            + (f"v4l2ctl: {','.join(ctl)}\n" if ctl else ""))
    sfx = "" if n == 1 else str(n)
    obico = (f"# Obico lokal (R1-F15), Bild alle 30 bis 60 s. Name muss zur Webcam in Moonraker passen.\n[webcam{'' if n == 1 else ' ' + cam.lower()}]\n"
             f"snapshot_url = http://127.0.0.1/webcam{sfx}/?action=snapshot\nstream_url = http://127.0.0.1/webcam{sfx}/?action=stream\n")
    return {"crowsnest.conf": crow, "moonraker-obico.cfg": obico}
