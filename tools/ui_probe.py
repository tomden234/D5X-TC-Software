# SPDX-License-Identifier: AGPL-3.0-or-later
"""Look at the phantom printer's device page in a headless Edge (Chrome DevTools protocol, local only).

  python tools/ui_probe.py --url http://127.0.0.1:7135/ --shot out.png [--size 1500x900] [--wait 8] [--js "expr"]
  python tools/ui_probe.py --url ... --fps 10            frames per second, long frames and script errors over 10 s

No download: uses the installed Edge and the websockets package of the venv. A throw-away profile is used.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

EDGE = (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")


def edge_exe() -> str | None:
    return next((p for p in EDGE if os.path.isfile(p)), None)


class Browser:
    def __init__(self, size=(1500, 900), port: int = 0, dark: bool | None = None):
        from websockets.sync.client import connect

        self._connect = connect
        exe = edge_exe()
        if not exe:
            raise RuntimeError("Edge nicht gefunden")
        self.profile = tempfile.mkdtemp(prefix="d5x_edge_")
        args = [exe, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={self.profile}", "--no-first-run",
                "--no-default-browser-check", "--enable-gpu", "--use-angle=d3d11", "--ignore-gpu-blocklist", "--hide-scrollbars",
                "--disable-background-timer-throttling", "--disable-renderer-backgrounding", f"--window-size={size[0]},{size[1]}", "about:blank"]
        self.proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pf = Path(self.profile) / "DevToolsActivePort"
        t0 = time.time()
        while not (pf.is_file() and pf.read_text().strip()):
            if time.time() - t0 > 30:
                raise RuntimeError("Edge startet nicht")
            time.sleep(0.1)
        port = int(pf.read_text().split()[0])
        tabs = []
        while not tabs:
            tabs = [t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list")) if t["type"] == "page"]
            time.sleep(0.1)
        self.ws = connect(tabs[0]["webSocketDebuggerUrl"], max_size=2 ** 27)
        self.n = 0
        self.errors: list[str] = []
        for m in ("Runtime.enable", "Page.enable", "Log.enable"):
            self.call(m)
        self.resize(*size)
        if dark is not None:
            self.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark" if dark else "light"}])

    def call(self, method: str, **params):
        self.n += 1
        n = self.n
        self.ws.send(json.dumps({"id": n, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv(timeout=120))
            if m.get("id") == n:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})
            if m.get("method") == "Runtime.exceptionThrown":
                d = m["params"]["exceptionDetails"]
                self.errors.append((d.get("exception") or {}).get("description") or d.get("text", ""))
            elif m.get("method") == "Runtime.consoleAPICalled" and m["params"]["type"] == "error":
                self.errors.append(" ".join(str(a.get("value", a.get("description", ""))) for a in m["params"]["args"]))
            elif m.get("method") == "Log.entryAdded" and m["params"]["entry"]["level"] == "error":
                self.errors.append(m["params"]["entry"]["text"] + " " + m["params"]["entry"].get("url", ""))

    def resize(self, w: int, h: int):
        self.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)

    def open(self, url: str):
        self.call("Page.navigate", url=url)

    def js(self, expr: str):
        r = self.call("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", r["exceptionDetails"]["text"]))
        return r["result"].get("value")

    def wait(self, seconds: float):
        t0 = time.time()
        while time.time() - t0 < seconds:
            self.js("1")                    # keeps reading events
            time.sleep(0.2)

    def shot(self, path: str):
        d = self.call("Page.captureScreenshot", format="png")["data"]
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(base64.b64decode(d))

    def renderer(self) -> str:
        return self.js("(()=>{const g=document.createElement('canvas').getContext('webgl2');const e=g&&g.getExtension('WEBGL_debug_renderer_info');"
                       "return e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):'?'})()")

    def fps(self, seconds: float, position_js: str) -> dict:
        """Frame intervals and how often the drawn nozzle position changed (position_js: expression giving it)."""
        return self.js(f"""new Promise(done=>{{const d=[],p=[];let last=performance.now(),prev='',t0=last,still=0,run=0,worst=0,tl=last;
          function f(){{const n=performance.now();d.push(n-last);last=n;const q=JSON.stringify({position_js});
            if(q!==prev){{p.push(n-tl);tl=n;prev=q;}}
            if(n-t0<{seconds * 1000})requestAnimationFrame(f);else{{d.sort((a,b)=>a-b);p.sort((a,b)=>a-b);const s=(n-t0)/1000;
              done({{fps:+(d.length/s).toFixed(1),frame_ms_p50:+d[d.length>>1].toFixed(1),frame_ms_p99:+d[Math.floor(d.length*.99)].toFixed(1),frame_ms_max:+d[d.length-1].toFixed(0),
                new_positions_per_s:+(p.length/s).toFixed(1),position_gap_ms_p99:p.length?+p[Math.floor(p.length*.99)].toFixed(0):null,position_gap_ms_max:p.length?+p[p.length-1].toFixed(0):null,
                standstill_ms_at_end:+(n-tl).toFixed(0)}});}}}}
          requestAnimationFrame(f);}})""")

    def close(self):
        try:
            self.call("Browser.close")
        except Exception:
            pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        shutil.rmtree(self.profile, ignore_errors=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:7135/")
    ap.add_argument("--shot")
    ap.add_argument("--size", default="1500x900")
    ap.add_argument("--wait", type=float, default=8.0)
    ap.add_argument("--js", action="append", default=[], help="evaluated after loading, before the screenshot")
    ap.add_argument("--fps", type=float, help="measure for so many seconds")
    ap.add_argument("--position", default="(window.d5x?window.d5x.tcp():cur.tcp)")
    ap.add_argument("--dark", action="store_true")
    ap.add_argument("--light", action="store_true")
    a = ap.parse_args(argv)
    b = Browser(tuple(int(v) for v in a.size.split("x")), dark=True if a.dark else False if a.light else None)
    try:
        b.open(a.url)
        b.wait(a.wait)
        for e in a.js:
            print(json.dumps(b.js(e), ensure_ascii=False))
            b.wait(1.0)
        if a.fps:
            print("GPU:", b.renderer())
            print(json.dumps(b.fps(a.fps, a.position)))
        if a.shot:
            b.shot(a.shot)
            print(a.shot)
        if b.errors:
            print("Skriptfehler:", *b.errors[:10], sep="\n  ")
            return 1
        return 0
    finally:
        b.close()


if __name__ == "__main__":
    sys.exit(main())
