"""Stromzähler: Klipper-Simulation, echtes Moonraker, Oberfläche und nachgebaute Steckdose: python lauf.py
Umgebung wie messung_nacht_2312."""

import json
import os
import pathlib
import subprocess
import sys
import time

HIER = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HIER), str(HIER.parent / "messung_nacht_2312")]
sys.argv[1:] = ["bilder"]
from app import NGINX  # noqa: E402
from messen import WURZEL, Drucker  # noqa: E402
from steckdose import Steckdose  # noqa: E402

BILDER = HIER / "bilder"


def ok(bedingung, text):
    if not bedingung:
        raise AssertionError(text)
    print("ok:", text, flush=True)


def warten(f, sekunden=30):
    for _ in range(sekunden * 5):
        if f():
            return True
        time.sleep(0.2)
    return False


def lauf(d, s, seite):
    def strom():
        return d.api("server/d5x/strom")

    def zustand():
        return d.tempo()[1]["state"]

    ok(warten(lambda: strom().get("geprueft")), "Moonraker findet die Steckdose, Passwort stimmt")  # fmt: skip
    ok(strom()["offen"] == [], "Taste gesperrt, kein Abschalt-Timer, nach Stromausfall an")  # fmt: skip
    d.drucken(6)
    d.sim.zeit(10)
    d.api("printer/print/start?filename=nacht.gcode", {})
    ok(warten(lambda: strom()["druck"]), "Druck beginnt, Zähler läuft mit")
    anfang = s.wh
    while not d.tempo()[1]["print_duration"] > 0:
        time.sleep(0.05)
    d.sim.zeit(1)
    s.taste()
    ok(s.an and zustand() == "printing", "Taste an der Steckdose gedrückt: bleibt an, Druck läuft weiter")  # fmt: skip
    seite.goto("http://127.0.0.1:8090/#Status")
    seite.wait_for_function("document.body.textContent.includes('dieser Druck')")  # fmt: skip
    seite.screenshot(path=BILDER / "druck.png")
    d.moon.terminate()
    d.moon.wait()
    time.sleep(3)
    d.moonraker()
    ok(warten(lambda: strom().get("druck")), "Moonraker mitten im Druck neu gestartet: derselbe Druck zählt weiter")  # fmt: skip
    s.watt = 2612.0
    ok(warten(lambda: strom()["watt"] == 2612) and not strom()["warnung"], "2612 W, Drucker mit beiden ACE: keine Warnung")  # fmt: skip
    s.watt = 2900.0
    ok(warten(lambda: strom()["warnung"]), "2900 W: Warnung vor der Abschaltung")  # fmt: skip
    seite.wait_for_function("document.body.textContent.includes('schaltet sie ab')")  # fmt: skip
    s.watt = 1000.0
    d.sim.zeit(10)
    ok(warten(lambda: zustand() == "complete", 400), "Druck fertig")
    s.rpc("Switch.GetStatus", {})
    soll = s.wh - anfang
    ok(warten(lambda: strom()["drucke"]), "Druck ist gespeichert")
    j = strom()["drucke"][-1]
    print("    Steckdose %.1f Wh, gespeichert %.1f Wh" % (soll, j["wh"]))
    ok(abs(j["wh"] - soll) < 2.5 and not j["luecke"], "kWh stimmen mit dem Zähler der Steckdose überein")  # fmt: skip
    h = d.api("server/history/list?limit=1&order=desc")["jobs"][0]
    ok(h["filename"] == j["datei"] and abs(h["start_time"] - j["start"]) < 15, "passt zum Eintrag im Verlauf")  # fmt: skip
    seite.goto("http://127.0.0.1:8090/#Verlauf")
    seite.wait_for_function("document.body.textContent.includes('kWh')")
    seite.screenshot(path=BILDER / "verlauf.png")
    seite.goto("http://127.0.0.1:8090/#Maschine")
    seite.wait_for_selector("#strom .line")
    seite.locator(".card", has=seite.locator("#strom")).screenshot(
        path=BILDER / "karte.png"
    )
    ok(not {"Switch.Set", "Switch.Toggle"} & set(s.gerufen), "kein einziger Schaltbefehl an die Steckdose")  # fmt: skip
    d.sim.zeit(10)
    d.api("printer/print/start?filename=nacht.gcode", {})
    ok(warten(lambda: strom()["druck"]), "zweiter Druck beginnt")
    d.api("printer/emergency_stop", {})
    ok(warten(lambda: len(strom()["drucke"]) == 2 and not strom()["druck"], 10), "Not-Aus mitten im Druck: der Zähler hört auf")  # fmt: skip
    s.ende()
    ok(warten(lambda: not strom()["erreichbar"]), "Steckdose weg: gemeldet, Drucker unberührt")  # fmt: skip
    return {"steckdose_wh": round(soll, 1), "gespeichert_wh": j["wh"]}


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright

    BILDER.mkdir(exist_ok=True)
    s = Steckdose(password="nur-im-test", watt=1000.0)
    d = Drucker("strom", 7160)
    conf = d.data / "config/moonraker.conf"
    conf.write_text(conf.read_text() + "\n[d5x_strom]\naddress: 127.0.0.1:%d\npassword: {secrets.shelly.password}\n" % s.port)  # fmt: skip
    (d.data / "moonraker.secrets").write_text(
        json.dumps({"shelly": {"password": s.password}})
    )
    with d, sync_playwright() as p:
        ng = d.sim.HOME / "nginx.conf"
        ng.write_text((NGINX % {"d": d.sim.HOME, "ui": WURZEL / "deploy/d5x/ui", "port": d.port}).replace("8089", "8090"))  # fmt: skip
        web = subprocess.Popen(["nginx", "-c", str(ng)])
        b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        fehler = []
        try:
            seite = b.new_page(viewport={"width": 1100, "height": 900})
            seite.on("pageerror", lambda e: fehler.append(str(e)))
            erg = lauf(d, s, seite)
            ok(not fehler, "keine Fehler im Browser " + "; ".join(fehler))
        finally:
            web.terminate()
            b.close()
    (HIER / "ergebnis.json").write_text(json.dumps(erg, indent=1) + "\n")
    print(erg)
