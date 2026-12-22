// Letzter Stand im Speicher des Handys (Tom 22.12., Startseite „sofort da“): Die App zeigt ihn beim Öffnen sofort,
// mit Hinweis „Stand von vor …“, bis die Verbindung steht. Er gilt nur für den Drucker, von dem er stammt.
const KEY = 'dtc_control_stand';

export function standLesen(base) {
  try { const s = JSON.parse(localStorage.getItem(KEY) || 'null'); return s && (!base || s.base === base) ? s : null; } catch (e) { return null; }
}
export function standSchreiben(base, teil) {
  const s = Object.assign(standLesen(base) || {base}, teil);
  try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) {          // Speicher voll: ohne Bilder
    try { localStorage.setItem(KEY, JSON.stringify(Object.assign(s, {bild: null, thumbs: {}}))); } catch (e2) { /* */ }
  }
}
// Vorschaubild als data:-URL merken (auch ohne Verbindung sichtbar), höchstens 6 Stück
export async function bildLaden(mr, rel) {
  const s = standLesen(mr.base), thumbs = (s && s.thumbs) || {};
  if (thumbs[rel]) return thumbs[rel];
  try {
    const r = await fetch(mr.fileUrl(rel), {headers: mr.headers(false)});
    if (!r.ok) return null;
    const b = await r.blob();
    const d = await new Promise(res => { const f = new FileReader(); f.onload = () => res(f.result); f.readAsDataURL(b); });
    const neu = Object.entries(Object.assign({}, (standLesen(mr.base) || {}).thumbs, {[rel]: d})).slice(-6);
    standSchreiben(mr.base, {thumbs: Object.fromEntries(neu)});
    return d;
  } catch (e) { return null; }
}
// Pfad des größten Vorschaubilds (bis 320 px) aus den Metadaten einer Datei
export function vorschauPfad(datei, meta) {
  const th = ((meta && meta.thumbnails) || []).slice().sort((a, b) => b.width - a.width).find(x => x.width <= 320) || ((meta && meta.thumbnails) || [])[0];
  return th ? (datei.includes('/') ? datei.replace(/[^/]+$/, '') : '') + th.relative_path : null;
}
