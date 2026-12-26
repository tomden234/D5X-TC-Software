# DTC Control – Aufgabe 1 (JETZT2): Feinschliff, Livestream härten, Sicherheit. Gegen den Phantom-Drucker des Twins.
# Start wie test_app_phantom.py (im Twin-Ordner):  python -m pytest -q <pfad>/handy-app/test
# Eigener Phantom-Prozess (Modul-Fixture), damit die Abnahme-Tests in test_app_phantom.py unverändert laufen.
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

from test_app_phantom import APP, http, phantom, page, shot   # noqa: F401  (Fixtures)


def gehe(pg, seite):
    # vier Tabs unten (Tom 21.12., Vorschlag 17 A); Werkzeuge, Verlauf, Zeichnen hängen an einem Tab
    if pg.locator(f"nav.unten button[data-id={seite}]").count():
        pg.click(f"nav.unten button[data-id={seite}]")
    else:
        pg.evaluate(f"window.dispatchEvent(new CustomEvent('dtc-gehe', {{detail: '{seite}'}}))")
    pg.wait_for_timeout(300)


def target(base, heizer):
    return json.loads(http(base + f"/printer/objects/query?{heizer}=target"))["result"]["status"][heizer]["target"]


def lade_hoch(base, name, text="G28\nG1 X0 Y0 Z5 F3000\n"):
    bnd = "----dtc"
    form = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"root\"\r\n\r\ngcodes\r\n"
            f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\nContent-Type: application/octet-stream\r\n\r\n"
            ).encode() + text.encode() + f"\r\n--{bnd}--\r\n".encode()
    req = urllib.request.Request(base + "/server/files/upload", data=form, headers={"Content-Type": f"multipart/form-data; boundary={bnd}"})
    urllib.request.urlopen(req, timeout=30).read()


# ------------------------------------------------------------------ Dockplan, Druckerbelegung und Temperatur-Grenzen
def test_dockplan_und_gemeldete_belegung(page):
    gehe(page, "werkzeuge")
    page.wait_for_selector("#dockbild img[src*='/K4/']")
    page.wait_for_selector(".dockplan .dock >> nth=7")
    ace = page.evaluate("""async () => {
      const {app} = await import('./js/core.js');
      return app.status.d5x_ace || {};
    }""")
    kacheln = page.locator(".wz")
    assert page.locator(".dockplan .dock").count() == kacheln.count() >= 8
    for i, mm in enumerate(("0,25", "0,5", "0,5", "0,5", "0,5", "0,5", "0,5", "1,0")):
        kopf = (ace.get("heads") or [])
        if i not in ace.get("empty_tools", []) and i != ace.get("pen_tool") and not (i < len(kopf) and kopf[i].get("nozzle")):
            assert f"{mm} mm" in page.locator(".dockplan .dock").nth(i).inner_text()
    for i in ace.get("empty_tools", []):
        leer = page.locator(f".wz[data-t='{i}']")
        assert "kein Werkzeug" in leer.inner_text() and "°C" not in leer.inner_text()
        leer.click()
        page.wait_for_selector(f".toast:has-text('T{i}: kein Werkzeug')", timeout=3000)
    if ace.get("pen_tool", -1) >= 0:
        i = ace["pen_tool"]
        stift = page.locator(f".wz[data-t='{i}']")
        assert "Stift" in stift.inner_text() and "keine Heizung" in stift.inner_text() and "°C" not in stift.inner_text()
        stift.click()
        page.wait_for_selector(f".toast:has-text('T{i} ist der Stift')", timeout=3000)
    assert "°C" in page.locator(".wz[data-t='0']").inner_text()
    assert page.locator("dialog").count() == 0
    shot(page, "08_werkzeuge_10.png")


def test_temperatur_grenzen_und_rueckfrage_ueber_260(page, phantom):
    gehe(page, "werkzeuge")
    page.wait_for_selector(".wz[data-t='6']")
    page.click(".wz[data-t='6']"); page.fill("dialog input", "999"); page.click("dialog button[value=ja]")
    page.wait_for_selector(".toast:has-text('höchstens 300')", timeout=3000)
    page.click(".wz[data-t='6']"); page.fill("dialog input", "-5"); page.click("dialog button[value=ja]")
    page.wait_for_selector(".toast:has-text('Ungültiger Wert')", timeout=3000)
    page.click(".wz[data-t='6']"); page.fill("dialog input", "270"); page.click("dialog button[value=ja]")
    page.wait_for_selector("dialog:has-text('260')", timeout=3000)   # zweite Rückfrage
    page.click("dialog button[value=nein]")
    page.wait_for_timeout(800)
    assert target(phantom, "extruder6") not in (270, 999)
    page.click(".wz[data-t='6']"); page.fill("dialog input", "270"); page.click("dialog button[value=ja]")
    page.wait_for_selector("dialog:has-text('260')", timeout=3000)
    page.click("dialog button[value=ja]")
    deadline = time.time() + 10
    while time.time() < deadline and target(phantom, "extruder6") != 270:
        time.sleep(0.3)
    assert target(phantom, "extruder6") == 270
    page.click(".wz[data-t='6']"); page.fill("dialog input", "0"); page.click("dialog button[value=ja]")


# ------------------------------------------------------------------ Ein Licht-Knopf (Tom 22.12.)
def test_ein_licht_knopf(page):
    gesendet = []
    page.on("request", lambda r: gesendet.append(urllib.parse.unquote(r.url)) if "/printer/gcode/script" in r.url else None)
    gehe(page, "mehr")
    assert page.locator("#kanaele").count() == 0
    gehe(page, "uebersicht")
    page.wait_for_selector(".lichtplatz .licht")
    assert page.locator("button.licht").count() == 1
    page.click(".lichtplatz .licht")
    page.wait_for_timeout(500)
    assert any("script=LICHT_UMSCHALTEN" in g for g in gesendet)


# ------------------------------------------------------------------ Dateien: 200 Stück, Suche, wenige Anfragen
def test_dateisuche_mit_200_dateien(page, phantom):
    for i in range(200):
        lade_hoch(phantom, f"teil_{i:03d}.gcode")
    meta = []
    page.on("request", lambda r: meta.append(r.url) if "/server/files/metadata" in r.url else None)
    gehe(page, "uebersicht"); gehe(page, "dateien")
    page.wait_for_selector("li[data-name='teil_199.gcode']", timeout=20000)
    n = page.locator("li[data-name]").count()
    assert n >= 200
    assert page.locator("#anz").inner_text() == f"{n} Dateien"
    page.wait_for_timeout(1500)
    assert len(meta) < 60, len(meta)                                  # nur sichtbare Zeilen, nicht alle 200+
    page.fill("#such", "teil_137")
    assert page.locator("li[data-name]:visible").count() == 1
    page.fill("#such", "TEIL 13")                                      # Wörter, ohne Groß/Klein
    assert page.locator("li[data-name]:visible").count() == 12         # teil_013, teil_113, teil_130..139
    assert page.locator("#anz").inner_text() == f"12 von {n}"
    shot(page, "09_dateien_suche.png")
    page.fill("#such", "")
    assert page.locator("li[data-name]:visible").count() == n


# ------------------------------------------------------------------ Livestream härten
def kamera_gross(page):
    # B4 (Tom 22.12.): Tippen im Kamera-Raster öffnet sofort das Vollbild; Kamerabild mit Umschalter bleibt auf der Übersicht
    gehe(page, "uebersicht")
    page.wait_for_selector("#kamreihe .kamwahl button", timeout=20000)


def test_kamera_offline_markiert_und_verbindet_selbst_neu(page):
    page.route("**/webcam/K3/stream*", lambda r: r.abort())
    kamera_gross(page)
    page.wait_for_selector(".kamwahl button:has-text('K3')", timeout=20000)
    page.click(".kamwahl button:has-text('K3')")
    page.wait_for_selector("#kambox .kam.offline", timeout=10000)
    assert "offline" in page.locator("#kambox .kam .leer").inner_text()
    assert "aus" in page.locator(".kamwahl button:has-text('K3')").get_attribute("class")
    shot(page, "10_kamera_offline.png")
    page.click(".kamwahl button:has-text('K2')")                      # die anderen Kameras laufen weiter
    page.wait_for_function("document.querySelector('#kambox .kam img').src.includes('/K2/') && document.querySelector('#kambox .kam img').naturalWidth > 0", timeout=60000)
    assert "aus" in page.locator(".kamwahl button:has-text('K3')").get_attribute("class")
    page.click(".kamwahl button:has-text('K3')")
    page.wait_for_selector("#kambox .kam.offline", timeout=10000)
    page.unroute("**/webcam/K3/stream*")                               # Kamera wieder da: ohne Tippen neu verbunden
    page.wait_for_function("document.querySelector('#kambox .kam img').src.includes('/K3/') && document.querySelector('#kambox .kam img').naturalWidth > 0"
                           " && !document.querySelector('#kambox .kam').classList.contains('offline')", timeout=40000)
    page.wait_for_function("!document.querySelector('.kamwahl button.an').classList.contains('aus')", timeout=5000)


def test_stream_pausiert_im_hintergrund(page):
    kamera_gross(page)
    page.click(".kamwahl button:has-text('K2')")
    page.wait_for_function("document.querySelector('#kambox .kam img').src.includes('/stream')", timeout=10000)
    page.evaluate("Object.defineProperty(document, 'hidden', {value: true, configurable: true}); document.dispatchEvent(new Event('visibilitychange'))")
    assert page.evaluate("document.querySelector('#kambox .kam img').getAttribute('src')") == "data:,"
    page.evaluate("Object.defineProperty(document, 'hidden', {value: false, configurable: true}); document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_function("document.querySelector('#kambox .kam img').src.includes('/stream')", timeout=5000)


# ------------------------------------------------------------------ Tippflächen, Kontrast
SEITEN = ["uebersicht", "kamera", "werkzeuge", "dateien", "verlauf", "mehr"]

TIPP_JS = """() => [...document.querySelectorAll('button, input, select, a[href]')].filter(e => {
  const r = e.getBoundingClientRect(), s = getComputedStyle(e);
  const lab = e.tagName === 'INPUT' && e.closest('label');          // Häkchen im Schalter: die ganze Zeile ist die Tippfläche
  if (lab) { const q = lab.getBoundingClientRect(); if (Math.min(q.width, q.height) >= 44) return false; }
  return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && !e.closest('[hidden]');
}).map(e => { const r = e.getBoundingClientRect(); return {t: (e.innerText || e.id || e.className || e.tagName).slice(0, 30), w: Math.round(r.width), h: Math.round(r.height)}; })
.filter(x => Math.min(x.w, x.h) < 44)"""


def test_tippflaechen_mindestens_44px(page):
    zu_klein = {}
    for s in SEITEN:
        gehe(page, s)
        page.wait_for_timeout(600)
        k = page.evaluate(TIPP_JS)
        if k:
            zu_klein[s] = k
    assert not zu_klein, zu_klein


KONTRAST_JS = """() => {
  const lum = c => { const v = c.map(x => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
  const rgba = s => { const z = (s.match(/[\\d.]+/g) || []).map(Number); return s.startsWith('color(srgb') ? z.map((v, i) => i < 3 ? v * 255 : v) : z; };   // color-mix() liefert Werte 0..1
  const misch = (o, u) => { const a = o.length > 3 ? o[3] : 1; return [0, 1, 2].map(i => o[i] * a + u[i] * (1 - a)); };
  function grund(e) {                       // erste deckende Hintergrundfarbe nach oben, halbtransparente gemischt
    const stapel = [];
    for (let x = e; x; x = x.parentElement) {
      const c = rgba(getComputedStyle(x).backgroundColor);
      if (c.length >= 3 && (c.length < 4 || c[3] > 0)) { stapel.push(c); if (c.length < 4 || c[3] >= 1) break; }
    }
    let u = [255, 255, 255];
    if (stapel.length && (stapel[stapel.length - 1].length < 4 || stapel[stapel.length - 1][3] >= 1)) u = stapel.pop().slice(0, 3);
    while (stapel.length) u = misch(stapel.pop(), u);
    return u;
  }
  const out = [];
  for (const e of document.querySelectorAll('body *')) {
    if (!e.childNodes.length || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const s = getComputedStyle(e), r = e.getBoundingClientRect();
    if (!r.width || s.visibility === 'hidden' || e.closest('[hidden], .kam, .vollbild, button:disabled')) continue;
    const f = rgba(s.color), g = grund(e), a = f.length > 3 ? f[3] : 1;
    const fg = misch(f, g), L1 = lum(fg), L2 = lum(g), k = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    const gross = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.66 && parseInt(s.fontWeight) >= 700);
    if (k < (gross ? 3 : 4.5)) out.push({t: e.textContent.trim().slice(0, 25), k: Math.round(k * 100) / 100, farbe: s.color});
  }
  return out;
}"""


@pytest.mark.parametrize("thema", ["hell", "dunkel"])
def test_kontrast_wcag_aa(page, thema):
    page.evaluate(f"localStorage.setItem('dtc_control_theme', '{thema}'); document.documentElement.dataset.theme = '{thema}'")
    schlecht = {}
    for s in SEITEN:
        gehe(page, s)
        page.wait_for_timeout(600)
        k = page.evaluate(KONTRAST_JS)
        if k:
            schlecht[s] = k
    page.evaluate("localStorage.setItem('dtc_control_theme', 'dunkel'); document.documentElement.dataset.theme = 'dunkel'")
    assert not schlecht, schlecht


# ------------------------------------------------------------------ Englisch vollständig
def schluessel(d, p=""):
    out = set()
    for k, v in d.items():
        out |= schluessel(v, p + k + ".") if isinstance(v, dict) else {p + k}
    return out


def test_englisch_vollstaendig(page):
    de = json.loads((APP / "lang" / "de.json").read_text(encoding="utf-8"))
    en = json.loads((APP / "lang" / "en.json").read_text(encoding="utf-8"))
    assert schluessel(de) == schluessel(en)
    benutzt = set()                                                # jeder t('…')-Schlüssel im Code steht in beiden Dateien
    for f in list((APP / "js").rglob("*.js")):
        code = "\n".join(z for z in f.read_text(encoding="utf-8").splitlines() if not z.strip().startswith("//"))
        benutzt |= {k for k in re.findall(r"\bt\('([a-z_]+\.[a-z_0-9]+)'", code) if not k.endswith("_")}   # zusammengesetzte Schlüssel
    assert not benutzt - schluessel(en), benutzt - schluessel(en)
    page.evaluate("localStorage.setItem('dtc_control_sprache', 'en')")
    page.reload(); page.wait_for_selector("#verb.an", timeout=30000)
    try:
        deutsch = re.compile(r"\b(Werkzeuge|Dateien|Verlauf|Übersicht|Drucken|Düse|Bett|Kammer|Licht|Stift|Suchen|keine|aus|an)\b")
        roh = re.compile(r"\b(knopf|frage|status|werkzeuge|dateien|kamera|mehr|melde|fehler|licht)\.[a-z_]+\b")
        for s in SEITEN:
            gehe(page, s)
            page.wait_for_timeout(700)
            txt = page.locator("main").inner_text() + " " + page.locator("nav.unten").inner_text()
            assert not roh.findall(txt), (s, roh.findall(txt))
            assert not deutsch.findall(txt), (s, deutsch.findall(txt))
        shot(page, "11_englisch_werkzeuge.png")
    finally:
        page.evaluate("localStorage.setItem('dtc_control_sprache', 'de')")
        page.reload(); page.wait_for_selector("#verb.an", timeout=30000)


# ------------------------------------------------------------------ Sicherheit, Fehlertexte
def test_keine_zugangsdaten_im_speicher(page):
    r = page.evaluate("""async () => {
      const api = await import(new URL('js/api.js', location.href).href);
      const echt = window.fetch;
      window.fetch = async (u, o) => String(u).includes('/access/login')
        ? new Response(JSON.stringify({result: {token: 'jwt-test', refresh_token: 'refresh-test'}}), {status: 200})
        : echt(u, o);
      try {
        const mr = new api.Moonraker({base: location.origin});
        await mr.login('tom', 'GEHEIM-pw-123');
        const conn = Object.assign({base: location.origin}, mr.conn, {gemerkt: true});
        return {conn: JSON.stringify(conn), speicher: JSON.stringify(Object.assign({}, localStorage))};
      } finally { window.fetch = echt; }
    }""")
    assert "GEHEIM-pw-123" not in r["conn"] and "GEHEIM-pw-123" not in r["speicher"]
    assert "pass" not in json.loads(r["conn"])


def test_fehlertexte_kurz(page):
    r = page.evaluate("""async () => {
      const c = await import(new URL('js/core.js', location.href).href);
      return [c.kurz('!! Unknown command: "FOO"\\nTraceback (most recent call last):\\n  File x'), c.kurz('x'.repeat(300))];
    }""")
    assert r[0] == 'Unknown command: "FOO"'
    assert len(r[1]) <= 90 and r[1].endswith("…")


def test_cors_nur_noetige_urspruenge():
    conf = (APP.parent / "klipper" / "moonraker.conf").read_text(encoding="utf-8")
    m = re.search(r"cors_domains:\n((?:[ \t]+.*\n)+)", conf)
    eintraege = [z.strip() for z in m.group(1).splitlines() if z.strip() and not z.strip().startswith("#")]
    assert "*" not in eintraege and not any(e.startswith("http://*") or e == "*.*" for e in eintraege)
    assert set(eintraege) <= {"*.local", "https://localhost", "capacitor://localhost", "http://localhost"}


# ------------------------------------------------------------------ APK-Brücke ohne Gerät (Capacitor-Attrappe)
CAP_ATTRAPPE = """window.__cap = []; window.Capacitor = {isNativePlatform: () => true, Plugins: {
  LocalNotifications: {requestPermissions: async () => ({display: 'granted'}), schedule: async o => { window.__cap.push(['meldung', o]); }},
  ForegroundService: {startForegroundService: async o => { window.__cap.push(['start', o]); },
                      updateForegroundService: async o => { window.__cap.push(['update', o]); },
                      stopForegroundService: async () => { window.__cap.push(['stopp']); }}}};"""


def test_apk_bruecke_dauerbenachrichtigung_mit_attrappe(page, phantom):
    """Kein Emulator (Android Studio nur mit OK): die Brücke native-bruecke.js gegen eine Capacitor-Attrappe."""
    ctx = page.context.browser.new_context(viewport={"width": 390, "height": 844}, locale="de-DE")
    pg = ctx.new_page()
    try:
        pg.add_init_script(CAP_ATTRAPPE)
        pg.goto(phantom + "/dtc/")
        pg.wait_for_selector("#verb.an", timeout=30000)
        pg.add_script_tag(url=phantom + "/dtc/capacitor/native-bruecke.js", type="module")
        pg.evaluate("window.dispatchEvent(new CustomEvent('dtc-meldung', {detail: {titel: 'DTC (5X): Druck pausiert', text: 'demo'}}))")
        pg.wait_for_function("window.__cap.some(c => c[0] === 'meldung')", timeout=5000)
        http(phantom + "/printer/print/start?filename=demo_app.gcode", data=b"", method="POST")
        pg.wait_for_function("window.__cap.some(c => c[0] === 'start')", timeout=40000)      # alle 10 s aus dem Status
        st = pg.evaluate("window.__cap.find(c => c[0] === 'start')[1]")
        assert st["title"].startswith("DTC (5X)") and st["progress"]["max"] == 100 and "%" in st["body"]
        http(phantom + "/printer/print/cancel", data=b"", method="POST")
        pg.wait_for_function("window.__cap.some(c => c[0] === 'stopp')", timeout=40000)
    finally:
        ctx.close()
