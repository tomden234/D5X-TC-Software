"""Twin bei Zeitraffer: die Kopfanzeige muss der 5-mal schnelleren Druckeruhr folgen (23.12.: Kopf sprang, Zeichnung hielt an)."""
import re

import pytest

from d5x_soak import camrender
from d5x_soak import phantom

RUN = """([src, rate]) => {
  let poseBuf = [], poseOff = null, poseCursor = null, poseRate = 1, poseHist = [], clock = 0;
  const last = {time_scale: 1}, performance = {now: () => clock * 1000};
  eval(src);
  const lag = [];
  for (let n = 0; n < 1800; n++) {           // 30 s at 60 pictures per second, a poll every 100 ms
    clock = n / 60; const machine = 1000 + clock * rate;
    if (n % 6 === 0) { poseSync(clock, machine); for (let t = machine - 2 * rate; t <= machine; t += 0.033) if (!poseBuf.length || t > poseBuf[poseBuf.length - 1][0]) poseBuf.push([t, t, 0, 0, 0, null]);
      while (poseBuf[0][0] < machine - 2 * rate) poseBuf.shift(); }
    const r = poseAt(1 / 60);
    if (n > 600) lag.push(r ? (machine - r.p[0]) / rate : 99);
  }
  return [Math.min(...lag), Math.max(...lag)];
}"""


@pytest.mark.parametrize("rate", [1, 5, 10])
def test_anzeige_folgt_der_druckeruhr(rate):
    sync = pytest.importorskip("playwright.sync_api")
    html = phantom.VIEW.read_text(encoding="utf-8")
    src = "\n".join(re.search(r"^function %s\(.*?^\}" % n, html, re.S | re.M).group(0) for n in ("poseSync", "poseAt"))
    exe = camrender.browser_exe()
    if not exe:
        pytest.skip("weder Edge noch Chrome installiert")
    with sync.sync_playwright() as p:
        b = p.chromium.launch(executable_path=str(exe))
        low, high = b.new_page().evaluate(RUN, [src, rate])
        b.close()
    assert 0.5 < low and high < 1.0, (low, high)        # 0,75 echte Sekunden hinter dem Drucker
