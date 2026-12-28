# SPDX-License-Identifier: AGPL-3.0-or-later
# Vier Fehler aus der Prüfung vom 23.12., gegen test/sim_drucker.py: stille Verbindung, verlorene Tipps beim Drucken,
# Doppeltipp auf Pause, Bedienung nach Verbindungsabbruch. Braucht dasselbe wie test_app_sim.py. ALLES SIMULIERT.
import json
import os
import time
import urllib.request

import pytest

from test_app_sim import gcode, sim, tab   # noqa: F401  (Fixture sim)

pytestmark = pytest.mark.skipif(not os.environ.get("D5X_MOONRAKER"), reason="D5X_MOONRAKER nicht gesetzt")


@pytest.fixture
def netz(sim):
    """Seite mit schaltbarem WebSocket: netz["still"] = True verschluckt alles, die Verbindung bleibt dabei „offen“."""
    from playwright.sync_api import sync_playwright
    gcode(sim, "SIM AN"); gcode(sim, "SIM STATE=standby")
    gcode(sim, "SDCARD_PRINT_FILE FILENAME=Halter.gcode")
    with sync_playwright() as pw:
        exe = os.environ.get("D5X_RENDER_BROWSER")
        b = pw.chromium.launch(**({"executable_path": exe} if exe else {}))
        ctx = b.new_context(viewport={"width": 384, "height": 824}, is_mobile=True, has_touch=True, locale="de-DE", service_workers="block")
        ctx.add_init_script('localStorage.setItem("dtc_control_verbindung", JSON.stringify({base:"%s",gemerkt:true}));'
                            'const W = WebSocket; window.dosen = []; window.WebSocket = class extends W {'
                            ' constructor(u) { super(u); window.dosen.push(this); } };' % sim["mr"])
        pg = ctx.new_page()
        n = {"page": pg, "still": False, "gesendet": []}

        def dose(ws):
            server = ws.connect_to_server()

            def hin(m):
                n["gesendet"].append(m)
                if not n["still"]:
                    server.send(m)
            ws.on_message(hin)
            server.on_message(lambda m: None if n["still"] else ws.send(m))
        pg.route_web_socket("**/websocket*", dose)
        fehler, n["posts"] = [], []
        pg.on("pageerror", lambda e: fehler.append(str(e)))
        pg.on("request", lambda r: n["posts"].append(r.url.split(sim["mr"])[-1]) if r.method == "POST" else None)
        pg.goto(sim["app"]); pg.wait_for_selector("#verb.an", timeout=30000)
        pg.wait_for_selector("#verb >> text=druckt")
        yield n
        assert not fehler
        b.close()


def abbrechen(n):
    """Verbindung weg und bleibt weg (neue Versuche bekommen keine Antwort)."""
    n["still"] = True
    n["page"].evaluate("window.dosen.at(-1).close()")
    n["page"].wait_for_selector("#verb >> text=getrennt", timeout=10000)


def test_stille_verbindung_wird_erkannt_und_kommt_wieder(netz, sim):
    pg = netz["page"]
    netz["still"] = True
    pg.wait_for_selector("#verb >> text=getrennt", timeout=25000)
    assert pg.locator("#pause").is_disabled()
    netz["still"] = False
    pg.wait_for_selector("#verb.an >> text=druckt", timeout=45000)
    assert pg.locator("#pause").is_enabled()


def test_zurueck_in_die_app_fragt_sofort_nach(netz):
    pg = netz["page"]
    netz["gesendet"].clear()
    pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    pg.wait_for_timeout(500)
    assert any("server.info" in m for m in netz["gesendet"])


def halten(pg, wahl, s=0.8):
    """Finger bleibt liegen, während mindestens ein Status ankommt."""
    pg.locator(wahl).evaluate("e => e.scrollIntoView({block: 'center'})")        # nicht hinter der Tab-Leiste
    k = pg.locator(wahl).element_handle().bounding_box()
    pg.mouse.move(k["x"] + k["width"] / 2, k["y"] + k["height"] / 2)
    pg.mouse.down(); pg.wait_for_timeout(s * 1000); pg.mouse.up()


def test_tipps_gehen_beim_drucken_nicht_verloren(netz, sim):
    pg = netz["page"]
    for _ in range(3):
        halten(pg, "#temps button >> nth=1")
        pg.wait_for_selector("dialog", timeout=2000); pg.click("dialog button[value=nein]")
        halten(pg, "#zu-werkzeugen")
        pg.wait_for_selector("#wzr.raster", timeout=2000)
        halten(pg, ".wz[data-t='1']")
        pg.wait_for_selector("dialog", timeout=2000); pg.click("dialog button[value=nein]")
        tab(pg, "uebersicht")


def test_warteschlange_entfernen_beim_drucken(netz, sim):
    pg = netz["page"]
    basis = sim["mr"] + "/server/job_queue/"
    urllib.request.urlopen(urllib.request.Request(basis + "job?filenames=Benchy.gcode", method="POST")).read()
    tab(pg, "dateien"); pg.wait_for_selector("#schlange li.naechste button")
    halten(pg, "#schlange li.naechste button")
    pg.wait_for_selector("#schlange li.naechste", state="detached", timeout=4000)
    assert json.load(urllib.request.urlopen(basis + "status"))["result"]["queued_jobs"] == []


@pytest.mark.parametrize("wo", ["start", "vollbild"])
def test_doppeltipp_auf_pause_setzt_nicht_fort(netz, wo):
    pg = netz["page"]
    knopf = "#pause"
    if wo == "vollbild":
        pg.click("#vollplatz .voll"); knopf = ".vb-pause"
        pg.evaluate("document.querySelector('.vb-leiste').hidden = false")
    pg.wait_for_timeout(2600)
    pg.locator(knopf).tap()
    pg.wait_for_selector(f"{knopf} >> text=Fortsetzen", state="attached")
    assert pg.locator(knopf).is_disabled()                                # gesperrt ist sichtbar, nicht stillschweigend
    pg.evaluate("s => document.querySelector(s).click()", knopf)          # der zweite Tipp trifft schon „Fortsetzen“
    pg.wait_for_timeout(1000)
    assert not [p for p in netz["posts"] if "resume" in p or "on=0" in p], netz["posts"]
    pg.wait_for_timeout(2000)                                             # mit Abstand geht Fortsetzen
    pg.evaluate("s => document.querySelector(s).click()", knopf)
    pg.wait_for_selector(f"{knopf} >> text=Pause", state="attached")


def test_nach_abbruch_ist_die_bedienung_gesperrt_stopp_bleibt(netz):
    pg = netz["page"]
    pg.locator("#pause").tap(); pg.wait_for_selector("#pause >> text=Fortsetzen")
    abbrechen(netz)
    assert pg.locator("#pause").is_disabled()
    assert pg.locator("#temps button >> nth=1").is_disabled()
    assert pg.locator("#stopp").is_enabled()
    pg.click("#vollplatz .voll"); assert pg.locator(".vb-pause").is_disabled(); pg.click(".vollbild .zu")
    pg.click("#zu-werkzeugen"); pg.click(".wz[data-t='1']")
    pg.wait_for_timeout(500)
    assert pg.locator("dialog").count() == 0


def test_nach_abbruch_startet_keine_datei(netz, sim):
    pg = netz["page"]
    gcode(sim, "SIM STATE=standby"); pg.wait_for_selector("#naechste .druck")
    abbrechen(netz)
    pg.wait_for_selector("#naechste .druck[disabled]")
    tab(pg, "dateien"); pg.click("li[data-name='Halter.gcode'] button")
    pg.wait_for_timeout(1000)
    assert pg.locator("dialog").count() == 0


def test_weiter_im_fehlerfenster_ohne_verbindung_sendet_nichts(netz, sim):
    pg = netz["page"]
    urllib.request.urlopen(urllib.request.Request(sim["mr"] + "/printer/print/pause", method="POST")).read()
    pg.wait_for_selector("#alarm:not([hidden])", timeout=15000)
    pg.wait_for_selector("#pause >> text=Fortsetzen")
    abbrechen(netz)
    assert pg.locator("#pause").is_disabled()
    k = pg.locator("#pause").bounding_box()
    pg.touchscreen.tap(k["x"] + k["width"] / 2, k["y"] + k["height"] / 2)
    pg.wait_for_timeout(1000)
    assert not [p for p in netz["posts"] if "resume" in p or "on=0" in p], netz["posts"]
