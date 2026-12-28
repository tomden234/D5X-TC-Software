# SPDX-License-Identifier: AGPL-3.0-or-later
# DTC Control gegen test/sim_drucker.py (echtes Moonraker, nachgebildeter Drucker). Fehler, die beim Durchklicken am 22.12.
# aufgefallen sind. Braucht: D5X_MOONRAKER (Moonraker-Quelltext), D5X_SIM_PYTHON (Python mit dessen Paketen und pillow),
# playwright und Chromium/Edge/Chrome. Ohne D5X_MOONRAKER werden die Tests übersprungen. ALLES SIMULIERT.
import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not os.environ.get("D5X_MOONRAKER"), reason="D5X_MOONRAKER nicht gesetzt")


def port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    mr, web = port(), port()
    p = subprocess.Popen([os.environ.get("D5X_SIM_PYTHON", sys.executable), str(APP / "test" / "sim_drucker.py"),
                          "--moonraker", os.environ["D5X_MOONRAKER"], "--daten", str(tmp_path_factory.mktemp("sim")),
                          "--mr-port", str(mr), "--web-port", str(web)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{mr}"
    for _ in range(120):
        try:
            if json.load(urllib.request.urlopen(url + "/server/info", timeout=2))["result"]["klippy_state"] == "ready":
                break
        except Exception:
            pass
        time.sleep(0.5)
    else:
        p.kill(); pytest.fail("Simulator startet nicht")
    yield {"mr": url, "app": f"http://127.0.0.1:{web}/dtc/"}
    p.terminate()
    try:
        p.wait(15)
    except subprocess.TimeoutExpired:
        p.kill()


def gcode(sim, s):
    urllib.request.urlopen(urllib.request.Request(sim["mr"] + "/printer/gcode/script?script=" + urllib.parse.quote(s), method="POST"), timeout=10).read()


def hochladen(sim, name):
    body = f'--x\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: text/plain\r\n\r\nG28\n\r\n--x--\r\n'
    urllib.request.urlopen(urllib.request.Request(sim["mr"] + "/server/files/upload", data=body.encode(),
                                                  headers={"Content-Type": "multipart/form-data; boundary=x"}), timeout=10).read()


@pytest.fixture
def page(sim):
    from playwright.sync_api import sync_playwright
    gcode(sim, "SIM AN"); gcode(sim, "SIM STATE=standby")
    with sync_playwright() as pw:
        exe = os.environ.get("D5X_RENDER_BROWSER")
        b = pw.chromium.launch(**({"executable_path": exe} if exe else {}))
        ctx = b.new_context(viewport={"width": 384, "height": 824}, is_mobile=True, has_touch=True, locale="de-DE", service_workers="block")
        ctx.add_init_script('localStorage.setItem("dtc_control_verbindung", JSON.stringify({base:"%s",gemerkt:true}))' % sim["mr"])
        pg = ctx.new_page()
        pg.errors = []
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pg.goto(sim["app"]); pg.wait_for_selector("#verb.an", timeout=30000)
        yield pg
        assert not pg.errors
        b.close()


def tab(pg, name):
    pg.click(f"nav.unten button[data-id={name}]")


def test_neue_datei_vom_slicer_erscheint_ohne_neuladen(page, sim):
    page.wait_for_selector("#naechste .dzeile")
    hochladen(sim, "Neu_Start.gcode")
    page.wait_for_selector("#naechste >> text=Neu_Start.gcode", timeout=8000)
    tab(page, "dateien"); page.wait_for_selector("li[data-name]")
    page.fill("#such", "neu")
    hochladen(sim, "Neu_Liste.gcode")
    page.wait_for_selector("li[data-name='Neu_Liste.gcode']", timeout=8000)
    assert page.input_value("#such") == "neu"                              # Suche bleibt stehen
    assert page.locator("li[data-name]:visible").count() == 2


def test_zurueck_taste_schliesst_vollbild_und_unterseite(page):
    page.click("#vollplatz .voll"); page.wait_for_selector(".vollbild")
    page.go_back(); page.wait_for_selector(".vollbild", state="detached")
    tab(page, "dateien"); page.wait_for_selector("#such")
    page.click("[data-geh=verlauf]"); page.go_back()
    page.wait_for_selector("#kambox")
    page.click("#vollplatz .voll"); page.click(".vollbild .zu")             # selbst geschlossen: kein Rest im Zurück-Stapel
    tab(page, "mehr"); tab(page, "uebersicht"); tab(page, "kamera"); page.go_back()
    page.wait_for_selector("#kambox")
    assert "/dtc/" in page.url


def test_drucker_getrennt_wird_angezeigt_und_kommt_wieder(page, sim):
    gcode(sim, "SIM STATE=printing"); page.wait_for_selector("#verb >> text=druckt")
    gcode(sim, "SIM AUS")
    page.wait_for_selector("#verb >> text=getrennt", timeout=10000)
    assert page.locator("#pause").is_hidden()
    # Moonraker verbindet Klippy neu; der Simulator trennt, solange „aus“ gilt
    for _ in range(40):
        try:
            gcode(sim, "SIM AN"); break
        except Exception:
            time.sleep(0.5)
    page.wait_for_selector("#verb >> text=druckt", timeout=30000)


def test_doppeltipp_oeffnet_nur_einen_dialog_und_stellt_nur_einmal_an(page, sim):
    tab(page, "dateien"); page.wait_for_selector("li[data-name='Halter.gcode']", state="attached")
    knopf = "li[data-name='Halter.gcode'] button"
    if page.locator(knopf).is_hidden():
        page.click("#alle-dateien")                      # die Liste zeigt zuerst nur drei Dateien
    page.evaluate("s => { const b = document.querySelector(s); b.click(); b.click(); }", knopf)
    page.wait_for_selector("dialog.startdialog")
    assert page.locator("dialog.startdialog").count() == 1
    page.click("dialog button[value=nein]")
    gcode(sim, "SIM STATE=printing"); page.wait_for_selector(f"{knopf} >> text=Anstellen")
    page.evaluate("s => { const b = document.querySelector(s); b.click(); b.click(); }", knopf)
    page.wait_for_selector("#schlange li.naechste"); time.sleep(1)
    jobs = json.load(urllib.request.urlopen(sim["mr"] + "/server/job_queue/status"))["result"]["queued_jobs"]
    assert [j["filename"] for j in jobs] == ["Halter.gcode"]
    urllib.request.urlopen(urllib.request.Request(sim["mr"] + "/server/job_queue/job?all=true", method="DELETE")).read()


def test_dateien_ohne_verbindung_sagen_nicht_leer(page):
    page.route("**/server/files/list?root=gcodes", lambda r: r.abort())
    tab(page, "dateien")
    page.wait_for_selector("text=Keine Verbindung zum Drucker")
    assert page.locator("text=Keine Dateien").count() == 0


def test_langsames_netz_keine_doppelten_eintraege(page):
    page.route("**/server/files/list?root=gcodes", lambda r: (time.sleep(1), r.continue_()))
    tab(page, "dateien"); tab(page, "mehr"); tab(page, "dateien")
    page.wait_for_selector("li[data-name]"); page.wait_for_timeout(2500)
    namen = page.eval_on_selector_all("li[data-name]", "e => e.map(x => x.dataset.name)")
    assert len(namen) == len(set(namen))
