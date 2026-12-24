# DTC (5X) - Moonraker-Komponente: Flugschreiber
#
# Waehrend eines Drucks liegen immer die letzten `seconds` Sekunden im Speicher: Kopfposition, Werkzeug,
# Temperaturen, Schicht, Kraft (nur wenn Klipper eine Waage meldet), Meldungen der Fehlererkennung und
# Kamerabilder. Bei Fehler, Klipper-Abschaltung, Abbruch oder Pause wird das als "Flug" gespeichert:
#   <data_path>/d5x_flug/<Zeit>/daten.json und bilder/<Kamera>_<nr>.jpg
# Alle Werte und Bilder tragen dieselbe Zeit t in Sekunden bis zum Halt (negativ = davor).
# Klipper kann selbst ausloesen: {action_call_remote_method("d5x_flug_ausloesen", grund="...")}
# Der Anstoss-Waechter (Klipper-Modul d5x_anstoss) meldet einen Stoss mit d5x_flug_stoss: gespeichert wird kurz danach,
# damit auch Bilder von nach dem Stoss dabei sind. Der Druck und die Aufzeichnung laufen weiter.
# Installation: moonraker/components/d5x_flug.py, Abschnitt [d5x_flug]
# Copyright (C) 2026  DTC (5X) - GPL-3.0
import asyncio
import collections
import datetime
import json
import logging
import re
import shutil
import statistics
import time
from pathlib import Path

ID = re.compile(r'^\d{8}-\d{6}(-\d+)?$')
FEHLER_ZEILE = 'Fehlererkennung: '
NACH_DEM_STOSS = 1.0  # s, dann erst speichern


def parse_cameras(text):
    """'K1=http://.../snapshot, K2=...' -> dict"""
    out = {}
    for part in (text or '').replace('\n', ',').split(','):
        if '=' in part:
            k, v = part.split('=', 1)
            k = ''.join(ch for ch in k.strip().upper() if ch.isalnum())
            if k:
                out[k] = v.strip()
    return out


def runde(v, n=1):
    return None if v is None else round(float(v), n)


def probe(t, status):
    """Eine Messzeile aus den Klipper-Objekten. Was Klipper nicht meldet, bleibt None."""
    bewegung = status.get('motion_report') or {}
    pos = bewegung.get('live_position') or (status.get('toolhead') or {}).get('position') or [None] * 3
    name = (status.get('toolhead') or {}).get('extruder') or 'extruder'
    kopf = (status.get('d5x_ace') or {}).get('active_head')
    if kopf is None:
        kopf = int(name[8:] or 0) if name.startswith('extruder') else None
    duese = status.get(name) or {}
    druck = status.get('print_stats') or {}
    alarm = (status.get('d5x_fehlererkennung') or {}).get('alarm') or {}
    return {'t': t, 'x': runde(pos[0], 2), 'y': runde(pos[1], 2), 'z': runde(pos[2], 2), 'werkzeug': kopf,
            'duese': runde(duese.get('temperature'), 1), 'soll': runde(duese.get('target'), 1),
            'bett': runde((status.get('heater_bed') or {}).get('temperature'), 1),
            'schicht': (druck.get('info') or {}).get('current_layer'),
            'tempo': runde(bewegung.get('live_velocity'), 1),
            'kraft': runde((status.get('load_cell_probe') or status.get('load_cell') or {}).get('force_g'), 1),
            'alarm': sorted(c for c, an in alarm.items() if an)}


def anstoss(proben, meldungen, sprung_g=50.0):
    """Wo es anfing: (t, Quelle) oder None. Nur aus Messwerten, nichts wird geschaetzt.
    1. Kraftsprung gegen den Median des ersten Drittels, 2. erster Alarm, 3. erste Meldung der Fehlererkennung."""
    kraefte = [(p['t'], p['kraft']) for p in proben if p['kraft'] is not None]
    if len(kraefte) >= 30:
        anfang = [k for _, k in kraefte[:len(kraefte) // 3]]
        mitte = statistics.median(anfang)
        grenze = max(sprung_g, 6 * statistics.median(abs(k - mitte) for k in anfang))
        for t, k in kraefte:
            if abs(k - mitte) > grenze:
                return t, 'Kraftsprung'
    for p in proben:
        if p['alarm']:
            return p['t'], 'Alarm ' + '+'.join(p['alarm'])
    if meldungen:
        return meldungen[0]['t'], 'Meldung der Fehlererkennung'
    return None


def grund_text(art, status_text, meldungen):
    if meldungen and art != 'stoss':
        return meldungen[-1]['text']
    if status_text:
        return status_text
    return {'error': 'Fehler', 'shutdown': 'Klipper hat abgeschaltet', 'cancelled': 'Abbruch',
            'paused': 'Pause', 'hand': 'Von Hand gespeichert', 'stoss': 'Stoß gespürt'}.get(art, art)


def aufraeumen(ordner, behalten):
    """Aeltere Fluege loeschen. Blosse Pausen und Stoesse gehen zuerst, damit sie keinen Fehler verdraengen."""
    fluege = []
    for d in sorted(Path(ordner).iterdir()):
        if d.is_dir() and ID.match(d.name):
            try:
                art = json.loads((d / 'daten.json').read_text())['art']
            except (OSError, ValueError, KeyError):
                art = ''
            fluege.append((art not in ('paused', 'stoss', ''), d.name, d))
    fluege.sort()
    for _, _, d in fluege[:max(0, len(fluege) - behalten)]:
        shutil.rmtree(d, ignore_errors=True)


def schreiben(ordner, kopf, proben, bilder, meldungen, ende, behalten):
    """Puffer -> Ordner. ende: Zeit des Halts auf der Uhr der Puffer."""
    basis = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    ziel, nr = Path(ordner) / basis, 2
    while ziel.exists():
        ziel, nr = Path(ordner) / ('%s-%d' % (basis, nr)), nr + 1
    (ziel / 'bilder').mkdir(parents=True)

    def rel(t):
        return round(t - ende, 2)

    proben = [dict(p, t=rel(p['t'])) for p in proben]
    meldungen = [dict(m, t=rel(m['t'])) for m in meldungen]
    listen = collections.defaultdict(list)
    for i, (t, cam, daten) in enumerate(bilder):
        datei = 'bilder/%s_%04d.jpg' % (cam, i)
        (ziel / datei).write_bytes(daten)
        listen[cam].append([rel(t), datei])
    start = kopf.pop('stoss_t', None)
    start = (rel(start), 'Anstoß-Wächter') if start is not None else anstoss(proben, meldungen)
    kopf = dict(kopf, id=ziel.name, grund=grund_text(kopf['art'], kopf.pop('status_text', ''), meldungen),
                anstoss=start and {'t': start[0], 'quelle': start[1]},
                von=min([p['t'] for p in proben] + [b[0] for liste in listen.values() for b in liste] + [0]),
                schicht=next((p['schicht'] for p in reversed(proben) if p['schicht'] is not None), None))
    (ziel / 'daten.json').write_text(json.dumps(dict(kopf, proben=proben, bilder=listen, meldungen=meldungen)))
    aufraeumen(ordner, behalten)
    return kopf


class D5xFlug:
    def __init__(self, config):
        self.server = config.get_server()
        self.cameras = parse_cameras(config.get(
            'cameras', 'K1=http://127.0.0.1/webcam/?action=snapshot, K2=http://127.0.0.1/webcam2/?action=snapshot'))
        self.seconds = config.getfloat('seconds', 120., above=1.)
        self.data_hz = config.getfloat('data_hz', 10., above=0.)
        self.image_hz = config.getfloat('image_hz', 2., above=0.)
        self.keep = config.getint('keep', 5, minval=1)
        pfad = config.get('path', None) or str(Path(self.server.get_app_args()['data_path']) / 'd5x_flug')
        self.path = Path(pfad).expanduser()
        self.path.mkdir(parents=True, exist_ok=True)
        self.proben, self.bilder, self.meldungen = collections.deque(), collections.deque(), collections.deque()
        self.objekte, self.datei, self.running, self.runde = None, '', False, 0
        self.server.lookup_component('file_manager').register_directory('d5x_flug', str(self.path))
        self.server.register_event_handler('job_state:started', self._on_start)
        self.server.register_event_handler('job_state:resumed', self._on_start)
        self.server.register_event_handler('job_state:complete', self._on_complete)
        for art in ('paused', 'cancelled', 'error'):
            self.server.register_event_handler('job_state:' + art, self._halt_handler(art))
        self.server.register_event_handler('server:klippy_shutdown', self._on_shutdown)
        self.server.register_event_handler('server:gcode_response', self._on_gcode)
        self.server.register_endpoint('/server/d5x/flug', ['GET'], self._liste)
        self.server.register_endpoint('/server/d5x/flug/ausloesen', ['POST'], self._ausloesen)
        self.server.register_notification('d5x_flug:gespeichert', 'd5x_flug_gespeichert')
        self.server.register_remote_method('d5x_flug_ausloesen', self._remote)
        self.server.register_remote_method('d5x_flug_stoss', self._stoss)

    # ---------- Aufzeichnen ----------
    def _now(self):
        return time.monotonic()

    def _trim(self, jetzt):
        for puffer, zeit in ((self.proben, lambda e: e['t']), (self.bilder, lambda e: e[0]),
                             (self.meldungen, lambda e: e['t'])):
            while puffer and zeit(puffer[0]) < jetzt - self.seconds:
                puffer.popleft()

    async def _on_start(self, *args):
        if self.running:
            return
        self.running, self.objekte = True, None
        self.runde += 1
        self.datei = (args[-1] or {}).get('filename', self.datei) if args else self.datei
        loop = self.server.get_event_loop()
        loop.register_callback(self._schleife, self.data_hz, self.sample_once, self.runde)
        for cam, url in self.cameras.items():
            loop.register_callback(self._schleife, self.image_hz, self._bild_fn(cam, url), self.runde)

    async def _schleife(self, hz, arbeit, runde):
        while self.running and runde == self.runde:
            start = self._now()
            try:
                await arbeit()
            except Exception:
                logging.debug('d5x_flug: Messung ausgefallen', exc_info=True)
            await asyncio.sleep(max(0.02, 1. / hz - (self._now() - start)))

    async def sample_once(self):
        kapis = self.server.lookup_component('klippy_apis')
        if self.objekte is None:
            da = await kapis.get_object_list()
            gesucht = ('motion_report', 'toolhead', 'heater_bed', 'print_stats', 'd5x_ace', 'd5x_fehlererkennung',
                       'load_cell', 'load_cell_probe')
            self.objekte = {n: None for n in da if n in gesucht or re.match(r'^extruder\d*$', n)}
        status = await kapis.query_objects(self.objekte)
        if not self.running:
            return
        jetzt = self._now()
        self.datei = (status.get('print_stats') or {}).get('filename') or self.datei
        self.proben.append(probe(jetzt, status))
        self._trim(jetzt)

    def _bild_fn(self, cam, url):
        async def holen():
            client = self.server.lookup_component('http_client')
            jetzt = self._now()
            antwort = await client.get(url, connect_timeout=1., request_timeout=2., enable_cache=False)
            if self.running and not antwort.has_error():
                self.bilder.append((jetzt, cam, antwort.content))
                self._trim(self._now())
        return holen

    def _on_gcode(self, zeile):
        if self.running and FEHLER_ZEILE in zeile:
            text = zeile[zeile.index(FEHLER_ZEILE):].strip().rstrip('"')
            self.meldungen.append({'t': self._now(), 'text': text})

    # ---------- Halt ----------
    def _leeren(self):
        self.proben.clear()
        self.bilder.clear()
        self.meldungen.clear()

    async def _on_complete(self, *args):
        self.running = False
        self._leeren()

    def _halt_handler(self, art):
        async def halt(*args):
            neu = (args[-1] or {}) if args else {}
            await self.speichern(art, neu.get('message', ''))
        return halt

    async def _on_shutdown(self, *args):
        if self.running:
            await self.speichern('shutdown', '')

    async def speichern(self, art, status_text='', weiter=False, **mehr):
        if not self.proben and not self.bilder:
            self.running = weiter and self.running
            return None
        ende = self._now()
        inhalt = list(self.proben), list(self.bilder), list(self.meldungen)
        if not weiter:
            self.running = False
            self._leeren()
        kopf = {'art': art, 'status_text': status_text, 'datei': self.datei,
                'zeit': datetime.datetime.now().astimezone().isoformat(timespec='seconds'), **mehr}
        kopf = await self.server.get_event_loop().run_in_thread(
            schreiben, self.path, kopf, *inhalt, ende, self.keep)
        logging.info('d5x_flug: Flug %s gespeichert (%s)', kopf['id'], art)
        self.server.send_event('d5x_flug:gespeichert', kopf)
        return kopf

    async def _remote(self, grund=''):
        await self.speichern('hand', grund, weiter=True)

    async def _stoss(self, grund='', vor_s=0., kraft_g=None):
        t = self._now() - float(vor_s)
        await asyncio.sleep(NACH_DEM_STOSS)
        await self.speichern('stoss', grund, weiter=True, stoss_t=t, kraft_g=kraft_g)

    async def _ausloesen(self, web_request):
        kopf = await self.speichern('hand', web_request.get_str('grund', ''), weiter=True)
        return {'flug': kopf}

    async def _liste(self, web_request):
        def lesen():
            fluege = []
            for d in sorted(self.path.iterdir(), reverse=True):
                if d.is_dir() and ID.match(d.name):
                    try:
                        daten = json.loads((d / 'daten.json').read_text())
                    except (OSError, ValueError):
                        continue
                    fluege.append({k: v for k, v in daten.items() if k not in ('proben', 'bilder', 'meldungen')})
            return fluege
        return {'fluege': await self.server.get_event_loop().run_in_thread(lesen)}


def load_component(config):
    return D5xFlug(config)
