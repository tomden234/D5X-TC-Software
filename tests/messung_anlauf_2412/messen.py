# SPDX-License-Identifier: AGPL-3.0-or-later
"""Misst im Browser ohne Fenster, wie die Anzeige der Maschinenzeit folgt (angezeigt gegen Quelle).

    python tests/messung_anlauf_2412/messen.py [fall ...]       Faelle: siehe CASES; --html <datei> misst eine andere Seite

Je Fall: Tempo der Anzeige (1,0 = richtig), Rueckstand in s, Spruenge (> 0,3 s auf einmal), Stillstand (Bild ohne
Fortschritt > 0,25 s) in den ersten 20 s und danach."""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC_PORT, PORT = 7199, 8799

# Blockaden des Browser-Hauptfadens: so lange, wie Modell, Druckdatei und Linien beim Laden auf Toms PC brauchen
# (Modell entpacken, grosse Bahn hochladen und zusammenfassen). Ohne CAD-Daten in der Cloud nachgestellt.
BUSY = """(plan) => { for (const [at, ms] of plan) setTimeout(() => { const e = performance.now() + ms; while (performance.now() < e); }, at); }"""
LOAD = [[300, 900], [1600, 700], [2600, 500], [3500, 400], [4500, 350], [5600, 300], [7000, 250]]

REC = """() => { window.__rec = []; const f = () => { __rec.push([Date.now() / 1000, last && last.replay ? (tl && last.key === tl.key ? clock.t : null) : poseCursor, poseRate, window.d5x.tcp(), shown.s ? shown.s.seg : -1, poseBuf.length]);
  requestAnimationFrame(f); }; requestAnimationFrame(f); }"""

CASES = {
    # name: (source settings before, main thread stalls, what happens during the measurement, seconds)
    "neuladen_1x": ({"x": 1}, [], [], 30),
    "laden_1x": ({"x": 1}, LOAD, [], 30),
    "laden_5x": ({"x": 5}, LOAD, [], 30),
    "laden_20x": ({"x": 20}, LOAD, [], 30),
    "wackel_1x": ({"x": 1, "stall": "3,0.9", "jitter": "0.08"}, LOAD, [], 30),
    "neuer_druck_1x": ({"x": 1}, [], [(8, {"neu": 1}, LOAD)], 30),
    "tempo": ({"x": 1}, [], [(8, "tempo 5", []), (18, "tempo 20", []), (24, "tempo 1", [])], 34),
    "tab_weg": ({"x": 1}, [], [(8, "hidden", []), (16, "visible", [])], 30),
    "wiedergabe_1x": ({"x": 1, "replay": 1}, LOAD, [], 30),           # Wiedergabe im Twin statt Live
    "wiedergabe_20x": ({"x": 1, "replay": 20}, LOAD, [], 30),
    "pause": ({"x": 1}, [], [(8, {"pause": 1}, []), (16, {"pause": 0}, [])], 30),
}


def post(q):
    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/test/set?%s" % (SRC_PORT, "&".join("%s=%s" % kv for kv in q.items())), data=b"", method="POST"), timeout=5).read()


def analyse(rec, truth, events):
    """rec: per picture; truth: [(wall, machine_t, x)]"""
    import bisect
    walls = [t[0] for t in truth]
    rows, t_first = [], rec[0][0]
    for wall, cur, rate, tcp, seg, _ in rec:
        i = min(bisect.bisect_left(walls, wall), len(truth) - 1)
        w, mt, x = truth[i]
        rows.append((wall - t_first, cur, rate, mt + (wall - w) * x, x, seg, tcp))
    out = {}
    for label, lo, hi in (("anfang_0_20s", 0.0, 20.0), ("danach", 20.0, 1e9)):
        part = [r for r in rows if lo <= r[0] < hi and r[1] is not None]
        if len(part) < 5:
            continue
        lags = [(r[3] - r[1]) / r[4] for r in part]
        jumps = stills = 0
        still_since, fastest = None, 0.0
        for a, b in zip(part, part[1:]):
            dw = b[0] - a[0]
            adv = (b[1] - a[1]) / b[4]
            if adv - dw > 0.3:
                jumps += 1
            if adv < 1e-4:
                still_since = a[0] if still_since is None else still_since
                if b[0] - still_since > 0.25:
                    stills += 1
                    still_since = b[0]
            else:
                still_since = None
        # speed of the picture over windows of 1 s (1.0 = same as the printer)
        j = 0
        for i, r in enumerate(part):
            while part[j][0] < r[0] - 1.0:
                j += 1
            if r[0] - part[j][0] > 0.7:
                fastest = max(fastest, (r[1] - part[j][1]) / (r[0] - part[j][0]) / r[4])
        out[label] = {"rueckstand_s": [round(min(lags), 2), round(max(lags), 2)], "tempo_max": round(fastest, 2),
                      "uhr_faktor_max": round(max(r[2] / r[4] for r in part), 2), "spruenge": jumps, "stillstand": stills, "bilder": len(part)}
    return out


def run(cases, html=None, verbose=False):
    from playwright.sync_api import sync_playwright
    exe = os.environ.get("D5X_RENDER_BROWSER") or "/opt/pw-browsers/chromium"
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    src = subprocess.Popen([sys.executable, str(HERE / "quelle.py"), str(SRC_PORT)], env=env)
    code = ("import sys; from pathlib import Path; from d5x_soak import phantom\n"
            + ("phantom.VIEW = Path(%r)\n" % str(html) if html else "")
            + "from d5x_twin import klipper_view\nklipper_view.main(['--port', '%d', '--moonraker', 'http://127.0.0.1:%d'])" % (PORT, SRC_PORT))
    srv = subprocess.Popen([sys.executable, "-c", code], env=env, cwd=str(ROOT))
    results = {}
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen("http://127.0.0.1:%d/phantom/live" % PORT, timeout=2).read()
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=exe, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            for name in cases:
                setup, load, events, seconds = CASES[name]
                post({"x": 1, "stall": "0,0", "jitter": "0", "pause": 0, "neu": 1})
                time.sleep(0.5)
                replay = setup.get("replay")
                post({k: v for k, v in setup.items() if k != "replay"})
                urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/phantom/replay%s" % (PORT, "?x=%s" % replay if replay else "/stop"), data=b"", method="POST"), timeout=60).read()
                time.sleep(12)                           # the printer has been running for a while, the server knows it
                page = b.new_page(viewport={"width": 640, "height": 400})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto("http://127.0.0.1:%d/" % PORT, wait_until="domcontentloaded")
                page.evaluate(REC)
                page.evaluate(BUSY, load)
                start, todo, truth = time.time(), list(events), []
                while time.time() - start < seconds:
                    st = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/test/truth" % SRC_PORT, timeout=5).read())
                    truth.append((st["wall"], st["wall"] * replay, replay) if replay else (st["wall"], st["t"], st["x"]))
                    if todo and time.time() - start >= todo[0][0]:
                        _, what, busy = todo.pop(0)
                        if isinstance(what, str) and what.startswith("tempo"):       # like the buttons of the page
                            urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/phantom/speed?x=%s" % (PORT, what[6:]), data=b"", method="POST"), timeout=10).read()
                        elif isinstance(what, str):
                            page.evaluate("v => { Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => v}); Object.defineProperty(document, 'hidden', {configurable: true, get: () => v === 'hidden'});"
                                          " if (v === 'hidden') { window.__raf = window.requestAnimationFrame.bind(window); window.__held = []; window.requestAnimationFrame = f => __held.push(f); }"
                                          " else { window.requestAnimationFrame = __raf; __held.splice(0).forEach(f => __raf(f)); } document.dispatchEvent(new Event('visibilitychange')); }", what)
                        else:
                            post(what)
                            page.evaluate(BUSY, busy)
                    page.wait_for_timeout(100)
                rec = page.evaluate("__rec")
                results[name] = analyse(rec, truth, events)
                if replay:              # replay has its own clock: speed and jumps count, a lag to the printer does not exist
                    for v in results[name].values():
                        v.pop("rueckstand_s", None)
                if errors:
                    results[name]["fehler"] = errors[:3]
                if verbose:
                    (HERE / ("roh_%s.json" % name)).write_text(json.dumps({"rec": rec, "truth": truth}))
                page.close()
                print(name, json.dumps(results[name]), flush=True)
            b.close()
    finally:
        srv.terminate()
        src.terminate()
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--html")
    ap.add_argument("--roh", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    res = run(a.cases or list(CASES), a.html, a.roh)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1))
