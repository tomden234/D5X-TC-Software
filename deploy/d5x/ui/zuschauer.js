// DTC (5X): card "Zuschauer" (Issue 147, point 22). The page itself comes from deploy/d5x/watch/dtc_zuschauer.py.
"use strict";
const ZUSCHAUER = {now: null, async call(what = '', method = 'GET') {
  const r = await fetch('instant/zuschauer/' + what, {method, cache: 'no-store'}), j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.fehler || 'HTTP ' + r.status);
  return j;
}, async load() {
  try { this.now = await this.call(); } catch (e) { this.now = {fehler: 'Die Zuschauer-Seite antwortet nicht: ' + e.message}; }
  this.draw();
}, html() {
  const n = this.now;
  if (!n) return '<p class="muted">lädt …</p>';
  if (n.fehler) return `<p class="pill bad" style="white-space:normal">${esc(n.fehler)}</p>`;
  const code = (qr, url) => `<img src="${esc(qr)}" alt="QR-Code" style="display:block;margin:8px auto;width:min(100%,200px);border-radius:var(--brad);background:#fff"><p style="word-break:break-all;text-align:center"><a href="${esc(url)}" target="_blank" rel="noreferrer">${esc(url)}</a></p>`;
  return '<p>Bild, Fortschritt und Restzeit zum Zuschauen. Steuern geht dort nicht.</p><h3>Im eigenen WLAN</h3>' +
    (n.wlan ? code(n.wlan_qr, n.wlan) : '<p class="muted">Der Drucker-PC ist in keinem Heimnetz.</p>') + '<h3>Von überall</h3>' +
    (n.warnung ? `<p class="pill bad" style="white-space:normal">${esc(n.warnung)}</p>` : '') +
    (n.link ? code(n.link_qr, n.link) + `<p>An bis ${day(n.bis)}</p><div class="row fill"><button id="zu-kopie">Link kopieren</button><button class="danger" id="zu-aus">Link ausschalten</button></div>`
      : `<p>Aus. Der Link hat einen Geheimcode und geht nach ${n.stunden} Stunden wieder aus.</p><div class="row fill"><button id="zu-an" ${n.simulation ? 'disabled' : ''}>Link einschalten</button></div>${n.simulation ? '<p class="muted">In der Simulation bleibt er aus.</p>' : ''}`);
}, draw() {
  const box = $('#zuschauer'); if (!box) return;
  html(box, this.html());
  const on = (id, fn) => { const e = $('#' + id); if (e) e.onclick = fn; };
  const set = async what => { try { this.now = await this.call(what, 'POST'); } catch (e) { toast(e.message, true); return this.load(); } this.draw(); };
  on('zu-an', async () => { if (await ask('Link für überall einschalten?', `Jeder mit dem Link sieht ${this.now.stunden} Stunden lang das Kamerabild und den Fortschritt, auch außerhalb des WLANs.`, 'Einschalten')) set('an'); });
  on('zu-aus', () => set('aus'));
  on('zu-kopie', () => navigator.clipboard ? run(navigator.clipboard.writeText(this.now.link), 'Kopiert') : toast('Kopieren geht hier nicht, bitte den Link antippen', true));
}};
