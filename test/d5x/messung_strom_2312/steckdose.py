"""Nachgebaute Shelly Plug S Gen3 für Tests: RPC über HTTP mit Passwort (Digest, SHA-256), Zähler, Taste, Überlast.
Nachgebaut nach https://shelly-api-docs.shelly.cloud/gen2/ (Switch, PLUGS_UI, Authentication). Kein echtes Gerät."""

import hashlib
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def h(text):
    return hashlib.sha256(text.encode()).hexdigest()


class Steckdose:
    def __init__(self, port=0, password="", watt=0.0, zaehler=1234.5):
        self.password, self.watt, self.wh = password, watt, zaehler
        self.an, self.errors, self.gerufen = True, [], []
        # as it comes out of the box: button switches, off after a power cut, cloud on
        self.switch = {"id": 0, "initial_state": "off", "auto_off": True, "auto_off_delay": 60.0, "power_limit": 2500}  # fmt: skip
        self.ui = {"controls": {"switch:0": {"in_mode": "momentary"}}}
        self.cloud, self.plaene, self.stur = True, [], False
        self.t = time.monotonic()
        self.lock = threading.Lock()
        plug = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                if plug.password and not plug.darf(self):
                    self.send_response(401)
                    self.send_header("WWW-Authenticate", 'Digest qop="auth", realm="shellyplugsg3-test", nonce="60dc2c6b", algorithm=SHA-256')  # fmt: skip
                    self.end_headers()
                    return
                r = json.loads(body)
                try:
                    out = {"id": r["id"], "result": plug.rpc(r["method"], r.get("params") or {})}  # fmt: skip
                except KeyError:
                    out = {"id": r["id"], "error": {"code": 404, "message": "No handler for " + r["method"]}}  # fmt: skip
                text = json.dumps(out).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(text)))
                self.end_headers()
                self.wfile.write(text)

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def darf(self, r):
        a = r.headers.get("Authorization") or ""
        f = dict(re.findall(r'(\w+)="?([^",]+)"?', a))
        if not f:
            return False
        ha1 = h("admin:shellyplugsg3-test:" + self.password)
        ha2 = h("%s:%s" % (r.command, r.path))
        return f["nonce"] == "60dc2c6b" and f["response"] == h(":".join((ha1, f["nonce"], f["nc"], f["cnonce"], "auth", ha2)))  # fmt: skip

    def laufen(self):
        """energy since the last look"""
        now = time.monotonic()
        if self.an:
            self.wh += self.watt * (now - self.t) / 3600.0
        self.t = now
        if self.watt > self.switch["power_limit"]:
            self.an, self.errors = False, ["overpower"]

    def rpc(self, method, params):
        with self.lock:
            self.laufen()
            self.gerufen.append(method)
            if method == "Switch.GetStatus":
                w = self.watt if self.an else 0.0
                return {"id": 0, "source": "init", "output": self.an, "apower": w, "voltage": 230.0, "current": w / 230.0, "aenergy": {"total": round(self.wh, 3)}, "temperature": {"tC": 31.0}, "errors": self.errors}  # fmt: skip
            if method == "Switch.GetConfig":
                return dict(self.switch)
            if method == "Switch.SetConfig":
                if not self.stur:
                    self.switch.update(params["config"])
                return {"restart_required": False}
            if method == "PLUGS_UI.GetConfig":
                return self.ui
            if method == "PLUGS_UI.SetConfig":
                if not self.stur:
                    self.ui = params["config"]
                return {"restart_required": False}
            if method == "Shelly.GetDeviceInfo":
                return {"id": "shellyplugsg3-test", "gen": 3, "auth_en": bool(self.password)}  # fmt: skip
            if method == "Cloud.GetConfig":
                return {"enable": self.cloud}
            if method == "Schedule.List":
                return {"jobs": self.plaene, "rev": 1}
            if method in ("Switch.Set", "Switch.Toggle"):
                self.an = params.get("on", not self.an)
                return {"was_on": True}
            raise KeyError(method)

    def taste(self):
        """somebody presses the button on the plug"""
        with self.lock:
            self.laufen()
            if self.ui["controls"]["switch:0"]["in_mode"] == "momentary":
                self.an = not self.an

    def ende(self):
        self.server.shutdown()
        self.server.server_close()
