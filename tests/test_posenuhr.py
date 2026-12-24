"""Twin ab Start flüssig (24.12., Tom: die ersten Sekunden sprangen und liefen zu schnell) und bei Zeitraffer (23.12.).

Tempo und "jetzt" der Druckeruhr kommen vom Twin-Server (Ankunft der Motormeldungen), nicht aus der Ankunft der
Antworten im Browser: die ist spaet, solange die Seite Modell und Auftrag laedt. Vorher lief das Bild dann bis
1,8-fach, blieb stehen und sprang. Ganzer Ablauf mit Server und Browser: tests/messung_anlauf_2412."""
import re

import pytest

from d5x_soak import camrender
from d5x_soak import phantom
from d5x_twin import klipper_view as kv


def history(rate, seconds, late=()):
    """(arrival, machine time) at 30 samples a second; late = {index: seconds later}"""
    h = []
    for n in range(int(seconds * 30)):
        m = n / 30
        kv.clock_add(h, 100.0 + m + dict(late).get(n, 0.0), 5000.0 + rate * m)
    return h


@pytest.mark.parametrize("rate", [1, 5, 20])
def test_server_misst_das_tempo(rate):
    assert kv.clock_rate(history(rate, 4), rate) == rate            # nahe am eingestellten Faktor: genau dieser
    assert abs(kv.clock_rate(history(rate, 4), 1.0) - rate) < 0.02 * rate   # nicht gesagt: gemessen


def test_server_tempo_am_anfang_und_bei_verspaeteten_meldungen():
    assert kv.clock_rate(history(1, 0.5), 1.0) == 1.0               # noch keine Sekunde: der eingestellte Faktor
    late = {n: 0.4 for n in range(0, 12)}                           # die ersten Meldungen kommen verspaetet
    assert kv.clock_rate(history(1, 4, late.items()), 1.0) == 1.0
    h = history(1, 4, {119: 0.3}.items())                           # die letzte kommt verspaetet: "jetzt" bleibt
    assert abs(kv.clock_now(h, 100.0 + 119 / 30, 1.0) - (5000.0 + 119 / 30)) < 0.05


RUN = """([src, rates, busy]) => {
  let poseBuf = [], poseHist = [], poseCursor = null, poseSeen = 0, poseRate = 1, clock = 0, machine = 1000, next = 0, wait = [];
  const performance = {now: () => clock * 1000};
  eval(src);
  const out = [];
  let prev = null;
  for (let n = 0; n < 600 * rates.length; n++) {   // 10 s per factor, 40 s at 60 pictures per second
    const rate = rates[Math.min(rates.length - 1, n / 600 | 0)];
    clock = n / 60; machine += rate / 60;
    const blocked = busy.some(([a, b]) => clock >= a && clock < b);
    if (n >= next && !wait.length) { wait.push({sent: clock, now: machine, rate}); next = n + 6; }
    if (blocked) continue;                   // no picture, and the answer is not read yet
    for (const a of wait.splice(0)) { poseSync(a.sent, a.now, a.rate);
      for (let t = a.now - 2 * a.rate; t <= machine; t += 0.033) if (!poseBuf.length || t > poseBuf[poseBuf.length - 1][0]) poseBuf.push([t, t, 0, 0, 0, null]);
      while (poseBuf[0][0] < machine - 3 * 20) poseBuf.shift(); }
    const r = poseAt();
    if (r && prev) out.push({t: clock, speed: (r.p[0] - prev[1]) / (clock - prev[0]), lag: machine - r.p[0], rate});
    prev = r ? [clock, r.p[0]] : null;
  }
  return out;
}"""


def run(rates, busy):
    sync = pytest.importorskip("playwright.sync_api")
    html = phantom.VIEW.read_text(encoding="utf-8")
    src = "\n".join(re.search(r"^function %s\(.*?^\}" % n, html, re.S | re.M).group(0) for n in ("poseSync", "poseAt"))
    exe = camrender.browser_exe()
    if not exe:
        pytest.skip("weder Edge noch Chrome installiert")
    with sync.sync_playwright() as p:
        b = p.chromium.launch(executable_path=str(exe))
        res = b.new_page().evaluate(RUN, [src, rates, busy])
        b.close()
    return res


@pytest.mark.parametrize("rate", [1, 5, 20])
def test_anzeige_folgt_auch_wenn_die_seite_beim_laden_blockiert(rate):
    busy = [[0.3, 1.2], [1.6, 2.3], [2.6, 3.1], [3.5, 3.9]]
    out = run([rate], busy)
    after = lambda s: any(a <= s["t"] < b + 0.05 for a, b in busy)     # the one picture after a block catches up at once
    assert max(s["speed"] / rate for s in out if not after(s) and s["t"] > 4) < 1.11
    assert max(s["speed"] / rate for s in out if s["t"] > 4) < 1.11 and min(s["speed"] / rate for s in out if s["t"] > 4) > 0.89
    assert all(0.4 < s["lag"] / rate < 1.0 for s in out if s["t"] > 5)


def test_tempowechsel_ueberspringt_nichts():
    out = run([1, 5, 20, 1, 1], [])
    # 1x -> 5x -> 20x -> 1x: the part before the change is shown at its old speed, the picture never runs faster than the printer
    old = lambda s: 29.9 < s["t"] < 30.8                              # the last 20x part, still shown at 20x
    assert max(s["speed"] / s["rate"] for s in out if not old(s)) < 1.11
    assert min(s["lag"] for s in out) > -0.3                          # 20x -> 1x: not past the printer
    assert all(0.6 < s["lag"] / s["rate"] < 0.9 for s in out if s["t"] > 46)
