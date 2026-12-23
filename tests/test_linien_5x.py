"""Tom 21.12. 15:10 (Issue 43): bei 5x erscheinen keine Linien. Gemessen (tests/messung_heizen_5x_2112): der Twin
verglich die Kopfposition, die zwischen zwei Motormeldungen (30 je Sekunde) interpoliert ist, nur mit der Bahn der
frueheren Meldung und erlaubt 3 mm. Bei 5x faehrt der Kopf zwischen zwei Meldungen ueber viele kurze Bahnen, der Abstand
lag dauerhaft bei 3..12 mm, nach 0,35 s kam "Positionsabweichung" und der Rest des Drucks wurde nicht mehr gezeichnet.
Jetzt zaehlt jede Bahn bis zur aktiven Bahn der naechsten Meldung. Eine echte Abweichung meldet der Twin weiter.

Der Test fuehrt timedPath() aus phantom_view.html im Browser aus (braucht playwright + Chromium, sonst uebersprungen)."""
import math
import re

import pytest

from d5x_soak import camrender, phantom


def timed_path_source():
    html = phantom.VIEW.read_text(encoding="utf-8")
    m = re.search(r"^function timedPath\(sample, nozzle\) \{.*?^\}", html, re.S | re.M)
    assert m, "timedPath fehlt in phantom_view.html"
    return m.group(0)


def circle(n=400, r=8.0, z=0.2):
    """Kreis aus n kurzen Bahnen (je ~0,13 mm), 8 Werte je Bahn wie part.S (x0 y0 z0 x1 y1 z1 ...)."""
    pts = [(r * math.cos(2 * math.pi * k / 40), r * math.sin(2 * math.pi * k / 40)) for k in range(n + 1)]
    out = []
    for k in range(n):
        out += [pts[k][0], pts[k][1], z, pts[k + 1][0], pts[k + 1][1], z, 0, 0]
    return out, pts


RUN = """([src, S, samples]) => {
  let part = {S: new Float32Array(S), n: S.length / 8}, tl = {key: 'k'}, last = {key: 'k', job_kind: 'print'};
  let renderedPath = null, pathFault = null, now = 0;
  const performance = {now: () => now};
  const timedPath = eval('(' + src + ')');
  const out = [];
  for (const s of samples) { now = s.t; const r = timedPath(s, s.p); out.push([r && r.seg, pathFault ? !!pathFault.confirmed : false]); }
  return out;
}"""


def run(samples, S):
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as p:
        exe = camrender.browser_exe()
        if not exe:
            pytest.skip("weder Edge noch Chrome installiert")
        b = p.chromium.launch(executable_path=str(exe))
        pg = b.new_page()
        res = pg.evaluate(RUN, [timed_path_source(), S, samples])
        b.close()
    return res


def test_5x_viele_bahnen_zwischen_zwei_meldungen_bleibt_ohne_abweichung():
    S, pts = circle()
    samples = []
    # 5x: 10 Bahnen je Meldung (33 ms), die Position liegt auf halbem Weg zur naechsten Meldung
    for m in range(30):
        a, nxt = m * 10, m * 10 + 10
        x, y = pts[a + 5]
        samples.append({"t": m * 33.0, "key": "k", "path": [1, a, a + 1], "pathNext": [1, nxt, nxt + 1], "p": [x, y, 0.5]})
    res = run(samples, S)
    assert not any(f for _, f in res), res
    segs = [s for s, _ in res]
    assert segs[-1] > 250 and segs == sorted(segs), segs


def test_echte_abweichung_wird_weiter_gemeldet():
    S, pts = circle()
    samples = [{"t": m * 33.0, "key": "k", "path": [1, m * 10, m * 10 + 1], "pathNext": [1, m * 10 + 10, m * 10 + 11],
                "p": [30.0, 30.0, 0.5]} for m in range(30)]
    res = run(samples, S)
    assert res[-1][1] is True  # nach 0,35 s bestaetigt: "Positionsabweichung"


def test_nach_kurzem_aussetzer_wird_weiter_gezeichnet():
    S, pts = circle()
    samples = []
    for m in range(30):
        a = m * 10
        x, y = (30.0, 30.0) if m < 15 else pts[a + 5]      # 0,5 s daneben, danach wieder auf der Bahn
        samples.append({"t": m * 33.0, "key": "k", "path": [1, a, a + 1], "pathNext": [1, a + 10, a + 11], "p": [x, y, 0.5]})
    res = run(samples, S)
    assert res[14][1] is True
    assert res[-1][1] is False and res[-1][0] > 250, res[-1]


def test_abgeschnittene_ecke_ist_keine_abweichung():
    S, pts = circle()
    # die Zwischenposition liegt 8 mm neben der Bahn (Sehne), die gemessene Meldung selbst liegt auf ihr
    samples = [{"t": m * 33.0, "key": "k", "path": [1, m * 10, m * 10 + 1], "pathNext": [1, m * 10 + 10, m * 10 + 11],
                "p": [0.0, 0.0, 0.2], "at": [*pts[m * 10 + 1], 0.2]} for m in range(30)]
    res = run(samples, S)
    assert not any(f for _, f in res) and res[-1][0] > 250, res[-1]
