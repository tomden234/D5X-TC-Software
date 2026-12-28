# SPDX-License-Identifier: AGPL-3.0-or-later
# Paket S: Meldungen vom Drucker bis in die App, ohne Fenster. Echt sind Moonraker, nginx (Einstellungen des Druckers), der
# Sendedienst (dtc_watch.py, dtc_push.py aus dem Zweig klipper), die Verschlüsselung, der Browser und der Service Worker.
# NACHGEBILDET sind der Drucker (sim_drucker.py) und der Push-Dienst: Er nimmt die Meldung an wie der von Google, prüft die
# Unterschrift, entschlüsselt sie an Stelle des Handys und gibt sie dem Service Worker. Am echten Handy testet Tom.
#
# Braucht: D5X_MOONRAKER und D5X_SIM_PYTHON wie test_app_sim.py, dazu D5X_KLIPPER (Quelltext des Zweigs klipper), nginx und
# die Pakete cryptography, http_ece, segno, numpy, pillow. Ergebnis der Messung: D5X_MELDUNGEN_JSON=<datei>
import base64
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1]
KLIPPER = os.environ.get("D5X_KLIPPER")
pytestmark = pytest.mark.skipif(not (os.environ.get("D5X_MOONRAKER") and KLIPPER and shutil.which("nginx")),
                                reason="D5X_MOONRAKER, D5X_KLIPPER oder nginx fehlt")
PY = os.environ.get("D5X_SIM_PYTHON", sys.executable)
MESSUNG = {}
FREMD = "100.101.102.103"            # so sieht ein Handy über Tailscale aus


def port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def ruf(url, daten=None, kopf=None, methode=None):
    req = urllib.request.Request(url, data=None if daten is None else json.dumps(daten).encode(), method=methode,
                                 headers={"Content-Type": "application/json", **(kopf or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class PushDienst:
    """Nachgebildeter Push-Dienst mit den Schlüsseln der „Handys“."""

    def __init__(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        self.ec, self.handys, self.post, self.antwort = ec, {}, [], 201
        dienst = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                daten = self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(dienst.antwort); self.end_headers()
                if dienst.antwort == 201:
                    dienst.post.append(dienst.lesen(self.path[1:], daten, self.headers))

            def log_message(self, *a):
                pass

        self.port = port()
        self.web = ThreadingHTTPServer(("127.0.0.1", self.port), H)
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.punkt = lambda k: k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)

    def handy(self, name):
        k, auth = self.ec.generate_private_key(self.ec.SECP256R1()), os.urandom(16)
        self.handys[name] = (k, auth)
        return {"endpoint": f"http://127.0.0.1:{self.port}/{name}", "keys": {"p256dh": b64(self.punkt(k)), "auth": b64(auth)}}

    def lesen(self, name, daten, kopf):
        import http_ece
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
        assert kopf["Content-Encoding"] == "aes128gcm" and int(kopf["TTL"]) > 0 and len(daten) <= 4096
        t, k = re.fullmatch(r"vapid t=(\S+), k=(\S+)", kopf["Authorization"]).groups()
        a, b, sig = t.split(".")
        sig = unb64(sig)
        self.ec.EllipticCurvePublicKey.from_encoded_point(self.ec.SECP256R1(), unb64(k)).verify(
            encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")), f"{a}.{b}".encode(),
            self.ec.ECDSA(hashes.SHA256()))
        rechte = json.loads(unb64(b))
        assert rechte["aud"] == f"http://127.0.0.1:{self.port}" and 0 < rechte["exp"] - time.time() <= 86400
        privat, auth = self.handys[name]
        return {"handy": name, "t": time.time(), "groesse": len(daten),
                "m": json.loads(http_ece.decrypt(daten, private_key=privat, auth_secret=auth, version="aes128gcm"))}

    def warten(self, ereignis, ab, handy=None, s=8):
        ende = time.time() + s
        while time.time() < ende:
            for p in list(self.post):
                if p["t"] >= ab and p["m"]["ereignis"] == ereignis and handy in (None, p["handy"]):
                    return p
            time.sleep(0.05)
        raise AssertionError(f"keine Meldung „{ereignis}“ in {s} s, da: {[(p['handy'], p['m']['ereignis']) for p in self.post if p['t'] >= ab]}")


class Anlage:
    def __init__(self, tmp):
        self.tmp, self.dienst = tmp, PushDienst()
        self.mr, web, self.http = port(), port(), port()
        self.prozesse = [subprocess.Popen(
            [PY, str(APP / "test" / "sim_drucker.py"), "--moonraker", os.environ["D5X_MOONRAKER"], "--daten", str(tmp / "daten"),
             "--mr-port", str(self.mr), "--web-port", str(web)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)]
        self.basis = f"http://127.0.0.1:{self.http}"
        self.warte_auf(f"http://127.0.0.1:{self.mr}/server/info", b'"ready"')
        self.instant = port()
        self.watch_start()
        # nginx.conf des Druckers, nur Ordner und Ports ausgetauscht
        heim = tmp / "heim"
        for o, z in (("dtc-ui", Path(KLIPPER) / "deploy/d5x/ui"), ("dtc-control", APP), ("mainsail", tmp)):
            heim.mkdir(exist_ok=True); (heim / o).symlink_to(z)
        conf = (Path(KLIPPER) / "deploy/d5x/nginx.conf").read_text().replace("@HOME@", str(heim))
        conf = conf.replace("listen 80 default_server", f"listen 127.0.0.1:{self.http}").replace("listen 81", f"listen 127.0.0.1:{port()}")
        conf = conf.replace("127.0.0.1:7125", f"127.0.0.1:{self.mr}").replace("127.0.0.1:7126", f"127.0.0.1:{self.instant}")
        (tmp / "nginx.conf").write_text(f"{'user root;' if os.getuid() == 0 else ''}\ndaemon off;\npid {tmp}/nginx.pid;\nerror_log {tmp}/nginx.log;\nevents {{}}\n"
                                        f"http {{\ninclude /etc/nginx/mime.types;\naccess_log off;\n{conf}\n}}\n")
        self.prozesse.append(subprocess.Popen(["nginx", "-c", str(tmp / "nginx.conf")]))
        self.warte_auf(self.basis + "/instant/push/schluessel", b"schluessel")

    def watch_start(self, sim="1"):
        umg = dict(os.environ, DTC_MOONRAKER=f"http://127.0.0.1:{self.mr}", DTC_DATA=str(self.tmp / "daten"), DTC_SIMULATION=sim,
                   DTC_MODEL="/gibt/es/nicht", DTC_INSTANT_PORT=str(self.instant), DTC_APP_URL=self.adresse() if hasattr(self, "http") else "")
        self.log = open(self.tmp / "watch.log", "a")
        self.watch = subprocess.Popen([PY, str(Path(KLIPPER) / "deploy/d5x/watch/dtc_watch.py")], env=umg, stdout=self.log, stderr=self.log)

    def adresse(self):
        return f"http://127.0.0.1:{self.http}/dtc/"

    @staticmethod
    def warte_auf(url, teil, s=60):
        for _ in range(s * 4):
            try:
                if teil in urllib.request.urlopen(url, timeout=2).read():
                    return
            except OSError:
                pass
            time.sleep(0.25)
        raise AssertionError("antwortet nicht: " + url)

    def gcode(self, s):
        assert ruf(f"http://127.0.0.1:{self.mr}/printer/gcode/script?script=" + urllib.parse.quote(s), methode="POST")[0] == 200

    def push(self, was, daten=None, kopf=None):
        c, b = ruf(f"{self.basis}/instant/push/{was}", daten, kopf)
        return c, json.loads(b)

    def koppeln(self, name, einst=None):
        c, j = self.push("koppeln", {})
        assert c == 200, j
        code = j["url"].split("#koppeln=")[1]
        c, g = self.push("anmelden", {"code": code, "name": name, "sub": self.dienst.handy(name), "einst": einst or {}}, {"X-Forwarded-For": FREMD})
        assert c == 200, g
        return dict(g, code=code)

    def zustand(self):
        return json.loads(ruf(f"http://127.0.0.1:{self.mr}/printer/objects/query?print_stats")[1])["result"]["status"]["print_stats"]["state"]

    def drucken(self):
        self.gcode("SIM AN"); self.gcode("SIM LAYER=1"); self.gcode("SIM STATE=standby"); time.sleep(1.6)
        self.gcode("SDCARD_PRINT_FILE FILENAME=Halter.gcode"); time.sleep(1.6)

    def ende(self):
        for p in [self.watch, *self.prozesse[::-1]]:
            p.terminate()
            try:
                p.wait(15)
            except subprocess.TimeoutExpired:
                p.kill()


@pytest.fixture(scope="module")
def anlage(tmp_path_factory):
    a = Anlage(tmp_path_factory.mktemp("meldungen"))
    yield a
    a.ende()
    if os.environ.get("D5X_MELDUNGEN_JSON") and MESSUNG:
        Path(os.environ["D5X_MELDUNGEN_JSON"]).write_text(json.dumps(MESSUNG, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


ALLES = {"an": {e: True for e in ("complete", "error", "paused", "erste_schicht", "runout", "fehlererkennung", "stoss", "gestartet", "cancelled", "offline", "wartung")}}


@pytest.fixture(scope="module")
def handy(anlage):
    return anlage.koppeln("alles", ALLES)


def messen(anlage, name, ereignis, ausloesen, grenze=5.0, warte=8):
    t0 = time.time()
    ausloesen()
    p = anlage.dienst.warten(ereignis, t0, "alles", warte)
    MESSUNG[name] = {"sekunden": round(p["t"] - t0, 2), "titel": p["m"]["titel"], "text": p["m"]["text"], "bild": bool(p["m"]["bild"]),
                     "knopf": p["m"]["knopf"], "groesse": p["groesse"]}
    assert p["t"] - t0 <= grenze, MESSUNG[name]
    return p["m"]


# ------------------------------------------------------------------ jede Meldungsart
def test_gestartet_schicht_fertig_wartung(anlage, handy):
    anlage.gcode("SIM LAYER=1"); anlage.gcode("SIM STATE=standby"); time.sleep(1.6)
    m = messen(anlage, "Druck gestartet", "gestartet", lambda: anlage.gcode("SDCARD_PRINT_FILE FILENAME=Halter.gcode"))
    assert m["knopf"] == "pause" and m["text"] == "Halter"
    time.sleep(1.5)
    m = messen(anlage, "Erste Schicht fertig", "erste_schicht", lambda: anlage.gcode("SIM LAYER=2"))
    assert m["knopf"] == "pause" and m["bild"]
    ruf(f"http://127.0.0.1:{anlage.mr}/server/database/item", {"namespace": "dtc", "key": "wartung", "value": {"items": [{"name": "Riemen prüfen", "hours": 0.0001, "base": -1}]}})
    t0 = time.time()
    m = messen(anlage, "Druck fertig", "complete", lambda: anlage.gcode("SIM STATE=complete"))
    assert m["knopf"] == ""
    p = anlage.dienst.warten("wartung", t0, "alles")
    MESSUNG["Wartung fällig"] = {"sekunden": round(p["t"] - t0, 2), "titel": p["m"]["titel"], "text": p["m"]["text"], "bild": bool(p["m"]["bild"]), "knopf": "", "groesse": p["groesse"]}
    assert "Riemen" in p["m"]["text"] and p["t"] - t0 <= 5


def test_pause_mit_grund_und_weiter(anlage, handy):
    anlage.drucken(); anlage.gcode("SIM P=0.62")
    def los():
        anlage.gcode("SIM ZEILE !! Werkzeug T1 nicht gegriffen"); anlage.gcode("PAUSE")
    m = messen(anlage, "Druck pausiert", "paused", los)
    assert m["text"] == "Werkzeug T1 nicht gegriffen · 62 %" and m["tun"].startswith("Dock T1 prüfen") and m["knopf"] == "weiter"
    c, bild = ruf(anlage.basis + m["bild"], kopf={"X-Forwarded-For": FREMD})
    assert c == 200 and bild[:2] == b"\xff\xd8"
    assert anlage.push("letzte")[1]["meldung"]["text"] == m["text"]
    # der Knopf setzt fort, genau einmal
    c, j = anlage.push("aktion", {"code": m["code"]}, {"X-Forwarded-For": FREMD})
    assert (c, j["ok"]) == (200, True) and anlage.zustand() == "printing"
    time.sleep(1.5)
    assert anlage.push("letzte")[1]["meldung"] is None
    anlage.gcode("PAUSE"); time.sleep(1.5)
    c, j = anlage.push("aktion", {"code": m["code"]}, {"X-Forwarded-For": FREMD})
    assert c == 409 and anlage.zustand() == "paused", "alte Meldung darf eine neue Pause nicht beenden"


def test_abbruch_fehler_notaus(anlage, handy):
    anlage.drucken()
    messen(anlage, "Abgebrochen", "cancelled", lambda: anlage.gcode("CANCEL_PRINT"))
    anlage.drucken()
    m = messen(anlage, "Fehler", "error", lambda: anlage.gcode("SIM FEHLER Move out of range"))
    assert m["knopf"] == "" and "Move out of range" in m["text"]
    anlage.drucken()
    m = messen(anlage, "Not-Aus", "error", lambda: anlage.gcode("SIM NOTAUS Shutdown due to webhooks request"))
    assert m["knopf"] == "" and "Not-Aus" in m["titel"]


def test_filament_leer_nicht_doppelt(anlage, handy):
    anlage.drucken()
    t0 = time.time()
    def los():
        anlage.gcode("SIM ACE T1: Spule leer, kein Ersatz"); anlage.gcode("PAUSE")
    m = messen(anlage, "Filament leer", "runout", los)
    assert "Spule leer" in m["text"] and "Neue Spule" in m["tun"]
    time.sleep(4)
    assert [p["m"]["ereignis"] for p in anlage.dienst.post if p["t"] > t0 and p["handy"] == "alles"] == ["runout"]


def test_fehlererkennung(anlage, handy):
    anlage.drucken()
    m = messen(anlage, "Fehlererkennung (nur melden)", "fehlererkennung", lambda: anlage.gcode("SIM KAMERA K2: Fadensalat"))
    assert m["knopf"] == "pause"
    c, j = anlage.push("aktion", {"code": m["code"]})
    assert c == 200 and anlage.zustand() == "paused"


def test_stoss_warnt_mit_bild_und_druckt_weiter(anlage, handy):
    anlage.drucken()
    m = messen(anlage, "Stoß gespürt", "stoss", lambda: anlage.gcode("SIM STOSS 900"))
    assert m["bild"] and "900 g" in m["text"] and "läuft weiter" in m["text"] and anlage.zustand() == "printing"
    anlage.gcode("DX_ANSTOSS WARNEN=0"); t0 = time.time(); anlage.gcode("SIM STOSS 900"); time.sleep(3)
    assert not [p for p in anlage.dienst.post if p["t"] > t0], "abgeschaltet heißt: keine Meldung"
    anlage.gcode("DX_ANSTOSS WARNEN=1")


def test_makro_ohne_pause(anlage, handy):
    anlage.drucken()
    def los():
        assert anlage_direkt(anlage, "senden", {"level": "warn", "message": "Tuer offen waehrend Druck"})[0] == 200
    m = messen(anlage, "Hinweis eines Makros", "paused", los)
    assert "Tuer offen" in m["text"]
    # über nginx (also von außen) darf niemand Texte einwerfen
    assert anlage.push("senden", {"level": "error", "message": "x"})[0] == 403


def anlage_direkt(a, was, daten):
    return ruf(f"http://127.0.0.1:{a.instant}/push/{was}", daten)


def test_nicht_erreichbar(anlage, handy):
    """Ein Neustart von Klipper dauert auch mal 20 s, deshalb erst nach 30 s."""
    anlage.drucken()
    try:
        m = messen(anlage, "Drucker nicht erreichbar (nach 30 s Wartezeit)", "offline", lambda: anlage.gcode("SIM AUS"), grenze=35, warte=40)
        assert "Klipper antwortet nicht" in m["text"]
    finally:
        neu_verbinden(anlage)


# ------------------------------------------------------------------ Schalter, Schutz, Simulation
def neu_verbinden(anlage):
    """Nach SIM AUS: Klippy des Simulators wieder einschalten (direkt am Socket, Moonraker hat keine Verbindung)."""
    s = socket.socket(socket.AF_UNIX); s.connect(str(anlage.tmp / "daten" / "comms" / "klippy.sock"))
    s.sendall(json.dumps({"id": 1, "method": "gcode/script", "params": {"script": "SIM AN"}}).encode() + b"\x03"); s.recv(4096); s.close()
    anlage.warte_auf(f"http://127.0.0.1:{anlage.mr}/server/info", b'"ready"')


def test_schalter_nachtruhe_trennen(anlage, handy):
    aus = anlage.koppeln("aus", {"an": {"paused": False}})
    nacht = anlage.koppeln("nacht", {"an": {}, "ruhe": True, "von": "00:00", "bis": "23:59", "zone": "Europe/Berlin"})
    weg = anlage.koppeln("weg")
    c, ueb = anlage.push("trennen", {"id": weg["id"]})
    assert c == 200 and "weg" not in [g["name"] for g in ueb["geraete"]]
    anlage.drucken(); t0 = time.time(); anlage.gcode("PAUSE"); anlage.dienst.warten("paused", t0, "alles"); time.sleep(1)
    assert {p["handy"] for p in anlage.dienst.post if p["t"] > t0} == {"alles"}
    t0 = time.time(); anlage.gcode("SIM FEHLER Heizung"); anlage.dienst.warten("error", t0, "nacht"); time.sleep(1)
    assert {p["handy"] for p in anlage.dienst.post if p["t"] > t0} == {"alles", "aus", "nacht"}, "Fehler kommen auch nachts"
    # Schalter ändern geht nur mit dem Geheimnis des Handys
    assert anlage.push("aendern", {"id": aus["id"], "geheim": "falsch", "einst": {}})[0] == 403
    assert anlage.push("aendern", {"id": aus["id"], "geheim": aus["geheim"], "sub": anlage.dienst.handy("aus"), "einst": {"an": {"paused": True}}})[0] == 200
    for g in (aus, nacht):
        anlage.push("abmelden", {"id": g["id"], "geheim": g["geheim"]})


def test_von_aussen_nur_mit_anmeldung(anlage, handy):
    """Tailscale läuft als Vermittler auf demselben PC. Ohne Vorkehrung hielte Moonraker jeden Besucher für „lokal“."""
    aussen = {"X-Forwarded-For": FREMD}
    for weg in ("/server/info", "/printer/objects/query?print_stats", "/access/oneshot_token"):
        assert ruf(anlage.basis + weg)[0] == 200
        assert ruf(anlage.basis + weg, kopf=aussen)[0] == 401, weg
    assert ruf(anlage.basis + "/printer/print/pause", {}, aussen)[0] == 401
    for weg in ("/instant/stop", "/instant/push/koppeln", "/instant/push/trennen", "/instant/push/test"):
        assert ruf(anlage.basis + weg, {}, aussen)[0] == 401, weg
    assert ruf(anlage.basis + "/instant/push/geraete", kopf=aussen)[0] == 401
    # eine gefälschte Adresse im Kopf hilft nicht: gezählt wird, was der Vermittler angehängt hat
    assert ruf(anlage.basis + "/server/info", kopf={"X-Forwarded-For": f"127.0.0.1, {FREMD}"})[0] == 401
    assert ruf(anlage.basis + "/instant/push/geraete", kopf={"X-Forwarded-For": FREMD, "X-Real-IP": "127.0.0.1"})[0] == 401
    # das gekoppelte Handy kommt mit seinem Konto hinein
    c, b = ruf(anlage.basis + "/access/refresh_jwt", {"refresh_token": handy["refresh"]}, aussen)
    drin = dict(aussen, Authorization="Bearer " + json.loads(b)["result"]["token"])
    assert ruf(anlage.basis + "/server/info", kopf=drin)[0] == 200
    assert ruf(anlage.basis + "/instant/push/letzte", kopf=drin)[0] == 200
    assert ruf(anlage.basis + "/instant/push/letzte", kopf=dict(aussen, Authorization="Bearer erfunden"))[0] == 401
    # der QR-Code gilt einmal
    c, j = anlage.push("anmelden", {"code": handy["code"], "name": "zweites", "sub": None}, aussen)
    assert c == 403
    # nach „Trennen“ ist auch das Konto weg
    g = anlage.koppeln("kurz")
    anlage.push("trennen", {"id": g["id"]})
    assert ruf(anlage.basis + "/access/refresh_jwt", {"refresh_token": g["refresh"]}, aussen)[0] >= 400
    # fremde Webseite, die im Heimnetz geöffnet ist
    assert ruf(anlage.basis + "/instant/push/koppeln", {}, {"Origin": "https://boese.example"})[0] == 403


def test_simulation_erreicht_kein_echtes_handy(anlage, handy):
    """Ein Handy mit echter Adresse: in der Simulation bleibt die Meldung hier."""
    sub = dict(anlage.dienst.handy("echt"), endpoint="https://push.example.invalid/echt")
    c, j = anlage.push("koppeln", {})
    c, g = anlage.push("anmelden", {"code": j["url"].split("=")[1], "name": "echt", "sub": sub, "einst": ALLES})
    assert c == 200
    anlage.drucken(); t0 = time.time(); anlage.gcode("PAUSE"); anlage.dienst.warten("paused", t0, "alles"); time.sleep(0.5)
    echt = next(x for x in anlage.push("geraete")[1]["geraete"] if x["name"] == "echt")
    assert echt["letzt"]["ok"] is False and "Simulation" in echt["letzt"]["text"]
    anlage.push("trennen", {"id": g["id"]})


def test_abgelaufene_anmeldung_wird_geloescht(anlage, handy):
    g = anlage.koppeln("alt")
    anlage.dienst.antwort = 410
    try:
        anlage.push("test", {"id": g["id"]}); time.sleep(3)
    finally:
        anlage.dienst.antwort = 201
    alt = next(x for x in anlage.push("geraete")[1]["geraete"] if x["name"] == "alt")
    assert alt["meldungen"] is False
    anlage.push("trennen", {"id": g["id"]})


# ------------------------------------------------------------------ Browser: Oberfläche, App, Service Worker
@pytest.fixture
def browser(anlage):
    from playwright.sync_api import sync_playwright
    anlage.gcode("SIM AN"); anlage.gcode("SIM STATE=standby")
    with sync_playwright() as pw:
        exe = os.environ.get("D5X_RENDER_BROWSER")
        # Playwright schaltet im fensterlosen Betrieb Meldungen ab; hier werden sie gebraucht
        b = pw.chromium.launch(ignore_default_args=["--disable-notifications"], **({"executable_path": exe} if exe else {}))
        yield b
        b.close()


# Der Browser im Test hat keinen Zugang zum Push-Dienst von Google, deshalb liefert der Test die Anmeldung
ABO = """(() => { const sub = %s; let da = localStorage.getItem('test_abo') === '1';
  const abo = k => ({toJSON: () => sub, options: {applicationServerKey: k}, unsubscribe: async () => { da = false; localStorage.removeItem('test_abo'); return true; }});
  let key = null;
  PushManager.prototype.subscribe = async function (o) { if (!o.userVisibleOnly || o.applicationServerKey.length !== 65) throw new Error('Schlüssel'); key = o.applicationServerKey; da = true; localStorage.setItem('test_abo', '1'); return abo(key); };
  PushManager.prototype.getSubscription = async function () { return da && key ? abo(key) : null; }; })()"""


def bild(pg, name):
    if os.environ.get("D5X_BILDER"):
        pg.screenshot(path=os.path.join(os.environ["D5X_BILDER"], name + ".png"))


def test_qr_app_meldung_knopf_fenster(anlage, handy, browser):
    # 1. PC: Karte „Meldung aufs Handy“, QR-Code
    pc = browser.new_page(viewport={"width": 1400, "height": 900}, color_scheme="dark")
    fehler = []
    pc.on("pageerror", lambda e: fehler.append(str(e)))
    pc.goto(anlage.basis + "/#Überwachung")
    pc.wait_for_selector("#phone-on:enabled"); bild(pc, "pc_karte")
    with pc.expect_response(lambda r: r.url.endswith("/push/koppeln")) as antwort:
        pc.click("#phone-on")
    pc.wait_for_selector("#phone-qr"); time.sleep(0.3); bild(pc, "pc_qr")
    url = antwort.value.json()["url"]
    cv2 = pytest.importorskip("cv2")
    import numpy as np
    roh = cv2.imdecode(np.frombuffer(pc.locator("#phone-qr").screenshot(), np.uint8), cv2.IMREAD_COLOR)
    assert cv2.QRCodeDetector().detectAndDecode(roh)[0] == url, "QR-Code nicht lesbar"

    # 2. Handy: Seite aus dem QR-Code, ein Tipp
    ctx = browser.new_context(viewport={"width": 412, "height": 915}, is_mobile=True, has_touch=True, locale="de-DE", color_scheme="dark",
                              user_agent="Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36",
                              permissions=["notifications"])
    ctx.add_init_script(ABO % json.dumps(anlage.dienst.handy("browser")))
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: fehler.append(str(e)))
    pg.goto(url); pg.wait_for_selector("#kja"); bild(pg, "app_koppeln")
    assert "koppeln=" not in pg.url
    pg.click("#kja"); pg.wait_for_selector("#verb.an", timeout=20000)
    pc.wait_for_selector("#phones .line"); assert "Android-Handy" in pc.inner_text("#phones"); bild(pc, "pc_verbunden")
    pg.click("nav.unten button[data-id=mehr]"); pg.wait_for_selector("#ereig input")
    assert pg.locator("#ereig label").all_inner_texts() == ["Druck fertig", "Fehler / Not-Aus", "Pausiert, du musst was tun", "Erste Schicht fertig",
                                                          "Filament leer", "Fehlererkennung (Kamera)", "Stoß am Kopf gespürt", "Druck gestartet", "Abgebrochen", "Drucker nicht erreichbar", "Wartung fällig"]
    assert pg.locator("#ereig input").evaluate_all("l => l.map(x => x.checked)") == [True] * 7 + [False] * 4
    assert "auch wenn die App zu ist" in pg.inner_text("#mz")
    pg.locator("#ereig").scroll_into_view_if_needed(); bild(pg, "app_schalter")
    # ein Schalter in der App kommt beim Drucker an
    with pg.expect_response(lambda r: r.url.endswith("/push/aendern")) as r:
        pg.locator("#ereig input").nth(7).check()
    assert r.value.status == 200
    pg.click("nav.unten button[data-id=uebersicht]")

    # 3. Pause: Meldung im echten Service Worker, Fenster in der App
    anlage.drucken(); anlage.gcode("SIM P=0.62")
    p = anlage.dienst.warten("gestartet", time.time() - 6, "browser")
    t0 = time.time()
    anlage.gcode("SIM ZEILE !! Werkzeug T1 nicht gegriffen"); anlage.gcode("PAUSE")
    p = anlage.dienst.warten("paused", t0, "browser")
    cdp = ctx.new_cdp_session(pg)
    regs = []
    cdp.on("ServiceWorker.workerRegistrationUpdated", lambda e: regs.extend(e["registrations"]))
    cdp.send("ServiceWorker.enable"); pg.wait_for_timeout(300)
    reg = next(r["registrationId"] for r in regs if r["scopeURL"].endswith("/dtc/"))

    def zustellen(m):
        cdp.send("ServiceWorker.deliverPushMessage", {"origin": anlage.basis, "registrationId": reg, "data": json.dumps(m)})

    def meldungen():
        return pg.evaluate("navigator.serviceWorker.ready.then(r => r.getNotifications()).then(l => l.map(n => ({titel: n.title, text: n.body, bild: (n.image || '').slice(0, 22), tag: n.tag, aktionen: n.actions.map(a => a.title)})))")

    zustellen(p["m"])
    for _ in range(50):
        if meldungen():
            break
        pg.wait_for_timeout(100)
    assert meldungen() == [{"titel": "Druck pausiert", "text": "Werkzeug T1 nicht gegriffen · 62 %", "bild": "data:image/jpeg;base64", "tag": "halt", "aktionen": ["Weiter", "Öffnen"]}]
    pg.wait_for_selector("#alarm:not([hidden])", timeout=6000)
    MESSUNG["Fehlerfenster in der offenen App"] = {"sekunden": round(time.time() - t0, 2)}
    pg.wait_for_selector("#fbild:not([hidden]) img"); pg.wait_for_timeout(400); bild(pg, "app_fehlerfenster")
    pg.wait_for_selector("#alarm-rat:has-text('Dock T1 prüfen')")
    assert "Werkzeug T1 nicht gegriffen" in pg.inner_text("#alarm") and "Dock T1 prüfen" in pg.inner_text("#alarm-rat")
    # Schließen lässt die Pause; Stopp nur durch Halten
    pg.locator("#stopp").click(); assert anlage.zustand() == "paused"
    pg.click("#alarm-zu"); pg.wait_for_selector("#alarm", state="hidden"); pg.wait_for_timeout(2500)
    assert anlage.zustand() == "paused" and pg.locator("#alarm").is_hidden()

    # 4. „Weiter“ in der Meldung, App im Hintergrund
    sw = next(w for w in ctx.service_workers if w.url.endswith("/dtc/sw.js"))
    klick = """async a => { const n = (await registration.getNotifications())[0], warten = [];
      const e = new NotificationEvent('notificationclick', {notification: n, action: a}); e.waitUntil = x => warten.push(x);
      self.dispatchEvent(e); await Promise.all(warten); return (await registration.getNotifications()).map(n => [n.title, n.body]); }"""
    assert sw.evaluate(klick, "weiter") == [["Erledigt", "Der Druck wird fortgesetzt."]]
    assert anlage.zustand() == "printing"
    # dieselbe Meldung noch einmal: ehrliche Absage, der Druck läuft unverändert
    zustellen(p["m"]); pg.wait_for_timeout(800)
    assert sw.evaluate(klick, "weiter")[0][0] == "Nicht ausgeführt"
    # Drucker (Dienst) weg: die Meldung sagt es, statt so zu tun
    zustellen(p["m"]); pg.wait_for_timeout(800)
    anlage.watch.terminate(); anlage.watch.wait(10)
    try:
        assert sw.evaluate(klick, "weiter")[0][0] == "Nicht ausgeführt"
        zustellen(dict(p["m"], tag="ohne", titel="Ohne Bild")); pg.wait_for_timeout(3200)
        assert next(m for m in meldungen() if m["tag"] == "ohne")["bild"] == ""
    finally:
        anlage.watch_start(); anlage.warte_auf(anlage.basis + "/instant/push/schluessel", b"schluessel")

    # 5. Fehler: Fenster ohne „Weiter“
    time.sleep(1.5); anlage.gcode("SIM FEHLER Heater extruder not heating at expected rate")
    pg.wait_for_selector("#alarm:not([hidden])", timeout=6000); pg.wait_for_timeout(500); bild(pg, "app_fenster_fehler")
    assert pg.locator("#pause").is_hidden() and pg.locator("#stopp").is_hidden()
    pg.go_back(); pg.wait_for_selector("#alarm", state="hidden")            # Zurück-Taste schließt das Fenster
    # 6. PC trennt das Handy: es kommt nicht mehr an den Drucker
    pc.reload(); pc.wait_for_selector("[data-unpair]")
    pc.locator("#phones .line", has_text="Android-Handy").locator("[data-unpair]").first.click()
    pc.click("#modal [data-a='1']"); pc.wait_for_timeout(800)
    assert "Android-Handy" not in " ".join(g["name"] for g in anlage.push("geraete")[1]["geraete"])
    assert not fehler, fehler
