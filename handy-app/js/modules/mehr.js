// Mehr: Licht, NOT-AUS (doppelt bestätigt), Wartung (19 A+B), Meldungen je Ereignis mit Nachtruhe (09 B), Sprache, Verbindung.
// Hell/dunkel folgt der Handy-Einstellung (16 B), darum keine Wahl mehr hier.
import {app, h, esc, t, frage, befehl, lichtAn, melden, toast, VERSION, EREIGNISSE, meldeEinst} from '../core.js';
import {liste as wartungsListe} from './wartung.js';
import {setLang, lang} from '../i18n.js';
import {abgleichen, abmelden, verbunden, zustandText} from '../push.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/></svg>';
let el = null;
function wahl(id, werte, aktiv, fn) {
  const w = h(`<div class="wahl" id="${id}"></div>`);
  for (const [v, txt] of werte) {
    const b = h(`<button class="${v === aktiv ? 'an' : ''}">${esc(txt)}</button>`);
    b.onclick = () => { w.querySelectorAll('button').forEach(x => x.classList.remove('an')); b.classList.add('an'); fn(v); };
    w.append(b);
  }
  return w;
}

export default {
  id: 'mehr', icon: ICON,
  zeigen(main) {
    const mel = localStorage.getItem('dtc_control_meldungen') !== 'aus' && 'Notification' in window && Notification.permission === 'granted';
    el = h(`<div>
      <section class="karte"><div class="daumen" style="position:static;padding:0;background:none">
        <button class="k-pe" id="licht">💡 ${t('knopf.licht')}</button></div></section>
      <section class="karte"><button class="notaus" id="notaus">${t('knopf.notaus')}</button></section>
      <section class="karte"><h2>${t('wartung.titel')}</h2><ul class="liste" id="wart"></ul></section>
      <section class="karte"><h2>${t('mehr.meldungen')}</h2><p id="mz">${esc(verbunden() || !mel ? zustandText() : '✓')}</p>
        <div class="ereignisse" id="ereig"></div>
        <label class="schalter" id="stossw" hidden><input type="checkbox"> <span></span></label>
        <label class="schalter"><input type="checkbox" id="ruhe"> ${t('mehr.nachtruhe')}</label>
        <div class="zeile ruhezeit"><label>${t('mehr.von')} <input type="time" id="von"></label><label>${t('mehr.bis')} <input type="time" id="bis"></label></div>
        <div class="daumen" style="position:static;padding:0;background:none"><button class="k-grau" id="erlaube">${t('mehr.meldungen_an')}</button><button class="k-grau" id="test">${t('knopf.testmeldung')}</button></div></section>
      <section class="karte"><h2>${t('mehr.sprache')}</h2><div id="sp"></div></section>
      <section class="karte"><h2>${t('mehr.verbindung')}</h2><p>${t('mehr.adresse')}: <b>${esc(app.mr.base)}</b>${app.mr.conn.user ? ' · ' + esc(app.mr.conn.user) : ''}</p>
        <button class="knopf k-grau" id="vergessen" style="width:100%">${t('knopf.abmelden')}</button>
        <p style="color:var(--leise);font-size:13px">${t('app.name')} ${VERSION} · ${t('mehr.module')}: ${app.module.map(m => t('nav.' + m.id)).join(', ')}</p></section></div>`);
    main.append(el);
    wartungsListe(el.querySelector('#wart'));
    const e = meldeEinst(), sichern = () => {
      localStorage.setItem('dtc_control_meldeeinst', JSON.stringify(e));
      if (verbunden()) befehl(() => abgleichen());         // der Drucker muss die Schalter kennen, die App ist meist zu
    };
    el.querySelector('#ereig').replaceChildren(...EREIGNISSE.map(k => { const l = h(`<label class="schalter"><input type="checkbox" ${e.an[k] !== false ? 'checked' : ''}> ${t('ereignis.' + k)}</label>`);
      l.querySelector('input').onchange = ev => { e.an[k] = ev.target.checked; sichern(); }; return l; }));
    const ruhe = el.querySelector('#ruhe'), von = el.querySelector('#von'), bis = el.querySelector('#bis');
    ruhe.checked = !!e.ruhe; von.value = e.von; bis.value = e.bis;
    ruhe.onchange = () => { e.ruhe = ruhe.checked; sichern(); }; von.onchange = () => { e.von = von.value; sichern(); }; bis.onchange = () => { e.bis = bis.value; sichern(); };
    el.querySelector('#sp').append(wahl('spw', [['de', 'Deutsch'], ['en', 'English']], lang, v => { setLang(v); location.reload(); }));
    el.querySelector('#licht').onclick = () => befehl(() => app.mr.gcode('LICHT_UMSCHALTEN'));
    el.querySelector('#notaus').onclick = async () => {
      if (!await frage(t('frage.notaus1'), {ja: t('knopf.notaus'), klasse: 'k-rot'})) return;
      if (!await frage(t('frage.notaus2'), {ja: t('knopf.notaus'), klasse: 'k-rot'})) return;
      if (await befehl(() => app.mr.emergencyStop()) !== null) toast(t('melde.notaus'));
    };
    el.querySelector('#erlaube').onclick = async () => {
      localStorage.removeItem('dtc_control_meldungen');
      if (verbunden()) await befehl(() => abgleichen(true));
      else if ('Notification' in window) await Notification.requestPermission();
      if (el) el.querySelector('#mz').textContent = verbunden() || !('Notification' in window) || Notification.permission !== 'granted' ? zustandText() : '✓';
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
    b.className = an ? 'k-or' : 'k-pe'; b.textContent = (an ? '💡 ' : '○ ') + t('knopf.licht') + ' – ' + t(an ? 'licht.an' : 'licht.aus');
  },
};
