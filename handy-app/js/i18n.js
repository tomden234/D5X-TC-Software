// Texte aus lang/<sprache>.json. Deutsch ist Standard, Englisch ist vorbereitet (Einstellungen > Sprache).
let T = {};
export let lang = localStorage.getItem('dtc_control_sprache') || 'de';
export async function loadLang(l) {
  lang = l || lang;
  // B6: die Texte der gleichen App-Version liegen im Handy, so wartet der Start nicht auf den Drucker
  const merk = 'dtc_control_texte:1.4.0:' + lang;
  let t0 = null;
  try { t0 = JSON.parse(localStorage.getItem(merk) || 'null'); } catch (e) { /* */ }
  const laden = fetch(`lang/${lang}.json`).then(r => r.json()).then(j => { T = j; localStorage.setItem(merk, JSON.stringify(j)); });
  if (t0) { T = t0; laden.catch(() => null); } else await laden;
  document.documentElement.lang = lang;
}
export function setLang(l) { localStorage.setItem('dtc_control_sprache', l); }
// t('kurz.text', {n: 3}) -> Text mit {n} ersetzt; fehlt der Schlüssel, steht der Schlüssel da (fällt beim Test auf)
export function t(key, vars) {
  let s = key.split('.').reduce((o, k) => (o && o[k] !== undefined ? o[k] : undefined), T);
  if (s === undefined) return key;
  if (vars) for (const k in vars) s = s.split('{' + k + '}').join(vars[k]);
  return s;
}
