# DTC (5X) - Fehlererkennung K1/K2: Kamera-Bewertungen zusammenfuehren (H1-H3)
#
# Kameras liefern Bewertungen (0..1, Klasse) ueber D5X_ERROR_SCORE - z. B. aus
# der Moonraker-Komponente d5x_fehler (Obico-ML-API oder eigenes Modell).
# Dieses Modul entscheidet nach error_detect_mode:
#   warn        nur Meldung (Slicer "!" + ntfy)
#   pause_2cam  Pause nur wenn K1 UND K2 Alarm haben, sonst Meldung
#   pause_1cam  Pause schon bei einer Kamera
#   off         nichts
# Alarm einer Kamera = mindestens k der letzten n Bewertungen >= threshold
# (zeitliche Mehrheitsentscheidung gegen Einzelbild-Fehlalarme). Fuer eine
# Kamera allein gelten strengere Werte (threshold/votes/window) als fuer die
# Einigkeit von zwei Kameras (*_2cam), siehe fehlererkennung/BERICHT_2.4.md.
#
# Aufgabe 6 (JETZT2): Totzeit und Ausblendzonen gegen Fehlalarme.
#   Totzeit: nach Werkzeugwechsel, Wischen/Spuelen, Duesen-XY-Pruefung und Fortsetzen
#   sieht das Bild fuer kurze Zeit "falsch" aus (Kopf faehrt zur Dockreihe, Spuelstrang
#   faellt). Bewertungen in dieser Zeit werden verworfen (D5X_ERROR_DEADTIME, von den
#   Makros aufgerufen). Ausblendzonen: Bildbereiche je Kamera (Dock, Station, geparkter
#   Kopf), die die Bewertung (Moonraker-Komponente d5x_fehler) vor dem Modell schwaerzt;
#   hier nur geprueft und ueber get_status bereitgestellt.
#
# Copyright (C) 2026  DTC (5X) - GPL-3.0 wie Klipper/Kalico
import collections
import logging
import re

MODES = ('off', 'warn', 'pause_2cam', 'pause_1cam')


def clean_class(text):
    """Klassenname nur aus a-z, 0-9, _ (Aufgabe 15, B2): ein Anfuehrungszeichen im Namen
    braeche sonst MSG="..." im Melde-Makro."""
    c = re.sub(r'[^a-z0-9_]', '', str(text or '').lower())[:24]
    return c or 'fehler'


def parse_masks(text):
    """'x0,y0,x1,y1; x0,y0,x1,y1' (Anteile 0..1 der Bildbreite/-hoehe) -> Liste von Rechtecken."""
    out = []
    for part in (text or '').split(';'):
        part = part.strip()
        if not part:
            continue
        v = [float(x) for x in part.split(',')]
        if len(v) != 4 or not all(0.0 <= x <= 1.0 for x in v) or v[0] >= v[2] or v[1] >= v[3]:
            raise ValueError('Ausblendzone %r: vier Werte 0..1, x0<x1, y0<y1' % part)
        out.append(tuple(v))
    return out


def masked_share(masks):
    """Anteil der Bildflaeche, der ausgeblendet wird (Ueberlappungen nur grob: Summe, hoechstens 1)."""
    return min(1.0, sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in masks))


def cam_alarm(scores, threshold, k, n):
    """scores: Liste der letzten Bewertungen (neueste zuletzt)."""
    last = list(scores)[-n:]
    return sum(1 for s in last if s >= threshold) >= k


def decide(mode, alarms, online, alarms_2cam=None):
    """alarms (eine Kamera, streng), alarms_2cam (Einigkeit, lockerer), online:
    dict Kamera -> bool. Ergebnis: None | 'warn' | 'pause'."""
    if mode == 'off':
        return None
    on = [c for c, o in online.items() if o]
    if mode == 'pause_2cam':
        a2 = alarms if alarms_2cam is None else alarms_2cam
        if len(on) >= 2 and all(a2.get(c) for c in on):
            return 'pause'
    act = [c for c in on if alarms.get(c)]
    if not act:
        return None
    return 'pause' if mode == 'pause_1cam' else 'warn'


class D5xFehlererkennung:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object('gcode')
        mode = config.get('error_detect_mode', 'warn').lower()
        if mode not in MODES:
            raise config.error('error_detect_mode: %s (erlaubt: %s)' % (mode, ', '.join(MODES)))
        self.mode = mode
        self.cameras = [c.strip().upper() for c in config.get('cameras', 'K1, K2').split(',') if c.strip()]
        self.threshold = config.getfloat('threshold', 0.6, minval=0.0, maxval=1.0)
        self.n = config.getint('window', 24, minval=1)
        self.k = config.getint('votes', 18, minval=1, maxval=self.n)
        self.threshold2 = config.getfloat('threshold_2cam', 0.7, minval=0.0, maxval=1.0)
        self.n2 = config.getint('window_2cam', 5, minval=1)
        self.k2 = config.getint('votes_2cam', 3, minval=1, maxval=self.n2)
        self.offline_s = config.getfloat('offline_s', 30.0, above=0.0)
        self.start_delay_s = config.getfloat('start_delay_s', 120.0, minval=0.0)
        self.cooldown_s = config.getfloat('cooldown_s', 300.0, minval=0.0)
        self.deadtime_s = config.getfloat('deadtime_s', 45.0, minval=0.0)
        self.deadtime_resume_s = config.getfloat('deadtime_resume_s', 60.0, minval=0.0)
        self.masks = {}
        for c in self.cameras:
            try:
                self.masks[c] = parse_masks(config.get('mask_' + c.lower(), ''))
            except ValueError as e:
                raise config.error('mask_%s: %s' % (c.lower(), e))
            if masked_share(self.masks[c]) > 0.5:
                raise config.error('mask_%s blendet mehr als die Haelfte des Bildes aus' % c.lower())
        self.dead_until = 0.0
        self.dead_reason = ''
        self.ignored = 0
        self.pause_macro = config.get('pause_macro', 'PAUSE REASON=fehlererkennung')
        self.notify_macro = config.get('notify_macro', '_D5X_NOTIFY')
        self.scores = {c: collections.deque(maxlen=max(self.n, self.n2)) for c in self.cameras}
        self.classes = {c: collections.Counter() for c in self.cameras}
        self.last_seen = {c: None for c in self.cameras}
        self.active = False
        self.started = None
        self.last_action = None
        self.last_action_time = None
        self.events = []
        for name, fn, desc in (
                ('D5X_ERROR_SCORE', self.cmd_SCORE, 'Bewertung einer Kamera: CAM= SCORE=0..1 CLASS='),
                ('D5X_ERROR_DETECT_START', self.cmd_START, 'Fehlererkennung fuer diesen Druck einschalten'),
                ('D5X_ERROR_DETECT_STOP', self.cmd_STOP, 'Fehlererkennung ausschalten'),
                ('D5X_ERROR_DETECT_MODE', self.cmd_MODE, 'MODE=off|warn|pause_2cam|pause_1cam'),
                ('D5X_ERROR_DETECT_STATUS', self.cmd_STATUS, 'Zustand der Fehlererkennung'),
                ('D5X_ERROR_ACK', self.cmd_ACK, 'Meldung quittieren, Fenster leeren'),
                ('D5X_ERROR_DEADTIME', self.cmd_DEADTIME, 'Bewertungen kurz verwerfen: S=Sekunden REASON=wechsel|wischen|xy|fortsetzen')):
            self.gcode.register_command(name, fn, desc=desc)

    # ------------------------------------------------------------ Logik
    def _now(self):
        return self.reactor.monotonic()

    def _online(self, now):
        return {c: (t is not None and now - t <= self.offline_s) for c, t in self.last_seen.items()}

    def _alarms(self):
        return {c: cam_alarm(self.scores[c], self.threshold, self.k, self.n) for c in self.cameras}

    def _alarms2(self):
        return {c: cam_alarm(self.scores[c], self.threshold2, self.k2, self.n2) for c in self.cameras}

    def _printing(self):
        ps = self.printer.lookup_object('print_stats', None)
        if ps is None:
            return True
        return ps.get_status(self._now()).get('state') == 'printing'

    def evaluate(self, now):
        if not self.active or self.started is None or now - self.started < self.start_delay_s:
            return None
        if now < self.dead_until:
            return None
        if not self._printing():
            return None
        act = decide(self.mode, self._alarms(), self._online(now), self._alarms2())
        if act is None:
            return None
        if (self.last_action_time is not None and now - self.last_action_time < self.cooldown_s
                and not (act == 'pause' and self.last_action == 'warn')):
            return None
        self.last_action, self.last_action_time = act, now
        al = self._alarms2() if act == 'pause' and self.mode == 'pause_2cam' else self._alarms()
        cams = [c for c, a in al.items() if a]
        cls = collections.Counter()
        for c in cams:
            cls.update(self.classes[c])
        top = cls.most_common(1)[0][0] if cls else 'fehler'
        self.events.append({'t': now, 'action': act, 'cams': cams, 'class': top})
        msg = 'Fehlererkennung: %s (%s)' % (top, '+'.join(cams))
        # Aufgabe 15 (B3): erst pausieren, dann melden. Fehlt das Melde-Makro oder scheitert es,
        # darf das die Pause nicht verhindern.
        if act == 'pause':
            self.gcode.run_script_from_command(self.pause_macro)
        self._notify('error' if act == 'pause' else 'warn',
                     '%s - %s' % (msg, 'Pause' if act == 'pause' else 'bitte pruefen'))
        return act

    def _notify(self, level, msg):
        try:
            self.gcode.run_script_from_command('%s LEVEL=%s MSG="%s"' % (self.notify_macro, level, msg))
        except Exception as e:                                  # Meldung ist zweitrangig
            logging.warning('d5x_fehlererkennung: Meldung fehlgeschlagen (%s): %s', e, msg)
            self.gcode.respond_info('Fehlererkennung: %s' % msg)

    # ------------------------------------------------------------ Befehle
    def cmd_SCORE(self, gcmd):
        cam = gcmd.get('CAM').upper()
        if cam not in self.scores:
            raise gcmd.error('Unbekannte Kamera %s (cameras: %s)' % (cam, ', '.join(self.cameras)))
        score = gcmd.get_float('SCORE', minval=0.0, maxval=1.0)
        cls = clean_class(gcmd.get('CLASS', 'fehler'))
        now = self._now()
        self.last_seen[cam] = now
        if now < self.dead_until:          # Totzeit: Kamera gilt als online, das Bild zaehlt nicht
            self.ignored += 1
            return
        self.scores[cam].append(score)
        if score >= min(self.threshold, self.threshold2):
            self.classes[cam][cls] += 1
        self.evaluate(now)

    def _clear(self):
        for c in self.cameras:
            self.scores[c].clear()
            self.classes[c].clear()

    def cmd_START(self, gcmd):
        self.active = True
        self.started = self._now()
        self.last_action = self.last_action_time = None
        self._clear()
        gcmd.respond_info('Fehlererkennung an (%s, Start nach %.0f s)' % (self.mode, self.start_delay_s))

    def cmd_DEADTIME(self, gcmd):
        reason = gcmd.get('REASON', 'wechsel').lower()
        default = self.deadtime_resume_s if reason == 'fortsetzen' else self.deadtime_s
        s = gcmd.get_float('S', default, minval=0.0, maxval=600.0)
        self.dead_until = max(self.dead_until, self._now() + s)
        self.dead_reason = reason
        # Fenster leeren: Bilder kurz vor dem Ereignis (Kopf faehrt schon los) sollen nach der Totzeit nicht mitzaehlen
        for c in self.cameras:
            self.scores[c].clear()

    def cmd_STOP(self, gcmd):
        self.active = False
        gcmd.respond_info('Fehlererkennung aus')

    def cmd_MODE(self, gcmd):
        mode = gcmd.get('MODE').lower()
        if mode not in MODES:
            raise gcmd.error('MODE: %s' % ', '.join(MODES))
        self.mode = mode
        gcmd.respond_info('error_detect_mode = %s (bis Neustart; dauerhaft in d5x_fehlererkennung.cfg)' % mode)

    def cmd_ACK(self, gcmd):
        self._clear()
        self.last_action = None
        self.last_action_time = self._now()
        gcmd.respond_info('Fehlermeldung quittiert')

    def cmd_STATUS(self, gcmd):
        now = self._now()
        on, al = self._online(now), self._alarms()
        gcmd.respond_info('Modus %s, aktiv %s; ' % (self.mode, self.active) + '; '.join(
            '%s: %s, Alarm %s, letzte %s' % (c, 'online' if on[c] else 'offline', al[c],
                                            ['%.2f' % s for s in self.scores[c]]) for c in self.cameras))

    def get_status(self, eventtime):
        on, al = self._online(eventtime), self._alarms()
        return {'mode': self.mode, 'active': self.active, 'online': on, 'alarm': al,
                'last_action': self.last_action or '', 'events': len(self.events),
                'threshold': self.threshold, 'votes': self.k, 'window': self.n,
                'deadtime': max(0.0, self.dead_until - eventtime), 'deadtime_reason': self.dead_reason,
                'ignored': self.ignored, 'masks': {c: [list(m) for m in v] for c, v in self.masks.items()}}


def load_config(config):
    return D5xFehlererkennung(config)
