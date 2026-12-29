// Mehr: Licht, NOT-AUS (doppelt bestätigt), Wartung (19 A+B), Meldungen je Ereignis mit Nachtruhe (09 B), Sprache, Verbindung.
// Hell/dunkel folgt der Handy-Einstellung (16 B), darum keine Wahl mehr hier.
import {app, h, esc, t, frage, befehl, lichtAn, melden, notaus, VERSION, EREIGNISSE, meldeEinst, symbol, pushAktiv} from '../core.js';
import {liste as wartungsListe} from './wartung.js';
import {setLang, lang} from '../i18n.js';
import {abgleichen, abmelden, verbunden, zustandText} from '../push.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/></svg>';
let el = null;
function wahl(id, werte, aktiv, fn) {
  const w = h(`<div class="wahl" id="${id}"></div>`);
  for (const [v, txt] of werte) {
    const b = h(`<button class="${v === aktiv ? 'an' : ''}" aria-pressed="${v === aktiv}">${esc(txt)}</button>`);
    b.onclick = () => {
      w.querySelectorAll('button').forEach(x => { x.classList.toggle('an', x === b); x.setAttribute('aria-pressed', x === b); });
      fn(v);
    };
    w.append(b);
  }
  return w;
}
function meldestand() {
  const push = pushAktiv();
  el.querySelector('.melde-stand summary').textContent = t(push ? 'mehr.meldungen_direkt' : verbunden() ? 'mehr.meldungen_aus' : 'mehr.meldungen_nur_app');
  el.querySelector('#mz').textContent = zustandText();
}

export default {
  id: 'mehr', icon: ICON,
  zeigen(main) {
    el = h(`<div class="gestaltete-seite mehrseite">
      <section class="karte mehr-schnell">
        <button class="b2-knopf licht" id="licht">${symbol('licht')}<span>${t('knopf.licht')}</span></button>
        <button class="notaus" id="notaus">${symbol('warnung')}${t('knopf.notaus')}</button></section>
      <section class="karte mehr-wartung"><header class="b2-kartenkopf"><h2>${t('wartung.titel')}</h2><small id="wart-stand"></small></header>
        <ul id="wart"></ul></section>
      <section class="karte mehr-meldungen"><header class="b2-kartenkopf"><h2>${t('mehr.meldungen')}</h2>
        <details class="melde-stand"><summary></summary><small id="mz"></small></details></header>
        <div class="ereignisse" id="ereig"></div>
        <label class="schalter" id="stossw" hidden><input type="checkbox" role="switch"> <span></span></label>
        <div class="mehr-ruhe">
          <label class="schalter"><input type="checkbox" role="switch" id="ruhe"> <span>${t('mehr.nachtruhe')}</span></label>
          <div class="ruhezeit"><input type="time" id="von" aria-label="${t('mehr.von')}"><span aria-hidden="true">–</span>
            <input type="time" id="bis" aria-label="${t('mehr.bis')}"></div></div>
        <div class="mehr-meldeknopfe"><button class="b2-knopf" id="erlaube">${t('mehr.meldungen_an')}</button><button class="b2-knopf" id="test">${t('knopf.testmeldung')}</button></div></section>
      <section class="karte mehr-einstellungen"><div class="b2-kartenkopf"><h2>${t('mehr.sprache')}</h2><div id="sp"></div></div>
        <div class="b2-kartenkopf mehr-verbindung"><div class="info"><h2>${t('mehr.verbindung')}</h2>
          <small>${t('mehr.adresse')}: <b>${esc(app.mr.base)}</b>${app.mr.conn.user ? ' · ' + esc(app.mr.conn.user) : ''}</small></div>
          <button class="b2-knopf" id="vergessen">${t('knopf.abmelden')}</button></div>
        <small class="app-meta">${t('app.name')} ${VERSION} · ${t('mehr.module')}: ${app.module.map(m => t('nav.' + m.id)).join(', ')}</small></section></div>`);
    main.append(el);
    meldestand();
    wartungsListe(el.querySelector('#wart'), el.querySelector('#wart-stand'));
    const e = meldeEinst(), sichern = () => {
      localStorage.setItem('dtc_control_meldeeinst', JSON.stringify(e));
      if (verbunden()) befehl(() => abgleichen());         // der Drucker muss die Schalter kennen, die App ist meist zu
    };
    el.querySelector('#ereig').replaceChildren(...EREIGNISSE.map(k => { const l = h(`<label class="schalter"><input type="checkbox" role="switch" ${e.an[k] !== false ? 'checked' : ''}><span>${t('ereignis.' + k)}</span></label>`);
      l.querySelector('input').onchange = ev => { e.an[k] = ev.target.checked; sichern(); }; return l; }));
    const ruhe = el.querySelector('#ruhe'), von = el.querySelector('#von'), bis = el.querySelector('#bis');
    ruhe.checked = !!e.ruhe; von.value = e.von; bis.value = e.bis;
    ruhe.onchange = () => { e.ruhe = ruhe.checked; sichern(); }; von.onchange = () => { e.von = von.value; sichern(); }; bis.onchange = () => { e.bis = bis.value; sichern(); };
    el.querySelector('#sp').append(wahl('spw', [['de', t('mehr.deutsch')], ['en', t('mehr.englisch')]], lang, v => { setLang(v); location.reload(); }));
    el.querySelector('#licht').onclick = () => befehl(() => app.mr.gcode('LICHT_UMSCHALTEN'));
    el.querySelector('#notaus').onclick = notaus;
    el.querySelector('#erlaube').onclick = async () => {
      localStorage.removeItem('dtc_control_meldungen');
      if (verbunden()) await befehl(() => abgleichen(true));
      else if ('Notification' in window) await Notification.requestPermission();
      if (el) meldestand();
    };
    el.querySelector('#test').onclick = () => melden(t('app.drucker'), t('melde.test'), 'test');
    el.querySelector('#vergessen').onclick = async () => {
      if (await frage(t('knopf.abmelden') + '?')) { await abmelden(); localStorage.removeItem('dtc_control_verbindung'); location.reload(); }
    };
  },
  verlassen() { el = null; },
  status(st) {
    if (!el) return;
    const w = st.d5x_anstoss, sw = el.querySelector('#stossw'), haken = sw.querySelector('input');      // gilt am Drucker, für alle Handys
    sw.hidden = !w;
    if (w) {
      if (!haken.disabled) haken.checked = !!w.warnen;
      sw.querySelector('span').textContent = t(w.gemessen ? 'mehr.stoss' : 'mehr.stoss_ungemessen', {n: Math.round(w.grenze_g)});
      haken.onchange = async () => {
        haken.disabled = true;                                  // bis der Drucker den neuen Stand meldet
        await befehl(() => app.mr.gcode('DX_ANSTOSS WARNEN=' + (haken.checked ? 1 : 0)));
        haken.disabled = false;
      };
    }
    const b = el.querySelector('#licht'), an = lichtAn(st);
    b.classList.toggle('an', an); b.setAttribute('aria-pressed', an);
    b.querySelector('span').textContent = t('knopf.licht') + ' · ' + t(an ? 'licht.an' : 'licht.aus');
  },
};
