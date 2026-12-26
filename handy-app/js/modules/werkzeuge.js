// Werkzeugkamera, Dockplan und Werkzeugdetails aus Moonraker.
import {app, h, esc, t, lage, heizer, setTemp, toast, nachfuehren, gehe, zahl, symbol} from '../core.js';
import {kameraBild, kamName} from './kamera.js';

export const N_WERKZEUGE = 8;
const DUESEN_MM = [0.25, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1.0];
const ICON = symbol('duese');
let el = null, bild = null;

export const dockKamera = cams => cams.find(c => kamName(c.name).id === 'K4') || cams.find(c => /dock/i.test(c.name));

export function werkzeugInfo(st, i) {
  const ace = st.d5x_ace || {}, k = (ace.heads || [])[i] || {};
  const stift = i === ace.pen_tool, kein = (ace.empty_tools || []).includes(i);
  const farbe = String(k.color || '').replace(/^#/, '');
  const mm = k.nozzle ?? DUESEN_MM[i];
  return {stift, kein, leer: !!(ace.empty || [])[i], farbe: /^[0-9a-f]{6}$/i.test(farbe) ? '#' + farbe : '',
    material: k.material || '', duese: mm > 0 ? t('werkzeuge.duese', {d: zahl(mm)}) : '',
    mass: mm > 0 ? zahl(mm) + ' mm' : ''};
}

function beschreibung(k, tl) {
  if (k.stift) return t(tl ? 'werkzeuge.keine_heizung' : 'werkzeuge.stift');
  return k.kein ? t('werkzeuge.kein_werkzeug') : k.duese;
}

export default {
  id: 'werkzeuge', icon: ICON, nav: false,
  zeigen(main) {
    el = h(`<div class="werkzeugseite">
      <header class="bereichstitel"><button class="b2-knopf" aria-label="${t('werkzeuge.zurueck')}">${symbol('zurueck')}</button><h2>${t('nav.werkzeuge')}</h2></header>
      <section class="karte b2-camkarte"><div id="dockbild"></div>
        <div class="dockleiste"><b></b><div class="b2-werkzeugknopfe"></div></div></section>
      <section class="karte"><h2>${t('werkzeuge.dockplan')}</h2><div class="dockplan"></div></section>
      <section class="karte kopfwerkzeug">
        <div class="werkzeugemblem">${ICON}</div><div><h2></h2><small></small></div>
        <button class="b2-knopf temperatur">${symbol('temp')}<span></span></button></section>
      <section class="karte stifthinweis">${symbol('stift')}<div><h2>${t('werkzeuge.zeichenstift')}</h2><p></p></div></section>
      <section class="karte"><h2>${t('werkzeuge.titel')}</h2><div class="raster" id="wzr"></div></section>
    </div>`);
    main.append(el);
    el.querySelector('.bereichstitel button').onclick = () => gehe('uebersicht');
    const strip = el.querySelector('.dockleiste'), knoepfe = strip.querySelector('.b2-werkzeugknopfe');
    bild = kameraBild(el.querySelector('#dockbild'), null, null, {
      fest: dockKamera, vollBox: knoepfe, lichtBox: knoepfe,
      beiKamera: c => { strip.querySelector('b').textContent = c ? t('werkzeuge.kamera', {k: kamName(c.name).id}) : t('kamera.keine'); },
    });
  },
  verlassen() { bild?.ende(); bild = el = null; },
  sichtbar(v) { if (bild) v ? bild.weiter() : bild.stopp(); },
  status(st) {
    if (!el) return;
    bild.lichtStatus(st);
    const l = lage(st), ace = st.d5x_ace || {}, jeWerkzeug = st.extruder1 !== undefined;
    const anzahl = Math.max(N_WERKZEUGE, (ace.heads || []).length,
      ...Object.keys(st).filter(k => /^extruder\d+$/.test(k)).map(k => Number(k.slice(8)) + 1));
    const werkzeuge = Array.from({length: anzahl}, (_, i) => werkzeugInfo(st, i));
    nachfuehren(el.querySelector('.dockplan'), werkzeuge.map((k, i) => {
      const an = l.werkzeug === i, text = k.stift || k.kein ? beschreibung(k) : k.mass;
      return h(`<div class="dock ${an ? 'an' : ''}" ${an ? 'aria-current="true"' : ''}>
        <span class="dockform" style="--werkzeugfarbe:${k.farbe || 'var(--leise)'}">${symbol(k.stift ? 'stift' : 'duese')}</span>
        <b>T${i}</b><small>${esc(text)}</small></div>`);
    }));
    const aktiv = werkzeugInfo(st, l.werkzeug), kopf = el.querySelector('.kopfwerkzeug'), hz = heizer(st)[0];
    kopf.querySelector('h2').textContent = l.werkzeug >= 0 ? t('werkzeuge.kopf', {n: l.werkzeug}) : t('status.kein_werkzeug');
    const detail = kopf.querySelector('small');
    detail.textContent = l.werkzeug >= 0 ? beschreibung(aktiv, true) : '';
    detail.hidden = !detail.textContent;
    const temp = kopf.querySelector('button');
    temp.hidden = hz.ist == null;
    temp.disabled = !hz.id || !!app.alt;
    temp.querySelector('span').innerHTML = hz.ist == null ? '' : `<b>${Math.round(hz.ist)} °C</b>${hz.soll == null ? '' : `<small>${esc(t('status.soll', {n: Math.round(hz.soll)}))}</small>`}`;
    temp.onclick = () => setTemp(hz);
    el.querySelector('.stifthinweis p').textContent = Number.isInteger(ace.pen_tool) && ace.pen_tool >= 0
      ? t('werkzeuge.stift_dock', {n: ace.pen_tool}) : t('werkzeuge.stift_hand');

    nachfuehren(el.querySelector('#wzr'), werkzeuge.map((k, i) => {
      const an = l.werkzeug === i;
      const n = jeWerkzeug ? (i === 0 ? 'extruder' : `extruder${i}`) : (an ? l.kopf : null);
      const hz = st[n] || {};
      const art = k.stift || k.kein ? beschreibung(k) : '';
      const temp = k.stift ? t('werkzeuge.keine_heizung') : k.kein ? '' : !an && !jeWerkzeug ? t('werkzeuge.im_dock')
        : [hz.temperature == null ? '' : Math.round(hz.temperature) + ' °C',
          hz.target == null ? '' : '→ ' + (hz.target ? Math.round(hz.target) + ' °C' : t('werkzeuge.aus'))].filter(Boolean).join(' ');
      const b = h(`<button class="wz ${an ? 'an' : ''} ${k.leer ? 'leer' : ''} ${k.stift || k.kein ? 'stift' : ''}" data-t="${i}">
        <h3><span class="farbe" style="background:${k.farbe || 'var(--balken)'}"></span>T${i}${art ? ' · ' + esc(art) : ''}</h3>
        <small>${esc(temp)}</small><small>${k.stift || k.kein ? '' : esc([k.material, k.duese].filter(Boolean).join(' · '))}</small>
        <small>${an ? '● ' + t('werkzeuge.aktiv') : ''}${k.leer ? ' ⚠ ' + t('werkzeuge.leer') : ''}</small></button>`);
      b.onclick = () => app.alt ? toast(t('zustand.offline')) : k.stift ? toast(t('werkzeuge.stift_hinweis', {n: i})) : k.kein ? toast(t('werkzeuge.kein_hinweis', {n: i}))
        : !n || !st[n] ? toast(t('werkzeuge.im_dock_hinweis', {n: i})) : setTemp({id: n, name: `T${i}`, soll: hz.target});
      return b;
    }));
  },
};
