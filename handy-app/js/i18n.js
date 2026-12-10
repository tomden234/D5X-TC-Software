// Texte aus lang/<sprache>.json. Deutsch ist Standard, Englisch ist vorbereitet (Einstellungen > Sprache).
let T = {};
export let lang = localStorage.getItem('dtc_control_sprache') || 'de';
export async function loadLang(l) {
  lang = l || lang;
  const r = await fetch(`lang/${lang}.json`);
  T = await r.json();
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
