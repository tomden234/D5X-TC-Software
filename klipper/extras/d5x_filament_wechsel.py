# DTC (5X) - Gefuehrter Filamentwechsel je Kopf (Aufgabe 2.3, G3)
#
# Zustandsautomat, bedienbar aus Mainsail (action:prompt-Dialoge), der
# Slicer-Druckerzentrale und der Touch-Ansicht (gleiche Befehle, Status-Objekt).
#
#   BEREIT -> HOLEN_HEIZEN -> ENTLADEN -> SPULE -> LADEN -> TEST -> SPOOLMAN -> FERTIG
#                  (Fehler/Abbruch aus jedem Schritt -> ABBRUCH, Heizung aus)
#
# Befehle:
#   D5X_FILAMENT_WECHSEL HEAD=n [TEMP=] [ENTLADEN=1] [LADEN=1]   Start
#   D5X_FW_WEITER [ANTWORT=ja|nein|...] [SPOOL=id] [MATERIAL=] [COLOR=]
#   D5X_FW_ZURUECK / D5X_FW_ABBRUCH
# Status printer.d5x_filament_wechsel: state, head, step_no, steps, text, buttons
# Lizenz: GNU GPL v3.

STEPS = ['HOLEN_HEIZEN', 'ENTLADEN', 'SPULE', 'LADEN', 'TEST', 'SPOOLMAN', 'FERTIG']
TEXT = {
    'BEREIT': 'Kein Filamentwechsel aktiv.',
    'HOLEN_HEIZEN': 'T{h} wird geholt und auf {temp} C geheizt.',
    'ENTLADEN': 'T{h}: Filament wird entladen (Spitze formen, {path} mm zurueck in die ACE).',
    'SPULE': 'T{h}: Spule in ACE {u}, Fach {s} tauschen bzw. einlegen. Filament bis zum Sensor einschieben. Fertig?',
    'LADEN': 'T{h}: Filament wird geladen ({path} mm aus der ACE, dann langsam in die Duese).',
    'TEST': 'T{h}: Test-Extrusion {test} mm. Kommt sauberes Filament aus der Duese?',
    'SPOOLMAN': 'T{h}: Spule in Spoolman zuordnen (Druckerzentrale/Touch) oder ohne Spoolman weiter.',
    'FERTIG': 'T{h}: Filamentwechsel fertig.',
    'ABBRUCH': 'Filamentwechsel abgebrochen. Heizung aus.',
}


class FilamentWechsel(object):
    def __init__(self, config):
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object('gcode')
        self.path_len = [float(x) for x in config.get(
            'path_lengths', '0, 1000, 1000, 1000, 1000, 1000, 1000, 1000, 1000, 0').split(',')]
        self.temp_default = config.getfloat('temp_default', 230.0)
        self.tip_macro = config.get('tip_macro', '_D5X_TIP_FORM')
        self.test_mm = config.getfloat('test_mm', 30.0)
        self.load_rest_mm = config.getfloat('load_rest_mm', 60.0)
        self.feed_speed = config.getint('feed_speed', 50)
        self.prompts = config.getboolean('mainsail_prompts', True)
        self.state = 'BEREIT'
        self.head = -1
        self.temp = 0.0
        self.do_unload = True
        self.do_load = True
        self.test_tries = 0
        self.history = []
        for n, f, d in (('D5X_FILAMENT_WECHSEL', self.cmd_START, 'Gefuehrter Filamentwechsel HEAD= [TEMP=]'),
                        ('D5X_FW_WEITER', self.cmd_WEITER, 'naechster Schritt [ANTWORT=] [SPOOL=] [MATERIAL=] [COLOR=]'),
                        ('D5X_FW_ZURUECK', self.cmd_ZURUECK, 'Schritt wiederholen'),
                        ('D5X_FW_ABBRUCH', self.cmd_ABBRUCH, 'Filamentwechsel abbrechen')):
            self.gcode.register_command(n, f, desc=d)

    # ------------------------------------------------ Hilfen
    def _ace(self):
        return self.printer.lookup_object('d5x_ace')

    def _run(self, script):
        self.gcode.run_script_from_command(script)

    def _pfad(self, h):
        # Aufgabe 5 (10 Docks): ein Wert je Werkzeug T0..T9. Alte Fassung mit einem Wert je ACE-Fach
        # (8 Werte) wird auf die Werkzeuge mit Fach verteilt; ohne Fach (T8 leer, T9 Stift) = 0.
        lanes = self._ace().lanes
        if len(self.path_len) != len(lanes):
            werte = iter(self.path_len)
            self.path_len = [next(werte, 1000.0) if l is not None else 0.0 for l in lanes]
        return self.path_len[h]

    def _text(self):
        ace = self._ace()
        u, s = ace.lanes[self.head] if self.head >= 0 and ace.lanes[self.head] else (0, 0)
        return TEXT[self.state].format(h=self.head, temp=int(self.temp), u=u + 1, s=s + 1,
                                       path=int(self._pfad(self.head) if self.head >= 0 else 0),
                                       test=int(self.test_mm))

    def _buttons(self):
        if self.state == 'SPULE':
            return [('Fertig', 'D5X_FW_WEITER'), ('Abbrechen', 'D5X_FW_ABBRUCH')]
        if self.state == 'TEST':
            return [('Ja, sauber', 'D5X_FW_WEITER ANTWORT=ja'), ('Nein, nochmal', 'D5X_FW_WEITER ANTWORT=nein'),
                    ('Abbrechen', 'D5X_FW_ABBRUCH')]
        if self.state == 'SPOOLMAN':
            return [('Ohne Spoolman weiter', 'D5X_FW_WEITER'), ('Abbrechen', 'D5X_FW_ABBRUCH')]
        if self.state in ('FERTIG', 'ABBRUCH'):
            return [('Schliessen', 'RESPOND TYPE=command MSG=action:prompt_end')]
        return [('Abbrechen', 'D5X_FW_ABBRUCH')]

    def _prompt(self):
        self.history.append(self.state)
        if not self.prompts:
            return
        lines = ['action:prompt_begin Filamentwechsel T%d' % self.head, 'action:prompt_text %s' % self._text()]
        for label, cmd in self._buttons():
            lines.append('action:prompt_button %s|%s' % (label, cmd))
        lines.append('action:prompt_show')
        for l in lines:
            self._run('RESPOND TYPE=command MSG="%s"' % l.replace('"', "'"))

    def _go(self, state):
        self.state = state
        self._prompt()
        if state == 'HOLEN_HEIZEN':
            self._run('D5X_TOOL T=%d' % self.head if self._ace().active_head != self.head else 'G4 P0')
            self._run('M109 S%.0f' % self.temp)
            return self._go('ENTLADEN' if self.do_unload else 'SPULE')
        if state == 'ENTLADEN':
            self._run('%s HEAD=%d' % (self.tip_macro, self.head))
            self._run('D5X_ACE_RETRACT HEAD=%d LENGTH=%.0f SPEED=%d' % (self.head, self._pfad(self.head), self.feed_speed))
            return self._go('SPULE')
        if state == 'LADEN':
            self._run('D5X_ACE_FEED HEAD=%d LENGTH=%.0f SPEED=%d' % (
                self.head, self._pfad(self.head) - self.load_rest_mm, self.feed_speed))
            self._run('M83\nG1 E%.1f F300' % (self.load_rest_mm + 10.0))
            return self._go('TEST')
        if state == 'TEST':
            self._run('M83\nG1 E%.1f F120' % self.test_mm)
            return
        if state == 'FERTIG':
            self._run('_D5X_NOTIFY LEVEL=info MSG="T%d: Filamentwechsel fertig"' % self.head)

    # ------------------------------------------------ Befehle
    def cmd_START(self, gcmd):
        if self.state not in ('BEREIT', 'FERTIG', 'ABBRUCH'):
            raise gcmd.error('Filamentwechsel laeuft schon (T%d, %s)' % (self.head, self.state))
        ps = self.printer.lookup_object('print_stats', None)
        if ps is not None and ps.get_status(0).get('state') == 'printing':
            raise gcmd.error('Waehrend des Drucks erst pausieren')
        lanes = self._ace().lanes
        head = gcmd.get_int('HEAD', minval=0, maxval=len(lanes) - 1)
        if lanes[head] is None:
            raise gcmd.error('T%d hat kein ACE-Fach (T8 leer / T9 Stift): dort gibt es kein Filament zu wechseln' % head)
        self.head = head
        self.temp = gcmd.get_float('TEMP', self.temp_default, minval=150.0, maxval=320.0)
        self.do_unload = bool(gcmd.get_int('ENTLADEN', 1))
        self.do_load = bool(gcmd.get_int('LADEN', 1))
        self.test_tries = 0
        self.history = []
        self._go('HOLEN_HEIZEN')

    def cmd_WEITER(self, gcmd):
        st = self.state
        if st == 'SPULE':
            ace = self._ace()
            if ace.lane_now[self.head] is not None and not ace.lane_now[self.head]['present']:
                gcmd.respond_info('ACE-Sensor sieht noch kein Filament in Fach von T%d' % self.head)
                return self._prompt()
            return self._go('LADEN' if self.do_load else 'SPOOLMAN')
        if st == 'TEST':
            if gcmd.get('ANTWORT', 'ja').lower() == 'nein':
                self.test_tries += 1
                if self.test_tries >= 3:
                    gcmd.respond_info('3 Versuche ohne sauberes Filament: Kopf/Duese pruefen')
                    return self.cmd_ABBRUCH(gcmd)
                return self._go('TEST')
            return self._go('SPOOLMAN')
        if st == 'SPOOLMAN':
            args = []
            for k in ('SPOOL', 'MATERIAL', 'COLOR'):
                v = gcmd.get(k, None)
                if v is not None:
                    args.append('%s=%s' % (k, v))
            if args:
                self._run('D5X_HEAD_SET HEAD=%d %s' % (self.head, ' '.join(args)))
            return self._go('FERTIG')
        raise gcmd.error('Kein Schritt wartet auf Bestaetigung (Zustand %s)' % st)

    def cmd_ZURUECK(self, gcmd):
        if self.state in ('SPULE', 'TEST', 'SPOOLMAN'):
            prev = {'SPULE': 'ENTLADEN', 'TEST': 'LADEN', 'SPOOLMAN': 'TEST'}[self.state]
            return self._go(prev)

    def cmd_ABBRUCH(self, gcmd):
        if self.head >= 0:
            self._run('D5X_ACE_PARK HEAD=%d' % self.head)
        self._run('M104 S0')
        self.state = 'ABBRUCH'
        self._prompt()

    def get_status(self, eventtime):
        return {'state': self.state, 'head': self.head,
                'step_no': STEPS.index(self.state) + 1 if self.state in STEPS else 0,
                'steps': list(STEPS), 'text': self._text() if self.head >= 0 or self.state == 'BEREIT' else '',
                'buttons': [b[0] for b in self._buttons()]}


def load_config(config):
    return FilamentWechsel(config)
