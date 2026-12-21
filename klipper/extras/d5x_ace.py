# DTC (5X) - Anbindung von 2 x Anycubic ACE 2 Pro an 10 Werkzeug-Docks T0..T9 (Kalico/Klipper)
#
# Abschnitt in printer.cfg: [d5x_ace]   (siehe klipper/d5x_ace.cfg)
#
# Aufbau
#   - Geraeteprotokoll: unveraenderter ACE-2-Codec aus multiACE+ 1.99
#     (d5x_multiace/, GPL-3.0). Das D5X-Modul spricht nur dessen
#     "Host-Vokabular" (get_status, feed_filament, start_feed_assist ...).
#   - Transport: echte Schnittstelle (pyserial, nicht blockierend) oder die
#     virtuelle ACE aus d5x_ace_mock.py (backend: mock).
#   - Feste Zuordnung: jedes der 8 Faecher versorgt fest ein Werkzeug (T0..T3, T6..T9).
#     10 Docks, Belegung fest (Tom 15.12.2026): T0 0,25 / T1-T3 0,5 / T4 leer / T5 Stift / T6-T8 0,5 / T9 1,0;
#     die 8 Duesen haengen an den 8 ACE-Faechern. Werkzeuge ohne Fach ('-' in head_lanes): T4 (leer) und T5 (Stift).
#     Sie melden nie 'Fach leer'; nur der Kopfsensor
#     (D5X_RUNOUT) wirkt. Anzahl Werkzeuge = Zahl der Eintraege in head_lanes.
#   - Runout: Ersatzkopf (gleiches Material, gleiche Farbe, gleiche Duese)
#     -> sofort wechseln und weiterdrucken; sonst Pause + Park (Makro
#     D5X_PAUSE_PARK), nach 2 min Heizungen runter (Makro, delayed_gcode),
#     Meldung (Druckerzentrale "!" ueber den Status, Handy ueber ntfy).
#
# Die Entscheidungslogik steht in reinen Funktionen (find_spare, apply_swap,
# lane_events) und ist mit pytest geprueft (tests/test_d5x_ace.py).
#
# Lizenz: GNU GPL v3 (wie Klipper/Kalico und multiACE+).
import json
import logging
import os

try:
    from .d5x_multiace import ace_protocol_v2 as PV2
    from . import d5x_ace_mock as MOCK
except ImportError:  # pytest ausserhalb des Klipper-Pakets
    from d5x_multiace import ace_protocol_v2 as PV2
    import d5x_ace_mock as MOCK

N_HEADS = 10          # Standard: 10 Docks (CAD v18); tatsaechlich = Eintraege in head_lanes
DEFAULT_LANES = '0:0, 0:1, 0:2, 0:3, -, -, 1:0, 1:1, 1:2, 1:3'
DEFAULT_NOZZLES = '0.25, 0.5, 0.5, 0.5, 0, 0, 0.5, 0.5, 0.5, 1.0'
DEFAULT_PEN_TOOL = 5
DEFAULT_EMPTY_TOOLS = '4'
STATE_VERSION = 4     # 15.12.2026: T0-T3 / T6-T9 an ACE 1 / 2
ERROR_STATES = ('feed_error', 'rollback_error', 'assist_error',
                'preload_error', 'stuck_error', 'tangled_error', 'motor_error')


# ====================================================================
# Reine Logik (ohne Klipper, mit pytest geprueft)
# ====================================================================
def norm_color(c):
    """'#ff0000', 'FF0000', (255,0,0) -> 'FF0000'; leer -> ''"""
    if c is None:
        return ''
    if isinstance(c, (list, tuple)):
        return '%02X%02X%02X' % tuple(int(x) & 0xFF for x in c[:3])
    c = str(c).strip().lstrip('#').upper()
    return c[:6] if len(c) >= 6 else c


def same_filament(a, b, nozzle_tol=0.01, any_color=False):
    """a, b: dict(material, color, nozzle). Alles muss bekannt und gleich sein.
    any_color: Farbe darf abweichen (Wahl 18.12., Frage 4 C: nur wenn fuer den Kopf so eingestellt, z. B. Infill)."""
    ma, mb = (a.get('material') or '').strip().upper(), (b.get('material') or '').strip().upper()
    ca, cb = norm_color(a.get('color')), norm_color(b.get('color'))
    if not ma or ma != mb:
        return False
    if not any_color and (not ca or ca != cb):
        return False
    try:
        return abs(float(a.get('nozzle')) - float(b.get('nozzle'))) <= nozzle_tol
    except (TypeError, ValueError):
        return False


def find_spare(head, heads, empty, blocked=(), explicit=None, remaining_g=None, any_color=False):
    """Ersatzkopf fuer 'head' suchen.

    heads:     Liste dict(material, color, nozzle, enabled, spare) je Kopf
    empty:     Liste bool je Kopf (Fach leer)
    blocked:   Koepfe, die nicht in Frage kommen (z. B. schon Runout)
    explicit:  Liste fester Ersatzkoepfe (aus Config/Slicer) oder None = auto
    remaining_g: optionale Restmenge je Kopf (Spoolman); groesste zuerst
    any_color: Farbe darf abweichen (Kopf-Einstellung spare='farbe' wirkt genauso), Material und Duese nicht
    Rueckgabe: Kopfnummer oder None.
    """
    h = heads[head]
    if h.get('spare') == 'none':
        return None
    any_color = any_color or h.get('spare') == 'farbe'
    cands = []
    order = explicit if explicit else [i for i in range(len(heads)) if i != head]
    for i in order:
        if i == head or i < 0 or i >= len(heads) or empty[i] or i in blocked:
            continue
        if not heads[i].get('enabled', True):
            continue
        if not same_filament(h, heads[i], any_color=any_color):
            continue
        cands.append(i)
    if not cands:
        return None
    if explicit or not remaining_g:
        return cands[0]
    return max(cands, key=lambda i: (remaining_g[i] if remaining_g[i] is not None else -1, -i))


def apply_swap(remap, from_p, to_p):
    """Alle logischen Werkzeuge, die auf den physischen Kopf from_p zeigen,
    auf to_p umlegen. Gibt die neue Liste und die betroffenen Werkzeuge zurueck."""
    new = list(remap)
    moved = [l for l, p in enumerate(remap) if p == from_p]
    for l in moved:
        new[l] = to_p
    return new, moved


def lane_events(prev, now):
    """prev/now: dict(present, state) je Kopf. Ereignisse: ('empty', h),
    ('refill', h), ('error', h, state)."""
    ev = []
    for h in range(len(now)):
        p, n = prev[h], now[h]
        if p is None or n is None:
            continue
        if p['present'] and not n['present']:
            ev.append(('empty', h))
        elif not p['present'] and n['present']:
            ev.append(('refill', h))
        if n['state'] in ERROR_STATES and p['state'] != n['state']:
            ev.append(('error', h, n['state']))
    return ev


def parse_lane_map(text):
    """'-, 0:0, 0:1, ..., 1:3, -' -> [None, (unit, slot), ...]; '-' = Werkzeug ohne ACE-Fach"""
    out = []
    for part in text.replace('\n', ',').split(','):
        part = part.strip()
        if not part:
            continue
        if part in ('-', 'none', 'kein'):
            out.append(None)
            continue
        u, s = part.split(':')
        out.append((int(u), int(s)))
    return out


def migrate_heads(d, n):
    """Keep spool data with its ACE lane. Discard old nozzle sizes and non-printing docks."""
    heads = list(d.get('heads', []))
    ver = d.get('version', 1)
    if n == 10 and ver in (1, 2, 3):
        start = 1 if ver == 2 else 0
        result = [None] * n
        for lane, data in enumerate(heads[start:start + 8]):
            if data:
                item = dict(data)
                item.pop('nozzle', None)
                result[lane if lane < 4 else lane + 2] = item
        return result
    return heads[:n]


# ====================================================================
# Verbindung zu einem Geraet (Codec aus multiACE+)
# ====================================================================
class Ace2Link(object):
    def __init__(self, transport, name='ace0'):
        self.t = transport
        self.name = name
        self.codec = PV2.AceProtocolV2()
        self.buf = bytearray()
        self.seq = 0
        self.status = None          # letzte get_status-Antwort (result)
        self.info = None
        self.pending = {}           # seq -> method
        self.last_reply = None
        self.errors = []            # Antworten mit code != 0
        self.rx_frames = 0          # Aufgabe 5: empfangene Rahmen (Zeitueberschreitung erkennen)

    def request(self, method, params=None):
        self.seq = (self.seq + 1) & 0xFFFF or 1
        req = {'id': self.seq, 'method': method, 'params': params or {}}
        self.t.write(self.codec.encode_request(req))
        self.pending[self.seq] = method
        return self.seq

    def poll(self):
        n = self.t.in_waiting
        if n:
            self.buf.extend(self.t.read(n))
        for r in self.codec.decode_frames(self.buf):
            self.rx_frames += 1
            method = self.pending.pop(r.get('id'), None)
            self.last_reply = r
            if method == 'get_status' and r.get('code', 0) == 0:
                self.status = r.get('result') or {}
            elif method == 'get_info':
                self.info = r.get('result')
            if r.get('code', 0) != 0:
                self.errors.append((method, r.get('code'), r.get('msg')))
        return self.status

    def slot(self, i):
        if not self.status:
            return None
        s = self.status['slots'][i]
        return {'present': s.get('status') != 'empty',
                'state': s.get('slot_status', 'unknown')}

    # Host-Vokabular (wie multiACE+)
    def get_status(self):
        return self.request('get_status')

    def feed(self, slot, length, speed):
        return self.request('feed_filament', {'index': slot, 'length': int(length), 'speed': int(speed)})

    def retract(self, slot, length, speed):
        return self.request('unwind_filament', {'index': slot, 'length': int(length), 'speed': int(speed)})

    def stop(self, slot):
        return self.request('stop_feed_filament', {'index': slot})

    def assist_on(self, slot, speed):
        return self.request('start_feed_assist', {'index': slot, 'speed': int(speed)})

    def assist_off(self, slot):
        return self.request('stop_feed_assist', {'index': slot})

    def dry(self, temp, minutes):
        return self.request('drying', {'temp': int(temp), 'duration': int(minutes)})

    def dry_stop(self):
        return self.request('drying_stop')


def open_serial(path):
    import serial
    return serial.Serial(port=path, baudrate=PV2.AceProtocolV2.DEFAULT_BAUD,
                         timeout=0, write_timeout=0.05)


# ====================================================================
# Klipper-Objekt [d5x_ace]
# ====================================================================
class D5xAce(object):
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object('gcode')
        self.backend = config.getchoice('backend', {'mock': 'mock', 'ace2': 'ace2'}, 'mock')
        self.units = config.getint('units', 2, minval=1, maxval=4)
        self.lanes = parse_lane_map(config.get('head_lanes', DEFAULT_LANES))
        self.n = len(self.lanes)
        if not 1 <= self.n <= 16:
            raise config.error('head_lanes: 1 bis 16 Eintraege')
        belegt = [l for l in self.lanes if l is not None]
        if len(set(belegt)) != len(belegt):
            raise config.error('head_lanes: ein ACE-Fach ist zwei Werkzeugen zugeordnet')
        nozzles = [float(x) for x in config.get('head_nozzles', DEFAULT_NOZZLES).split(',')]
        if len(nozzles) != self.n:
            raise config.error('head_nozzles braucht genau %d Werte (wie head_lanes)' % self.n)
        # Belegung (Tom 15.12.2026): pen_tool = Stift (keine Duese, keine Heizung), empty_tools = Docks ohne Werkzeug
        self.pen_tool = config.getint('pen_tool', DEFAULT_PEN_TOOL, minval=-1, maxval=self.n - 1)
        self.empty_tools = [int(x.strip().lstrip('Tt')) for x in config.get('empty_tools', DEFAULT_EMPTY_TOOLS).split(',') if x.strip()]
        for e in self.empty_tools + ([self.pen_tool] if self.pen_tool >= 0 else []):
            if not 0 <= e < self.n:
                raise config.error('pen_tool/empty_tools: T%d gibt es nicht' % e)
            if self.lanes[e] is not None:
                raise config.error('pen_tool/empty_tools: T%d hat ein ACE-Fach (head_lanes)' % e)
        self.serials = [s.strip() for s in config.get('serials', '').split(',') if s.strip()]
        if self.backend != 'mock' and self.units > 1 and len(self.serials) < self.units:
            # Aufgabe 15 (B5): ohne feste Pfade entscheidet die USB-Buchse, welche ACE "1" ist.
            # Steckt man um, bekommen T0-T3 die Spulen von T6-T9.
            logging.warning('d5x_ace: serials fehlt - Reihenfolge der ACE haengt von den USB-Buchsen ab')
        self.spare_enable = config.getboolean('spare_enable', True)
        self.runout_extra_mm = config.getfloat('runout_extra_mm', 0.0, minval=0.0)
        self.poll_interval = config.getfloat('poll_interval', 0.5, above=0.05)
        # Aufgabe 5 (VM-Test): antwortet eine ACE so lange nicht (USB da, Geraet haengt), gilt sie als getrennt.
        # Vorher blieb sie "verbunden" mit altem Zustand, und offene Anfragen sammelten sich an. 0 = aus.
        self.reply_timeout = config.getfloat('reply_timeout', 3.0, minval=0.0)
        self.assist_speed = config.getint('assist_speed', 50, minval=1)
        self.feed_speed = config.getint('feed_speed', 50, minval=1)
        self.park_retract_mm = config.getfloat('park_retract_mm', 0.0, minval=0.0)
        self.pause_macro = config.get('pause_macro', 'D5X_PAUSE_PARK')
        self.swap_macro = config.get('swap_macro', '_D5X_RUNOUT_SWAP')
        self.notify_macro = config.get('notify_macro', '_D5X_NOTIFY')
        self.state_file = os.path.expanduser(config.get(
            'state_file', '~/printer_data/config/d5x_heads.json'))
        # Zustand
        self.heads = [dict(material='', color='', nozzle=nozzles[i], spool_id=None,
                           enabled=True, spare='auto') for i in range(self.n)]
        self.explicit_spares = {}       # Kopf -> [Ersatzkoepfe]
        for i in range(self.n):
            v = config.get('spare_T%d' % i, '')
            if v.strip():
                self.explicit_spares[i] = [int(x.strip().lstrip('Tt')) for x in v.split(',') if x.strip()]
        # Wahl 18.12. (Frage 4 C): Ersatzkopf automatisch nur bei gleichem Material, gleicher Farbe und Duese.
        # Andere Farbe nur fuer Koepfe, die hier (oder per D5X_HEAD_SET SPARE=farbe) freigegeben sind,
        # z. B. ein Infill-Kopf, dessen Farbe man nicht sieht. Sonst Pause + Warnung.
        self.spare_any_color = [int(x.strip().lstrip('Tt')) for x in config.get('spare_any_color', '').split(',') if x.strip()]
        self._load_state()
        for e in self.empty_tools + ([self.pen_tool] if self.pen_tool >= 0 else []):
            self.heads[e]['nozzle'] = 0.0               # Stift/leer: keine Duese
        for e in self.empty_tools:
            self.heads[e]['enabled'] = False            # leeres Dock: nie als Ersatzkopf
        self.remap = list(range(self.n))
        self.runout = [False] * self.n
        self.lane_now = [None] * self.n
        self.active_head = -1
        self.active_logical = -1
        self.pending_tool = -1
        self.alert = None
        self.extra_wait = None          # (Kopf, E-Start) bei runout_extra_mm > 0
        self.last_e = None
        self.links = []
        self.mock_devices = []
        self.connected = [False] * self.units
        self.last_rx = [None] * self.units  # Zeit der letzten Antwort je Einheit
        self.last_rx_count = [0] * self.units
        self.timer = None
        self.printer.register_event_handler('klippy:ready', self._ready)
        for name, fn, desc in (
                ('D5X_ACE_STATUS', self.cmd_STATUS, 'Zustand der ACE-Faecher und Koepfe'),
                ('D5X_ACE_SELECT', self.cmd_SELECT, 'Kopf aktiv: Nachfoerderung auf sein Fach'),
                ('D5X_ACE_PARK', self.cmd_PARK, 'Kopf geparkt: Nachfoerderung aus'),
                ('D5X_ACE_FEED', self.cmd_FEED, 'Filament vorschieben HEAD= LENGTH= [SPEED=]'),
                ('D5X_ACE_RETRACT', self.cmd_RETRACT, 'Filament zurueckziehen HEAD= LENGTH= [SPEED=]'),
                ('D5X_ACE_REMAP', self.cmd_REMAP, 'Werkzeug umlegen T= HEAD= oder RESET=1'),
                ('D5X_ACE_PRINT_START', self.cmd_PRINT_START, 'Runout-Zustand fuer neuen Druck loeschen'),
                ('D5X_ACE_PENDING', self.cmd_PENDING, 'Offener Werkzeugwechsel nach Pause T= / CLEAR=1'),
                ('D5X_ACE_ALERT_CLEAR', self.cmd_ALERT_CLEAR, 'Meldung quittieren'),
                ('D5X_HEAD_SET', self.cmd_HEAD_SET, 'Kopfdaten: HEAD= MATERIAL= COLOR= NOZZLE= SPOOL= SPARE=auto|none|farbe ENABLED='),
                ('D5X_ACE_DRY', self.cmd_DRY, 'Trocknen UNIT= TEMP= DURATION= (min)'),
                ('D5X_ACE_DRY_STOP', self.cmd_DRY_STOP, 'Trocknen aus UNIT='),
                ('D5X_ACE_MOCK', self.cmd_MOCK, 'Nur Mock: HEAD= REMAIN=mm | ERROR=name | REFILL=1'),
                ('D5X_RUNOUT', self.cmd_RUNOUT, 'Filament-Ende vom Kopfsensor: HEAD= (oder TOOL=) [CLEAR=1]'),
        ):
            self.gcode.register_command(name, fn, desc=desc)

    # ------------------------------------------------ Zustand speichern
    def _load_state(self):
        try:
            with open(self.state_file) as f:
                d = json.load(f)
            for i, h in enumerate(migrate_heads(d, self.n)):
                if not h or i == self.pen_tool or i in self.empty_tools:
                    continue
                self.heads[i].update({k: h[k] for k in ('material', 'color', 'nozzle', 'spool_id', 'enabled', 'spare') if k in h})
        except (IOError, OSError, ValueError):
            pass

    def _save_state(self):
        try:
            tmp = self.state_file + '.tmp'
            with open(tmp, 'w') as f:
                json.dump({'version': STATE_VERSION, 'heads': self.heads}, f, indent=1)
            os.replace(tmp, self.state_file)
        except (IOError, OSError):
            logging.exception('d5x_ace: Zustand nicht gespeichert')

    # ------------------------------------------------ Verbindung
    def _ready(self):
        self._connect()
        self.timer = self.reactor.register_timer(self._poll, self.reactor.NOW)

    def _connect(self):
        self.links = []
        self.mock_devices = []
        for u in range(self.units):
            if self.backend == 'mock':
                dev = MOCK.VirtualAce2(uid=(0x10 + u, 0x20, 0x30), clock=self.reactor.monotonic)
                self.mock_devices.append(dev)
                link = Ace2Link(MOCK.MockSerial(dev), 'ace%d' % u)
            else:
                path = self.serials[u] if u < len(self.serials) else None
                if path is None:
                    found = PV2.AceProtocolV2.discover()
                    path = found[u] if u < len(found) else None
                if path is None:
                    self.links.append(None)
                    continue
                try:
                    link = Ace2Link(open_serial(path), 'ace%d' % u)
                except Exception:
                    logging.exception('d5x_ace: %s nicht zu oeffnen', path)
                    self.links.append(None)
                    continue
            link.request('get_info')
            self.links.append(link)

    def _poll(self, eventtime):
        now_lanes = [None] * self.n
        self._mock_consume(eventtime)
        for u, link in enumerate(self.links):
            if link is None:
                self.connected[u] = False
                continue
            try:
                link.poll()
                if link.rx_frames != self.last_rx_count[u] or self.last_rx[u] is None:
                    self.last_rx_count[u] = link.rx_frames
                    self.last_rx[u] = eventtime
                elif self.reply_timeout and eventtime - self.last_rx[u] > self.reply_timeout:
                    raise IOError('keine Antwort seit %.1f s' % (eventtime - self.last_rx[u]))
                link.get_status()
                self.connected[u] = link.status is not None
            except (IOError, OSError):
                logging.exception('d5x_ace: Verbindung %d verloren', u)
                try:
                    link.t.close()
                except Exception:
                    pass
                self.links[u] = None
                self.connected[u] = False
                self.last_rx[u] = None
                self._unit_lost(u)
        for h, lane in enumerate(self.lanes):
            if lane is None:
                continue                      # T4 leer / T5 Stift: kein ACE-Fach
            u, s = lane
            link = self.links[u] if u < len(self.links) else None
            now_lanes[h] = link.slot(s) if link is not None else None
        prev = self.lane_now
        self.lane_now = now_lanes
        # lane_events ueberspringt Faecher ohne Wert (erste Abfrage, ACE getrennt). Vorher wurde
        # nur ausgewertet, wenn ALLE Faecher einen Wert hatten: war eine ACE getrennt, blieb
        # "Fach leer" der anderen unbemerkt (mit Werkzeugen ohne Fach waere es nie ausgewertet worden).
        for ev in lane_events(prev, now_lanes):
            self._on_event(ev)
        self._check_extra()
        if not all(self.connected[:self.units]) and self.backend != 'mock':
            # alle 5 s neu verbinden. Aufgabe 15 (B4): je Einheit - vorher nur, wenn ALLE weg
            # waren; eine einzelne ACE blieb nach einem USB-Aussetzer bis zum Neustart getrennt.
            if int(eventtime) % 5 == 0:
                self._reconnect_missing()
        return eventtime + self.poll_interval

    def _reconnect_missing(self):
        found = None
        while len(self.links) < self.units:
            self.links.append(None)
        for u in range(self.units):
            if self.links[u] is not None:
                continue
            path = self.serials[u] if u < len(self.serials) else None
            if path is None:
                if found is None:
                    found = PV2.AceProtocolV2.discover()
                # ohne feste Pfade nur, wenn die Zuordnung eindeutig ist (alle Einheiten gefunden)
                path = found[u] if len(found) == self.units else None
            if path is None:
                continue
            try:
                link = Ace2Link(open_serial(path), 'ace%d' % u)
                link.request('get_info')
            except Exception as e:
                logging.warning('d5x_ace: ACE %d (%s) noch nicht erreichbar: %s', u + 1, path, e)
                continue
            self.links[u] = link
            logging.info('d5x_ace: ACE %d wieder verbunden (%s)', u + 1, path)

    def _unit_lost(self, u):
        lane = self.lanes[self.active_head] if self.active_head >= 0 else None
        if self._printing() and lane is not None and lane[0] == u:
            self._pause('ace_offline', self.active_head,
                        'ACE %d antwortet nicht (USB/Strom pruefen)' % (u + 1))

    # ------------------------------------------------ Druckzustand
    def _printing(self):
        ps = self.printer.lookup_object('print_stats', None)
        if ps is None:
            return False
        st = ps.get_status(self.reactor.monotonic())
        return st.get('state') == 'printing'

    def _e_pos(self):
        th = self.printer.lookup_object('toolhead', None)
        if th is None:
            return None
        try:
            return th.get_status(self.reactor.monotonic())['position'][3]
        except Exception:
            return None

    def _mock_consume(self, eventtime):
        """Mock: das Filament, das der Extruder verbraucht, kommt aus dem aktiven Fach."""
        if self.backend != 'mock':
            return
        e = self._e_pos()
        if e is None:
            return
        lane = self.lanes[self.active_head] if self.active_head >= 0 else None
        if self.last_e is not None and lane is not None and e > self.last_e:
            u, s = lane
            self.mock_devices[u].consume(s, e - self.last_e)
        self.last_e = e

    def empty_list(self):
        return [bool(l is not None and not l['present']) for l in self.lane_now]

    # ------------------------------------------------ Ereignisse
    def _on_event(self, ev):
        kind, h = ev[0], ev[1]
        if kind == 'refill':
            self.runout[h] = False
            self._notify('info', 'T%d: Fach wieder gefuellt' % h)
            return
        if kind == 'error':
            if self._printing() and h == self.active_head:
                self._pause('ace_error', h, 'T%d: ACE meldet %s' % (h, ev[2]))
            else:
                self._notify('warn', 'T%d: ACE meldet %s' % (h, ev[2]))
            return
        # Fach leer
        self.runout[h] = True
        if not self._printing():
            self._set_alert('runout', h, 'T%d: Spule leer (kein Druck aktiv)' % h, pause=False)
            return
        if h == self.active_head and self.runout_extra_mm > 0.0 and self._e_pos() is not None:
            self.extra_wait = (h, self._e_pos())
            return
        self._handle_runout(h)

    def _check_extra(self):
        if self.extra_wait is None:
            return
        h, e0 = self.extra_wait
        e = self._e_pos()
        if e is not None and e - e0 >= self.runout_extra_mm:
            self.extra_wait = None
            self._handle_runout(h)

    def _spare_for(self, h):
        if not self.spare_enable:
            return None
        explicit = self.explicit_spares.get(h)
        # Aufgabe 5: kein Ersatz auf einer getrennten ACE (Fachzustand unbekannt; vorher galt "unbekannt"
        # als "nicht leer"). Werkzeuge ohne Fach nur, wenn sie fest eingetragen sind (spare_Tn).
        blocked = [i for i in range(self.n) if self.runout[i]
                   or (self.lanes[i] is not None and self.lane_now[i] is None)
                   or (self.lanes[i] is None and not (explicit and i in explicit))]
        return find_spare(h, self.heads, self.empty_list(), blocked, explicit, any_color=h in self.spare_any_color)

    def _handle_runout(self, h):
        spare = self._spare_for(h)
        if spare is not None:
            self.remap, moved = apply_swap(self.remap, h, spare)
            farbe = norm_color(self.heads[spare].get('color')) != norm_color(self.heads[h].get('color'))
            msg = 'T%d: Spule leer -> Ersatzkopf T%d (%s), Druck laeuft weiter' % (h, spare, 'gleiches Material/Duese, ANDERE Farbe (freigegeben)' if farbe else 'gleiches Material/Farbe/Duese')
            self._set_alert('swap', h, msg, pause=False, spare=spare)
            if h == self.active_head and self._printing():
                logical = self.active_logical if self.active_logical >= 0 else h
                self._run('%s FROM=%d TO=%d T=%d' % (self.swap_macro, h, spare, logical))
            return
        if h == self.active_head:
            self._pause('runout', h, 'T%d: Spule leer, kein Ersatzkopf -> Pause + Park' % h)
        else:
            self._set_alert('runout', h, 'T%d: Spule leer, kein Ersatzkopf. Pause, sobald T%d gebraucht wird' % (h, h), pause=False)

    def _pause(self, reason, h, msg):
        self._set_alert(reason, h, msg, pause=True)
        self._run('%s REASON=%s HEAD=%d' % (self.pause_macro, reason, h))

    def _set_alert(self, reason, h, msg, pause, spare=None):
        self.alert = {'reason': reason, 'head': h, 'message': msg, 'pause': pause,
                      'spare': -1 if spare is None else spare,
                      'time': self.reactor.monotonic()}
        self.gcode.respond_info('D5X ACE: ' + msg)
        self._notify('error' if pause else 'warn', msg)

    def _notify(self, level, msg):
        self._run('%s LEVEL=%s MSG="%s"' % (self.notify_macro, level, msg.replace('"', "'")), quiet=True)

    def _run(self, script, quiet=False):
        def cb(e):
            try:
                self.gcode.run_script(script)
            except Exception:
                if not quiet:
                    logging.exception('d5x_ace: Skript fehlgeschlagen: %s', script)
        self.reactor.register_callback(cb)

    # ------------------------------------------------ G-Code-Befehle
    def _link_for(self, h):
        if self.lanes[h] is None:
            raise self.gcode.error('T%d hat kein ACE-Fach' % h)
        u, s = self.lanes[h]
        link = self.links[u] if u < len(self.links) else None
        if link is None:
            raise self.gcode.error('ACE %d nicht verbunden' % (u + 1))
        return link, s

    def _head(self, gcmd, name='HEAD'):
        return gcmd.get_int(name, minval=0, maxval=self.n - 1)

    def cmd_SELECT(self, gcmd):
        h = self._head(gcmd)
        l = gcmd.get_int('LOGICAL', h, minval=0, maxval=self.n - 1)
        if self.active_head >= 0 and self.active_head != h and self.lanes[self.active_head] is not None:
            try:
                link, s = self._link_for(self.active_head)
                link.assist_off(s)
            except self.gcode.error as e:
                # Aufgabe 15 (B6): nicht still schlucken - die Foerderhilfe des alten Kopfs
                # koennte weiterlaufen und Filament in den geparkten Kopf schieben.
                logging.warning('d5x_ace: Foerderhilfe T%d nicht abgeschaltet: %s', self.active_head, e)
                self.gcode.respond_info('ACE: Foerderhilfe T%d nicht abgeschaltet (%s)' % (self.active_head, e))
        self.active_head, self.active_logical = h, l
        self.last_e = self._e_pos()
        if self.lanes[h] is None:
            return                            # Stift/leeres Dock: keine Foerderhilfe
        if self.lane_now[h] is not None and not self.lane_now[h]['present']:
            gcmd.respond_info('D5X ACE: T%d hat kein Filament am ACE-Sensor' % h)
            return
        link, s = self._link_for(h)
        link.assist_on(s, self.assist_speed)

    def cmd_PARK(self, gcmd):
        h = self._head(gcmd)
        if self.lanes[h] is None:
            if h == self.active_head:
                self.active_head = -1
            return
        link, s = self._link_for(h)
        link.assist_off(s)
        mm = gcmd.get_float('RETRACT', self.park_retract_mm, minval=0.0)
        if mm > 0.0:
            link.retract(s, mm, self.feed_speed)
        if h == self.active_head:
            self.active_head = -1

    def cmd_FEED(self, gcmd):
        h = self._head(gcmd)
        link, s = self._link_for(h)
        link.feed(s, gcmd.get_float('LENGTH', above=0.0), gcmd.get_int('SPEED', self.feed_speed, minval=1))

    def cmd_RETRACT(self, gcmd):
        h = self._head(gcmd)
        link, s = self._link_for(h)
        link.retract(s, gcmd.get_float('LENGTH', above=0.0), gcmd.get_int('SPEED', self.feed_speed, minval=1))

    def cmd_REMAP(self, gcmd):
        if gcmd.get_int('RESET', 0):
            self.remap = list(range(self.n))
        else:
            t = gcmd.get_int('T', minval=0, maxval=self.n - 1)
            self.remap[t] = self._head(gcmd)
        gcmd.respond_info('D5X ACE: Zuordnung ' + ' '.join('T%d->T%d' % (l, p) for l, p in enumerate(self.remap)))

    def cmd_PRINT_START(self, gcmd):
        self.remap = list(range(self.n))
        self.runout = [bool(x) for x in self.empty_list()]
        self.pending_tool = -1
        self.alert = None
        self.extra_wait = None

    def cmd_PENDING(self, gcmd):
        if gcmd.get_int('CLEAR', 0):
            self.pending_tool = -1
        else:
            self.pending_tool = gcmd.get_int('T', minval=0, maxval=self.n - 1)

    def cmd_ALERT_CLEAR(self, gcmd):
        self.alert = None

    def cmd_HEAD_SET(self, gcmd):
        h = self._head(gcmd)
        d = self.heads[h]
        if h == self.pen_tool or h in self.empty_tools:
            raise gcmd.error('T%d hat keine Duese' % h)
        for key, name in (('material', 'MATERIAL'), ('color', 'COLOR'), ('spare', 'SPARE')):
            v = gcmd.get(name, None)
            if v is not None:
                if key == 'spare' and v.strip().lower() not in ('auto', 'none', 'farbe'):
                    raise gcmd.error('SPARE=auto|none|farbe (farbe: Ersatz auch in anderer Farbe, gleiches Material/Duese)')
                d[key] = norm_color(v) if key == 'color' else (v.strip().lower() if key == 'spare' else v.strip())
        if gcmd.get('NOZZLE', None) is not None:
            d['nozzle'] = gcmd.get_float('NOZZLE', minval=0.0)   # 0 = Stift
        if gcmd.get('SPOOL', None) is not None:
            d['spool_id'] = gcmd.get_int('SPOOL', minval=0) or None
        if gcmd.get('ENABLED', None) is not None:
            d['enabled'] = bool(gcmd.get_int('ENABLED'))
        self._save_state()
        gcmd.respond_info('D5X ACE: T%d = %s' % (h, json.dumps(d)))

    def cmd_DRY(self, gcmd):
        u = gcmd.get_int('UNIT', 0, minval=0, maxval=self.units - 1)
        link = self.links[u]
        if link is None:
            raise gcmd.error('ACE %d nicht verbunden' % (u + 1))
        link.dry(gcmd.get_int('TEMP', 50, minval=35, maxval=65), gcmd.get_int('DURATION', 240, minval=1))

    def cmd_DRY_STOP(self, gcmd):
        u = gcmd.get_int('UNIT', 0, minval=0, maxval=self.units - 1)
        if self.links[u] is not None:
            self.links[u].dry_stop()

    def cmd_RUNOUT(self, gcmd):
        # STAND 12-05 (ACE_ANBINDUNG "Hart (Kopf)"): der Sensor am Kopfeinlauf meldet das Ende, auch wenn die ACE
        # nichts merkt (Riss, Verheddern). Gleicher Weg wie "Fach leer": Ersatzkopf, sonst Pause + Park.
        name = 'HEAD' if gcmd.get('HEAD', None) is not None else 'TOOL'
        h = self._head(gcmd, name)
        if gcmd.get_int('CLEAR', 0):
            self.runout[h] = False
            self._notify('info', 'T%d: Kopfsensor meldet wieder Filament' % h)
            return
        if self.runout[h]:
            return
        self._on_event(('empty', h))

    def cmd_MOCK(self, gcmd):
        if self.backend != 'mock':
            raise gcmd.error('D5X_ACE_MOCK nur mit backend: mock')
        h = self._head(gcmd)
        if self.lanes[h] is None:
            raise gcmd.error('T%d hat kein ACE-Fach' % h)
        u, s = self.lanes[h]
        dev = self.mock_devices[u]
        if gcmd.get('REMAIN', None) is not None:
            dev.set_remaining(s, gcmd.get_float('REMAIN', minval=0.0))
        if gcmd.get('ERROR', None) is not None:
            e = gcmd.get('ERROR')
            dev.set_error(s, None if e in ('', 'none') else e)
        if gcmd.get_int('REFILL', 0):
            dev.refill(s)

    def cmd_STATUS(self, gcmd):
        lines = ['D5X ACE (%s): verbunden %s' % (self.backend, self.connected)]
        for h in range(self.n):
            ln = self.lane_now[h]
            d = self.heads[h]
            wo = 'ACE%d/Fach%d' % (self.lanes[h][0] + 1, self.lanes[h][1] + 1) if self.lanes[h] else 'ohne ACE  '
            lines.append('T%d  %s  %s  %s %s D%.2f  Ersatz:%s  ->T%d%s' % (
                h, wo, ('leer' if ln and not ln['present'] else (ln['state'] if ln else ('-' if self.lanes[h] is None else '?'))),
                d['material'] or '-', d['color'] or '-', d['nozzle'], d['spare'], self.remap[h],
                '  AKTIV' if h == self.active_head else ''))
        if self.alert:
            lines.append('Meldung: ' + self.alert['message'])
        gcmd.respond_info('\n'.join(lines))

    def get_status(self, eventtime):
        return {
            'backend': self.backend,
            'connected': list(self.connected),
            'active_head': self.active_head,
            'active_logical': self.active_logical,
            'remap': list(self.remap),
            'empty': self.empty_list(),
            'runout': list(self.runout),
            'lane_state': [l['state'] if l else ('none' if self.lanes[i] is None else 'unknown')
                           for i, l in enumerate(self.lane_now)],
            'lanes': [list(l) if l else None for l in self.lanes],
            'heads': [dict(h) for h in self.heads],
            'pen_tool': self.pen_tool,
            'empty_tools': list(self.empty_tools),
            'pending_tool': self.pending_tool,
            'alert': dict(self.alert) if self.alert else {},
            'has_alert': self.alert is not None,
        }


def load_config(config):
    return D5xAce(config)
