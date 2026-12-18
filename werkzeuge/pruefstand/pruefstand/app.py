"""Startpunkt: Prüfstand mit Live-Fenster.

  python pruefstand.py                 # 12 h, alle Kerne bis auf einen, Fenster öffnet sich
  python pruefstand.py --stunden 2     # kürzerer Lauf
Das Fenster ist eine lokale Seite (http://127.0.0.1:8765), geöffnet als eigenes App-Fenster.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import numpy as np

from . import bestand
from .abstimmung import Lauf
from .erkennung import erkenne, standard_parameter, KLASSEN, FARBEN

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(WURZEL, "ui", "index.html")
MAX_ANZEIGE = 160_000


def modell_json(lauf: Lauf, mid: str, welche: str = "bester"):
    g = bestand.lade_vorbereitet(WURZEL, mid)
    if g is None:
        return {"fehler": "noch nicht vorbereitet"}
    P = lauf.bester["P"] if (welche == "bester" and lauf.bester) else standard_parameter()
    t = time.time()
    lab, mm = erkenne(g, P, details=True)
    dauer = time.time() - t
    F = g["F"]
    sel = None
    if len(F) > MAX_ANZEIGE:
        sel = np.random.default_rng(0).choice(len(F), MAX_ANZEIGE, replace=False)
    Fz = F if sel is None else F[sel]
    labz = lab if sel is None else lab[sel]
    V = g["V"]
    out = {"id": mid, "V": np.round(V.astype(np.float32), 3).ravel().tolist(), "F": Fz.ravel().tolist(),
           "L": labz.tolist(), "merkmale": mm, "dreiecke": int(len(F)), "gezeigt": int(len(Fz)),
           "dauer_ms": round(dauer * 1000, 1), "mark": lauf.markierungen.get(mid)}
    if "wahrheit" in g:
        w = g["wahrheit"]
        out["W"] = (w if sel is None else w[sel]).tolist()
        a = g["a"]
        out["treffer"] = float((a * (w == lab)).sum() / a.sum())
    m = next((x for x in lauf.modelle if x.id == mid), None)
    if m:
        out["info"] = m.info()
    return out


def zwischenbericht(s: dict) -> str:
    """Zwischenstand während des Laufs (der volle Bericht entsteht erst nach der Schlussprüfung)."""
    import html as _h

    def p(x):
        return "–" if x is None else f"{100 * x:.1f} %".replace(".", ",")

    def std(sek):
        sek = int(sek or 0)
        return f"{sek // 3600} h {sek % 3600 // 60:02d} min"

    b, st = s.get("bester") or {}, s.get("standard") or {}
    bt, bte, stt = b.get("train") or {}, b.get("test") or {}, st.get("train") or {}
    zeilen = "".join(
        f"<tr><td>{_h.escape(k)}</td><td>{p((stt.get('iou') or [None] * 7)[i])}</td><td><b>{p((bt.get('iou') or [None] * 7)[i])}</b></td>"
        f"<td>{p((bte.get('iou') or [None] * 7)[i])}</td></tr>"
        for i, k in enumerate(s.get("klassen") or KLASSEN) if i > 0)
    schlecht = "".join(f"<tr><td>{_h.escape(str(x.get('id')))}</td><td>{x.get('wert')}</td><td>{_h.escape(str(x.get('grund')))}</td></tr>"
                       for x in (s.get("schlechteste") or [])[:15])
    meld = _h.escape("\n".join((s.get("meldungen") or [])[-15:]))
    return f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta http-equiv="refresh" content="30">
<title>Zwischenstand Prüfstand</title><style>body{{font-family:Segoe UI,sans-serif;margin:32px;color:#1b2b2e}}
table{{border-collapse:collapse;margin:8px 0 22px}}td,th{{border-bottom:1px solid #dde;padding:4px 12px;text-align:left}}
.gross{{font-size:28px;font-weight:600}}.k{{display:inline-block;margin-right:36px}}small{{color:#678}}pre{{background:#f3f6f6;padding:10px}}</style></head><body>
<h1>Prüfstand Detailerkennung · Zwischenstand</h1>
<p><small>Der vollständige Bericht entsteht nach der Schlussprüfung. Diese Seite aktualisiert sich alle 30 s.</small></p>
<div class="k"><div class="gross">{p(s.get('fortschritt'))}</div><small>Fortschritt</small></div>
<div class="k"><div class="gross">{std(s.get('rest'))}</div><small>Restdauer</small></div>
<div class="k"><div class="gross">{s.get('gen') or 0}</div><small>Runden</small></div>
<div class="k"><div class="gross">{p(bt.get('gesamt'))}</div><small>Bestwert Training (Start {p(stt.get('gesamt'))})</small></div>
<div class="k"><div class="gross">{p(bte.get('gesamt'))}</div><small>Bestwert Test</small></div>
<h2>Genauigkeit je Klasse (IoU)</h2><table><tr><th>Klasse</th><th>Start</th><th>Bestwert Training</th><th>Test</th></tr>{zeilen}</table>
<h2>Schlechteste Fälle</h2><table><tr><th>Modell</th><th>Wert</th><th>Grund</th></tr>{schlecht}</table>
<h2>Meldungen</h2><pre>{meld}</pre>
<p><small>{s.get('ok')} Modelle · {s.get('synth')} Testteile · {s.get('markiert')} markiert · {s.get('kerne')} Kerne · Laufzeit {std(s.get('laufzeit'))}</small></p>
</body></html>"""


def prozesse_buendeln():
    """Windows: alle Rechenprozesse in ein Job-Objekt, das beim Ende des Hauptprozesses alles mitbeendet,
    auch wenn er hart abgeschossen wird."""
    if not sys.platform.startswith("win"):
        return
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.GetCurrentProcess.restype = wintypes.HANDLE
    job = k.CreateJobObjectW(None, None)

    class IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ("a", "b", "c", "d", "e", "f")]

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class EXT(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("Io", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    info = EXT()
    info.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    k.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
    k.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(k.GetCurrentProcess()))
    prozesse_buendeln.job = job  # Handle offen halten; schließt erst mit dem Prozess
    k.SetPriorityClass(wintypes.HANDLE(k.GetCurrentProcess()), 0x4000)  # niedrige Priorität, erben alle Rechenprozesse


class Waechter:
    """Beendet den Prüfstand, wenn kein Fenster mehr nachfragt (Fenster geschlossen)."""
    def __init__(self):
        self.letzte = None      # Zeit der letzten Statusabfrage
        self.abschied = None    # Fenster meldet sich ab (Schließen oder Neu laden)

    def puls(self):
        self.letzte = time.time()
        self.abschied = None

    def laufe(self, lauf):
        while True:
            time.sleep(2)
            jetzt = time.time()
            weg = self.letzte is not None and (
                (self.abschied is not None and jetzt - self.abschied > 8) or jetzt - self.letzte > 150)
            if weg:
                print("Fenster geschlossen, Prüfstand beendet.", flush=True)
                lauf.stopp.set()
                os._exit(0)


def mach_handler(lauf: Lauf, waechter=None):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, obj, code=200):
            daten = json.dumps(obj, ensure_ascii=False, default=_js).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(daten)))
            self.end_headers()
            self.wfile.write(daten)

        def _datei(self, pfad, typ):
            if not os.path.exists(pfad):
                self.send_error(404)
                return
            with open(pfad, "rb") as fh:
                daten = fh.read()
            self.send_response(200)
            self.send_header("Content-Type", typ)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(daten)

        def do_GET(self):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if u.path in ("/", "/index.html"):
                    return self._datei(UI, "text/html; charset=utf-8")
                if u.path == "/bericht":
                    pfad = os.path.join(WURZEL, "ergebnisse", "bericht.html")
                    if os.path.exists(pfad) and lauf.status().get("phase") == "fertig":
                        return self._datei(pfad, "text/html; charset=utf-8")
                    daten = zwischenbericht(lauf.status()).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(daten)
                    return
                if u.path == "/api/status":
                    if waechter:
                        waechter.puls()
                    return self._json(lauf.status())
                if u.path == "/api/modell":
                    return self._json(modell_json(lauf, q["id"], q.get("p", "bester")))
                if u.path == "/api/liste":
                    return self._json(liste(lauf))
                if u.path == "/api/farben":
                    return self._json({"klassen": KLASSEN, "farben": FARBEN})
                self.send_error(404)
            except Exception as e:
                self._json({"fehler": repr(e)}, 500)

        def do_POST(self):
            u = urlparse(self.path)
            n = int(self.headers.get("Content-Length", 0))
            daten = json.loads(self.rfile.read(n) or b"{}")
            if u.path == "/api/steuerung":
                a = daten.get("aktion")
                if a == "pause":
                    lauf.pause.set()
                elif a == "weiter":
                    lauf.pause.clear()
                elif a == "stopp":
                    lauf.pause.clear()
                    lauf.stopp.set()
                elif a == "start":
                    if daten.get("stunden"):
                        lauf.stunden = max(1 / 60, float(daten["stunden"]))
                    lauf.starte()
                elif a == "kerne":
                    lauf.kerne_wunsch = max(1, min(lauf.max_kerne, int(daten["kerne"])))
                    if lauf.phase in ("bereit", "fertig", "fehler"):
                        lauf.kerne = lauf.kerne_wunsch
                elif a == "dauer":
                    lauf.stunden = max(1 / 60, float(daten["stunden"]))
                    if lauf.start:
                        lauf.ende_geplant = lauf.start + lauf.stunden * 3600
                return self._json({"ok": True})
            if u.path == "/api/abschied":
                if waechter:
                    waechter.abschied = time.time()
                return self._json({"ok": True})
            if u.path == "/api/markierung":
                lauf.setze_markierung(daten["id"], daten)
                return self._json({"ok": True, "anzahl": len(lauf.markierungen)})
            self.send_error(404)
    return H


def liste(lauf: Lauf):
    """Echte Modelle für Toms Markierungen; 30 Vorschläge gleichmäßig über die Größen verteilt."""
    echte = [m for m in lauf.modelle if not m.wahrheit and m.fehler is None]
    echte.sort(key=lambda m: m.id)
    rng = np.random.default_rng(7)
    vorschlag = set()
    if echte:
        nach_groesse = sorted(echte, key=lambda m: m.dreiecke or 0)
        stuecke = np.array_split(np.arange(len(nach_groesse)), min(30, len(nach_groesse)))
        for s in stuecke:
            if len(s):
                vorschlag.add(nach_groesse[int(rng.choice(s))].id)
    return [{**m.info(), "vorschlag": m.id in vorschlag, "markiert": m.id in lauf.markierungen}
            for m in echte]


def _js(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def oeffne_fenster(url):
    """Eigenes App-Fenster (Edge/Chrome --app), sonst Standardbrowser."""
    kandidaten = []
    if sys.platform.startswith("win"):
        for basis in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""),
                      os.environ.get("LOCALAPPDATA", "")):
            kandidaten += [os.path.join(basis, "Microsoft", "Edge", "Application", "msedge.exe"),
                           os.path.join(basis, "Google", "Chrome", "Application", "chrome.exe")]
    for name in ("msedge", "google-chrome", "chromium", "chrome"):
        p = shutil.which(name)
        if p:
            kandidaten.append(p)
    for k in kandidaten:
        if k and os.path.exists(k):
            try:
                subprocess.Popen([k, f"--app={url}", "--window-size=1600,980"])
                return
            except Exception:
                pass
    webbrowser.open(url)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Prüfstand Detailerkennung DTC (5X)")
    ap.add_argument("--stunden", type=float, default=None,
                    help="Laufzeit; wenn angegeben, startet der Lauf sofort (sonst Start im Fenster)")
    ap.add_argument("--kerne", type=int, default=None)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--kein-fenster", action="store_true")
    ap.add_argument("--im-hintergrund", action="store_true",
                    help="weiterlaufen, auch wenn das Fenster geschlossen wird")
    ap.add_argument("--kein-start", action="store_true", help="(veraltet) nicht automatisch starten")
    ap.add_argument("--synthetisch", type=int, default=0,
                    help="vorher so viele synthetische Testteile erzeugen (braucht manifold3d)")
    a = ap.parse_args(argv)
    if a.synthetisch:
        from . import synth
        synth.erzeuge_satz(os.path.join(WURZEL, "modelle", "synthetisch"), a.synthetisch)
    prozesse_buendeln()
    lauf = Lauf(WURZEL, a.stunden or 12.0, a.kerne)
    waechter = None if a.im_hintergrund else Waechter()
    server = ThreadingHTTPServer(("127.0.0.1", a.port), mach_handler(lauf, waechter))
    if waechter:
        threading.Thread(target=waechter.laufe, args=(lauf,), daemon=True).start()
    url = f"http://127.0.0.1:{a.port}/"
    print("Prüfstand läuft:", url, flush=True)
    if a.stunden and not a.kein_start:
        lauf.starte()
    if not a.kein_fenster:
        threading.Timer(0.8, oeffne_fenster, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        lauf.stopp.set()
