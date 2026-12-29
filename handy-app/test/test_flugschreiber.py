# SPDX-License-Identifier: AGPL-3.0-or-later
# Flugschreiber (moonraker/d5x_flug.py). Echt ist Moonraker, NACHGEBILDET sind Drucker und Kameras (sim_drucker.py).
# Braucht für den Ablauf D5X_MOONRAKER (Quelltext) und D5X_SIM_PYTHON wie test_app_sim.py.
import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

APP = Path(__file__).resolve().parents[1]
KOMPONENTE = APP.parent / "moonraker" / "d5x_flug.py"
MOONRAKER = os.environ.get("D5X_MOONRAKER")
PY = os.environ.get("D5X_SIM_PYTHON", sys.executable)
sys.path.insert(0, str(KOMPONENTE.parent))
import d5x_flug  # noqa: E402


def zeile(t, kraft=None, alarm=()):
    return {"t": t, "kraft": kraft, "alarm": list(alarm), "schicht": 3}


def test_anstoss_nur_aus_messwerten():
    ruhig = [zeile(-i, 10.0 + i % 3) for i in range(60, 0, -1)]
    assert d5x_flug.anstoss(ruhig, []) is None
    stoss = [dict(p, kraft=400.0) if p["t"] == -20 else p for p in ruhig]
    assert d5x_flug.anstoss(stoss, []) == (-20, "Kraftsprung")
    assert d5x_flug.anstoss([zeile(-9), zeile(-8, alarm=["K1"])], []) == (-8, "Alarm K1")
    assert d5x_flug.anstoss([zeile(-9)], [{"t": -4, "text": "x"}]) == (-4, "Meldung der Fehlererkennung")


def test_stoss_behaelt_zeit_und_text(tmp_path):
    proben = [{"t": 100.0 + i, "kraft": 10.0, "alarm": [], "schicht": 7} for i in range(5)]
    alt = [{"t": 101.0, "text": "Fehlererkennung: alte Meldung"}]
    kopf = d5x_flug.schreiben(tmp_path, {"art": "stoss", "status_text": "Stoß gespürt: T1, 900 g", "datei": "a.gcode", "stoss_t": 103.5,
                                         "kraft_g": 900}, proben, [], alt, 105.0, 5)
    assert kopf["anstoss"] == {"t": -1.5, "quelle": "Anstoß-Wächter"} and kopf["grund"] == "Stoß gespürt: T1, 900 g"
    assert kopf["kraft_g"] == 900 and "stoss_t" not in kopf


def test_kraft_kommt_aus_der_waage_im_kopf():
    assert d5x_flug.probe(0, {"load_cell_probe": {"force_g": 12.34}})["kraft"] == 12.3
    assert d5x_flug.probe(0, {"load_cell_probe": {"force_g": None}})["kraft"] is None
    assert d5x_flug.probe(0, {})["kraft"] is None


def test_pausen_verdraengen_keinen_fehler(tmp_path):
    for i, art in enumerate(("error", "paused", "stoss", "paused")):
        d = tmp_path / f"20261223-17000{i}"
        d.mkdir()
        (d / "daten.json").write_text(json.dumps({"art": art}))
    d5x_flug.aufraeumen(tmp_path, 2)
    assert sorted(d.name for d in tmp_path.iterdir()) == ["20261223-170000", "20261223-170003"]


def test_puffer_schreiben_auf_einer_zeitachse(tmp_path):
    proben = [{"t": 100.0 + i, "kraft": None, "alarm": [], "schicht": 7} for i in range(5)]
    kopf = d5x_flug.schreiben(tmp_path, {"art": "error", "status_text": "Düse verstopft", "datei": "a.gcode"},
                              proben, [(101.0, "K1", b"x")], [], 105.0, 5)
    daten = json.loads((tmp_path / kopf["id"] / "daten.json").read_text())
    assert [p["t"] for p in daten["proben"]] == [-5, -4, -3, -2, -1]
    assert daten["bilder"]["K1"][0][0] == -4 and daten["von"] == -5 and daten["grund"] == "Düse verstopft"
    assert (tmp_path / kopf["id"] / daten["bilder"]["K1"][0][1]).read_bytes() == b"x"


def port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def bild(pg, name):
    if os.environ.get("D5X_BILDER"):
        pg.wait_for_timeout(6000)                                    # Einblendung unten ist dann weg
        pg.screenshot(path=os.path.join(os.environ["D5X_BILDER"], name + ".png"))


@pytest.fixture
def anlage(tmp_path):
    if not MOONRAKER:
        pytest.skip("D5X_MOONRAKER fehlt")
    mr, web = port(), port()
    ziel = Path(MOONRAKER) / "moonraker" / "components" / "d5x_flug.py"
    ziel.write_bytes(KOMPONENTE.read_bytes())
    konfig = tmp_path / "flug.conf"
    konfig.write_text(f"[d5x_flug]\nseconds: 4\ncameras: K1=http://127.0.0.1:{web}/cam/K1/snapshot,"
                      f" K2=http://127.0.0.1:{web}/cam/K2/snapshot\n")
    sim = subprocess.Popen([PY, str(APP / "test" / "sim_drucker.py"), "--moonraker", MOONRAKER, "--daten", str(tmp_path / "d"),
                            "--mr-port", str(mr), "--web-port", str(web), "--konfig", str(konfig)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    basis = f"http://127.0.0.1:{mr}"

    def ruf(pfad, post=False):
        with urllib.request.urlopen(urllib.request.Request(basis + pfad, data=b"" if post else None), timeout=10) as r:
            return r.read()

    def gcode(s):
        ruf("/printer/gcode/script?script=" + urllib.parse.quote(s), True)

    def fluege():
        return json.loads(ruf("/server/d5x/flug"))["result"]["fluege"]

    def warten(bedingung, was, s=30):
        ende = time.time() + s
        while time.time() < ende:
            try:
                wert = bedingung()
                if wert:
                    return wert
            except OSError:
                pass
            time.sleep(0.3)
        raise AssertionError(was)

    try:
        warten(lambda: json.loads(ruf("/server/info"))["result"]["klippy_state"] == "ready", "Moonraker startet nicht")
        yield SimpleNamespace(ruf=ruf, gcode=gcode, fluege=fluege, warten=warten, basis=basis, app=f"http://127.0.0.1:{web}/dtc/")
    finally:
        sim.terminate()
        sim.wait(20)
        ziel.unlink(missing_ok=True)


def test_ablauf_mit_echtem_moonraker(anlage):
    ruf, gcode, fluege, warten = anlage.ruf, anlage.gcode, anlage.fluege, anlage.warten
    assert fluege() == []
    gcode("SDCARD_PRINT_FILE FILENAME=Halter.gcode")
    time.sleep(6)
    gcode("SIM STOSS 900")                                       # Anstoß-Wächter: Aufnahme mit Bild, der Druck läuft weiter
    s = warten(fluege, "kein Flug nach dem Stoß")[0]
    daten = json.loads(ruf(f"/server/files/d5x_flug/{s['id']}/daten.json"))
    assert s["art"] == "stoss" and s["kraft_g"] == 900 and s["anstoss"]["quelle"] == "Anstoß-Wächter"
    assert -1.9 < s["anstoss"]["t"] < -1.4
    zeiten = [t for t, _ in daten["bilder"]["K1"]]
    assert min(zeiten) < s["anstoss"]["t"] < max(zeiten), "Bilder von vor und nach dem Stoß"
    assert json.loads(ruf("/printer/objects/query?print_stats"))["result"]["status"]["print_stats"]["state"] == "printing"
    gcode("SIM ALARM K1")
    time.sleep(1.5)
    gcode("SIM ZEILE // Fehlererkennung: spaghetti (K1) - Pause")
    gcode("SIM FEHLER Teil geloest")
    f = warten(lambda: fluege() if len(fluege()) > 1 else None, "kein Flug")[0]
    daten = json.loads(ruf(f"/server/files/d5x_flug/{f['id']}/daten.json"))
    assert f["art"] == "error" and f["grund"] == "Fehlererkennung: spaghetti (K1) - Pause"
    assert f["anstoss"]["quelle"] == "Alarm K1" and -2.8 < f["anstoss"]["t"] < -0.8
    assert -4.1 <= daten["von"] <= -3.4                         # nur die letzten `seconds`
    for reihe in (daten["proben"], [{"t": t} for t, _ in daten["bilder"]["K1"]], [{"t": t} for t, _ in daten["bilder"]["K2"]]):
        zeiten = [p["t"] for p in reihe]
        assert zeiten == sorted(zeiten) and daten["von"] <= zeiten[0] < -3 and -1 < zeiten[-1] <= 0
    assert len(daten["proben"]) >= 25 and len(daten["bilder"]["K1"]) >= 6
    assert daten["proben"][-1]["x"] is not None and daten["proben"][-1]["werkzeug"] == 1
    assert ruf(f"/server/files/d5x_flug/{f['id']}/{daten['bilder']['K1'][0][1]}")[:2] == b"\xff\xd8"


def test_stoss_karte_in_der_app(anlage):
    """Bild 11B aus Issue 147: „Stoß gespürt“, Kamerabild, „Druck läuft weiter“, „Ansehen“, und die Warnung ist abschaltbar."""
    from playwright.sync_api import sync_playwright
    anlage.gcode("SDCARD_PRINT_FILE FILENAME=Halter.gcode")
    with sync_playwright() as pw:
        exe = os.environ.get("D5X_RENDER_BROWSER")
        b = pw.chromium.launch(**({"executable_path": exe} if exe else {}))
        ctx = b.new_context(viewport={"width": 384, "height": 824}, is_mobile=True, has_touch=True, locale="de-DE", service_workers="block")
        ctx.add_init_script('localStorage.setItem("dtc_control_verbindung", JSON.stringify({base:"%s",gemerkt:true}))' % anlage.basis)
        pg, fehler = ctx.new_page(), []
        pg.on("pageerror", lambda e: fehler.append(str(e)))
        pg.goto(anlage.app)
        pg.wait_for_selector("#verb >> text=druckt", timeout=30000)
        time.sleep(3)
        anlage.gcode("SIM STOSS 900")
        pg.wait_for_selector("#flug >> text=Stoß gespürt", timeout=10000)
        text = pg.inner_text("#flug")
        assert "Kraft 900 g" in text and "Der Druck läuft weiter" in text
        pg.wait_for_function("document.querySelector('#flug img')?.naturalWidth > 0")
        assert pg.evaluate("document.querySelector('#livekarte').nextElementSibling.id") == "flug"      # gleich zu sehen
        pg.locator("#flug").scroll_into_view_if_needed()
        bild(pg, "stoss_karte")
        pg.click("#flug >> text=Ansehen")
        pg.wait_for_function("document.querySelector('.fl-buehne img')?.naturalWidth > 0")
        assert "Zum Stoß" in pg.inner_text(".fl") and pg.inner_text(".fl output").startswith("−1,")
        bild(pg, "stoss_film")
        pg.click(".fl .ff-zu")
        pg.click("#flug >> text=Nicht mehr warnen")
        pg.wait_for_selector("#flug .fl-aus", state="detached")
        pg.click("nav.unten button[data-id=mehr]")
        schalter = pg.locator("#stossw input")
        pg.wait_for_function("document.querySelector('#stossw input')?.checked === false")
        assert "Grenze noch nicht gemessen" in pg.inner_text("#stossw")
        pg.evaluate("document.querySelector('#stossw').scrollIntoView({block: 'center'})")
        bild(pg, "stoss_schalter")
        anlage.gcode("SIM STOSS 900")
        time.sleep(2.5)
        assert len(anlage.fluege()) == 1, "abgeschaltet: keine neue Aufnahme"
        schalter.click()
        pg.wait_for_function("document.querySelector('#stossw input')?.checked === true")
        time.sleep(1.5)
        assert schalter.is_checked()
        assert pg.inner_text("#verb").endswith("druckt") and not fehler
        b.close()
