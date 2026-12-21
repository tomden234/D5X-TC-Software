// Farbige Zeitleiste wie im Twin (Tom 21.12., Vorschlag 04 A+C): Start, Werkzeugwechsel, Drucken, Pause, dahinter der Rest.
// Die App merkt sich je Druck, was sie gesehen hat (auch nach dem Schließen, im Speicher des Handys). Was vor dem ersten
// Öffnen lag, zeigt sie als „nicht beobachtet“ (hellgrau gestreift), nichts wird erfunden.
import {h, t, lage} from '../core.js';

const SCHLUESSEL = 'dtc_control_zeitleiste';
export const PHASEN = ['start', 'wechsel', 'drucken', 'pause'];

function laden() { try { return JSON.parse(localStorage.getItem(SCHLUESSEL) || 'null'); } catch (e) { return null; } }
function sichern(z) { localStorage.setItem(SCHLUESSEL, JSON.stringify(z)); }

// Phase aus dem Status: Startablauf (Meldung „D5X start n/7“ oder noch keine Schicht), Werkzeugwechsel, Pause, Drucken
export function phase(st, vorher) {
  const l = lage(st);
  if (l.pause) return 'pause';
  const m = String(l.meldung || '');
  if (/start \d\/7|PRINT_START|heizt|wartet auf das Bett/i.test(m)) return 'start';
  if (vorher && vorher.werkzeug !== undefined && vorher.werkzeug !== l.werkzeug) return 'wechsel';
  if (/werkzeug|wechsel|dock|T\d+ (holen|ablegen)/i.test(m)) return 'wechsel';
  if (!l.schicht && l.p < 0.002) return 'start';
  return 'drucken';
}

// Einen Status einarbeiten. Gibt die Zeitleiste des laufenden Drucks zurück (oder null ohne Druck).
const merk = {werkzeug: undefined, wechselBis: 0};
export function erfassen(st, jetzt = Date.now() / 1000) {
  const l = lage(st), ps = st.print_stats || {};
  if (!(l.drucken || l.pause) || !l.datei) return laden();
  let z = laden();
  const beginn = jetzt - (ps.total_duration || 0);
  if (!z || z.datei !== l.datei || Math.abs(z.beginn - beginn) > 120) z = {datei: l.datei, beginn, teile: []};
  let ph = phase(st, merk);
  if (ph === 'wechsel') merk.wechselBis = jetzt + 8;                 // ein Wechsel dauert einige Sekunden, kurz halten
  else if (ph === 'drucken' && jetzt < merk.wechselBis) ph = 'wechsel';
  merk.werkzeug = l.werkzeug;
  const letzt = z.teile[z.teile.length - 1];
  if (letzt && letzt.ph === ph && jetzt - letzt.bis < 30) letzt.bis = jetzt;
  else z.teile.push({ph, von: letzt && jetzt - letzt.bis < 30 ? letzt.bis : jetzt, bis: jetzt});
  if (z.teile.length > 400) z.teile.splice(0, z.teile.length - 400);
  z.ende = l.rest;
  sichern(z);
  return z;
}

export function zeichnen(box, z, st) {
  const l = lage(st);
  if (!z || !(l.drucken || l.pause) || z.datei !== l.datei) { box.hidden = true; return; }
  box.hidden = false;
  const jetzt = Date.now() / 1000, gesamt = Math.max(1, (jetzt - z.beginn) + (isFinite(l.rest) ? l.rest : 0));
  const pz = s => (s / gesamt * 100).toFixed(2) + '%';
  const teile = [], erst = z.teile.length ? z.teile[0].von : jetzt;
  if (erst - z.beginn > 2) teile.push(`<i class="ph-unbekannt" style="left:0;width:${pz(erst - z.beginn)}" title="${t('zeitleiste.unbekannt')}"></i>`);
  for (const s of z.teile) teile.push(`<i class="ph-${s.ph}" style="left:${pz(s.von - z.beginn)};width:${pz(Math.max(s.bis - s.von, gesamt / 400))}"></i>`);
  teile.push(`<b class="jetzt" style="left:${pz(jetzt - z.beginn)}"></b>`);
  box.replaceChildren(h(`<div class="zeitleiste">${teile.join('')}</div>`),
    h(`<div class="legende">${PHASEN.map(p => `<span><i class="ph-${p}"></i>${t('zeitleiste.' + p)}</span>`).join('')}<span><i class="ph-rest"></i>${t('zeitleiste.rest')}</span></div>`));
}
