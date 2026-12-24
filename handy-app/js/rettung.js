// Rettungs-Knopf (Idee 7, Tom 23.12.): nach Druckfehler oder Abbruch erst zwei Fragen („Kurz schauen“, Bild a7C),
// dann der Regler „Bis wohin ist es gut?“ mit Weiterdrucken / Rest ankleben (Bild h7). Der Drucker-Teil ist
// d5x_resume (DX_WEITERDRUCKEN GUT=, DX_REST_DATEI GUT=, DX_RETTEN). Nichts startet ohne Tipp.
import {app, h, esc, t, befehl, frage, toast, zurueckFuer, zahl} from './core.js';
import {drucken} from './modules/dateien.js';

const stand = () => app.status.d5x_resume || {};
// Was der Drucker zum Retten anbietet, sonst null
export const angebot = () => (stand().pending && stand().rettung) || null;
export function gerettet(s) {
  if (!(s > 0)) return '–';
  return s < 3600 ? `${Math.max(1, Math.round(s / 60))} min` : `${zahl(Math.round(s / 360) / 10)} h`;
}
// Der Rat aus den zwei Antworten
export function rat(fest, frei) {
  if (frei === false) return 'duese';
  if (fest === false) return 'rest';
  return fest && frei ? 'weiter' : null;
}

let offen = null;
export function schliessen() {
  if (!offen) return;
  const o = offen; offen = null;
  o.el.remove(); o.zurueck();
}

export function zeigen() {
  const a = angebot();
  if (!a) return toast(t('rettung.nichts'));
  schliessen();
  const el = h(`<div class="ff-grund"><section class="ff rt" role="dialog" aria-modal="true" aria-labelledby="rt-titel">
    <button class="ff-zu" aria-label="${t('fenster.zu')}">✕</button><div id="rt-in"></div></section></div>`);
  document.body.append(el);
  const zurueck = zurueckFuer(() => { offen = null; el.remove(); });
  offen = {el, zurueck};
  el.querySelector('.ff-zu').onclick = schliessen;
  el.onclick = e => { if (e.target === el) schliessen(); };
  fragen(el.querySelector('#rt-in'));
}

function fragen(box) {
  let fest = null, frei = null;
  const karte = (k, wert) => `<div class="rt-frage"><span>${t('rettung.' + k)}</span><div>${[true, false].map(v =>
    `<button data-k="${k}" data-v="${v ? 1 : 0}" class="${wert === v ? 'an' : ''}" aria-pressed="${wert === v}">${t(v ? 'rettung.ja' : 'rettung.nein')}</button>`).join('')}</div></div>`;
  const malen = () => {
    const r = rat(fest, frei);
    box.innerHTML = `<h2 id="rt-titel">${t('rettung.schauen')}</h2>${karte('fest', fest)}${karte('frei', frei)}
      ${r ? `<button class="rt-rat" data-rat="${r}"><span>${t('rettung.rat')}</span><b>${t('rettung.rat_' + r)}</b></button>` : ''}`;
    box.querySelectorAll('.rt-frage button').forEach(b => b.onclick = () => {
      if (b.dataset.k === 'fest') fest = b.dataset.v === '1'; else frei = b.dataset.v === '1';
      malen();
    });
    const weiter = box.querySelector('.rt-rat');
    if (weiter && r !== 'duese') weiter.onclick = () => regler(box, fest);
  };
  malen();
}

function regler(box, fest) {
  const a = angebot();
  if (!a) return schliessen();
  const bett = ((app.status.heater_bed || {}).target || 0) > 0;
  box.innerHTML = `<h2 id="rt-titel">${t('rettung.wohin')}</h2><p id="rt-schicht"></p>
    <input type="range" id="rt-regler" min="${a.gut_min}" max="${a.gut_max}" step="1" value="${a.gut_max}" aria-label="${t('rettung.wohin')}">
    <p class="rt-klein">${t('rettung.gerettet')}</p><b class="rt-zeit" id="rt-zeit"></b>
    ${fest ? `<button class="knopf k-pe" data-a="weiter">${t('rettung.rat_weiter')}</button>` : ''}
    <button class="knopf k-or" data-a="rest">${t('rettung.rat_rest')}</button>
    ${fest && a.art === 'strom' ? `<button class="knopf k-grau" data-a="genau">${t('rettung.genau')}</button>` : ''}
    <p class="rt-klein">${t(bett ? 'rettung.bett_warm' : 'rettung.bett_kalt')}</p>`;
  const r = box.querySelector('#rt-regler');
  const zeigeWert = () => {
    const g = Number(r.value);
    box.querySelector('#rt-schicht').textContent = t('rettung.schicht', {a: g, b: a.schichten || '?'});
    box.querySelector('#rt-zeit').textContent = gerettet(a.zeit_s[g - 1]);
  };
  r.oninput = zeigeWert; zeigeWert();
  const q = x => box.querySelector(`[data-a=${x}]`);
  if (q('weiter')) q('weiter').onclick = () => weiterdrucken(Number(r.value));
  if (q('genau')) q('genau').onclick = () => weiterdrucken(null);
  q('rest').onclick = () => restDrucken(Number(r.value), q('rest'));
}

// Fiel der Strom beim Wechsel aus, fragt der Drucker, was im Kopf steckt
async function kopf(pending) {
  if (!pending.werkzeug_fragen) return '';
  const nr = pending.werkzeug;
  if (nr !== null && nr !== undefined && await frage(t('rettung.kopf', {n: nr}), {ja: t('rettung.ja')})) return ' WERKZEUG=' + nr;
  return (await frage(t('rettung.kopf_leer'), {ja: t('rettung.ja')})) ? ' WERKZEUG=-1' : null;
}

async function weiterdrucken(gut) {
  if (app.alt) return toast(t('zustand.offline'));
  const text = gut === null ? t('rettung.sicher_genau') : t('rettung.sicher', {n: gut});
  if (!await frage(text, {ja: t('rettung.rat_weiter')})) return;
  const w = await kopf(stand().pending || {});
  if (w === null) return;
  schliessen();
  befehl(() => app.mr.gcode('DX_WEITERDRUCKEN' + (gut === null ? '' : ' GUT=' + gut) + w));
}

async function restDrucken(gut, knopf) {
  if (app.alt) return toast(t('zustand.offline'));
  knopf.disabled = true;
  knopf.textContent = t('rettung.schreibt');
  const ok = await befehl(async () => { await app.mr.gcode('DX_REST_DATEI GUT=' + gut); return true; });
  const rest = ok && await warten(() => { const r = stand().rest; return r && r.gut === gut ? r : null; });
  knopf.disabled = false;
  knopf.textContent = t('rettung.rat_rest');
  if (!rest) return;
  if (!await frage(t('rettung.bett_leer', {n: gut}), {ja: t('rettung.ist_leer'), klasse: 'k-or'})) return;
  schliessen();
  drucken(rest.datei);
}

// Der Stand kommt über die Verbindung einen Moment nach der Antwort
function warten(holen, ms = 8000) {
  return new Promise(res => {
    const ende = Date.now() + ms;
    const schau = () => { const x = holen(); if (x || Date.now() > ende) res(x); else setTimeout(schau, 100); };
    schau();
  });
}

// Aus der Pause heraus: Druck beenden, Bett bleibt warm, dann retten
export async function ausPause() {
  if (app.alt) return toast(t('zustand.offline'));
  if (!await frage(t('rettung.aus_pause'), {ja: t('rettung.knopf'), klasse: 'k-or'})) return;
  await befehl(() => app.mr.gcode('DX_RETTEN'));
  if (await warten(angebot)) zeigen();
}
