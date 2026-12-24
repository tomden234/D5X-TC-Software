// DTC (5X): energy per print (Issue 147, point 21), from moonraker/components/d5x_strom.py. Shows only, never switches.
"use strict";
const STROM = {now: null, async get() {
  try { this.now = await api('server/d5x/strom'); } catch (x) { this.now = null; }
}, async poll() {
  await this.get();
  const n = this.now;
  if (n?.warnung && !this.warned) notify(`Steckdose: ${Math.round(n.watt)} W. Über ${n.grenze_w} W schaltet sie ab und der Druck ist verloren. Trocknen am ACE ausschalten.`, true);
  this.warned = !!n?.warnung;
  this.used ||= !!n?.eingerichtet;               // Moonraker restarts: do not wait a minute
  setTimeout(() => this.poll(), this.used ? 2500 : 60000);
}, kwh: wh => (wh / 1000).toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' kWh',
job(d) { return (d.luecke ? 'mind. ' : '') + this.kwh(d.wh); },          // part of the print was not metered
line() {                                      // in the panel "Druckauftrag"
  const n = this.now;
  if (!n?.eingerichtet) return '';
  if (!n.erreichbar) return '<p class="muted">Stromzähler antwortet nicht</p>';
  return `<p class="muted">Strom ${Math.round(n.watt)} W${n.druck ? ' · dieser Druck ' + this.job(n.druck) : ''}</p>`;
}, of(j) {                                    // the print of the history: same file, started at the same time
  const d = this.now?.drucke?.find(d => d.datei === j.filename && Math.abs(d.start - j.start_time) < 15);
  return d ? this.job(d) : '';
}, card() {                                   // page "Maschine"
  const n = this.now;
  if (!n) return '<p class="muted">Moonraker kennt den Stromzähler noch nicht. Bitte das Installationsskript noch einmal starten.</p>';
  if (!n.eingerichtet) return '<p class="muted">Kein Zähler eingetragen. Wie es geht, steht in ANSCHLUSS.md.</p>';
  const line = (a, b, c = '') => `<div class="line"><span>${a}</span><b class="${c}">${b}</b></div>`;
  return line('Steckdose', n.erreichbar ? 'verbunden' : 'antwortet nicht') + (n.erreichbar ? line('Leistung', `${Math.round(n.watt)} von ${n.grenze_w} W`, n.warnung ? 'pill bad' : '') : '') + line('Alle Drucke', this.kwh(n.gesamt_wh)) +
    (n.erreichbar && n.geprueft ? n.offen.length ? n.offen.map(t => `<p class="pill bad" style="white-space:normal">${esc(t)}</p>`).join('') : '<p class="muted">Taste gesperrt, Passwort gesetzt, kein Zeitplan.</p>' : '') +
    '<p class="muted">Ausschalten in der Shelly-App oder in Home Assistant bricht einen laufenden Druck ab.</p>' + (n.fehler ? `<p class="muted">${esc(n.fehler)}</p>` : '');
}};
addEventListener('DOMContentLoaded', () => STROM.poll());
