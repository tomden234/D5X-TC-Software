# DTC (5X) - Moonraker-Komponente: Kamerabilder K1/K2 bewerten lassen und
# als D5X_ERROR_SCORE an Klipper/Kalico geben (Aufgabe 2.4, H1-H3)
#
# Ablauf (nur waehrend eines Drucks, alle interval_s Sekunden, Kameras
# nacheinander -> geringe CPU-Last):
#   Schnappschuss-URL der Kamera -> Detektor -> hoechste Konfidenz je Klasse
#   -> D5X_ERROR_SCORE CAM=K1 SCORE=0.83 CLASS=spaghetti
# Detektor (backend):
#   obico : Obico-ML-API (selbst gehostet, CPU), GET <url>/p/?img=<snapshot>
#           Antwort {"detections": [[label, conf, [x, y, w, h]], ...]}
#   d5x   : eigenes Modell (JETZT2 fehlererkennung/train.py + export.py), gleiche
#           Schnittstelle ueber fehlererkennung/bewerten.py --server (schwaerzt die
#           Ausblendzonen selbst vor dem Modell, liefert leere Boxen)
# Ausblendzonen (Aufgabe 6): mask_k1 / mask_k2 wie in d5x_fehlererkennung.cfg
# (x0,y0,x1,y1 als Anteil, ';' getrennt). Obico liefert Boxen [xc, yc, w, h] in
# Pixeln (image_size) oder als Anteil (alle Werte <= 1): Erkennungen, deren Mitte
# in einer Zone liegt (Dockreihe, Station, geparkter Kopf), werden verworfen.
# Installation: moonraker/components/d5x_fehler.py, Abschnitt [d5x_fehler]
# Copyright (C) 2026  DTC (5X) - GPL-3.0
import logging
import urllib.parse

# Obico kennt nur "failure"; eigene Modelle liefern Klassennamen
CLASS_ALIASES = {'failure': 'fehler', 'spaghetti': 'spaghetti'}


def parse_masks(text):
    out = []
    for part in (text or '').split(';'):
        if part.strip():
            v = [float(x) for x in part.split(',')]
            if len(v) != 4:
                raise ValueError('Ausblendzone %r: vier Werte' % part)
            out.append(tuple(v))
    return out


def in_mask(box, masks, size):
    """box [xc, yc, w, h] (Pixel oder Anteil) -> Mitte liegt in einer Zone?"""
    try:
        xc, yc = float(box[0]), float(box[1])
    except (IndexError, TypeError, ValueError):
        return False
    if not (xc <= 1.0 and yc <= 1.0 and all(float(b) <= 1.0 for b in box[2:4])):
        xc, yc = xc / size[0], yc / size[1]
    return any(x0 <= xc <= x1 and y0 <= yc <= y1 for x0, y0, x1, y1 in masks)


def parse_detections(data, min_conf=0.0, masks=(), size=(1920, 1080)):
    """-> (score, klasse). Leere Liste -> (0.0, 'ok'). Erkennungen in Ausblendzonen zaehlen nicht."""
    best, cls = 0.0, 'ok'
    for det in (data or {}).get('detections', []) or []:
        try:
            label, conf = str(det[0]).lower(), float(det[1])
        except (IndexError, TypeError, ValueError):
            continue
        if masks and len(det) > 2 and det[2] and in_mask(det[2], masks, size):
            continue
        if conf >= min_conf and conf > best:
            best, cls = conf, CLASS_ALIASES.get(label, label)
    return round(best, 3), cls


def detector_url(base, snapshot_url):
    return '%s/p/?img=%s' % (base.rstrip('/'), urllib.parse.quote(snapshot_url, safe=''))


def score_gcode(cam, score, cls):
    cls = ''.join(ch for ch in cls if ch.isalnum() or ch in '_-') or 'fehler'
    return 'D5X_ERROR_SCORE CAM=%s SCORE=%.3f CLASS=%s' % (cam, score, cls)


def parse_cameras(text):
    """'K1=http://127.0.0.1/webcam/?action=snapshot, K2=...' -> dict"""
    out = {}
    for part in (text or '').replace('\n', ',').split(','):
        if '=' in part:
            k, v = part.split('=', 1)
            out[k.strip().upper()] = v.strip()
    return out


class D5xFehler:
    def __init__(self, config):
        self.server = config.get_server()
        self.backend = config.get('backend', 'obico')
        self.detector = config.get('detector_url', 'http://127.0.0.1:3333')
        self.cameras = parse_cameras(config.get(
            'cameras', 'K1=http://127.0.0.1/webcam/?action=snapshot, K2=http://127.0.0.1/webcam2/?action=snapshot'))
        self.interval = config.getfloat('interval_s', 10.0)
        self.min_conf = config.getfloat('min_conf', 0.2)
        self.size = tuple(int(x) for x in (config.get('image_size', '1920, 1080') or '1920, 1080').split(','))
        self.masks = {c: parse_masks(config.get('mask_' + c.lower(), '') or '') for c in self.cameras}
        self.running = False
        self.handle = None
        self.last = {}
        self.server.register_event_handler('job_state:started', self._on_start)
        for ev in ('job_state:complete', 'job_state:cancelled', 'job_state:error', 'job_state:paused'):
            self.server.register_event_handler(ev, self._on_stop)
        self.server.register_event_handler('job_state:resumed', self._on_start)

    async def _on_start(self, *args):
        self.running = True
        self._schedule()

    async def _on_stop(self, *args):
        self.running = False
        if self.handle is not None:
            self.handle.cancel()
            self.handle = None

    def _schedule(self):
        if self.running:
            self.handle = self.server.get_event_loop().delay_callback(self.interval, self._tick)

    async def _tick(self):
        try:
            await self.poll_once()
        except Exception:
            logging.exception('d5x_fehler: Bewertung fehlgeschlagen')
        self._schedule()

    async def poll_once(self):
        client = self.server.lookup_component('http_client')
        kapis = self.server.lookup_component('klippy_apis')
        for cam, snap in self.cameras.items():
            try:
                resp = await client.get(detector_url(self.detector, snap))
                score, cls = parse_detections(resp.json(), self.min_conf, self.masks.get(cam, ()), self.size)
            except Exception:
                # Kamera/Detektor weg: nichts senden -> Klipper sieht "offline"
                logging.info('d5x_fehler: %s keine Bewertung', cam)
                continue
            self.last[cam] = (score, cls)
            await kapis.run_gcode(score_gcode(cam, score, cls))


def load_component(config):
    return D5xFehler(config)
