"""Tom 21.12. 15:14 (Issue 43, Ansicht "Kopf"): dunkelgraue gerade Linien quer ueber das Teil, farbige Bahnen nur
bruchstueckhaft. Ursache: solange die Kamera faehrt, zeichnet der Twin eine Grobkopie; die alte fasste bis zu k
aufeinanderfolgende Bahnen zu EINER Geraden vom ersten Anfang zum letzten Ende zusammen (k = Zeilen / LOD_MAX, bei
MAJORASMASK 573), quer ueber ganze Ringe. Die neue Grobkopie (mit Grafikkarte) fasst nur zusammen, solange die Gerade
hoechstens LOD_TOL (0,05 mm) vom gedruckten Weg abweicht.

Fuehrt buildShape() aus phantom_view.html im Browser aus (braucht playwright + Chromium, sonst uebersprungen)."""
import math
import re

import pytest

from d5x_soak import camrender, phantom


def source(name):
    html = phantom.VIEW.read_text(encoding="utf-8")
    m = re.search(r"^function\*? %s\(S.*?\) \{.*?^\}" % name, html, re.S | re.M)
    assert m, name + " fehlt in phantom_view.html"
    return m.group(0)


def rings(n_rings=20, per=360, r0=5.0, dr=0.45):
    """Spirale aus kurzen, aneinander anschliessenden Bahnen (ein Werkzeug, eine Hoehe), wie Waende eines Teils."""
    S, pts = [], []
    for k in range(n_rings * per + 1):
        a = 2 * math.pi * k / per
        r = r0 + dr * k / per
        pts.append((r * math.cos(a), r * math.sin(a)))
    for k in range(len(pts) - 1):
        S += [pts[k][0], pts[k][1], 0.2, pts[k + 1][0], pts[k + 1][1], 0.2, 0, 1]
    return S, pts


RUN = """([src, steps, S]) => {
  const LOD_TOL = 0.05; let lodInfo = null;
  const lineVao = L => ({vao: null, buf: null, L});
  const build = eval(steps + ';(' + src + ')');          // buildShape runs shapeSteps to its end
  const r = build(new Float32Array(S));
  return {n: r.n, rows: Array.from(r.L || []), ends: Array.from(r.ends)};
}"""


def dev_max(rows, pts):
    """groesster Abstand eines gedruckten Punkts von der Zeile, die ihn ersetzt"""
    worst, i = 0.0, 0
    for g in range(len(rows) // 8):
        ax, ay, bx, by = rows[8 * g], rows[8 * g + 1], rows[8 * g + 3], rows[8 * g + 4]
        L = math.hypot(bx - ax, by - ay) or 1e-9
        j = i
        while j < len(pts) - 1 and math.hypot(pts[j + 1][0] - bx, pts[j + 1][1] - by) > 1e-3:
            j += 1
        for q in range(i, j + 2):
            px, py = pts[q]
            worst = max(worst, abs((px - ax) * (by - ay) - (py - ay) * (bx - ax)) / L)
        i = j + 1
    return worst


def test_formtreue_grobkopie_bleibt_am_weg():
    sync = pytest.importorskip("playwright.sync_api")
    exe = camrender.browser_exe()
    if not exe:
        pytest.skip("weder Edge noch Chrome installiert")
    S, pts = rings()
    with sync.sync_playwright() as p:
        b = p.chromium.launch(executable_path=str(exe))
        pg = b.new_page()
        res = pg.evaluate(RUN, [source("buildShape"), source("shapeSteps"), S])
        b.close()
    assert res["ends"][-1] == len(S) // 8          # jede Bahn genau einmal abgedeckt
    assert res["n"] < len(S) // 8 / 2               # trotzdem deutlich weniger Zeilen
    assert dev_max(res["rows"], pts) <= 0.06        # hoechstens LOD_TOL (+ float32)


def test_alte_sehnenkopie_lief_quer_ueber_das_teil():
    """Dieselbe Spirale mit der alten Regel (k = 573 Bahnen je Zeile): Abweichung so gross wie das Teil."""
    S, pts = rings()
    k, rows = 573, []
    n = len(S) // 8
    for i in range(0, n, k):
        j = min(n, i + k) - 1
        rows += S[8 * i:8 * i + 3] + S[8 * j + 3:8 * j + 6] + [0, 1]
    assert dev_max(rows, pts) > 5.0
