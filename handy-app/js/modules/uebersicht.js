// Druckerseite B2 mit Livebild, Auftragswahl und Fehleransicht.
import {app, h, esc, t, dauer, uhr, lage, heizer, befehl, setTemp, gehe, halten, dateiName, istZeichnung, ladeQueue,
  nachfuehren, einmalTippen, pauseGesperrt, notaus, symbol, zurueckFuer} from '../core.js';
import {standLesen, standSchreiben, bildLaden, vorschauPfad} from '../stand.js';
import {drucken} from './dateien.js';
import {werkzeugInfo} from './werkzeuge.js';
import {kameraBild, kamName, vollbild} from './kamera.js';
import {erfassen, zeichnen} from './zeitleiste.js';
import {faellig} from './wartung.js';
import * as rettung from '../rettung.js';
import * as flug from '../flug.js';
import * as fehler from '../fehlerfenster.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>';
// Tempo-Stufen wie bei Bambu (Tom 21.12., Vorschlag 13 A)
export const TEMPO = [['leise', 50], ['standard', 100], ['sport', 124], ['turbo', 166]];
let el = null, bild = null, live = null, ruecklauf = null, kurveT = null;
let dateien = null, dateienFuer = '', naechsteFuer = '', dateienAbruf = 0;
let vorfall = null, fehlerZurueck = null;
const q = s => el.querySelector(s);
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
    if (!box.isConnected) return;
    if (!reihen.length) { box.hidden = true; return; }
    const alle = reihen.flatMap(x => x.w.concat(x.s)), max = Math.max(60, Math.ceil(Math.max(...alle) / 20) * 20), B = 300, H = 90;
    const pfad = a => a.length < 2 ? '' : a.map((v, i) => `${(i / (a.length - 1) * B).toFixed(1)},${(H - v / max * H).toFixed(1)}`).join(' ');
    box.hidden = false; el.querySelector('#mehrk').hidden = false;
    box.innerHTML = `<svg viewBox="0 0 ${B} ${H}" preserveAspectRatio="none" class="kurve">
      ${[0.25, 0.5, 0.75].map(f => `<line x1="0" x2="${B}" y1="${H * f}" y2="${H * f}" />`).join('')}
      ${reihen.map(x => `<polyline points="${pfad(x.s)}" stroke="${x.farbe}" class="soll"/><polyline points="${pfad(x.w)}" stroke="${x.farbe}"/>`).join('')}</svg>
      <div class="legende">${reihen.map(x => `<span><i style="background:${x.farbe}"></i>${esc(x.name)}</span>`).join('')}<span>${t('status.kurve', {max})}</span></div>`;
  } catch (e) { box.hidden = true; }
}

const dateiBasename = p => String(p || '').split('/').pop();
const fortschrittBekannt = st => Number.isFinite(st.display_status?.progress ?? st.virtual_sdcard?.progress);

function dateiKopf(l) {
  q('#mname').textContent = dateiBasename(l.datei);
  q('#mname').title = l.datei;
  q('#mschicht').textContent = l.schicht ? t('status.schicht_von', {a: l.schicht, b: l.schichten || '?'}) : '';
  const n = app.queue.jobs[0];
  q('#danach').textContent = n ? t('queue.danach_kurz', {name: dateiName(n.filename)}) : '';
  q('#danach').hidden = !n;
  const im = q('#mbild');
  const rel = app.meta?.datei === l.datei ? vorschauPfad(l.datei, app.meta) : null;
  if ((im.dataset.rel || null) === rel) return;
  im.dataset.rel = rel || '';
  im.hidden = true;
  if (rel) bildLaden(app.mr, rel).then(src => {
    if (src && im.isConnected && im.dataset.rel === rel) { im.src = src; im.hidden = false; q('#mehrk').hidden = false; }
  });
}

async function ladeDateien() {
  const nr = ++dateienAbruf, mr = app.mr;
  const [hist, fs] = await Promise.all([mr.history(5).catch(() => null), mr.files().catch(() => null)]);
  if (!fs || !el || nr !== dateienAbruf || mr !== app.mr) return;
  const da = new Map(fs.filter(f => /\.(gcode|g|gco|3mf)$/i.test(f.path)).map(f => [f.path, f]));
  const letzt = ((hist && hist.jobs) || []).find(j => da.has(j.filename));
  dateien = letzt ? [{datei: letzt.filename, info: t('ueb.zuletzt')}] : [];
  for (const f of [...da.values()].sort((a, b) => b.modified - a.modified)) {
    if (dateien.length >= 2) break;
    if (!dateien.some(x => x.datei === f.path)) dateien.push({datei: f.path,
      info: istZeichnung(f.path) ? t('ueb.zeichnung') : new Date(f.modified * 1000).toLocaleDateString()});
  }
  standSchreiben(mr.base, {dateien});
  naechsteZeigen();
}

function dateiInfo(z, x) {
  const mr = app.mr, im = z.querySelector('img'), info = z.querySelector('small');
  const metadaten = app.alt ? Promise.resolve(null) : mr.metadata(x.datei).catch(() => null);
  metadaten.then(async m => {
    if (!z.isConnected || mr !== app.mr) return;
    if (m?.estimated_time > 0) info.textContent = [x.info, t('dateien.dauer', {zeit: dauer(m.estimated_time)})].filter(Boolean).join(' · ');
    const rel = im && (m ? vorschauPfad(x.datei, m) : x.rel);
    if (!rel) return;
    if (dateien?.includes(x)) { x.rel = rel; standSchreiben(mr.base, {dateien}); }
    const src = await bildLaden(mr, rel);
    if (src && z.isConnected) { im.src = src; im.hidden = false; z.querySelector('.dateisymbol svg').hidden = true; }
  });
}

function dateiZeile(x, {naechste = false, nummer = 0} = {}) {
  const z = h(`<div class="dzeile">${nummer ? `<span class="reihennummer">${nummer}</span>` : `<span class="dateisymbol">${symbol('datei')}<img alt="" hidden></span>`}
    <div class="info"><b>${esc(dateiBasename(x.datei))}</b><small>${esc(x.info || '')}</small></div>
    ${naechste ? '' : `<button class="k-${nummer ? 'grau raus' : 'pe druck'}"${nummer ? ` aria-label="${t('queue.weg')}"` : ''}>${nummer ? '✕' : t('knopf.drucken')}</button>`}</div>`);
  const b = z.querySelector('button');
  if (b) {
    b.disabled = !!app.alt;
    b.onclick = nummer ? () => entfernen(x.jobId) : () => drucken(x.datei);
  }
  return z;
}
function entfernen(id) {
  return befehl(async () => { await app.mr.queueDelete(id); await ladeQueue(); });
}

function naechsteZeigen() {
  const jobs = app.queue.jobs;
  const reihe = jobs.map(j => ({datei: j.filename, jobId: j.job_id, info: t('b2.aus_queue')}));
  const letzte = (dateien || []).filter(x => !jobs.some(j => j.filename === x.datei));
  const x = reihe[0] || letzte[0];
  const fuer = JSON.stringify([x?.datei, x?.jobId, jobs.map(j => [j.job_id, j.filename]), letzte.map(x => x.datei), !!app.alt]);
  if (fuer === naechsteFuer) return;
  const box = q('#naechste'), bestaetigt = naechsteFuer && box.dataset.datei === x?.datei && box.dataset.job === (x?.jobId || '') &&
    q('#bettleer').checked && !app.alt;
  naechsteFuer = fuer;
  box.dataset.datei = x?.datei || '';
  box.dataset.job = x?.jobId || '';
  const stelle = q('#startdatei'), check = q('#bettleer'), b = q('#direktstart'), raus = q('#direktweg');
  q('#keine-datei').hidden = !!x;
  q('.startzeile').hidden = !x;
  raus.hidden = !x?.jobId;
  raus.disabled = check.disabled = !!app.alt;
  check.checked = !!bestaetigt;
  b.disabled = !check.checked || !!app.alt;
  check.onchange = () => { b.disabled = !check.checked || !!app.alt; };
  b.onclick = () => { if (x && check.checked) drucken(x.datei, {jobId: x.jobId, bettGeprueft: true}); };
  raus.onclick = () => entfernen(x.jobId);
  stelle.replaceChildren();
  if (x) { const z = dateiZeile(x, {naechste: true}); stelle.append(z); dateiInfo(z, x); }

  const queue = q('#queue-rest');
  queue.hidden = reihe.length < 2;
  q('#queue-anzahl').textContent = t(reihe.length === 2 ? 'b2.auftrag' : 'b2.auftraege', {n: reihe.length - 1});
  const ul = q('#queue-liste'); ul.replaceChildren();
  reihe.slice(1).forEach((j, i) => {
    const li = h('<li></li>'), z = dateiZeile({...j, info: ''}, {nummer: i + 2});
    li.append(z); ul.append(li); dateiInfo(z, {...j, info: ''});
  });
  const weitere = reihe.length ? letzte : letzte.slice(1);
  q('#letzte').hidden = !weitere.length;
  q('#letzte-liste').replaceChildren(...weitere.map(x => {
    const z = dateiZeile(x); dateiInfo(z, x); return z;
  }));
}

// Fortsetzen verwendet denselben Knopf und Fortschritt in beiden Ansichten.
export function fortsetzen() {
  const l = lage(), e = app.status[l.kopf] || {};
  weiter = {t0: Date.now(), start: e.temperature ?? 0, heiss: 0};
  return befehl(() => app.mr.resume()).then(r => { if (r === null) weiter = null; return r; });
}

function temperaturKarten(st) {
  nachfuehren(q('#temps'), heizer(st).filter(hz => hz.ist != null || hz.soll != null).map(hz => {
    const kann = hz.id && !app.alt;
    const tag = hz.id ? 'button' : 'div';
    const soll = hz.id ? (hz.soll > 0 ? t('status.soll', {n: Math.round(hz.soll)}) : hz.soll === 0 ? t('b2.heizung_aus') : '') : t('b2.sensor');
    const k = h(`<${tag} class="kachel"><small>${esc(hz.name)}</small><b>${hz.ist == null ? '–' : Math.round(hz.ist) + ' °C'}</b><small>${esc(soll)}</small></${tag}>`);
    if (kann) k.onclick = () => setTemp(hz);
    else if (hz.id) k.disabled = true;
    return k;
  }));
}

function werkzeugZeile(st, l) {
  const k = werkzeugInfo(st, l.werkzeug);
  q('#werkzeug-kopf').textContent = l.werkzeug >= 0 ? t('werkzeuge.kopf', {n: l.werkzeug}) : t('status.kein_werkzeug');
  q('#werkzeugfarbe').style.background = k.farbe || 'var(--balken)';
  q('#werkzeugfarbe').hidden = l.werkzeug < 0;
}

function alarmZeigen(v, l, st) {
  const m = v.meldung, f = v.flug, ret = rettung.angebot();
  const grund = m?.text || v.text || (v.art === 'shutdown' ? st.webhooks?.state_message : l.meldung) || f?.grund || '';
  const zeit = (typeof m?.zeit === 'number' ? m.zeit * 1000 : Date.parse(m?.zeit)) || Date.parse(f?.zeit) || v.gesehen;
  q('#alarm-titel').textContent = t(v.art === 'fehlererkennung' ? 'melde.fund' : 'melde.' + (v.art === 'shutdown' ? 'notaus' : v.art));
  q('#alarm-zeit').textContent = zeit ? uhr(new Date(zeit)) : '';
  q('#alarm-grund').textContent = grund || m?.titel || '';
  q('#alarm-grund').hidden = !q('#alarm-grund').textContent;
  q('#alarm-datei').textContent = dateiBasename(l.datei);
  q('#alarm-pz').textContent = l.datei && fortschrittBekannt(st) ? Math.floor(l.p * 100) + ' %' : '';
  q('#alarm-rat').textContent = v.art === 'error' && ret ? t('rettung.tun_fehler') : m?.tun || t('b2.live_pruefen');
  q('#alarm-retten').hidden = !!app.alt || !(ret || (l.pause && st.d5x_resume));
  q('#alarm-retten').onclick = () => { if (rettung.angebot()) rettung.zeigen(); else rettung.ausPause(); };
  ruecklauf.setze(f, {warten: v.wartet, neu: v !== vorfall});
  if (v !== vorfall) {
    fehlerZurueck ||= zurueckFuer(() => { fehlerZurueck = null; fehler.schliessen(); });
    scrollTo(0, 0);
  }
}

function bedienung(l, st) {
  const p = q('#pause'), aktiv = l.drucken || l.pause;
  if (!l.pause) weiter = null;
  let text = t(l.pause ? 'knopf.weiter' : 'knopf.pause');
  p.className = l.pause ? 'k-pe' : 'k-or';
  if (weiter) {
    const e = st[l.kopf] || {}, f = weiterFortschritt(weiter, e.temperature || 0, e.target || 0);
    const pz = Math.round(f.anteil * 100);
    text = f.sek > 180 ? t('weiter.lange', {s: Math.round(f.sek)})
      : f.phase === 'heizt' ? t('weiter.heizt', {ist: Math.round(e.temperature || 0), soll: Math.round(e.target || 0), p: pz})
      : t('weiter.reinigt', {p: pz});
    p.classList.add('weiter-laeuft'); p.style.setProperty('--anteil', pz + '%');
  } else p.style.removeProperty('--anteil');
  const icon = l.pause ? 'spielen' : 'pause';
  if (p.textContent !== text || p.dataset.icon !== icon) { p.innerHTML = symbol(icon) + `<span>${esc(text)}</span>`; p.dataset.icon = icon; }
  p.disabled = !aktiv || !!app.alt || pauseGesperrt();
  q('#stopp').disabled = !aktiv || !!(app.alt && !app.alt.live);
}

export default {
  id: 'uebersicht', icon: ICON,
  zeigen(main) {
    el = h(`<div class="ueb b2">
      <section class="karte b2-camkarte" id="livekarte">
        <div id="kambox"></div>
        <div class="telemetrie">
          <div class="fort" id="fort" hidden><strong class="pz" id="pz"></strong>
            <div class="rest"><b id="rest"></b><small id="um"></small></div></div>
          <div class="bettblick" id="bettblick">${symbol('kamera')}<div><b id="kameraname"></b><small>${t('b2.vor_start')}</small></div></div>
          <div class="b2-werkzeugknopfe" id="vollplatz"></div>
        </div>
        <div id="kamera-obere-wahl"><div id="kamreihe"></div></div>
        <div class="live-auftrag" id="modell" hidden>
          <div class="auftragzeile"><b id="mname"></b><small id="mschicht"></small></div>
          <div class="balken" id="balb" role="progressbar" aria-label="${t('b2.fortschritt')}" aria-valuemin="0" aria-valuemax="100"><i id="bal"></i></div>
        </div>
      </section>
      <section class="karte warnkarte" id="alarm" hidden>
        <div class="alarmkopf"><span id="alarm-titel" role="status"></span><time id="alarm-zeit"></time>
          <button class="b2-knopf" id="alarm-zu" aria-label="${t('fenster.zu')}">✕</button></div><h2 id="alarm-grund"></h2>
      </section>
      <section class="karte ruecklauf" id="ruecklauf" hidden>
        <h2>${t('b2.ruecklauf')}</h2><p class="hilfe rueck-status" aria-live="polite"></p>
        <div class="wahl rueck-modus"><button data-modus="rueck">${t('b2.rueck')}</button><button data-modus="live">${t('b2.live')}</button></div>
        <div class="kam rueckbild"><img alt=""><button class="voll b2-knopf" aria-label="${t('knopf.vollbild')}">${symbol('voll')}</button></div>
        <div class="rueck-live" hidden></div>
        <div class="rueck-regler" hidden>
          <button class="b2-knopf rueck-spiel"></button>
          <div class="rueck-zeit"><input type="range" min="-15" max="0" step="0.05" aria-label="${t('flug.zeit')}">
            <div class="rueck-marken"><span class="rueck-von"></span><output></output><span>${t('b2.fehler_null')}</span></div></div>
          <button class="b2-knopf rueck-loop" aria-label="${t('b2.schleife')}" aria-pressed="true">${symbol('schleife')}</button>
        </div>
      </section>
      <section class="karte" id="alarm-auftrag" hidden>
        <div class="auftragzeile"><h2 id="alarm-datei"></h2><b id="alarm-pz"></b></div><p class="hilfe" id="alarm-rat"></p>
      </section>
      <section class="karte" id="naechste" hidden>
        <div class="b2-kartenkopf"><h2>${t('b2.naechster_druck')}</h2><button class="b2-link" id="zu-dateien">${symbol('datei')}${t('nav.dateien')}</button></div>
        <div id="startdatei"></div><p class="hilfe" id="keine-datei">${t('b2.kein_auftrag')}</p>
        <div class="startzeile"><label><input id="bettleer" type="checkbox">${t('b2.bett_leer')}</label>
          <button class="b2-knopf raus" id="direktweg" aria-label="${t('queue.weg')}">✕</button>
          <button class="k-pe b2-knopf druck" id="direktstart" disabled>${symbol('spielen')}${t('knopf.drucken')}</button></div>
      </section>
      <section class="karte" id="queue-rest" hidden>
        <div class="b2-kartenkopf"><h2>${t('queue.titel')}</h2><small id="queue-anzahl"></small></div>
        <ol id="queue-liste"></ol>
      </section>
      <section class="karte" id="regelung" hidden>
        <div id="temperaturen"><h2>${t('b2.temperaturen')}</h2><div class="kacheln" id="temps"></div></div>
        <div class="tempo" id="tempo" hidden><h3>${t('tempo.titel')}</h3><div class="wahl">${TEMPO.map(([k, v]) =>
          `<button data-v="${v}"><b>${t('tempo.' + k)}</b><small>${v} %</small></button>`).join('')}</div></div>
        <div class="werkzeugzeile" id="wzr"><i class="farbe" id="werkzeugfarbe"></i><b id="werkzeug-kopf"></b>
          <button class="b2-link weiter" id="zu-werkzeugen">${symbol('weiter')}${t('nav.werkzeuge')}</button></div>
      </section>
      <div id="kamera-untere-wahl"></div>
      <section class="b2-aktionen" id="aktionen" hidden>
        <div class="daumen" id="knoepfe"><button class="k-or" id="pause"></button>
          <button class="k-rot" id="stopp">${symbol('stopp')}<span>${t('knopf.stopp_halten')}</span></button></div>
        <button class="b2-knopf b2-notaus" id="notaus">${symbol('warnung')}${t('b2.notaus')}</button>
      </section>
      <button class="knopf k-or rt-karte" id="alarm-retten" hidden>${t('rettung.knopf')}</button>
      <button class="knopf k-or rt-karte" id="rettung" hidden>${t('rettung.karte')}</button>
      <section class="karte fl-karte" id="flug" hidden></section>
      <div class="karte" id="meldungen" hidden><h2 id="kopfz"></h2><div class="meldung" id="msg" hidden></div>
        <button class="b2-link" id="alarm-oeffnen" hidden>${t('b2.alarm_oeffnen')}</button>
        <div class="fehlerbild" id="fbild" hidden><img alt=""><small></small></div></div>
      <section class="karte" id="letzte" hidden><h2>${t('b2.letzte_dateien')}</h2><div id="letzte-liste"></div></section>
      <section class="karte" id="mehrk" hidden>
        <div class="modell-daten"><img id="mbild" alt="" hidden><div id="danach" class="hilfe" hidden></div></div>
        <div id="zl" hidden></div><div id="kurve" hidden></div>
      </section>
      <button class="karte hinweis" id="wartung" hidden></button>
    </div>`);
    main.append(el);
    einmalTippen(q('#pause'), () => el && this.status(app.status));
    const s = standLesen(app.mr.base) || {};
    const vollBox = q('#vollplatz'), lichtBox = h('<div class="lichtplatz"></div>');
    vollBox.append(lichtBox);
    bild = kameraBild(q('#kambox'), q('#kamreihe'), s.bild || null, {
      vollBox, lichtBox, beiKamera: c => {
        const name = c ? kamName(c.name) : null;
        q('#kameraname').textContent = name ? [name.id, name.text].filter(Boolean).join(' · ') : t('kamera.keine');
      },
    });
    let rueckKamera;
    ruecklauf = flug.ruecklauf(q('#ruecklauf'), (an, kamera) => {
      const wechsel = rueckKamera !== kamera;
      rueckKamera = kamera;
      if (an) {
        if (live) live.weiter(wechsel);
        else live = kameraBild(q('.rueck-live'), null, null, {
          fest: cams => cams.find(c => kamName(c.name).id === rueckKamera) || cams.find(c => c.name === app.cam),
        });
      } else live?.stopp();
    });
    q('.rueckbild').onclick = () => { const src = q('.rueckbild img').getAttribute('src'); if (src) vollbild(src); };
    q('#alarm-zu').onclick = fehler.schliessen;
    q('#alarm-oeffnen').onclick = fehler.wiederOeffnen;
    dateien = s.dateien || null; dateienFuer = naechsteFuer = '';
    q('#fbild img').onclick = e => { if (e.target.src) vollbild(e.target.src); };
    q('#pause').onclick = () => (lage().pause ? fortsetzen() : befehl(() => app.mr.pause()));
    halten(q('#stopp'), () => befehl(() => app.mr.cancel()));
    q('#notaus').onclick = notaus;
    q('#zu-dateien').onclick = () => gehe('dateien');
    q('#zu-werkzeugen').onclick = () => gehe('werkzeuge');
    q('#wartung').onclick = () => gehe('mehr');
    q('#rettung').onclick = rettung.zeigen;
    el.querySelectorAll('#tempo button').forEach(b => b.onclick = () => befehl(() => app.mr.speed(Number(b.dataset.v))));
    this.statusNeu = () => { if (el) this.status(app.status); };
    this.queueNeu = () => { dateienFuer = ''; this.statusNeu(); };
    this.flugNeu = () => { if (el) flug.karte(q('#flug')); };
    window.addEventListener('dtc-queue', this.queueNeu);
    window.addEventListener('dtc-files', this.queueNeu);
    window.addEventListener('dtc-fehler', this.statusNeu);
    app.mr.addEventListener('flug', this.flugNeu);
    this.flugNeu();
    kurve(); kurveT = setInterval(kurve, 30000);
    if (!app.alt) this.wartung();
  },
  wartung() {
    const w = q('#wartung');
    faellig().then(f => { if (w.isConnected) { w.hidden = !f.length; w.textContent = '🔧 ' + t('wartung.faellig', {was: f.map(x => x.name).join(', ')}); } });
  },
  verlassen() {
    ruecklauf?.ende(); bild?.ende(); live?.ende(); bild = live = ruecklauf = el = vorfall = null;
    if (fehlerZurueck) { fehlerZurueck(); fehlerZurueck = null; }
    ++dateienAbruf;
    clearInterval(kurveT);
    window.removeEventListener('dtc-queue', this.queueNeu);
    window.removeEventListener('dtc-files', this.queueNeu);
    window.removeEventListener('dtc-fehler', this.statusNeu);
    app.mr.removeEventListener('flug', this.flugNeu);
  },
  sichtbar(v) {
    if (vorfall) ruecklauf.sichtbar(v);
    else if (bild) v ? bild.weiter() : bild.stopp();
  },
  status(st, warAlt) {
    if (!el) return;
    if (warAlt) { this.wartung(); kurve(); }
    const l = lage(st), aktiv = l.drucken || l.pause, alt = !!app.alt, v = fehler.aktuell();
    const idle = !aktiv && !v && !!st.print_stats;
    const prozent = Math.floor(l.p * 100);
    el.classList.toggle('alt', alt);
    el.classList.toggle('b2-druckt', aktiv && !v);
    q('#livekarte').hidden = !!v;
    const wahl = q('#kamreihe'), lichtBox = q('.lichtplatz');
    const platz = q(aktiv ? '#kamera-obere-wahl' : '#kamera-untere-wahl');
    if (wahl.parentElement !== platz) platz.append(wahl);
    const lichtPlatz = aktiv ? wahl : q('#vollplatz');
    if (lichtBox.parentElement !== lichtPlatz) lichtPlatz.append(lichtBox);
    q('#kamera-untere-wahl').hidden = !!v || aktiv;
    q('#fort').hidden = q('#modell').hidden = !aktiv;
    q('#bettblick').hidden = aktiv;
    q('#alarm').hidden = q('#ruecklauf').hidden = q('#alarm-auftrag').hidden = !v;
    q('#naechste').hidden = !idle;
    if (!idle) {
      q('#queue-rest').hidden = q('#letzte').hidden = true;
      dateienFuer = naechsteFuer = '';
    } else {
      const fuer = l.zustand + '|' + app.queue.jobs.map(j => j.job_id).join() + '|' + alt;
      if (fuer !== dateienFuer) { dateienFuer = fuer; naechsteZeigen(); if (!alt) ladeDateien(); }
    }
    q('#regelung').hidden = !!v || !st.print_stats;
    q('#aktionen').hidden = !(v || aktiv);
    q('#knoepfe').hidden = !aktiv;
    q('#rettung').hidden = !!v || aktiv || alt || !rettung.angebot();
    if (aktiv) {
      dateiKopf(l);
      const hatFortschritt = fortschrittBekannt(st);
      q('#pz').textContent = hatFortschritt ? prozent + ' %' : '–';
      q('#rest').textContent = Number.isFinite(l.rest) ? t('b2.noch', {zeit: dauer(l.rest)}) : t('status.rest_offen');
      const bezug = alt ? app.alt.t : Date.now();
      q('#um').textContent = [l.pause ? t('zustand.paused') : '', Number.isFinite(l.rest) ? t('status.fertig_um', {uhr: uhr(new Date(bezug + l.rest * 1000))}) : ''].filter(Boolean).join(' · ');
      q('#bal').style.width = (l.p * 100) + '%';
      if (hatFortschritt) q('#balb').setAttribute('aria-valuenow', prozent);
      else q('#balb').removeAttribute('aria-valuenow');
    }
    q('#danach').hidden = !aktiv || !app.queue.jobs.length;
    if (!aktiv) { q('#mbild').hidden = true; q('#mbild').dataset.rel = ''; }
    if (v) { if (!vorfall) bild.stopp(); alarmZeigen(v, l, st); }
    else {
      q('#alarm-retten').hidden = true;
      if (vorfall) {
        ruecklauf.ende(); live?.ende(); live = null; q('.rueck-live').replaceChildren(); bild.weiter();
      }
      if (fehlerZurueck) { fehlerZurueck(); fehlerZurueck = null; }
    }
    vorfall = v;

    const fb = v?.bild ? {bild: v.bild, zeit: v.gesehen} : app.fehlerbild;
    const zeigFb = !!fb && (!!v || ['error', 'shutdown', 'cancelled'].includes(l.zustand));
    q('#fbild').hidden = !zeigFb;
    if (zeigFb && q('#fbild img').getAttribute('src') !== fb.bild) {
      q('#fbild img').src = fb.bild;
      q('#fbild small').textContent = fb.zeit ? t('fehler.bild_vom', {uhr: uhr(new Date(fb.zeit))}) : '';
    }
    const fertig = l.zustand === 'complete';
    const status = !aktiv && st.print_stats && l.zustand !== 'standby' && !v;
    q('#kopfz').hidden = !status;
    q('#kopfz').textContent = fertig ? t('ueb.fertig', {datei: dateiName(l.datei)}) : t('zustand.' + l.zustand);
    q('#msg').hidden = !!v || !l.meldung; q('#msg').textContent = l.meldung;
    q('#alarm-oeffnen').hidden = !fehler.geschlossen();
    q('#meldungen').hidden = !(status || !q('#msg').hidden || zeigFb || fehler.geschlossen());
    if (alt) q('#zl').hidden = true; else zeichnen(q('#zl'), erfassen(st), st);
    const sf = st.gcode_move?.speed_factor;
    q('#tempo').hidden = !aktiv;
    q('#tempo').querySelectorAll('button').forEach(b => {
      b.classList.toggle('an', sf != null && Math.abs(Number(b.dataset.v) - sf * 100) <= 2); b.disabled = alt;
    });
    q('#mehrk').hidden = q('#zl').hidden && q('#kurve').hidden && q('#danach').hidden && q('#mbild').hidden;
    temperaturKarten(st); q('#temperaturen').hidden = !q('#temps').children.length;
    werkzeugZeile(st, l);
    bild.lichtStatus(st);
    bedienung(l, st);
  },
};
