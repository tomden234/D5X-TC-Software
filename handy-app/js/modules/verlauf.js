// Druckverlauf (Tom 21.12., Vorschlag 11 B): Kacheln mit dem letzten Kamerabild des Drucks (die App nimmt es beim Ende
// auf; fehlt es, das Vorschaubild aus dem Slicer), Ergebnis, Dauer und „Nochmal drucken“.
// Zeitraffer (Vorschlag 15 A): liegt zum Druck ein fertiger Zeitraffer (moonraker-timelapse, Ordner „timelapse“), steht
// in der Kachel „Zeitraffer“ zum Ansehen und Teilen.
import {app, h, esc, t, dauer, befehl, lage, zurueckFuer, uhr} from '../core.js';
import * as flug from '../flug.js';
import {lang} from '../i18n.js';
import {drucken, umschalter, umschalterAn} from './dateien.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';
const WORT = {completed: 'ok', cancelled: 'abgebrochen', error: 'fehler', in_progress: 'laeuft', klippy_shutdown: 'unterbrochen', interrupted: 'unterbrochen', server_exit: 'unterbrochen'};
const BILDER = 'dtc_control_endbilder';
let el = null;

// Endbild eines Drucks merken (vom Kern beim Ende aufgerufen), höchstens 30 Stück
export function endbildMerken(datei, bild) {
  if (!bild) return;
  let l = [];
  try { l = JSON.parse(localStorage.getItem(BILDER) || '[]'); } catch (e) { /* */ }
  l.unshift({datei, zeit: Date.now() / 1000, bild}); l = l.slice(0, 30);
  for (;;) { try { localStorage.setItem(BILDER, JSON.stringify(l)); break; } catch (e) { if (!l.length) break; l.pop(); } }   // Speicher voll: älteste weg
}
function endbild(job) {
  let l = [];
  try { l = JSON.parse(localStorage.getItem(BILDER) || '[]'); } catch (e) { /* */ }
  const ende = job.end_time || (job.start_time + (job.total_duration || 0));
  const x = l.find(b => b.datei === job.filename && Math.abs(b.zeit - ende) < 300);
  return x ? x.bild : null;
}
async function zeitraffer() {
  try { return ((await app.mr.timelapses()) || []).filter(f => /\.(mp4|webm|mkv)$/i.test(f.path)); } catch (e) { return []; }
}

async function flugListe(karte) {
  const fluege = await flug.liste();
  if (!fluege.length || !karte.isConnected) return;
  const box = h(`<div class="fl-liste"><h2>${t('flug.titel')}</h2></div>`);
  for (const f of fluege) {
    const z = h(`<button><b>${esc(flug.titel(f))}</b><small>${esc(flug.unterzeile(f))} · ${esc(new Date(f.zeit).toLocaleDateString(lang))} ${uhr(new Date(f.zeit))}</small></button>`);
    z.onclick = () => flug.film(f.id);
    box.append(z);
  }
  karte.append(box);
}

export default {
  id: 'verlauf', icon: ICON, nav: false,
  async zeigen(main) {
    el = h(`<section class="karte">${umschalter('verlauf')}<h2>${t('verlauf.titel')}</h2><div class="verlauf" id="li"></div></section>`); main.append(el);
    flugListe(el); umschalterAn(el);
    const mein = el;
    const [r, tl] = await Promise.all([app.mr.history(50).catch(() => null), zeitraffer()]);
    if (el !== mein) return;                   // Seite schon gewechselt: sonst stünde alles doppelt da
    const li = el.querySelector('#li'), jobs = (r && r.jobs) || [];
    if (!r) { li.append(h(`<p>${t('dateien.offline')}</p>`)); return; }
    if (!jobs.length) { li.append(h(`<p>${t('verlauf.leer')}</p>`)); return; }
    for (const j of jobs) {
      const basis = j.filename.replace(/^.*\//, '').replace(/\.[^.]+$/, '');
      const film = tl.filter(f => f.path.includes(basis)).sort((a, b) => b.modified - a.modified)
        .find(f => !j.start_time || Math.abs(f.modified - (j.end_time || j.start_time)) < 3600 * 6);
      const ws = WORT[j.status] || 'unterbrochen';
      const z = h(`<div class="vkachel ${ws}"><div class="vbild"><img alt=""><span class="ergebnis">${t('verlauf.' + ws)}</span></div>
        <div class="info"><b>${esc(j.filename)}</b><small>${new Date(j.start_time * 1000).toLocaleString()} · ${dauer(j.print_duration || j.total_duration)}</small></div>
        <div class="zeile">${film ? `<button class="k-grau film">▶ ${t('verlauf.zeitraffer')}</button>` : ''}<button class="k-grau nochmal">${t('knopf.nochmal')}</button></div></div>`);
      const img = z.querySelector('img'), eb = endbild(j);
      if (eb) img.src = eb;
      else if (j.metadata && j.metadata.thumbnails && j.metadata.thumbnails.length) {
        const th = j.metadata.thumbnails.slice().sort((a, b) => b.width - a.width)[0];
        img.src = app.mr.fileUrl((j.filename.includes('/') ? j.filename.replace(/[^/]+$/, '') : '') + th.relative_path); img.classList.add('vorschau');
      } else img.hidden = true;
      z.querySelector('.nochmal').onclick = () => drucken(j.filename);
      if (j.exists === false) { z.querySelector('.nochmal').classList.add('aus'); z.querySelector('.nochmal').title = t('start.datei_weg', {datei: j.filename}); }
      if (film) z.querySelector('.film').onclick = () => filmZeigen(film.path);
      li.append(z);
    }
  },
  verlassen() { el = null; },
  // B2: die Knöpfe bleiben antippbar; geht der Start nicht, sagt drucken() warum
  status(st) { if (el) el.querySelectorAll('button.nochmal').forEach(b => b.classList.toggle('aus', b.classList.contains('aus') && !!b.title || lage(st).drucken || lage(st).pause)); },
};

function filmZeigen(pfad) {
  const url = app.mr.timelapseUrl(pfad);
  const v = h(`<div class="vollbild"><video controls autoplay playsinline></video><button class="zu">✕</button><button class="teilen">${t('verlauf.teilen')}</button></div>`);
  v.querySelector('video').src = url;
  const fertig = zurueckFuer(() => v.remove());
  v.querySelector('.zu').onclick = () => { v.remove(); fertig(); };
  v.querySelector('.teilen').onclick = async () => {
    try {                                     // Datei teilen (WhatsApp usw.), sonst den Link
      const b = await (await fetch(url, {headers: app.mr.headers(false)})).blob(), f = new File([b], pfad.replace(/^.*\//, ''), {type: b.type || 'video/mp4'});
      if (navigator.canShare && navigator.canShare({files: [f]})) return navigator.share({files: [f], title: f.name});
    } catch (e) { /* weiter mit Link */ }
    if (navigator.share) navigator.share({url, title: pfad}).catch(() => null); else window.open(url, '_blank');
  };
  document.body.append(v);
}
