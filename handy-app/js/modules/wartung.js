// Wartung (Tom 21.12., Vorschlag 19 A+B): Liste mit „zuletzt“ und Warnung, dazu ein Hinweis nach Betriebsstunden.
// Betriebsstunden = Druckzeit aller Aufträge aus Moonrakers Verlauf (history/totals). „Erledigt“ merkt sich die Stunden
// in der Moonraker-Datenbank (Namensraum dtc_control), damit jedes Handy denselben Stand sieht.
// Die Abstände sind Vorschläge (VORSCHLAG, nicht von Tom festgelegt) und stehen hier an einer Stelle.
import {app, h, esc, t, befehl, melden, symbol} from '../core.js';
import {lang} from '../i18n.js';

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
  const sekunden = tot?.job_totals?.total_print_time;
  const h_ = Number.isFinite(sekunden) ? sekunden / 3600 : null;
  return ARBEITEN.map(a => {
    const e = (erl || {})[a.id] || null, seit = h_ - (e ? e.stunden : 0);
    return Object.assign({}, a, {name: t('wartung.' + a.id), zuletzt: e ? e.zeit : null, seit, rest: a.stunden - seit, faellig: h_ !== null && seit >= a.stunden, jetzt: h_});
  });
}
export async function faellig() { try { return (await stand()).filter(x => x.faellig); } catch (e) { return []; } }

export async function erledigt(id) {
  const s = await stand(), erl = await app.mr.dbGet('wartung', {}) || {};
  erl[id] = {stunden: s[0]?.jetzt ?? erl[id]?.stunden ?? 0, zeit: Date.now()};
  return app.mr.dbSet('wartung', erl);
}

// einmal je Start melden, wenn etwas fällig ist (Hinweis nach Betriebsstunden, 19 B)
let gemeldet = false;
export async function pruefen() {
  if (gemeldet) return; gemeldet = true;
  const f = await faellig();
  if (f.length) melden(t('app.drucker') + ': ' + t('wartung.titel'), t('wartung.faellig', {was: f.map(x => x.name).join(', ')}), 'wartung');
}

export async function liste(box, info) {
  const s = await befehl(() => stand());
  if (!s || !box.isConnected) return;
  if (info) info.textContent = s[0]?.jetzt != null
    ? t('wartung.uebersicht', {n: s.filter(x => x.faellig).length, h: Math.round(s[0].jetzt)}) : '';
  box.replaceChildren(...s.sort((a, b) => Number(b.faellig) - Number(a.faellig)).map(x => {
    const zuletzt = x.zuletzt ? t('wartung.zuletzt', {datum: new Date(x.zuletzt).toLocaleDateString(lang)}) : t('wartung.nie');
    const frist = x.jetzt == null ? '' : x.faellig ? t('wartung.ueber', {h: Math.round(x.seit - x.stunden)})
      : t('wartung.in', {h: Math.max(0, Math.round(x.rest))});
    const z = h(`<li class="${x.faellig ? 'faellig' : ''}"><div class="info"><b>${x.faellig ? '⚠ ' : ''}${esc(x.name)}</b>
      <small>${esc([zuletzt, frist, t('wartung.alle', {h: x.stunden})].filter(Boolean).join(' · '))}</small></div>
      <button class="b2-knopf ${x.faellig ? 'k-or' : 'k-grau'}" title="${t('wartung.erledigt')}"
        aria-label="${esc(t('wartung.arbeit_erledigt', {was: x.name}))}">${x.faellig ? t('wartung.erledigt') : symbol('ok')}</button></li>`);
    z.querySelector('button').onclick = async () => { if (await befehl(() => erledigt(x.id)) !== null) liste(box, info); };
    return z;
  }));
}
