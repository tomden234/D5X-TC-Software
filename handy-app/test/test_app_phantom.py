# DTC Control (Handy-App DTC (5X)) gegen den Phantom-Drucker des Twins.
# Start: im Twin-Ordner  ->  python -m pytest -q <pfad>/handy-app/test/test_app_phantom.py
# Braucht: Twin (d5x_soak), playwright (Python-Paket) und ein installiertes Edge oder Chrome; lädt nichts herunter.
# Linux als root oder ohne Direct3D: D5X_RENDER_BROWSER auf test/chromium_linux.sh setzen, sonst gibt es keine Kamerabilder.
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1]
TWIN = Path(os.environ.get("D5X_TWIN", Path.cwd()))
sys.path.insert(0, str(TWIN / "tools"))


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def http(url, data=None, method=None):
    req = urllib.request.Request(url, data=data, method=method)
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read()


@pytest.fixture(scope="module")
def phantom(tmp_path_factory):
    port, work = free_port(), tmp_path_factory.mktemp("phantom")
    env = dict(os.environ, D5X_APP_DIR=str(APP), PYTHONPATH=os.pathsep.join([str(TWIN), os.environ.get("PYTHONPATH", "")]))
    p = subprocess.Popen([sys.executable, "-m", "d5x_soak", "phantom", "--port", str(port), "--time-scale", "40",
                          "--workdir", str(work / "soak"), "--dir", str(work / "ph")], cwd=TWIN, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    for _ in range(240):
        try:
            http(base + "/server/info"); break
        except Exception:
            time.sleep(0.5)
    else:
        p.kill(); pytest.fail("Phantom startet nicht")
    from make_phantom_demo import demo
    body, bnd = demo(6).encode(), "----dtc"
    form = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"root\"\r\n\r\ngcodes\r\n"
            f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"demo_app.gcode\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + body + f"\r\n--{bnd}--\r\n".encode()
    req = urllib.request.Request(base + "/server/files/upload", data=form, headers={"Content-Type": f"multipart/form-data; boundary={bnd}"})
    urllib.request.urlopen(req, timeout=30).read()
    yield base
    p.terminate()
    try:
        p.wait(10)
    except subprocess.TimeoutExpired:
        p.kill()


@pytest.fixture(scope="module")
def page(phantom):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        from d5x_soak.camrender import browser_exe          # installiertes Edge oder Chrome, nichts herunterladen
        b = pw.chromium.launch(executable_path=browser_exe(), headless=True)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="de-DE", color_scheme="dark")
        ctx.grant_permissions(["notifications"], origin=phantom)
        pg = ctx.new_page()
        pg.errors = []
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pg.add_init_script("window.__meldungen = []; window.addEventListener('dtc-meldung', e => window.__meldungen.push(e.detail));")
        pg.goto(phantom + "/dtc/")
        pg.wait_for_selector("#verb.an", timeout=30000)
        yield pg
        b.close()


def shot(pg, name):
    out = APP / "test" / "bilder"; out.mkdir(exist_ok=True)
    pg.screenshot(path=str(out / name))


def test_verbindet_ohne_eingabe_und_zeigt_bereit(page):
    assert page.locator("header h1").inner_text() == "DTC (5X)"
    assert page.locator("#verb").inner_text() in ("bereit", "fertig")
    assert page.locator("#naechste").is_visible()
    assert page.locator("#temps .kachel").count() >= 2
    assert not page.errors


def test_datei_starten_fortschritt_pause_weiter(page, phantom):
    gehe(page, "dateien")
    page.wait_for_selector("text=demo_app.gcode")
    page.click("li:has-text('demo_app.gcode') button.k-pe")
    page.click("dialog button[value=ja]")
    page.wait_for_selector("#verb.an >> text=druckt", timeout=30000)
    page.wait_for_function("parseInt(document.querySelector('#pz').textContent) >= 1", timeout=120000)
    assert page.locator("#mname").inner_text() == "demo_app.gcode"
    # Restzeit braucht Dauer > 0 oder die Schätzung aus der Datei: kurz warten statt sofort prüfen (wackelte bei genau 1 %)
    page.wait_for_function("document.querySelector('#rest').textContent.includes('Noch')", timeout=20000)
    page.wait_for_function("document.querySelector('#werkzeug-kopf').textContent.startsWith('T')", timeout=30000)   # beim Start noch kein Werkzeug am Kopf
    page.wait_for_timeout(1500)
    shot(page, "01_uebersicht_druck.png")
    page.click("#pause")
    page.wait_for_selector("#pause >> text=Fortsetzen", state="attached", timeout=30000)
    assert page.locator("#pause").inner_text() == "Fortsetzen"
    page.wait_for_timeout(2600)          # Schutz vor Doppeltipp: Der Knopf nimmt 2,5 s lang keinen zweiten Tipp an
    page.click("#pause")
    page.wait_for_selector("#verb.an >> text=druckt", timeout=30000)


def test_kamera_livestream_und_umschalter(page, phantom):
    gehe(page, "uebersicht")
    page.wait_for_selector(".kamwahl button:not(.licht):has-text('K4')", timeout=20000)
    names = page.locator(".kamwahl button[data-k] b").all_inner_texts()
    assert names == ["K1", "K2", "K3", "K4"]
    page.click(".kamwahl button:not(.licht):has-text('K4')")
    src = page.locator("#kambox .kam img").get_attribute("src")
    assert "/webcam/K4/stream" in src
    page.wait_for_function("document.querySelector('#kambox .kam img').naturalWidth > 0", timeout=60000)
    shot(page, "02_kamera_K4.png")
    page.click(".kamwahl button:not(.licht):has-text('K2')")
    page.wait_for_function("document.querySelector('#kambox .kam img').naturalWidth > 0 && document.querySelector('#kambox .kam img').src.includes('/K2/')", timeout=60000)
    page.wait_for_timeout(2500)
    assert page.locator("#kambox .kam .leer").is_hidden()
    shot(page, "03_kamera_K2.png")
    out = APP / "test" / "bilder"                          # Vorschaubilder der neuen Kamerastellen (Kamera-Paket)
    for k in ("K1", "K2", "K3", "K4"):
        (out / f"vorschau_{k}.jpg").write_bytes(http(phantom + f"/webcam/{k}/snapshot"))


def test_werkzeuge_und_temperatur(page, phantom):
    # eigenes Werkzeug an den Kopf holen: sonst hängt „genau eines ist aktiv“ davon ab, was der Test davor hinterlassen hat
    try:
        http(phantom + "/printer/gcode/script?script=T1", method="POST")
    except urllib.error.HTTPError:
        pass                                             # es läuft ein Druck: dann ist schon ein Werkzeug am Kopf
    gehe(page, "werkzeuge")
    page.wait_for_selector(".wz.an", timeout=20000)
    anzahl = page.evaluate("""async () => {
      const {app} = await import('./js/core.js');
      return Math.max(8, app.status.d5x_ace?.heads?.length || 0,
        ...Object.keys(app.status).filter(k => /^extruder[0-9]+$/.test(k)).map(k => Number(k.slice(8)) + 1));
    }""")
    assert page.locator(".wz").count() == anzahl and page.locator(".wz.an").count() == 1
    assert page.locator(".dockplan .dock").count() == anzahl and page.locator(".dockplan .dock.an").count() == 1
    shot(page, "04_werkzeuge.png")
    page.click(".wz[data-t='6']")
    page.fill("dialog input", "190")
    page.click("dialog button[value=ja]")
    import json
    deadline = time.time() + 10
    while time.time() < deadline:
        st = json.loads(http(phantom + "/printer/objects/query?extruder6=target"))
        if st["result"]["status"]["extruder6"]["target"] == 190:
            break
        time.sleep(0.3)
    assert st["result"]["status"]["extruder6"]["target"] == 190


def gehe(page, seite):
    if page.locator(f"nav.unten button[data-id={seite}]").count():
        page.click(f"nav.unten button[data-id={seite}]")
    else:
        page.evaluate(f"window.dispatchEvent(new CustomEvent('dtc-gehe', {{detail: '{seite}'}}))")
    page.wait_for_timeout(300)


def test_licht_hell_dunkel_und_testmeldung(page):
    gehe(page, "mehr")
    t0 = page.locator("#licht").inner_text()
    page.click("#licht")
    page.wait_for_function(f"document.querySelector('#licht').innerText !== {t0!r}", timeout=10000)
    # hell/dunkel folgt der Handy-Einstellung (Tom 21.12., Vorschlag 16 B), keine Wahl in der App
    assert page.locator("#thw").count() == 0
    page.emulate_media(color_scheme="light")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(244, 247, 247)"
    shot(page, "05_mehr_hell.png")
    page.emulate_media(color_scheme="dark")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(18, 23, 24)"
    page.click("#test")
    page.wait_for_function("window.__meldungen.some(m => m.text.includes('Testmeldung'))", timeout=5000)
    shot(page, "06_mehr_dunkel.png")


def test_stopp_halten_und_verlauf(page):
    # „Abgebrochen“ ist ab Werk aus (Tom 22.12., Issue 85 S): hier einschalten, dann muss die Meldung kommen
    gehe(page, "mehr")
    page.locator("#ereig label:has-text('Abgebrochen') input").check()
    # Start a fresh print once any earlier job has finished.
    gehe(page, "uebersicht")
    page.wait_for_function("/^(bereit|fertig|abgebrochen)$/.test(document.querySelector('#verb').textContent)", timeout=120000)
    gehe(page, "dateien")
    page.click("li:has-text('demo_app.gcode') button.k-pe")
    page.click("dialog button[value=ja]")
    page.wait_for_selector("#verb.an >> text=druckt", timeout=30000)
    # Stopp nur durch 1 s Halten (Tom 21.12., Vorschlag 05 B): kurzes Tippen stoppt nicht, zeigt nur den Hinweis
    page.click("#stopp")
    page.wait_for_selector(".toast:has-text('halten')", timeout=3000)
    page.wait_for_timeout(1000)
    assert page.locator("#verb").inner_text() == "druckt"
    box = page.locator("#stopp").bounding_box()
    page.mouse.move(box["x"] + 20, box["y"] + 20); page.mouse.down(); page.wait_for_timeout(1200); page.mouse.up()
    page.wait_for_function("/^(abgebrochen|bereit)$/.test(document.querySelector('#verb').textContent)", timeout=30000)
    page.wait_for_function("window.__meldungen.some(m => m.titel.includes('abgebrochen'))", timeout=10000)
    gehe(page, "verlauf")
    page.wait_for_selector(".vkachel:has-text('demo_app.gcode')", timeout=10000)
    shot(page, "07_verlauf.png")


def test_notaus_doppelt_bestaetigt(page, phantom):
    gehe(page, "mehr")
    page.click("#notaus")
    page.click("dialog button[value=ja]")                      # erste Bestätigung
    page.click("dialog button[value=nein]")                    # zweite abgelehnt -> nichts passiert
    page.wait_for_timeout(800)
    import json
    assert json.loads(http(phantom + "/printer/objects/query?webhooks"))["result"]["status"]["webhooks"]["state"] == "ready"
    page.click("#notaus")
    page.click("dialog button[value=ja]")
    page.click("dialog button[value=ja]")
    deadline = time.time() + 10
    while time.time() < deadline:
        if json.loads(http(phantom + "/printer/objects/query?webhooks"))["result"]["status"]["webhooks"]["state"] != "ready":
            break
        time.sleep(0.3)
    assert json.loads(http(phantom + "/printer/objects/query?webhooks"))["result"]["status"]["webhooks"]["state"] == "shutdown"
    assert not page.errors, page.errors
