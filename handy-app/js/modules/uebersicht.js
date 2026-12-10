// Übersicht im Stil "Bambu-Karte": Livebild oben, großer Fortschritt, Temperaturen, Werkzeug, Daumen-Knöpfe.
import {app, h, esc, t, dauer, uhr, lage, heizer, frage, befehl, setTemp, gehe} from '../core.js';
import {kameraBild} from './kamera.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>';
let el = null, bild = null;

export default {
  id: 'uebersicht', icon: ICON,
  zeigen(main) {
    el = h(`<div>
      <section class="karte">
        <div id="kambox"></div>
        <div class="datei" id="datei"></div>
        <div class="fort"><span class="pz" id="pz">0 %</span><span class="rest"><span class="zustand" id="zst"></span><br><b id="rest"></b> <span id="um"></span><br><span id="schicht"></span></span></div>
        <div class="balken"><i id="bal"></i></div>
        <div class="meldung" id="msg" hidden></div>
      </section>
      <section class="karte"><div class="kacheln" id="temps"></div>
        <div class="werkzeugzeile" id="wz"></div></section>
      <div class="daumen"><button class="k-or" id="pause"></button><button class="k-rot" id="stopp">${t('knopf.stopp')}</button></div>
    </div>`);
    main.append(el);
    bild = kameraBild(el.querySelector('#kambox'), true);
    el.querySelector('#pause').onclick = async () => {
      const l = lage();
      await befehl(() => (l.pause ? app.mr.resume() : app.mr.pause()));
    };
    el.querySelector('#stopp').onclick = async () => {
      if (await frage(t('frage.stopp'), {ja: t('knopf.stopp'), klasse: 'k-rot'})) await befehl(() => app.mr.cancel());
    };
    el.querySelector('#wz').onclick = () => gehe('werkzeuge');
  },
  verlassen() { bild && bild.stopp(); bild = null; el = null; },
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
    q('#msg').hidden = !l.meldung; q('#msg').textContent = l.meldung;
    const temps = q('#temps');
    temps.replaceChildren(...heizer(st).map(hz => {
      const b = h(`<button class="kachel"><small>${esc(hz.name)}</small><b>${hz.ist !== undefined ? Math.round(hz.ist) + ' °C' : '–'}</b><br><em>→ ${hz.soll ? Math.round(hz.soll) + ' °C' : t('werkzeuge.aus')}</em></button>`);
      if (hz.id) b.onclick = () => setTemp(hz); else b.disabled = true;
      return b;
    }));
    const ace = st.d5x_ace, w = l.werkzeug, kopf = ace && ace.heads ? ace.heads[w] : null;
    q('#wz').innerHTML = w >= 0 ? `<span class="farbe" style="background:#${esc((kopf && kopf.color) || '9DA8A6')}"></span><span>${t('status.werkzeug')} <b>T${w}</b>${kopf ? ' · ' + esc(kopf.material || '') + (kopf.nozzle ? ' · ' + kopf.nozzle + ' mm' : '') : ''}</span>`
      : `<span>${t('status.kein_werkzeug')}</span>`;
    const p = q('#pause');
    p.textContent = l.pause ? t('knopf.weiter') : t('knopf.pause');
    p.className = l.pause ? 'k-pe' : 'k-or';
    p.disabled = !laeuft; q('#stopp').disabled = !laeuft;
  },
};
