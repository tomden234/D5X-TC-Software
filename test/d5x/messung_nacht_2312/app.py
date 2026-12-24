"""Nachtmodus in der Oberfläche: python app.py [Bildordner]. Umgebung wie messen.py, dazu nginx und playwright (Python)."""

import datetime
import os
import pathlib
import subprocess
import sys
import time

from messen import BERLIN, WURZEL, Drucker

if len(sys.argv) < 2:  # probedrucke.py liest sys.argv[1] beim Laden
    sys.argv.append("bilder")
BILDER = pathlib.Path(sys.argv[1]).resolve()
NGINX = """
daemon off; pid %(d)s/nginx.pid; error_log %(d)s/nginx.log;
events {}
http { include /etc/nginx/mime.types; access_log off; client_body_temp_path %(d)s;
 server { listen 127.0.0.1:8089; root %(ui)s; index index.html;
  location ~ ^/(printer|api|access|machine|server)/ { proxy_pass http://127.0.0.1:%(port)d; proxy_read_timeout 600; } } }
"""


def uhr(minuten):
    t = datetime.datetime.now(BERLIN) + datetime.timedelta(minutes=minuten)
    return t.strftime("%H:%M")


def bedienen(d):
    from playwright.sync_api import sync_playwright

    def ok(bedingung, text):
        if not bedingung:
            raise AssertionError(text)
        print("ok:", text, flush=True)

    def tempo(soll):
        for _ in range(100):
            if d.tempo()[0] == soll:
                return True
            time.sleep(0.1)
        return False

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        s = b.new_page(viewport={"width": 1100, "height": 900})
        fehler = []
        s.on("pageerror", lambda e: fehler.append(str(e)))
        s.goto("http://127.0.0.1:8089/#Einstellungen")
        s.wait_for_selector('[data-nachtset="von"]')
        ok(
            s.input_value('[data-nachtset="von"]') == "22:00"
            and s.input_value('[data-nachtset="bis"]') == "06:00",
            "Start mit 22 bis 6 Uhr",
        )
        s.locator(".card", has=s.locator("[data-nachtset]")).screenshot(
            path=BILDER / "einstellung.png"
        )

        def frage():
            s.goto("http://127.0.0.1:8089/#Dateien")
            s.click('tr[data-file="nacht.gcode"]')
            s.click('#fprev [data-print="nacht.gcode"]')
            s.wait_for_selector("#modal h3")

        # night far away: the plain question as before
        s.fill('[data-nachtset="von"]', uhr(300))
        s.fill('[data-nachtset="bis"]', uhr(400))
        s.wait_for_timeout(700)
        frage()
        ok(s.inner_text("#modal h3") == "Drucken?", "Nacht weit weg: fragt nicht nach leise")  # fmt: skip
        s.click('#modal [data-a="0"]')
        # it is night now
        d.api("server/d5x/nacht", {"von": uhr(-5), "bis": uhr(60)})
        frage()
        s.wait_for_function("document.querySelectorAll('#modal b')[1]?.textContent.includes(':')")  # fmt: skip
        ok(s.inner_text("#modal h3") == "Heute Nacht leise?", "in der Nacht fragt er vor dem Druck")  # fmt: skip
        print("   ", s.inner_text(".nachtwahl").split("\n"))
        s.locator("#modal > div").screenshot(path=BILDER / "frage.png")
        s.click('#modal [data-n="x"]')
        time.sleep(1)
        ok(d.tempo()[1]["state"] == "standby", "Abbrechen startet nichts")
        frage()
        d.sim.zeit(10)
        s.click('#modal [data-n="1"]')
        while not d.tempo()[1]["print_duration"] > 0:
            time.sleep(0.05)
        d.sim.zeit(1)
        ok(tempo(50), "Ja: Druck läuft mit 50 %")
        s.wait_for_selector('.nacht [data-nacht="0"]')
        s.wait_for_timeout(1500)
        s.locator(".card", has=s.locator(".nacht")).screenshot(
            path=BILDER / "druckauftrag.png"
        )
        s.click('.nacht [data-nacht="0"]')
        ok(tempo(100), "„Heute nicht leise“ mitten im Druck: 100 %")
        s.wait_for_selector('.nacht [data-nacht="1"]')
        s.click('.nacht [data-nacht="1"]')
        ok(tempo(50), "„Doch leise“: wieder 50 %")
        s.wait_for_timeout(2500)
        d.api("printer/gcode/script", {"script": "M220 S124"})
        s.wait_for_function("document.querySelector('.nacht')?.textContent.includes('von Hand 124')")  # fmt: skip
        s.locator(".card", has=s.locator(".nacht")).screenshot(
            path=BILDER / "hand.png"
        )
        d.api("server/d5x/nacht", {"bis": uhr(-1)})
        time.sleep(4)
        ok(d.tempo()[0] == 124, "von Hand 124 % bleibt, auch wenn die Nacht endet")  # fmt: skip
        s.set_viewport_size({"width": 390, "height": 800})
        s.wait_for_timeout(500)
        ok(s.evaluate("document.documentElement.scrollWidth") <= 390, "passt aufs Handy")  # fmt: skip
        ok(not fehler, "keine Fehler im Browser " + "; ".join(fehler))
        b.close()


if __name__ == "__main__":
    BILDER.mkdir(parents=True, exist_ok=True)
    with Drucker("nacht_app", 7150) as d:
        d.drucken(40)
        conf = d.sim.HOME / "nginx.conf"
        conf.write_text(NGINX % {"d": d.sim.HOME, "ui": WURZEL / "deploy/d5x/ui", "port": d.port})  # fmt: skip
        web = subprocess.Popen(["nginx", "-c", str(conf)])
        try:
            bedienen(d)
        finally:
            web.terminate()
