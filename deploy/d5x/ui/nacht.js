// DTC (5X): quiet night mode (Issue 147, point 20). The clock and the sums are in moonraker/components/d5x_nacht.py.
"use strict";
const NACHT = {now: null, async poll() {
  try { this.now = await api('server/d5x/nacht'); } catch (x) { this.now = null; }     // older Moonraker: everything as before
  setTimeout(() => this.poll(), 2000);
}, clock(t) {
  const d = new Date(t * 1000), tz = {timeZone: 'Europe/Berlin'}, days = [d, new Date()].map(x => Date.parse(x.toLocaleDateString('en-US', tz)));
  const n = Math.round((days[0] - days[1]) / 864e5);
  return (n === 1 ? 'morgen ' : n > 1 ? d.toLocaleDateString('de-DE', {weekday: 'short', day: 'numeric', month: 'numeric', ...tz}) + ' ' : '') + d.toLocaleTimeString('de-DE', {hour: '2-digit', minute: '2-digit', ...tz});
}, rest() {
  return printing() && this.now?.fertig ? Math.max(0, this.now.fertig - Date.now() / 1000) : null;
}, line() {                                   // in the panel "Druckauftrag"
  const n = this.now;
  if (!n?.stand || !printing()) return '';
  if (!n.an && n.stand === 'aus') return '';
  const touches = n.nacht || !n.fertig_normal || n.fertig_normal > n.wechsel, both = n.fertig_leise - n.fertig_normal > 60 ? ` · leise fertig ${this.clock(n.fertig_leise)}, schnell ${this.clock(n.fertig_normal)}` : '';
  const [text, button] = n.stand === 'hand' ? [`Tempo von Hand ${n.tempo} %. Der Nachtmodus ändert es nicht.`, n.tempo === 100 ? '<button data-nacht="1">Nachts wieder leise</button>' : '']
    : n.stand === 'leise' ? [`Leise 50 % bis ${n.bis}${both}`, '<button data-nacht="0">Heute nicht leise</button>']
    : !touches ? ['', '']
    : n.stand === 'wartet' ? [n.nacht ? 'Wird gleich leise' : `Ab ${n.von} leise${both}`, '<button data-nacht="0">Heute nicht leise</button>']
    : [`Heute Nacht nicht leise${both}`, '<button data-nacht="1">Doch leise</button>'];
  return text && `<div class="row nacht"><span class="muted grow">☾ ${text}</span>${button}</div>`;
}, settings() {
  const n = this.now;
  if (!n) return '<p class="muted">Moonraker kennt den Nachtmodus noch nicht. Bitte das Installationsskript noch einmal starten.</p>';
  return `<div class="line"><span>Nachts leise (50 %)</span><input type="checkbox" class="sw" data-nachtset="an" ${n.an ? 'checked' : ''}></div>
    <div class="line"><span>von</span><input type="time" data-nachtset="von" value="${esc(n.von)}"></div><div class="line"><span>bis</span><input type="time" data-nachtset="bis" value="${esc(n.bis)}"></div>
    <p class="muted">Schaltet auch mitten im Druck um. Ein von Hand gestelltes Tempo bleibt, wie es ist.</p>`;
}, async askStart(file) {                     // "Drucken?", and with a night on the way "Heute Nacht leise?"
  const url = 'server/d5x/nacht/vorschau?filename=' + encodeURIComponent(file);
  let v = null;
  try { v = await api(url); } catch (x) {}
  if (!v?.frage) return ask('Drucken?', file, 'Drucken');
  const m = $('#modal');
  return new Promise(res => {
    let open = true;
    const end = r => { open = false; m.hidden = true; res(r); };
    const draw = () => {
      const time = t => t ? this.clock(t) : v.reading ? 'rechnet …' : '–';
      m.innerHTML = `<div role="dialog" aria-modal="true" aria-labelledby="nacht-titel"><h3 id="nacht-titel">Heute Nacht leise?</h3><p style="word-break:break-all">${esc(file)}</p>
        <div class="nachtwahl"><button class="primary" data-n="1">Ja<small>fertig</small><b>${time(v.fertig_leise)}</b></button><button data-n="0">Nein<small>fertig</small><b>${time(v.fertig_normal)}</b></button></div>
        <p class="muted">Leise heißt halbes Tempo von ${esc(v.von)} bis ${esc(v.bis)}.${v.fertig_leise && !v.mit_start ? ' Aufheizen ist noch nicht mitgerechnet.' : ''}${v.error ? ' Die Uhrzeiten lassen sich für diese Datei nicht berechnen.' : ''}</p>
        <div class="row" style="justify-content:flex-end"><button data-n="x">Abbrechen</button></div></div>`;
    };
    draw(); m.hidden = false;
    m.onclick = async e => {
      const a = e.target.closest('[data-n]')?.dataset.n;
      if (a === undefined && e.target !== m) return;
      if (a === undefined || a === 'x') return end(false);
      try { await post('server/d5x/nacht/wahl', {leise: a === '1', filename: file}); } catch (x) { toast('Nachtmodus: ' + x.message, true); }
      end(true);
    };
    (async () => {
      while (open && v.reading) {
        await new Promise(r => setTimeout(r, 700));
        try { const w = await api(url); if (!open) return; v = w; if (!v.frage && !v.reading) { open = false; return res(ask('Drucken?', file, 'Drucken')); } draw(); } catch (x) { v.reading = false; if (open) draw(); }
      }
    })();
  });
}};
document.addEventListener('click', async e => {
  const d = e.target.closest('[data-nacht]')?.dataset; if (!d) return;
  try { NACHT.now = await post('server/d5x/nacht/wahl', {leise: d.nacht === '1'}); page.update?.(); } catch (x) { toast(x.message, true); }
});
document.addEventListener('change', async e => {
  const t = e.target, k = t.dataset.nachtset; if (!k) return;
  try { NACHT.now = await post('server/d5x/nacht', {[k]: k === 'an' ? t.checked : t.value}); toast('Nachtmodus gespeichert'); } catch (x) { toast(x.message, true); page.render(); }
});
addEventListener('DOMContentLoaded', () => NACHT.poll());
