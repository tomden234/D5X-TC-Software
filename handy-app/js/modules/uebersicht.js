// Drucker (Startseite, Tom 21.12. Vorschlag 01 A): Livebild oben, Fortschritt mit farbiger Zeitleiste (04 A+C),
// Pause und Stopp (Stopp nur durch 1 s Halten, 05 B), Tempo in vier Stufen (13 A), Temperaturen als Kacheln mit
// Kurve der letzten 10 Minuten (06 B+C), Werkzeug, Wartungshinweis (19 B), Fehler mit Kamerabild vom Moment (10 B).
import {app, h, esc, t, dauer, uhr, lage, heizer, befehl, setTemp, gehe, halten} from '../core.js';
import {kameraBild, vollbild} from './kamera.js';
import {erfassen, zeichnen} from './zeitleiste.js';
import {faellig} from './wartung.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>';
// Tempo-Stufen wie bei Bambu (Tom 21.12., Vorschlag 13 A)
export const TEMPO = [['leise', 50], ['standard', 100], ['sport', 124], ['turbo', 166]];
let el = null, bild = null, kurveT = null;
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
    if (!reihen.length) { box.hidden = true; return; }
    const alle = reihen.flatMap(x => x.w.concat(x.s)), max = Math.max(60, Math.ceil(Math.max(...alle) / 20) * 20), B = 300, H = 90;
    const pfad = a => a.map((v, i) => `${(i / (a.length - 1) * B).toFixed(1)},${(H - v / max * H).toFixed(1)}`).join(' ');
    box.hidden = false;
    box.innerHTML = `<svg viewBox="0 0 ${B} ${H}" preserveAspectRatio="none" class="kurve">
      ${[0.25, 0.5, 0.75].map(f => `<line x1="0" x2="${B}" y1="${H * f}" y2="${H * f}" />`).join('')}
      ${reihen.map(x => `<polyline points="${pfad(x.s)}" stroke="${x.farbe}" class="soll"/><polyline points="${pfad(x.w)}" stroke="${x.farbe}"/>`).join('')}</svg>
      <div class="legende">${reihen.map(x => `<span><i style="background:${x.farbe}"></i>${esc(x.name)}</span>`).join('')}<span>${t('status.kurve', {max})}</span></div>`;
  } catch (e) { box.hidden = true; }
}

export default {
  id: 'uebersicht', icon: ICON,
  zeigen(main) {
    el = h(`<div class="ueb">
      <section class="karte">
        <div id="kambox"></div>
        <div class="datei" id="datei"></div>
        <div class="fort"><span class="pz" id="pz">0 %</span><span class="rest"><span class="zustand" id="zst"></span><br><b id="rest"></b> <span id="um"></span><br><span id="schicht"></span></span></div>
        <div class="balken"><i id="bal"></i></div>
        <div id="zl" hidden></div>
        <div class="meldung" id="msg" hidden></div>
        <div class="fehlerbild" id="fbild" hidden><img alt=""><small></small></div>
        <div class="tempo" id="tempo" hidden><small>${t('tempo.titel')}</small><div class="wahl">${TEMPO.map(([k, v]) =>
          `<button data-v="${v}"><b>${t('tempo.' + k)}</b><small>${v} %</small></button>`).join('')}</div></div>
      </section>
      <button class="karte hinweis" id="wartung" hidden></button>
      <section class="karte"><div class="kacheln" id="temps"></div><div id="kurve" hidden></div>
        <button class="werkzeugzeile" id="wz"></button></section>
      <div class="daumen"><button class="k-or" id="pause"></button><button class="k-rot" id="stopp">${t('knopf.stopp_halten')}</button></div>
    </div>`);
    main.append(el);
    bild = kameraBild(el.querySelector('#kambox'), true);
    el.querySelector('#fbild img').onclick = e => { if (e.target.src) vollbild(e.target.src); };   // B4: auch das Fehlerbild
    el.querySelector('#pause').onclick = async () => {
      const l = lage();
      if (l.pause) { const e = app.status[l.kopf] || app.status.extruder || {}; weiter = {t0: Date.now(), start: e.temperature || 0, heiss: 0}; }
      await befehl(() => (l.pause ? app.mr.resume() : app.mr.pause()));
    };
    halten(el.querySelector('#stopp'), () => befehl(() => app.mr.cancel()));
    el.querySelector('#wz').onclick = () => gehe('werkzeuge');
    el.querySelector('#wartung').onclick = () => gehe('mehr');
    el.querySelectorAll('#tempo button').forEach(b => b.onclick = () => befehl(() => app.mr.speed(Number(b.dataset.v))));
    kurve(); kurveT = setInterval(kurve, 30000);
    faellig().then(f => { if (!el) return; const w = el.querySelector('#wartung'); w.hidden = !f.length; w.textContent = '🔧 ' + t('wartung.faellig', {was: f.map(x => x.name).join(', ')}); });
  },
  verlassen() { bild && bild.stopp(); bild = null; el = null; clearInterval(kurveT); },
  sichtbar(v) { bild && (v ? bild.weiter() : bild.stopp()); },
  status(st) {
    if (!el) return;
    const l = lage(st), q = s => el.querySelector(s);
    q('#datei').textContent = l.datei || t('status.kein_druck');
    q('#pz').textContent = Math.floor(l.p * 100) + ' %';
    q('#zst').textContent = t('zustand.' + l.zustand) || l.zustand;
    q('#zst').className = 'zustand ' + l.zustand;
    const laeuft = l.drucken || l.pause;
    q('#rest').textContent = laeuft ? (isFinite(l.rest) ? t('status.noch', {zeit: dauer(l.rest)}) : t('status.rest_offen')) : '';
    q('#um').textContent = laeuft && isFinite(l.rest) ? '· ' + t('status.fertig_um', {uhr: uhr(new Date(Date.now() + l.rest * 1000))}) : '';
    q('#schicht').textContent = l.schicht ? t('status.schicht', {a: l.schicht, b: l.schichten || '?'}) : '';
    q('#bal').style.width = (l.p * 100).toFixed(1) + '%';
    zeichnen(q('#zl'), erfassen(st), st);
    q('#msg').hidden = !l.meldung; q('#msg').textContent = l.meldung;
    const fb = app.fehlerbild, zeigFb = !!fb && ['error', 'shutdown', 'cancelled'].includes(l.zustand);
    q('#fbild').hidden = !zeigFb;
    if (zeigFb && q('#fbild img').src !== fb.bild) { q('#fbild img').src = fb.bild; q('#fbild small').textContent = t('fehler.bild_vom', {uhr: uhr(new Date(fb.zeit))}); }
    const sf = Math.round(((st.gcode_move || {}).speed_factor ?? 1) * 100);
    q('#tempo').hidden = !laeuft;
    q('#tempo').querySelectorAll('button').forEach(b => b.classList.toggle('an', Math.abs(Number(b.dataset.v) - sf) <= 2));
    const temps = q('#temps');
    temps.replaceChildren(...heizer(st).map(hz => {
      const b = h(`<button class="kachel"><small>${esc(hz.name)}</small><b>${hz.ist !== undefined ? Math.round(hz.ist) + ' °C' : '–'}</b><br><em>→ ${hz.soll ? Math.round(hz.soll) + ' °C' : t('werkzeuge.aus')}</em></button>`);
      if (hz.id) b.onclick = () => setTemp(hz); else b.disabled = true;
      return b;
    }));
    const ace = st.d5x_ace, w = l.werkzeug, kopf = ace && ace.heads ? ace.heads[w] : null;
    q('#wz').innerHTML = (w >= 0 ? `<span class="farbe" style="background:#${esc((kopf && kopf.color) || '9DA8A6')}"></span><span>${t('status.werkzeug')} <b>T${w}</b>${kopf ? ' · ' + esc(kopf.material || '') + (kopf.nozzle ? ' · ' + kopf.nozzle + ' mm' : '') : ''}</span>`
      : `<span>${t('status.kein_werkzeug')}</span>`) + `<span class="weiter">${t('nav.werkzeuge')} ›</span>`;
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
    p.disabled = !laeuft; q('#stopp').disabled = !laeuft;
  },
};
