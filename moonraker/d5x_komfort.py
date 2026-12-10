# DTC (5X) - Moonraker-Komponente "d5x_komfort" (Aufgaben 2.1 und 2.3)
#
#   E5   Meldungen: Klipper-Makro _D5X_NOTIFY -> Remote-Methode d5x_notify
#        -> Handy-Push (ntfy) + Websocket-Ereignis "notify_d5x_alert" fuer die
#        Slicer-Druckerzentrale (Ausrufezeichen) + Liste /server/d5x/alerts
#   E6   Fruehwarnung Spoolman: reicht die Spule je Kopf fuer die Datei?
#        Sonst Warnung + Vorschlag Ersatzkopf (gleiches Material/Farbe/Duese)
#   G1   Nochmal drucken: letzte Datei, gleiche Einstellungen, Bett-frei-Hinweis
#   G2   Vorheizen: sofort oder zu einer Uhrzeit, Temperaturen aus der Datei
#
# Einbau: Datei nach ~/moonraker/moonraker/components/d5x_komfort.py,
# in moonraker.conf Abschnitt [d5x_komfort] (siehe klipper/moonraker_d5x.conf).
# Die Rechenlogik steht in reinen Funktionen (pytest: tests/test_d5x_komfort.py).
# Lizenz: GNU GPL v3 (wie Moonraker).
from __future__ import annotations

import datetime as _dt
import json
import logging
import re
import time

LEVELS = {'info': 1, 'warn': 2, 'error': 3}
NTFY_PRIO = {'info': 2, 'warn': 3, 'error': 5}
NTFY_TAGS = {'info': 'information_source', 'warn': 'warning', 'error': 'rotating_light'}


# ====================================================================
# Reine Funktionen
# ====================================================================
def ntfy_request(base_url, topic, level, message, title='DTC (5X)', token=None, click=None):
    """(url, headers, body) fuer einen ntfy-Push (HTTP POST auf base/topic)."""
    url = base_url.rstrip('/') + '/' + topic.strip('/')
    headers = {'Title': title, 'Priority': str(NTFY_PRIO.get(level, 3)),
               'Tags': NTFY_TAGS.get(level, 'printer')}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if click:
        headers['Click'] = click
    return url, headers, message.encode('utf-8')


_FW_RE = re.compile(r'^;\s*(?:total\s+)?filament used \[g\]\s*=\s*(.+)$', re.I | re.M)
_FIRST_EXTR_RE = re.compile(r'^;\s*first_layer_temperature\s*=\s*(.+)$', re.I | re.M)
_BED_RE = re.compile(r'^;\s*(?:first_layer_bed_temperature|first_layer_bed_temp|bed_temperature)\s*=\s*(.+)$', re.I | re.M)
_CHAMBER_RE = re.compile(r'^;\s*(?:chamber_temperature|chamber_temperatures)\s*=\s*(.+)$', re.I | re.M)


def _nums(text):
    out = []
    for x in re.split(r'[,;]', text):
        x = x.strip()
        try:
            out.append(float(x))
        except ValueError:
            pass
    return out


def parse_gcode_header(text):
    """Werte aus dem Kopf/Fuss einer OrcaSlicer-Datei: Gramm je Werkzeug,
    Temperaturen der ersten Schicht (je Werkzeug), Bett, Kammer."""
    out = {}
    m = _FW_RE.findall(text)
    if m:
        out['filament_weights'] = _nums(m[-1])
    m = _FIRST_EXTR_RE.findall(text)
    if m:
        out['first_layer_extr_temps'] = _nums(m[-1])
    m = _BED_RE.findall(text)
    if m:
        v = _nums(m[-1])
        if v:
            out['first_layer_bed_temp'] = max(v)
    m = _CHAMBER_RE.findall(text)
    if m:
        v = _nums(m[-1])
        if v:
            out['chamber_temp'] = max(v)
    return out


def preheat_targets(meta, active_tool=None):
    """Temperaturen fuers Vorheizen aus den Datei-Metadaten (Moonraker oder parse_gcode_header)."""
    bed = meta.get('first_layer_bed_temp')
    ext = meta.get('first_layer_extr_temp')
    temps = meta.get('first_layer_extr_temps') or []
    weights = meta.get('filament_weights') or []
    if ext is None and temps:
        # erstes Werkzeug, das wirklich etwas druckt
        used = [i for i, w in enumerate(weights) if w > 0] or list(range(len(temps)))
        i = active_tool if active_tool is not None and active_tool < len(temps) else used[0]
        ext = temps[i] if i < len(temps) else temps[0]
    out = {}
    if bed:
        out['bed'] = float(bed)
    if ext:
        out['extruder'] = float(ext)
    if meta.get('chamber_temp'):
        out['chamber'] = float(meta['chamber_temp'])
    return out


def preheat_gcode(t, chamber_heater='chamber'):
    lines = []
    if 'bed' in t:
        lines.append('M140 S%.0f' % t['bed'])
    if 'chamber' in t:
        lines.append('SET_HEATER_TEMPERATURE HEATER=%s TARGET=%.0f' % (chamber_heater, t['chamber']))
    if 'extruder' in t:
        # Duese nur auf Standby (150 C): kein Ausfliessen, volle Temperatur macht PRINT_START
        lines.append('M104 S%.0f' % min(t['extruder'], 150.0))
    return '\n'.join(lines)


def seconds_until(at, now=None):
    """'HH:MM' (heute oder morgen) oder ISO-Zeitpunkt -> Sekunden ab jetzt."""
    now = now or _dt.datetime.now()
    if re.fullmatch(r'\d{1,2}:\d{2}', at.strip()):
        h, m = (int(x) for x in at.strip().split(':'))
        t = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if t <= now:
            t += _dt.timedelta(days=1)
    else:
        t = _dt.datetime.fromisoformat(at.strip())
    return max(0.0, (t - now).total_seconds())


def spool_check(weights, heads, remaining_g, remap=None, reserve_g=20.0, find_spare=None):
    """Fruehwarnung je logischem Werkzeug.
    weights: Gramm je Werkzeug aus der Datei; heads: Kopfdaten (material, color, nozzle, spool_id)
    remaining_g: Restgewicht je Kopf (None = unbekannt); remap: logisch -> physisch
    Rueckgabe: Liste dict(tool, head, need_g, remaining_g, ok, spare)"""
    remap = remap or list(range(len(heads)))
    out = []
    for t, need in enumerate(weights):
        if need <= 0 or t >= len(remap):
            continue
        h = remap[t]
        rem = remaining_g[h] if h < len(remaining_g) else None
        ok = None if rem is None else (rem - reserve_g) >= need
        spare = None
        if ok is False and find_spare is not None:
            empty = [False] * len(heads)
            spare = find_spare(h, heads, empty, blocked=(), remaining_g=remaining_g)
            if spare is not None and remaining_g[spare] is not None:
                if remaining_g[spare] + rem - 2 * reserve_g < need:
                    spare = None    # auch zusammen reicht es nicht
        out.append(dict(tool=t, head=h, need_g=round(need, 1),
                        remaining_g=None if rem is None else round(rem, 1), ok=ok, spare=spare))
    return out


def spool_messages(rows):
    msgs = []
    for r in rows:
        if r['ok'] is False:
            m = 'T%d braucht %.0f g, Spule hat noch %.0f g.' % (r['tool'], r['need_g'], r['remaining_g'])
            m += (' Ersatzkopf T%d steht bereit.' % r['spare']) if r['spare'] is not None else ' Kein Ersatzkopf: Spule tauschen.'
            msgs.append(m)
        elif r['ok'] is None:
            msgs.append('T%d: Restmenge unbekannt (keine Spoolman-Spule zugeordnet).' % r['tool'])
    return msgs


def spool_to_head_args(head, spool):
    """Spoolman-Spule (JSON) -> Klipper-Argumente fuer D5X_HEAD_SET / D5X_FW_WEITER"""
    # Aufgabe 15 (B1): Spoolman-Felder kommen von einem anderen Dienst im Netz. Nur sichere Zeichen
    # durchlassen, sonst koennte ein Zeilenumbruch im Materialnamen einen zweiten G-Code-Befehl anhaengen.
    fil = spool.get('filament') or {}
    mat = re.sub(r'[^A-Za-z0-9_+.\-]', '', (fil.get('material') or '').strip().replace(' ', '_'))[:20] or 'UNBEKANNT'
    col = (fil.get('color_hex') or '').strip().lstrip('#')[:6].upper()
    if not re.fullmatch(r'[0-9A-F]{6}', col):
        col = ''
    out = 'SPOOL=%d MATERIAL=%s' % (int(spool['id']), mat)
    if col:
        out += ' COLOR=%s' % col
    return out


def _find_spare_local(head, heads, empty, blocked=(), explicit=None, remaining_g=None):
    """Gleiche Regel wie d5x_ace.find_spare (Klipper-Seite), hier ohne Import."""
    def norm(c):
        return str(c or '').strip().lstrip('#').upper()[:6]
    h = heads[head]
    best = None
    for i, o in enumerate(heads):
        if i == head or empty[i] or i in blocked or not o.get('enabled', True):
            continue
        if (h.get('material') or '').upper() != (o.get('material') or '').upper() or not h.get('material'):
            continue
        if norm(h.get('color')) != norm(o.get('color')) or not norm(h.get('color')):
            continue
        try:
            if abs(float(h.get('nozzle')) - float(o.get('nozzle'))) > 0.01:
                continue
        except (TypeError, ValueError):
            continue
        r = remaining_g[i] if remaining_g and remaining_g[i] is not None else -1
        if best is None or r > best[0]:
            best = (r, i)
    return None if best is None else best[1]


# ====================================================================
# Moonraker-Komponente
# ====================================================================
class D5xKomfort:
    def __init__(self, config):
        self.server = config.get_server()
        self.ntfy_url = config.get('ntfy_url', 'https://ntfy.sh')
        self.ntfy_topic = config.get('ntfy_topic', '')
        self.ntfy_token = config.get('ntfy_token', None)
        self.ntfy_min = config.get('ntfy_min_level', 'warn')
        self.click_url = config.get('click_url', None)
        self.spoolman_url = config.get('spoolman_url', '')
        self.reserve_g = config.getfloat('spool_reserve_g', 20.0)
        self.chamber_heater = config.get('chamber_heater', 'chamber')
        self.snapshot_url = config.get('bed_snapshot_url', '/webcam/?action=snapshot')
        self.alerts = []
        self.last_file = None
        self.preheat_handle = None
        self.preheat_job = None
        from ..common import RequestType  # Moonraker >= 0.8
        R = RequestType
        for path, rt, fn in (
                ('/server/d5x/notify', R.POST, self._h_notify),
                ('/server/d5x/alerts', R.GET | R.DELETE, self._h_alerts),
                ('/server/d5x/spoolcheck', R.GET, self._h_spoolcheck),
                ('/server/d5x/reprint', R.GET | R.POST, self._h_reprint),
                ('/server/d5x/preheat', R.GET | R.POST | R.DELETE, self._h_preheat),
                ('/server/d5x/head_spool', R.POST, self._h_head_spool),
        ):
            self.server.register_endpoint(path, rt, fn)
        self.server.register_remote_method('d5x_notify', self._remote_notify)
        self.server.register_remote_method('d5x_preheat', self._remote_preheat)
        self.server.register_notification('d5x:alert')
        self.server.register_notification('d5x:spool_warning')
        self.server.register_event_handler('job_state:started', self._on_started)
        for ev in ('job_state:complete', 'job_state:cancelled', 'job_state:error'):
            self.server.register_event_handler(ev, self._on_finished)

    # ------------------------------------------------ Meldungen
    def _remote_notify(self, level='info', message='', **kw):
        self.server.get_event_loop().create_task(self.notify(level, message))

    async def notify(self, level, message):
        level = level if level in LEVELS else 'info'
        a = {'time': time.time(), 'level': level, 'message': message}
        self.alerts = (self.alerts + [a])[-50:]
        self.server.send_event('d5x:alert', a)
        if self.ntfy_topic and LEVELS[level] >= LEVELS.get(self.ntfy_min, 2):
            url, headers, body = ntfy_request(self.ntfy_url, self.ntfy_topic, level, message,
                                              token=self.ntfy_token, click=self.click_url)
            try:
                client = self.server.lookup_component('http_client')
                await client.request('POST', url, body=body, headers=headers, attempts=2)
            except Exception:
                logging.exception('d5x_komfort: ntfy fehlgeschlagen')
        return a

    async def _h_notify(self, web_request):
        a = await self.notify(web_request.get_str('level', 'info'), web_request.get_str('message'))
        return {'alert': a}

    async def _h_alerts(self, web_request):
        if web_request.get_request_type().name == 'DELETE':
            self.alerts = []
        return {'alerts': self.alerts}

    # ------------------------------------------------ Spoolman
    async def _head_state(self):
        kapis = self.server.lookup_component('klippy_apis')
        st = await kapis.query_objects({'d5x_ace': ['heads', 'remap', 'empty']})
        return st.get('d5x_ace', {})

    async def _remaining(self, heads):
        out = []
        client = self.server.lookup_component('http_client')
        for h in heads:
            sid = h.get('spool_id')
            if not sid or not self.spoolman_url:
                out.append(None)
                continue
            try:
                resp = await client.get('%s/api/v1/spool/%d' % (self.spoolman_url.rstrip('/'), int(sid)))
                out.append(float(resp.json().get('remaining_weight')))
            except Exception:
                out.append(None)
        return out

    async def _meta(self, filename):
        fm = self.server.lookup_component('file_manager')
        md = dict(fm.get_file_metadata(filename) or {})
        if not md.get('filament_weights') or not md.get('first_layer_extr_temps'):
            try:
                path = fm.get_full_path('gcodes', filename)
                with open(path, 'r', errors='ignore') as f:
                    head = f.read(200000)
                    f.seek(0, 2)
                    size = f.tell()
                    f.seek(max(0, size - 200000))
                    tail = f.read()
                parsed = parse_gcode_header(head + '\n' + tail)
                for k, v in parsed.items():
                    md.setdefault(k, v)
            except Exception:
                logging.exception('d5x_komfort: Kopf von %s nicht lesbar', filename)
        return md

    async def check_spools(self, filename):
        md = await self._meta(filename)
        st = await self._head_state()
        heads = st.get('heads', [])
        rows = spool_check(md.get('filament_weights', []), heads, await self._remaining(heads),
                           st.get('remap'), self.reserve_g, _find_spare_local)
        msgs = spool_messages(rows)
        if any(r['ok'] is False for r in rows):
            self.server.send_event('d5x:spool_warning', {'filename': filename, 'rows': rows})
            await self.notify('warn', 'Spulen-Check %s: %s' % (filename, ' '.join(m for m in msgs if 'braucht' in m)))
        return {'filename': filename, 'rows': rows, 'messages': msgs}

    async def _h_spoolcheck(self, web_request):
        return await self.check_spools(web_request.get_str('filename'))

    async def _on_started(self, prev_stats, new_stats):
        fn = new_stats.get('filename')
        if fn:
            self.last_file = fn
            try:
                await self.check_spools(fn)
            except Exception:
                logging.exception('d5x_komfort: Spulen-Check fehlgeschlagen')

    async def _on_finished(self, prev_stats, new_stats):
        fn = new_stats.get('filename')
        if fn:
            self.last_file = fn

    async def _h_head_spool(self, web_request):
        """Spoolman-Spule einem Kopf zuordnen (G3 Schritt SPOOLMAN, oder jederzeit)."""
        head = int(web_request.get_float('head'))
        sid = int(web_request.get_float('spool_id'))
        client = self.server.lookup_component('http_client')
        resp = await client.get('%s/api/v1/spool/%d' % (self.spoolman_url.rstrip('/'), sid))
        args = spool_to_head_args(head, resp.json())
        kapis = self.server.lookup_component('klippy_apis')
        st = await kapis.query_objects({'d5x_filament_wechsel': ['state', 'head']})
        fw = st.get('d5x_filament_wechsel', {})
        if fw.get('state') == 'SPOOLMAN' and fw.get('head') == head:
            await kapis.run_gcode('D5X_FW_WEITER ' + args)
        else:
            await kapis.run_gcode('D5X_HEAD_SET HEAD=%d %s' % (head, args))
        return {'head': head, 'args': args}

    # ------------------------------------------------ G1 Nochmal drucken
    async def _h_reprint(self, web_request):
        fn = web_request.get_str('filename', self.last_file)
        if not fn:
            raise self.server.error('Keine letzte Datei bekannt', 404)
        if web_request.get_request_type().name == 'GET':
            return {'filename': fn, 'snapshot_url': self.snapshot_url,
                    'hinweis': 'Ist das Bett frei? Bild pruefen und bestaetigen.'}
        if not web_request.get_boolean('bed_clear', False):
            return {'started': False, 'filename': fn, 'snapshot_url': self.snapshot_url,
                    'hinweis': 'Bett frei bestaetigen (bed_clear=true).'}
        kapis = self.server.lookup_component('klippy_apis')
        await kapis.start_print(fn)
        return {'started': True, 'filename': fn}

    # ------------------------------------------------ G2 Vorheizen
    async def _h_preheat(self, web_request):
        rt = web_request.get_request_type().name
        if rt == 'GET':
            return {'job': self.preheat_job}
        if rt == 'DELETE':
            await self.preheat(cancel=True)
            return {'job': None}
        over = {}
        for k in ('bed', 'extruder', 'chamber'):
            v = web_request.get_float(k, None)
            if v is not None:
                over[k] = v
        job = await self.preheat(web_request.get_str('filename', None), web_request.get_str('at', None), False, over)
        return {'job': job}

    def _remote_preheat(self, filename='', at='', cancel=False, **kw):
        self.server.get_event_loop().create_task(self.preheat(filename or None, at or None, cancel))

    async def preheat(self, filename=None, at=None, cancel=False, override=None):
        if self.preheat_handle is not None:
            self.preheat_handle.cancel()
            self.preheat_handle = None
        if cancel:
            self.preheat_job = None
            return None
        fn = filename or self.last_file
        md = await self._meta(fn) if fn else {}
        t = preheat_targets(md)
        t.update(override or {})
        delay = seconds_until(at) if at else 0.0
        self.preheat_job = {'filename': fn, 'targets': t, 'start': time.time() + delay}
        if delay <= 0:
            await self._do_preheat(t)
        else:
            self.preheat_handle = self.server.get_event_loop().delay_callback(delay, self._do_preheat, t)
        return self.preheat_job

    async def _do_preheat(self, t):
        kapis = self.server.lookup_component('klippy_apis')
        await kapis.run_gcode(preheat_gcode(t, self.chamber_heater))
        self.preheat_handle = None
        await self.notify('info', 'Vorheizen gestartet: ' + json.dumps(t))


def load_component(config):
    return D5xKomfort(config)
