// Wartung (Tom 21.12., Vorschlag 19 A+B): Liste mit „zuletzt“ und Warnung, dazu ein Hinweis nach Betriebsstunden.
// Betriebsstunden = Druckzeit aller Aufträge aus Moonrakers Verlauf (history/totals). „Erledigt“ merkt sich die Stunden
// in der Moonraker-Datenbank (Namensraum dtc_control), damit jedes Handy denselben Stand sieht.
// Die Abstände sind Vorschläge (VORSCHLAG, nicht von Tom festgelegt) und stehen hier an einer Stelle.
import {app, h, esc, t, befehl, melden} from '../core.js';

export const ARBEITEN = [
  {id: 'bett', stunden: 20},        // Druckplatte (PEI) reinigen
  {id: 'wischer', stunden: 50},     // Düsen-Wischstation leeren und Bürste prüfen
  {id: 'duesen', stunden: 100},     // Düsen auf Verschleiß/Verstopfung prüfen
  {id: 'arme', stunden: 200},       // Arme, Gelenke und Riemen prüfen
  {id: 'docks', stunden: 200},      // Docks und Werkzeug-Magnete prüfen, Werkzeugwechsel-Test
  {id: 'filter', stunden: 500},     // Kammerfilter tauschen
];

export async function stand() {
  const [tot, erl] = await Promise.all([app.mr.totals().catch(() => null), app.mr.dbGet('wartung', {})]);
  const h_ = ((tot && tot.job_totals && tot.job_totals.total_print_time) || 0) / 3600;
  return ARBEITEN.map(a => {
    const e = (erl || {})[a.id] || null, seit = h_ - (e ? e.stunden : 0);
    return Object.assign({}, a, {name: t('wartung.' + a.id), zuletzt: e ? e.zeit : null, seit, rest: a.stunden - seit, faellig: seit >= a.stunden, jetzt: h_});
  });
}
export async function faellig() { try { return (await stand()).filter(x => x.faellig); } catch (e) { return []; } }

export async function erledigt(id) {
  const s = await stand(), erl = await app.mr.dbGet('wartung', {}) || {};
  erl[id] = {stunden: s[0] ? s[0].jetzt : 0, zeit: Date.now()};
  return app.mr.dbSet('wartung', erl);
}

// einmal je Start melden, wenn etwas fällig ist (Hinweis nach Betriebsstunden, 19 B)
let gemeldet = false;
export async function pruefen() {
  if (gemeldet) return; gemeldet = true;
  const f = await faellig();
  if (f.length) melden(t('app.drucker') + ': ' + t('wartung.titel'), t('wartung.faellig', {was: f.map(x => x.name).join(', ')}), 'wartung');
}

export async function liste(box) {
  const s = await befehl(() => stand());
  if (!s) return;
  box.replaceChildren(...s.map(x => {
    const z = h(`<li class="${x.faellig ? 'faellig' : ''}"><div class="info"><b>${x.faellig ? '⚠ ' : ''}${esc(x.name)}</b>
      <small>${x.zuletzt ? t('wartung.zuletzt', {datum: new Date(x.zuletzt).toLocaleDateString()}) : t('wartung.nie')} · ${x.faellig
        ? t('wartung.ueber', {h: Math.round(x.seit - x.stunden)}) : t('wartung.in', {h: Math.max(0, Math.round(x.rest))})} · ${t('wartung.alle', {h: x.stunden})}</small></div>
      <button class="${x.faellig ? 'k-or' : 'k-grau'}">${t('wartung.erledigt')}</button></li>`);
    z.querySelector('button').onclick = async () => { if (await befehl(() => erledigt(x.id)) !== null) liste(box); };
    return z;
  }));
}
