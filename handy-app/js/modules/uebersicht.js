// Drucker (Startseite, Tom 22.12. Vorschlag E + h4 B „alles ohne Scrollen“): Modell, Kamera, Fortschritt, Temperaturen,
// Werkzeuge, Kameras mit einem Licht-Knopf, Pause/Stopp. Darunter (scrollen): Zeitleiste, Tempo, Kurve, Wartung.
// Ohne Druck (h2 A): Kamera, Warteschlange und letzte Dateien zum direkten Drucken, Temperaturen, Werkzeuge.
// Aus der Auswahl vom 21.12.: Fortschritt mit farbiger Zeitleiste (04 A+C),
// Pause und Stopp (Stopp nur durch 1 s Halten, 05 B), Tempo in vier Stufen (13 A), Temperaturen als Kacheln mit
// Kurve der letzten 10 Minuten (06 B+C), Werkzeug, Wartungshinweis (19 B), Fehler mit Kamerabild vom Moment (10 B).
import {app, h, esc, t, dauer, uhr, lage, heizer, befehl, setTemp, gehe, halten, dateiName, istZeichnung, zahl, lichtAn,
  nachfuehren, einmalTippen, pauseGesperrt} from '../core.js';
import {standLesen, standSchreiben, bildLaden, vorschauPfad} from '../stand.js';
import {drucken} from './dateien.js';
import {N_WERKZEUGE, STIFT, LEER, DUESEN_MM} from './werkzeuge.js';
import {kameraBild, vollbild} from './kamera.js';
import {erfassen, zeichnen} from './zeitleiste.js';
import {faellig} from './wartung.js';
import * as rettung from '../rettung.js';
import * as flug from '../flug.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>';
// Tempo-Stufen wie bei Bambu (Tom 21.12., Vorschlag 13 A)
export const TEMPO = [['leise', 50], ['standard', 100], ['sport', 124], ['turbo', 166]];
let el = null, bild = null, kurveT = null, dateien = null, dateienFuer = '';
// Fortschritt nach „Fortsetzen“ (Tom 21.12., Issue 43: ja): der Drucker heizt die Düse wieder auf (M109) und reinigt
// sie an der Station, das dauert in der Simulation rund 40 s. Bisher stand so lange nur „Pause“ da. Jetzt zeigt der
// Knopf selbst, was gerade läuft, mit Füllbalken (keine neue Zeile, die Übersicht bleibt ohne Scrollen).
let weiter = null;                                  // {t0, start, heiss} seit dem Druck auf „Fortsetzen“
export const WEITER_REINIGEN_S = 15;                // Station nach dem Aufheizen, gemessen 14 s (Sim 21.12.)
export function weiterFortschritt(w, ist, soll, jetzt = Date.now()) {
  const sek = (jetzt - w.t0) / 1000;
  const heizt = soll > 0 && ist < soll - 1.5;           // M109 wartet bis kurz vor Soll (Sim: 219,4 bei 220)
  if (!heizt && !w.heiss) w.heiss = jetzt;
  if (heizt) {
    const fh = soll > w.start ? Math.min(1, Math.max(0, (ist - w.start) / (soll - w.start))) : 0;
    return {phase: 'heizt', anteil: 0.65 * fh, sek};
  }
  const nach = (jetzt - (w.heiss || jetzt)) / 1000;
  return {phase: 'reinigt', anteil: 0.65 + 0.30 * Math.min(1, nach / WEITER_REINIGEN_S), sek};
}

// Kurve der letzten 10 Minuten für Düse (Werkzeug am Kopf) und Bett aus Moonrakers Temperaturspeicher (1 Wert je Sekunde)
async function kurve() {
  if (!el) return;
  const box = el.querySelector('#kurve');
  try {
    const r = await app.mr.tempStore(), l = lage(), kopf = l.kopf || 'extruder';
    const reihen = [[kopf, 'var(--orange-2)', t('status.duese')], ['heater_bed', 'var(--petrol)', t('status.bett')]]
      .map(([n, farbe, name]) => ({farbe, name, w: ((r[n] || {}).temperatures || []).slice(-600), s: ((r[n] || {}).targets || []).slice(-600)}))
      .filter(x => x.w.length > 1);
    if (!el) return;
    if (!reihen.length) { box.hidden = true; return; }
    const alle = reihen.flatMap(x => x.w.concat(x.s)), max = Math.max(60, Math.ceil(Math.max(...alle) / 20) * 20), B = 300, H = 90;
    const pfad = a => a.map((v, i) => `${(i / (a.length - 1) * B).toFixed(1)},${(H - v / max * H).toFixed(1)}`).join(' ');
    box.hidden = false; el.querySelector('#mehrk').hidden = false;
    box.innerHTML = `<svg viewBox="0 0 ${B} ${H}" preserveAspectRatio="none" class="kurve">
      ${[0.25, 0.5, 0.75].map(f => `<line x1="0" x2="${B}" y1="${H * f}" y2="${H * f}" />`).join('')}
      ${reihen.map(x => `<polyline points="${pfad(x.s)}" stroke="${x.farbe}" class="soll"/><polyline points="${pfad(x.w)}" stroke="${x.farbe}"/>`).join('')}</svg>
      <div class="legende">${reihen.map(x => `<span><i style="background:${x.farbe}"></i>${esc(x.name)}</span>`).join('')}<span>${t('status.kurve', {max})}</span></div>`;
  } catch (e) { box.hidden = true; }
}

// Modellkarte: Vorschaubild und Name der laufenden Datei
function modellZeigen(l, q) {
  q('#mname').textContent = dateiName(l.datei);
  q('#mschicht').textContent = l.schicht ? t('status.schicht_von', {a: l.schicht, b: l.schichten || '?'}) : t('zustand.' + l.zustand);
  const naechster = app.queue.jobs[0];
  if (naechster) q('#mschicht').textContent += ' · ' + t('queue.danach_kurz', {name: dateiName(naechster.filename)});
  const rel = app.meta && app.meta.datei === l.datei ? vorschauPfad(l.datei, app.meta) : null, im = q('#mbild');
  if (!rel) { if (im.dataset.rel) { im.removeAttribute('src'); im.dataset.rel = ''; } return; }
  if (im.dataset.rel === rel) return;
  im.dataset.rel = rel;
  bildLaden(app.mr, rel).then(d => { if (d && el && im.dataset.rel === rel) im.src = d; });
}

// Ohne Druck: Warteschlange zuerst, dann der zuletzt gedruckte Auftrag und neue Dateien (h2 A)
async function ladeDateien() {
  const [hist, fs] = await Promise.all([app.mr.history(5).catch(() => null), app.mr.files().catch(() => null)]);
  if (!fs) return;
  const da = new Map(fs.filter(f => /\.(gcode|g|gco|3mf)$/i.test(f.path)).map(f => [f.path, f]));
  const letzt = ((hist && hist.jobs) || []).find(j => da.has(j.filename));
  const liste = letzt ? [{datei: letzt.filename, info: t('ueb.zuletzt')}] : [];
  for (const f of [...da.values()].sort((a, b) => b.modified - a.modified)) {
    if (liste.length >= 2) break;
    if (!liste.some(x => x.datei === f.path)) liste.push({datei: f.path, info: istZeichnung(f.path) ? t('ueb.zeichnung') : new Date(f.modified * 1000).toLocaleDateString()});
  }
  for (const x of liste) { try { x.rel = vorschauPfad(x.datei, await app.mr.metadata(x.datei)); } catch (e) { /* ohne Bild */ } }
  dateien = liste;
  standSchreiben(app.mr.base, {dateien: liste});
  if (el) naechsteZeigen();
}

function dateiZeile(x, {queue = null} = {}) {
  const z = h(`<div class="karte dzeile"><img alt=""><div class="info"><b>${esc(dateiName(x.datei))}</b><small>${esc(x.info || '')}</small></div>
    <button class="k-pe druck">${t('knopf.drucken')}</button>${queue ? `<button class="k-grau raus" aria-label="${t('queue.weg')}">✕</button>` : ''}</div>`);
  if (x.rel) bildLaden(app.mr, x.rel).then(d => { if (d) z.querySelector('img').src = d; });
  z.querySelector('.druck').onclick = () => drucken(x.datei, {jobId: queue});
  if (queue) z.querySelector('.raus').onclick = () => befehl(() => app.mr.queueDelete(queue));
  z.querySelectorAll('button').forEach(b => { b.disabled = !!app.alt; });
  return z;
}
function naechsteZeigen() {
  const box = el.querySelector('#naechste'), jobs = app.queue.jobs;
  const teile = jobs.slice(0, 2).map((j, i) => {
    const bekannt = (dateien || []).find(x => x.datei === j.filename) || {};
    const z = dateiZeile({datei: j.filename, info: t(i ? 'queue.danach' : 'queue.naechste'), rel: bekannt.rel}, {queue: j.job_id});
    if (!bekannt.rel) app.mr.metadata(j.filename).then(m => { const rel = vorschauPfad(j.filename, m); if (rel) return bildLaden(app.mr, rel).then(d => { if (d) z.querySelector('img').src = d; }); }).catch(() => null);
    return z;
  });
  if (jobs.length > 2) teile.push(h(`<p class="anzahl">${t('queue.weitere', {n: jobs.length - 2})}</p>`));
  const letzte = (dateien || []).filter(x => !jobs.some(j => j.filename === x.datei)).slice(0, Math.max(0, 2 - jobs.length));
  box.replaceChildren(...teile, ...letzte.map(x => dateiZeile(x)));
}

// Zehn Werkzeuge: Farbe, Nummer, Düse (Belegung aus d5x_ace, sonst die feste)
function werkzeugeZeigen(box, st, l) {
  const ace = st.d5x_ace || {}, heads = ace.heads || [], stift = ace.pen_tool ?? STIFT, leer = ace.empty_tools || [LEER];
  nachfuehren(box, Array.from({length: N_WERKZEUGE}, (_, i) => {
    const k = heads[i] || {}, kein = leer.includes(i), mm = k.nozzle || DUESEN_MM[i];
    const b = h(`<button class="wzk ${l.werkzeug === i ? 'an' : ''} ${(ace.empty || [])[i] ? 'spuleleer' : ''}"><i class="farbe" style="${kein ? '' : 'background:#' + esc(k.color || '9DA8A6')}"></i><b>T${i}</b><small>${kein ? t('kurz.leer') : i === stift ? t('kurz.stift') : mm ? zahl(mm) : '–'}</small></button>`);
    b.onclick = () => gehe('werkzeuge');
    return b;
  }));
}

// Fortsetzen mit Fortschritt im Knopf; auch vom Fehlerfenster aus
export function fortsetzen() {
  const l = lage(), e = app.status[l.kopf] || app.status.extruder || {};
  weiter = {t0: Date.now(), start: e.temperature || 0, heiss: 0};
  return befehl(() => app.mr.resume());
}

export default {
  id: 'uebersicht', icon: ICON,
  zeigen(main) {
    el = h(`<div class="ueb">
      <section class="karte modell" id="modell" hidden><img id="mbild" alt=""><div><b id="mname"></b><small id="mschicht"></small></div></section>
      <section class="kamk"><div id="kambox"></div></section>
      <button class="knopf k-or rt-karte" id="rettung" hidden>${t('rettung.karte')}</button>
      <section class="karte fl-karte" id="flug" hidden></section>
      <h2 class="kopfz" id="kopfz" hidden></h2>
      <div id="naechste" hidden></div>
      <section class="karte fortk" id="fortk">
        <div class="fort" id="fort"><span class="pz" id="pz">0 %</span><span class="rest"><span class="zustand" id="zst"></span> <b id="rest"></b><br><span id="um"></span></span></div>
        <div class="balken" id="balb"><i id="bal"></i></div>
        <div class="meldung" id="msg" hidden></div>
        <div class="fehlerbild" id="fbild" hidden><img alt=""><small></small></div>
      </section>
      <div class="kacheln" id="temps"></div>
      <div class="wzr" id="wzr"></div>
      <div id="kamreihe"></div>
      <div class="daumen" id="knoepfe"><button class="k-or" id="pause"></button><button class="k-rot" id="stopp">${t('knopf.stopp_halten')}</button></div>
      <section class="karte" id="mehrk">
        <div id="zl" hidden></div>
        <div class="tempo" id="tempo" hidden><small>${t('tempo.titel')}</small><div class="wahl">${TEMPO.map(([k, v]) =>
          `<button data-v="${v}"><b>${t('tempo.' + k)}</b><small>${v} %</small></button>`).join('')}</div></div>
        <div id="kurve" hidden></div>
      </section>
      <button class="karte hinweis" id="wartung" hidden></button>
    </div>`);
    main.append(el);
    einmalTippen(el.querySelector('#pause'), () => el && this.status(app.status));      // Seite verlassen: nichts zu tun
    const s = standLesen(app.mr.base) || {};
    bild = kameraBild(el.querySelector('#kambox'), el.querySelector('#kamreihe'), s.bild || null);
    dateien = dateien || s.dateien || null; dateienFuer = '';
    el.querySelector('#fbild img').onclick = e => { if (e.target.src) vollbild(e.target.src); };   // B4: auch das Fehlerbild
    el.querySelector('#pause').onclick = () => (lage().pause ? fortsetzen() : befehl(() => app.mr.pause()));
    halten(el.querySelector('#stopp'), () => befehl(() => app.mr.cancel()));
    el.querySelector('#wartung').onclick = () => gehe('mehr');
    el.querySelector('#rettung').onclick = rettung.zeigen;
    el.querySelectorAll('#tempo button').forEach(b => b.onclick = () => befehl(() => app.mr.speed(Number(b.dataset.v))));
    this.queueNeu = () => { if (el) { dateienFuer = ''; this.status(app.status); } };
    window.addEventListener('dtc-queue', this.queueNeu);
    this.flugNeu = () => { if (el) flug.karte(el.querySelector('#flug')); };
    app.mr.addEventListener('flug', this.flugNeu);
    this.flugNeu();
    window.addEventListener('dtc-files', this.queueNeu);
    kurve(); kurveT = setInterval(kurve, 30000);
    if (!app.alt) this.wartung();
  },
  wartung() {
    faellig().then(f => { if (!el) return; const w = el.querySelector('#wartung'); w.hidden = !f.length; w.textContent = '🔧 ' + t('wartung.faellig', {was: f.map(x => x.name).join(', ')}); });
  },
  verlassen() { bild && bild.ende(); bild = null; el = null; clearInterval(kurveT); window.removeEventListener('dtc-queue', this.queueNeu); window.removeEventListener('dtc-files', this.queueNeu); },
  sichtbar(v) { bild && (v ? bild.weiter() : bild.stopp()); },
  status(st, warAlt) {
    if (!el) return;
    if (warAlt) { this.wartung(); kurve(); }
    const l = lage(st), q = s => el.querySelector(s), alt = !!app.alt;
    const laeuft = l.drucken || l.pause;
    el.classList.toggle('alt', alt);
    q('#modell').hidden = !laeuft;
    q('#kopfz').hidden = q('#naechste').hidden = laeuft || !st.print_stats;
    q('#wzr').hidden = !st.print_stats;
    q('#knoepfe').hidden = !laeuft;
    q('#rettung').hidden = laeuft || alt || !rettung.angebot();
    if (laeuft) { modellZeigen(l, q); dateienFuer = ''; }
    else if (st.print_stats) {
      q('#kopfz').textContent = l.zustand === 'complete' ? t('ueb.fertig', {datei: dateiName(l.datei)}) : l.zustand === 'standby' ? t('ueb.bereit') : t('zustand.' + l.zustand);
      const fuer = l.zustand + '|' + app.queue.jobs.map(j => j.job_id).join() + '|' + alt;
      if (fuer !== dateienFuer) { dateienFuer = fuer; naechsteZeigen(); if (!alt) ladeDateien(); }
    }
    q('#pz').textContent = Math.floor(l.p * 100) + ' %';
    q('#zst').textContent = l.zustand === 'printing' ? '' : t('zustand.' + l.zustand) || l.zustand;
    q('#zst').className = 'zustand ' + l.zustand;
    q('#rest').textContent = laeuft ? (isFinite(l.rest) ? t('status.noch', {zeit: dauer(l.rest)}) : t('status.rest_offen')) : '';
    const bezug = alt ? app.alt.t : Date.now();
    q('#um').textContent = [laeuft && isFinite(l.rest) ? t('status.fertig_um', {uhr: uhr(new Date(bezug + l.rest * 1000))}) : '',
      l.schicht ? t('status.schicht_kurz', {a: l.schicht, b: l.schichten || '?'}) : ''].filter(Boolean).join(', ');
    q('#bal').style.width = (l.p * 100).toFixed(1) + '%';
    q('#msg').hidden = !l.meldung; q('#msg').textContent = l.meldung;
    const fb = app.fehlerbild, zeigFb = !!fb && ['error', 'shutdown', 'cancelled'].includes(l.zustand);
    q('#fbild').hidden = !zeigFb;
    if (zeigFb && q('#fbild img').src !== fb.bild) { q('#fbild img').src = fb.bild; q('#fbild small').textContent = t('fehler.bild_vom', {uhr: uhr(new Date(fb.zeit))}); }
    q('#fort').hidden = q('#balb').hidden = !laeuft && !!st.print_stats;
    q('#fortk').hidden = !laeuft && !!st.print_stats && !l.meldung && !zeigFb;
    if (alt) q('#zl').hidden = true; else zeichnen(q('#zl'), erfassen(st), st);
    const sf = Math.round(((st.gcode_move || {}).speed_factor ?? 1) * 100);
    q('#tempo').hidden = !laeuft;
    q('#tempo').querySelectorAll('button').forEach(b => { b.classList.toggle('an', Math.abs(Number(b.dataset.v) - sf) <= 2); b.disabled = alt; });
    q('#mehrk').hidden = q('#zl').hidden && q('#tempo').hidden && q('#kurve').hidden;
    nachfuehren(q('#temps'), (st.print_stats ? heizer(st) : []).map(hz => {
      const b = h(`<button class="kachel"><small>${esc(hz.name)}</small><b>${hz.ist !== undefined ? Math.round(hz.ist) + '°' : '–'}</b> <em>→ ${hz.soll ? Math.round(hz.soll) + '°' : t('werkzeuge.aus')}</em></button>`);
      if (hz.id && !alt) b.onclick = () => setTemp(hz); else b.disabled = true;
      return b;
    }));
    if (st.print_stats) werkzeugeZeigen(q('#wzr'), st, l);
    el.querySelectorAll('#kamreihe .licht').forEach(b => { b.classList.toggle('an', lichtAn(st)); b.disabled = alt; });
    const p = q('#pause');
    if (!l.pause) weiter = null;
    if (weiter) {
      const e = st[l.kopf] || st.extruder || {}, f = weiterFortschritt(weiter, e.temperature || 0, e.target || 0);
      const pz = Math.round(f.anteil * 100);
      p.textContent = f.sek > 180 ? t('weiter.lange', {s: Math.round(f.sek)})
        : f.phase === 'heizt' ? t('weiter.heizt', {ist: Math.round(e.temperature || 0), soll: Math.round(e.target || 0), p: pz})
        : t('weiter.reinigt', {p: pz});
      p.className = 'k-pe weiter-laeuft';
      p.style.setProperty('--anteil', pz + '%');
    } else {
      p.textContent = l.pause ? t('knopf.weiter') : t('knopf.pause');
      p.className = l.pause ? 'k-pe' : 'k-or';
      p.style.removeProperty('--anteil');
    }
    p.disabled = !laeuft || alt || pauseGesperrt(); q('#stopp').disabled = !laeuft || (alt && !app.alt.live);   // nach Abbruch: Stopp bleibt
  },
};
