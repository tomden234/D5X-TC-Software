"""Zuschauer-Seite: Klipper-Simulation, echtes Moonraker, echter Wächterdienst, nginx und Browser: python lauf.py
Umgebung wie messung_nacht_2312, dazu die Pakete von dtc-watch (segno, cryptography, numpy, pillow)."""

import http.client
import http.server
import io
import os
import pathlib
import subprocess
import sys
import threading
import time

HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "messung_nacht_2312"))
sys.argv[1:] = ["bilder"]
from app import NGINX  # noqa: E402
from messen import WURZEL, Drucker  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

BILDER = HIER / "bilder"
INSTANT = """  location /instant/ { proxy_pass http://127.0.0.1:7126/; proxy_set_header Host $http_host;
   proxy_set_header X-Real-IP $remote_addr; }
"""


def ok(bedingung, text):
    if not bedingung:
        raise AssertionError(text)
    print("ok:", text, flush=True)


class Kamera(http.server.BaseHTTPRequestHandler):
    """Testbild statt Kamera"""

    def do_GET(self):
        img = Image.new("RGB", (1280, 960), (38, 44, 46))
        z = ImageDraw.Draw(img)
        z.ellipse((240, 520, 1040, 860), fill=(70, 78, 80))
        z.rectangle((520, 430, 760, 680), fill=(222, 106, 20))
        z.text((40, 40), "Testbild, keine echte Kamera", fill=(230, 235, 235), font_size=44)  # fmt: skip
        b = io.BytesIO()
        img.save(b, "JPEG")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b.getvalue())

    def log_message(self, *a):
        pass


def fragen(port, pfad, art="GET"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request(art, pfad)
    r = c.getresponse()
    r.read()
    return r.status


def lauf(d, p):
    b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
    fehler = []
    s = b.new_page(viewport={"width": 390, "height": 760})
    s.on("pageerror", lambda e: fehler.append(str(e)))
    s.on(
        "console",
        lambda m: (
            m.type == "error"
            and fehler.append(m.text + " " + m.location["url"])
        ),
    )
    d.drucken(20)
    s.goto("http://127.0.0.1:7127/")
    s.get_by_text("Gerade kein Druck").wait_for()  # fmt: skip
    ok(True, "ohne Druck: „Gerade kein Druck“")
    d.los()
    s.locator("#rest", has_text="min").wait_for()  # fmt: skip
    s.wait_for_selector("#bild:not([hidden])")
    print("   ", s.inner_text("section").split("\n"))
    s.screenshot(path=BILDER / "seite.png")
    ok(s.evaluate("document.documentElement.scrollWidth") <= 390, "Bild, Fortschritt und Restzeit auf dem Handy")  # fmt: skip
    befehle = ["/printer/emergency_stop", "/printer/print/cancel", "/printer/gcode/script?script=M112", "/instant/abort", "/abort", "/machine/shutdown"]  # fmt: skip
    ok(all(fragen(7127, x, a) in (404, 405) for x in befehle for a in ("GET", "POST")), "Befehle über die Seite: alle abgewiesen")  # fmt: skip
    ok(all(fragen(7128, x) == 404 for x in ["/", "/status", "/bild", *befehle]), "Eingang für den öffentlichen Link: antwortet auf nichts, Link ist aus")  # fmt: skip
    time.sleep(1)
    ok(d.tempo()[1]["state"] == "printing", "der Druck läuft unberührt weiter")
    u = b.new_page(viewport={"width": 1100, "height": 1000})
    u.on("pageerror", lambda e: fehler.append(str(e)))
    u.goto("http://127.0.0.1:8091/#Überwachung")
    u.wait_for_selector("#zu-an")
    ok(u.is_disabled("#zu-an"), "Karte in der Oberfläche, in der Simulation lässt sich der Link nicht einschalten")  # fmt: skip
    u.locator(".card", has=u.locator("#zuschauer")).screenshot(path=BILDER / "karte.png")  # fmt: skip
    # how the card looks with a link (made-up address)
    import segno

    wlan, link = "http://192.168.0.50:7127/", "https://drucker.beispiel.ts.net:8443/geheimcode"  # fmt: skip
    qr = [segno.make(x, micro=False).svg_data_uri(scale=8, border=4, light="#fff") for x in (wlan, link)]  # fmt: skip
    u.evaluate("([w, l, q]) => { ZUSCHAUER.now = {stunden: 24, wlan: w, wlan_qr: q[0], link: l, link_qr: q[1], bis: Date.now() / 1000 + 86400}; ZUSCHAUER.draw(); }", [wlan, link, qr])  # fmt: skip
    u.locator(".card", has=u.locator("#zuschauer")).screenshot(path=BILDER / "karte_link.png")  # fmt: skip
    ok(not fehler, "keine Fehler im Browser " + "; ".join(fehler))
    b.close()


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright

    BILDER.mkdir(exist_ok=True)
    kam = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Kamera)
    threading.Thread(target=kam.serve_forever, daemon=True).start()
    d = Drucker("zuschauer", 7170)
    conf = d.data / "config/moonraker.conf"
    conf.write_text(conf.read_text() + "\n[webcam K1]\nsnapshot_url: http://127.0.0.1:%d/\nstream_url: http://127.0.0.1:%d/\n" % ((kam.server_address[1],) * 2))  # fmt: skip
    with d, sync_playwright() as p:
        ng = d.sim.HOME / "nginx.conf"
        text = NGINX % {"d": d.sim.HOME, "ui": WURZEL / "deploy/d5x/ui", "port": d.port}  # fmt: skip
        ng.write_text(text.replace("8089", "8091").replace("  location", INSTANT + "  location", 1))  # fmt: skip
        umgebung = dict(os.environ, DTC_MOONRAKER="http://127.0.0.1:%d" % d.port, DTC_DATA=str(d.data), DTC_SIMULATION="1")  # fmt: skip
        dienste = [
            subprocess.Popen(
                [sys.executable, str(WURZEL / "deploy/d5x/watch/dtc_watch.py")],
                env=umgebung,
                stdout=subprocess.DEVNULL,
            ),  # fmt: skip
            subprocess.Popen(["nginx", "-c", str(ng)]),
        ]
        try:
            time.sleep(3)
            lauf(d, p)
        finally:
            for x in dienste:
                x.terminate()
