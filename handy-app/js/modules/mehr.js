// Mehr: Licht, NOT-AUS (doppelt bestätigt), Wartung (19 A+B), Meldungen je Ereignis mit Nachtruhe (09 B), Sprache, Verbindung.
// Hell/dunkel folgt der Handy-Einstellung (16 B), darum keine Wahl mehr hier.
import {app, h, esc, t, frage, befehl, lichtAn, melden, toast, VERSION, EREIGNISSE, meldeEinst} from '../core.js';
import {liste as wartungsListe} from './wartung.js';
import {setLang, lang} from '../i18n.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/></svg>';
let el = null;
// Licht-Kanäle wie klipper/d5x_bedienung.cfg (LICHT KANAL=dock|ring|decke WERT=0..1), Pins licht_dock/ring/decke.
// Klipper-Satz d5x_lights.cfg: light_station, light_cam_k1, light_cam_k2, light_chamber (Makro LICHT KANAL=station|k1|k2|kammer)
export const KANAELE = ['station', 'k1', 'k2', 'kammer'];
const PIN = {station: 'light_station', k1: 'light_cam_k1', k2: 'light_cam_k2', kammer: 'light_chamber'};
const kanalAn = {};
function kanalStand(st, k) {
  const p = st['output_pin ' + PIN[k]] || st['output_pin licht_' + k];
  return p && p.value !== undefined ? Number(p.value) > 0 : kanalAn[k];
}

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
        <button class="k-pe" id="licht">💡 ${t('knopf.licht')}</button></div>
        <h2 style="margin-top:14px">${t('mehr.licht_kanaele')}</h2><div class="wahl" id="kanaele">${KANAELE.map(k =>
          `<button data-k="${k}">${t('licht.' + k)}</button>`).join('')}</div></section>
      <section class="karte"><button class="notaus" id="notaus">${t('knopf.notaus')}</button></section>
      <section class="karte"><h2>${t('wartung.titel')}</h2><ul class="liste" id="wart"></ul></section>
      <section class="karte"><h2>${t('mehr.meldungen')}</h2><p id="mz">${mel ? '✓' : t('mehr.meldungen_aus')}</p>
        <div class="ereignisse" id="ereig"></div>
        <label class="schalter"><input type="checkbox" id="ruhe"> ${t('mehr.nachtruhe')}</label>
        <div class="zeile ruhezeit"><label>${t('mehr.von')} <input type="time" id="von"></label><label>${t('mehr.bis')} <input type="time" id="bis"></label></div>
        <div class="daumen" style="position:static;padding:0;background:none"><button class="k-grau" id="erlaube">${t('mehr.meldungen_an')}</button><button class="k-grau" id="test">${t('knopf.testmeldung')}</button></div></section>
      <section class="karte"><h2>${t('mehr.sprache')}</h2><div id="sp"></div></section>
      <section class="karte"><h2>${t('mehr.verbindung')}</h2><p>${t('mehr.adresse')}: <b>${esc(app.mr.base)}</b>${app.mr.conn.user ? ' · ' + esc(app.mr.conn.user) : ''}</p>
        <button class="knopf k-grau" id="vergessen" style="width:100%">${t('knopf.abmelden')}</button>
        <p style="color:var(--leise);font-size:13px">${t('app.name')} ${VERSION} · ${t('mehr.module')}: ${app.module.map(m => t('nav.' + m.id)).join(', ')}</p></section></div>`);
    main.append(el);
    wartungsListe(el.querySelector('#wart'));
    const e = meldeEinst(), sichern = () => localStorage.setItem('dtc_control_meldeeinst', JSON.stringify(e));
    el.querySelector('#ereig').replaceChildren(...EREIGNISSE.map(k => { const l = h(`<label class="schalter"><input type="checkbox" ${e.an[k] !== false ? 'checked' : ''}> ${t('ereignis.' + k)}</label>`);
      l.querySelector('input').onchange = ev => { e.an[k] = ev.target.checked; sichern(); }; return l; }));
    const ruhe = el.querySelector('#ruhe'), von = el.querySelector('#von'), bis = el.querySelector('#bis');
    ruhe.checked = !!e.ruhe; von.value = e.von; bis.value = e.bis;
    ruhe.onchange = () => { e.ruhe = ruhe.checked; sichern(); }; von.onchange = () => { e.von = von.value; sichern(); }; bis.onchange = () => { e.bis = bis.value; sichern(); };
    el.querySelector('#sp').append(wahl('spw', [['de', 'Deutsch'], ['en', 'English']], lang, v => { setLang(v); location.reload(); }));
    el.querySelector('#licht').onclick = () => befehl(() => app.mr.gcode('LICHT_UMSCHALTEN'));
    el.querySelectorAll('#kanaele button').forEach(b => b.onclick = async () => {
      const k = b.dataset.k, an = !b.classList.contains('an');   // schaltet gegen das, was der Knopf zeigt
      if (await befehl(() => app.mr.gcode(`LICHT KANAL=${k} WERT=${an ? '0.6' : '0'}`)) !== null) {
        kanalAn[k] = an; b.classList.toggle('an', an);
      }
    });
    el.querySelector('#notaus').onclick = async () => {
      if (!await frage(t('frage.notaus1'), {ja: t('knopf.notaus'), klasse: 'k-rot'})) return;
      if (!await frage(t('frage.notaus2'), {ja: t('knopf.notaus'), klasse: 'k-rot'})) return;
      if (await befehl(() => app.mr.emergencyStop()) !== null) toast(t('melde.notaus'));
    };
    el.querySelector('#erlaube').onclick = async () => {
      localStorage.removeItem('dtc_control_meldungen');
      if ('Notification' in window) await Notification.requestPermission();
      el.querySelector('#mz').textContent = 'Notification' in window && Notification.permission === 'granted' ? '✓' : t('mehr.meldungen_aus');
    };
    el.querySelector('#test').onclick = () => melden(t('app.drucker'), t('melde.test'), 'test');
    el.querySelector('#vergessen').onclick = async () => {
      if (await frage(t('knopf.abmelden') + '?')) { localStorage.removeItem('dtc_control_verbindung'); location.reload(); }
    };
  },
  verlassen() { el = null; },
  status(st) {
    if (!el) return;
    const b = el.querySelector('#licht'), an = lichtAn(st);
    b.className = an ? 'k-or' : 'k-pe'; b.textContent = (an ? '💡 ' : '○ ') + t('knopf.licht') + ' – ' + t(an ? 'licht.an' : 'licht.aus');
    el.querySelectorAll('#kanaele button').forEach(k => k.classList.toggle('an', !!kanalStand(st, k.dataset.k)));
  },
};
