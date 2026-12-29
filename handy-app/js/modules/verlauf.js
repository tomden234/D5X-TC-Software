// Druckverlauf (Tom 21.12., Vorschlag 11 B): Kacheln mit dem letzten Kamerabild des Drucks (die App nimmt es beim Ende
// auf; fehlt es, das Vorschaubild aus dem Slicer), Ergebnis, Dauer und „Nochmal drucken“.
// Zeitraffer (Vorschlag 15 A): liegt zum Druck ein fertiger Zeitraffer (moonraker-timelapse, Ordner „timelapse“), steht
// in der Kachel „Zeitraffer“ zum Ansehen und Teilen.
import {app, h, esc, t, dauer, lage, zurueckFuer, uhr, symbol} from '../core.js';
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

async function flugListe(box) {
  const fluege = await flug.liste();
  if (!fluege.length || !box.isConnected) return;
  const neueste = fluege[0];
  const liste = h('<div class="fl-liste"></div>');
  const kopf = box.querySelector('summary');
  kopf.querySelector('small').textContent = [aufnahmeDatum(neueste), flug.titel(neueste)].filter(Boolean).join(' · ');
  for (const f of fluege) {
    const z = h(`<button><b>${esc(flug.titel(f))}</b><small>${esc([flug.unterzeile(f), aufnahmeDatum(f)].filter(Boolean).join(' · '))}</small></button>`);
    z.onclick = () => flug.film(f.id);
    liste.append(z);
  }
  box.append(liste);
  box.hidden = false;
}

function aufnahmeDatum(f) {
  const datum = new Date(f.zeit);
  return f.zeit && !Number.isNaN(datum.getTime()) ? `${datum.toLocaleDateString(lang)} ${uhr(datum)}` : '';
}

export default {
  id: 'verlauf', icon: ICON, nav: false,
  async zeigen(main) {
    el = h(`<div class="gestaltete-seite verlaufseite">${umschalter('verlauf')}<header class="seitenkopf"><h2>${t('verlauf.titel')}</h2></header>
      <div class="verlauf" id="li"></div>
      <details class="karte flug-karte" hidden><summary><span class="dateisymbol">${symbol('kamera')}</span>
        <span class="info"><b>${t('flug.titel')}</b><small></small></span>${symbol('weiter')}</summary></details>
      <details class="verlauf-weitere" hidden><summary class="listenwechsel">${t('verlauf.weitere')}</summary><div class="verlauf"></div></details></div>`);
    main.append(el);
    flugListe(el.querySelector('.flug-karte')); umschalterAn(el);
    const mein = el;
    const [r, tl] = await Promise.all([app.mr.history(50).catch(() => null), zeitraffer()]);
    if (el !== mein) return;                   // Seite schon gewechselt: sonst stünde alles doppelt da
    const li = el.querySelector('#li'), jobs = (r && r.jobs) || [];
    if (!r) { li.append(h(`<p>${t('dateien.offline')}</p>`)); return; }
    if (!jobs.length) { li.append(h(`<p>${t('verlauf.leer')}</p>`)); return; }
    const weitere = el.querySelector('.verlauf-weitere');
    weitere.hidden = jobs.length <= 2;
    for (const [i, j] of jobs.entries()) {
      const basis = j.filename.replace(/^.*\//, '').replace(/\.[^.]+$/, '');
      const film = tl.filter(f => f.path.includes(basis)).sort((a, b) => b.modified - a.modified)
        .find(f => !j.start_time || Math.abs(f.modified - (j.end_time || j.start_time)) < 3600 * 6);
      const ws = WORT[j.status] || 'unterbrochen';
      const zeit = [j.start_time ? new Date(j.start_time * 1000).toLocaleString(lang) : '', dauer(j.print_duration || j.total_duration)].filter(Boolean).join(' · ');
      const z = h(`<article class="karte vkachel ${ws}">
        <div class="verlauf-zeile"><div class="vbild"><img alt="" loading="${i === 0 ? 'eager' : 'lazy'}">${symbol('datei')}</div>
          <div class="info"><div class="b2-kartenkopf"><b>${esc(j.filename)}</b><span class="ergebnis">${t('verlauf.' + ws)}</span></div><small>${esc(zeit)}</small></div></div>
        <div class="zeile">${film ? `<button class="k-grau film">${t('verlauf.zeitraffer')}</button>` : ''}
          <button class="${i === 0 ? 'k-pe' : 'k-grau'} nochmal">${t('knopf.nochmal')}</button></div></article>`);
      const img = z.querySelector('img'), eb = endbild(j);
      img.onload = () => { img.classList.add('bild-bereit'); if (i === 0) z.classList.add('verlauf-gross'); };
      if (eb) img.src = eb;
      else if (j.metadata && j.metadata.thumbnails && j.metadata.thumbnails.length) {
        const th = j.metadata.thumbnails.slice().sort((a, b) => b.width - a.width)[0];
        img.src = app.mr.fileUrl((j.filename.includes('/') ? j.filename.replace(/[^/]+$/, '') : '') + th.relative_path); img.classList.add('vorschau');
      }
      z.querySelector('.nochmal').onclick = () => drucken(j.filename);
      if (j.exists === false) { z.querySelector('.nochmal').classList.add('aus'); z.querySelector('.nochmal').title = t('start.datei_weg', {datei: j.filename}); }
      if (film) z.querySelector('.film').onclick = () => filmZeigen(film.path);
      (i < 2 ? li : weitere.querySelector('.verlauf')).append(z);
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
