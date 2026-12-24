"""DTC (5X): the page for spectators (Issue 147, point 22): chamber picture, progress, time left. Part of dtc_watch.py.

Two listeners of their own, not behind nginx, so nothing else can be reached through them:
  port 7127  home network, address in the QR code of the interface, no code needed
  port 7128  this PC only. Tailscale Funnel may bring visitors from the internet here: https://<pc>:8443/<code>

There is nothing to forward and nothing to command: three fixed addresses, only GET, no body is read, no text of the
visitor goes on to Moonraker. What is shown was asked for by this file itself, at most every 2 seconds.

The public link is off whenever this service starts, gets a new code each time, and is off again after 24 hours: the
code is forgotten (the listener then answers 404 to everything) and the Funnel is switched off.
"""

import base64
import hashlib
import hmac
import io
import ipaddress
import json
import secrets
import shutil
import socket
import subprocess
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from dtc_push import HOME_NETS, simulation
from PIL import Image

HOME_PORT = 7127
PUBLIC_PORT = 7128
FUNNEL_PORT = 8443  # not 443: "tailscale serve" shows the whole interface there
HOURS = 24
FRESH = 2.0  # seconds a picture or state is used for everybody
KEEP = 10.0  # seconds it may still be shown while the next one is on its way
WAIT = 2.0  # seconds a visitor waits when there is none
VISITORS = 32  # requests at the same time

SCRIPT = """
const $ = id => document.getElementById(id), base = location.pathname.replace(/\\/$/, '');
const words = {printing: 'Der Drucker druckt', paused: 'Pause', complete: 'Druck fertig', cancelled: 'Druck abgebrochen', error: 'Druck gestoppt', offline: 'Drucker nicht erreichbar'};
const span = s => { const m = Math.max(1, Math.round(s / 60)); return m < 60 ? m + ' min' : Math.floor(m / 60) + ' h ' + m % 60 + ' min'; };
async function state() {
  let pause = 5000;
  try {
    const r = await fetch(base + '/status', {cache: 'no-store'});
    if (r.status === 404) { document.body.className = 'aus'; $('was').textContent = 'Dieser Link ist abgelaufen.'; return; }
    const s = await r.json(), busy = s.zustand === 'printing' || s.zustand === 'paused';
    document.body.className = busy ? 'druck' : '';
    $('was').textContent = words[s.zustand] || 'Gerade kein Druck';
    if (busy) {
      $('prozent').textContent = s.prozent + ' %';
      $('balken').value = s.prozent;
      $('rest').textContent = s.rest == null ? 'wird berechnet' : span(s.rest);
      $('fertig').textContent = s.rest == null || s.zustand === 'paused' ? '–' : new Date(Date.now() + s.rest * 1000).toLocaleTimeString('de-DE', {hour: '2-digit', minute: '2-digit'}) + ' Uhr';
    }
  } catch (e) { $('was').textContent = 'Keine Verbindung'; pause = 10000; }
  setTimeout(state, pause);
}
function picture() {
  const next = new Image();
  next.onload = () => { $('bild').src = next.src; $('bild').hidden = false; $('kein').hidden = true; setTimeout(picture, 3000); };
  next.onerror = () => { $('bild').hidden = true; $('kein').hidden = false; if (document.body.className !== 'aus') setTimeout(picture, 10000); };
  next.src = base + '/bild?' + Date.now();
}
state(); picture();
"""
STYLE = """
:root{color-scheme:light dark;--g:#f3f5f5;--k:#fff;--t:#1b2224;--m:#5d696c;--a:#0a7a80}
@media(prefers-color-scheme:dark){:root{--g:#131718;--k:#1d2324;--t:#eef2f2;--m:#9aa7aa;--a:#3cb8be}}
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0;background:var(--g);color:var(--t);font:17px/1.45 system-ui,sans-serif}
main{max-width:760px;margin:auto;padding:16px}
h1{font-size:18px;margin:0 0 12px}
.foto{background:#0c0f10;color:#b9c4c6;border-radius:14px;aspect-ratio:4/3;display:grid;place-items:center;overflow:hidden}
.foto img{width:100%;height:100%;object-fit:contain}
section{background:var(--k);border-radius:14px;padding:16px;margin-top:12px}
#was{margin:0;font-weight:600}
.lauf{display:none}.druck .lauf{display:block}.aus .foto{display:none}
#prozent{font-size:52px;font-weight:700;line-height:1.1;margin:6px 0}
progress{width:100%;height:12px;accent-color:var(--a)}
dl{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:14px 0 0}
dt{color:var(--m);font-size:15px}dd{margin:0;font-size:21px;font-weight:600}
"""
PAGE = f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><link rel="icon" href="data:,"><title>DTC (5X): zuschauen</title><style>{STYLE}</style></head>
<body><main><h1>DTC (5X)</h1>
<div class="foto"><img id="bild" alt="Blick in den Drucker" hidden><span id="kein">Kein Kamerabild</span></div>
<section><p id="was" role="status">Verbinde …</p>
<div class="lauf"><p id="prozent"></p><progress id="balken" max="100" value="0" aria-label="Fortschritt"></progress>
<dl><div><dt>Noch</dt><dd id="rest"></dd></div><div><dt>Fertig um</dt><dd id="fertig"></dd></div></dl></div></section>
</main><script>{SCRIPT}</script></body></html>""".encode()


def digest(text):
    return base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


HEADERS = {
    # the browser may run this one script and talk to this one page, nothing else
    "Content-Security-Policy": "default-src 'none'; img-src 'self' data:; connect-src 'self'; "
    f"script-src 'sha256-{digest(SCRIPT)}'; style-src 'sha256-{digest(STYLE)}'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",  # the code is part of the address
    "X-Robots-Tag": "noindex, nofollow",
    "Cache-Control": "no-store",
}


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, handler):
        self.free = threading.BoundedSemaphore(VISITORS)
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        if not self.free.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.free.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.free.release()

    def handle_error(self, request, client_address):
        pass  # visitors that hang up


class Latest:
    """The same answer for all visitors, asked for again after FRESH, one question at a time and in a thread of its own.
    Nobody waits for a camera that hangs: there is the last answer, up to KEEP old, or none after WAIT."""

    def __init__(self, ask):
        self.ask, self.value, self.at = ask, None, float("-inf")
        self.lock, self.asking = threading.Lock(), None

    def get(self):
        with self.lock:
            if self.asking is None and time.monotonic() - self.at > FRESH:
                self.asking = threading.Event()
                threading.Thread(target=self.work, daemon=True).start()
            asking = self.asking
        if asking and time.monotonic() - self.at > KEEP:
            asking.wait(WAIT)
        return self.value if time.monotonic() - self.at <= KEEP else None

    def work(self):
        try:
            value = self.ask()
        except Exception:
            value = None
        with self.lock:
            self.value, self.at = value, time.monotonic()
            self.asking.set()
            self.asking = None


class Spectators:
    def __init__(
        self,
        call,
        picture,
        cameras,
        home=("0.0.0.0", HOME_PORT),
        public=("127.0.0.1", PUBLIC_PORT),
    ):
        self.call, self.camera, self.cameras = call, picture, cameras
        self.state, self.photo = Latest(self.ask_state), Latest(self.ask_photo)
        self.code, self.since, self.until = "", 0.0, 0.0
        self.link, self.error = "", ""
        self.lock = threading.RLock()
        self.home = Server(home, self.handler(False))
        self.public = Server(public, self.handler(True))
        self.home_port = self.home.server_address[1]
        self.target = "http://127.0.0.1:%d" % self.public.server_address[1]

    def run(self):
        for s in (self.home, self.public):
            threading.Thread(target=s.serve_forever, daemon=True).start()
        self.close()  # a link left over from before a crash
        while True:
            time.sleep(20)
            self.tick()

    def tick(self):
        with self.lock:
            if self.link and not self.valid():
                self.close()

    # --- what is shown
    def ask_state(self):
        st = self.call(
            "/printer/objects/query?print_stats&webhooks&virtual_sdcard&display_status",
            timeout=5,
        )["status"]
        if (st.get("webhooks") or {}).get("state") != "ready":
            return {"zustand": "offline"}
        ps = st.get("print_stats") or {}
        state = str(ps.get("state") or "standby")
        if state not in ("printing", "paused"):
            return {"zustand": state}
        # the same numbers as in the interface: with the night mode the speed changes on the way
        done = (st.get("display_status") or {}).get("progress")
        if done is None:
            done = (st.get("virtual_sdcard") or {}).get("progress") or 0.0
        rest = None
        for path in ("/server/d5x/nacht", "/server/d5x/restzeit"):
            try:
                out = self.call(path, timeout=5)
            except (OSError, ValueError, KeyError):  # older Moonraker
                continue
            if out.get("fertig"):
                rest = out["fertig"] - time.time()
            elif out.get("rest") is not None:
                rest = out["rest"]
            if rest is not None:
                rest = max(0, round(rest))
                break
        return {
            "zustand": state,
            "prozent": min(99, max(0, int(done * 100 + 1e-6))),
            "rest": rest,
        }

    def ask_photo(self):
        urls = self.cameras()
        if not urls:
            return None
        jpeg = self.camera(urls.get("K1") or next(iter(urls.values())))
        img = Image.open(io.BytesIO(jpeg)).convert("RGB")
        img.thumbnail((960, 720))
        out = io.BytesIO()
        img.save(out, "JPEG", quality=78)  # written anew: no data about camera
        return out.getvalue()

    # --- the page
    def valid(self):
        return bool(self.code) and self.since <= time.time() < self.until

    def answer(self, what):
        """(type, bytes) of the three addresses there are, otherwise None"""
        if what == "":
            return "text/html; charset=utf-8", PAGE
        if what == "status":
            state = self.state.get() or {"zustand": "offline"}
            return "application/json", json.dumps(state).encode()
        if what == "bild":
            photo = self.photo.get()
            return ("image/jpeg", photo) if photo else None
        return None

    def handler(page, public):
        class Handler(BaseHTTPRequestHandler):
            timeout = 10
            server_version, sys_version = "DTC", ""

            def what(self):
                path = self.path.partition("?")[0]
                if not public:
                    ip = ipaddress.ip_address(self.client_address[0])
                    # a proxy on this PC would make strangers look local
                    if (
                        not any(ip in n for n in HOME_NETS)
                        or "X-Forwarded-For" in self.headers
                    ):
                        return None
                    return path[1:]
                code, _, rest = path[1:].partition("/")
                if not page.valid() or not hmac.compare_digest(
                    code.encode(), page.code.encode()
                ):
                    return None
                return rest

            def do_GET(self):
                what = self.what()
                out = None if what is None else page.answer(what)
                self.reply(200 if out else 404, *(out or ("text/plain", b"")))

            def reply(self, status, kind, body):
                self.send_response(status)
                for k, v in HEADERS.items():
                    self.send_header(k, v)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def send_error(self, code, message=None, explain=None):
                # every method but GET ends here, before anything of it is read
                self.close_connection = True
                self.reply(405 if code == 501 else code, "text/plain", b"")

            def log_message(self, *a):
                pass  # the address holds the code

        return Handler

    # --- public link
    def tailscale(self, *args, timeout=20):
        r = subprocess.run(
            ["tailscale", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
        if r.returncode:
            raise ValueError((r.stderr or r.stdout).strip()[:300])
        return r.stdout

    def funnels(self):
        """({"name:port": handlers} of everything public on this PC, handlers on our port)"""
        cfg = json.loads(self.tailscale("funnel", "status", "--json") or "{}")
        cfg = cfg or {}
        public, ours = {}, None
        for c in (cfg, *(cfg.get("Foreground") or {}).values()):
            web = c.get("Web") or {}
            for where, on in (c.get("AllowFunnel") or {}).items():
                if on:
                    public[where] = (web.get(where) or {}).get("Handlers")
            for where, w in web.items():
                if where.endswith(":%d" % FUNNEL_PORT):
                    ours = w.get("Handlers")
        return public, ours

    def others(self, public):
        """Something else on this PC is public. On port 443 that would be the whole interface with Moonraker."""
        return [w for w in public if not w.endswith(":%d" % FUNNEL_PORT)]

    def mine(self, handlers):
        return handlers == {"/": {"Proxy": self.target}}

    def open(self):
        with self.lock:
            if simulation():
                raise ValueError("In der Simulation bleibt der Link aus")
            if not shutil.which("tailscale"):
                raise ValueError("Tailscale ist auf diesem PC nicht eingerichtet")  # fmt: skip
            public, there = self.funnels()
            if self.others(public):
                raise ValueError(self.warning(public))
            if there is not None and not self.mine(there):
                raise ValueError("Port %d wird von Tailscale schon anders benutzt" % FUNNEL_PORT)  # fmt: skip
            status = json.loads(self.tailscale("status", "--json"))
            name = status["Self"]["DNSName"].rstrip(".")
            where = "%s:%d" % (name, FUNNEL_PORT)
            self.code = secrets.token_urlsafe(24)
            self.since = time.time()
            self.until = self.since + HOURS * 3600
            self.link = "https://%s/%s" % (where, self.code)
            try:
                self.tailscale("funnel", "--bg", "--https=%d" % FUNNEL_PORT, self.target)  # fmt: skip
                # believe only what Tailscale says afterwards
                public, there = self.funnels()
                if set(public) != {where} or not self.mine(there):
                    raise ValueError("Tailscale zeigt nicht nur die Zuschauer-Seite, Link wieder aus")  # fmt: skip
            except BaseException:
                self.close()
                raise

    def close(self):
        """First the code, that alone locks the page, then the way to it."""
        with self.lock:
            self.code = ""
            self.until = 0.0
            self.error = ""
            if not simulation() and shutil.which("tailscale"):
                try:
                    if self.mine(self.funnels()[1]):
                        self.tailscale("funnel", "--https=%d" % FUNNEL_PORT, "off")  # fmt: skip
                except (OSError, ValueError, subprocess.TimeoutExpired) as e:
                    # link stays set: tick() tries again
                    self.error = "Seite gesperrt, aber Tailscale meldet: %s" % e
                    return
            self.link = ""

    def warning(self, public):
        other = self.others(public)
        return (
            "Achtung, %s ist schon öffentlich. Bitte zuerst ausschalten: sudo tailscale funnel --https=%s off"
            % (other[0], other[0].rpartition(":")[2])
            if other
            else ""
        )

    # --- for the interface (/instant/zuschauer/..., home network or logged in only)
    def home_address(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.connect(("192.0.2.1", 9))  # sends nothing, picks the network
                ip = s.getsockname()[0]
            except OSError:
                return ""
        a = ipaddress.ip_address(ip)
        if a.is_loopback or not any(a in n for n in HOME_NETS):
            return ""
        return "http://%s:%d/" % (ip, self.home_port)

    def overview(self):
        import segno

        def qr(url):
            return url and segno.make(url, error="m", micro=False).svg_data_uri(
                scale=8, border=4, light="#fff", dark="#000"
            )

        home, link = self.home_address(), self.link if self.valid() else ""
        warn = self.error
        if not warn and not simulation() and shutil.which("tailscale"):
            try:
                warn = self.warning(self.funnels()[0])
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass
        return {
            "wlan": home,
            "wlan_qr": qr(home),
            "link": link,
            "link_qr": qr(link),
            "bis": self.until if link else None,
            "stunden": HOURS,
            "simulation": simulation(),
            "warnung": warn,
        }

    def http(self, method, path, headers):
        """(status, dict). The caller has checked who asks."""
        origin = headers.get("Origin")
        if origin and urllib.parse.urlsplit(origin).netloc != headers.get(
            "Host"
        ):  # a foreign web page open in a browser at home
            return 403, {"fehler": "fremde Seite"}
        try:
            if method == "POST" and path == "an":
                self.open()
            elif method == "POST" and path == "aus":
                self.close()
            elif method != "GET" or path:
                return 404, {"fehler": "unbekannt"}
            return 200, self.overview()
        except subprocess.TimeoutExpired:
            return 502, {"fehler": "Tailscale antwortet nicht. Ist Funnel in der Tailscale-Verwaltung erlaubt?"}  # fmt: skip
        except (OSError, ValueError, KeyError, TypeError) as e:
            return 502, {"fehler": str(e) or type(e).__name__}
