# DTC (5X) - Duesen-XY-Pruefung an der Station oben am Dock (Aufgabe 2.2, F1-F5)
#
# Abschnitt [d5x_duesen_xy] (siehe klipper/d5x_duesen_xy.cfg).
# Messung: Kontakt-Pin (Nudge-Bauart) ueber [tools_calibrate] aus
# viesturz/klipper-toolchanger (GPL-3.0): 4 seitliche Tastungen +/-X, +/-Y
# -> Mitte. Optional zusaetzlich Wirbelstrom-Spule LDC1612 (d5x_eddy_xy.py).
# Dieses Modul bewertet das Ergebnis je Werkzeug:
#   Abweichung < ok_limit (0,05)            -> ok
#   ok_limit ... fix_limit (0,05 ... 0,15)  -> Versatz automatisch korrigieren + speichern
#   > fix_limit (0,15)                      -> nicht uebernehmen, Pause (wenn Druck) + Meldung
# Versatz je Werkzeug = gemessene Duesenmitte - Pin-Lage (Pin fest am Rahmen),
# gespeichert in save_variables als d5x_offset_t<n> = {'x','y','z'}; Pin-Lage d5x_pin.
# Lizenz: GNU GPL v3.
import math

N_TOOLS = 10          # 10 Docks (CAD v18); T5 = Stift, T4 leer: ohne Duese, werden nicht gemessen


def classify(dev, ok_limit=0.05, fix_limit=0.15):
    """dev = XY-Abweichung in mm (Betrag)."""
    if dev < ok_limit:
        return 'ok'
    if dev <= fix_limit:
        return 'korrigiert'
    return 'zu_gross'


def evaluate(meas, ref, old_off, ok_limit=0.05, fix_limit=0.15):
    """meas: gemessene Duesenmitte (x, y, z) in Maschinenkoordinaten,
    ref: Pin-Lage (x, y, z), old_off: gespeicherter Versatz dict(x, y, z).
    Rueckgabe dict(new_off, dx, dy, dz, dev, status)."""
    new = {'x': meas[0] - ref[0], 'y': meas[1] - ref[1], 'z': meas[2] - ref[2]}
    dx, dy, dz = new['x'] - old_off.get('x', 0.0), new['y'] - old_off.get('y', 0.0), new['z'] - old_off.get('z', 0.0)
    dev = math.hypot(dx, dy)
    st = classify(dev, ok_limit, fix_limit)
    keep = dict(old_off)
    if st == 'korrigiert':
        keep['x'], keep['y'] = new['x'], new['y']       # Z nur anzeigen, nicht korrigieren (F: XY)
    return dict(new_off=keep, measured_off=new, dx=dx, dy=dy, dz=dz, dev=dev, status=st)


class D5xDuesenXY(object):
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object('gcode')
        self.ok_limit = config.getfloat('ok_limit', 0.05, above=0.0)
        self.fix_limit = config.getfloat('fix_limit', 0.15, above=0.0)
        self.check_every = config.getint('check_every', 0, minval=0)   # 0 = keine Pruefung mitten im Druck
        self.reference_tool = config.getint('reference_tool', 0, minval=0, maxval=N_TOOLS - 1)
        self.pause_macro = config.get('pause_macro', 'D5X_PAUSE_PARK')
        self.notify_macro = config.get('notify_macro', '_D5X_NOTIFY')
        self.results = [None] * N_TOOLS
        self.history = []
        self.need_check = False       # nach Kollision / Start
        self.need_home = False
        for name, fn, desc in (
                ('D5X_XY_EVAL', self.cmd_EVAL, 'Messung bewerten T= [MODE=check|calibrate] [X= Y= Z=] [SOURCE=pin|eddy]'),
                ('D5X_XY_ACCEPT', self.cmd_ACCEPT, 'Letzte Messung von T= trotz Grenzwert uebernehmen'),
                ('D5X_XY_RESET', self.cmd_RESET, 'Pin-Lage vergessen (neu kalibrieren)'),
                ('D5X_XY_FLAG', self.cmd_FLAG, 'NEED_CHECK=0/1 NEED_HOME=0/1'),
                ('D5X_XY_REPORT', self.cmd_REPORT, 'Letzte Ergebnisse je Werkzeug'),
        ):
            self.gcode.register_command(name, fn, desc=desc)

    # ------------------------------------------------ Speicher
    def _vars(self):
        sv = self.printer.lookup_object('save_variables', None)
        return dict(getattr(sv, 'allVariables', {}) or {}) if sv else {}

    def _save(self, name, value):
        self.gcode.run_script_from_command('SAVE_VARIABLE VARIABLE=%s VALUE="%s"' % (name, repr(value)))

    def _offset(self, t):
        return dict(self._vars().get('d5x_offset_t%d' % t, {'x': 0.0, 'y': 0.0, 'z': 0.0}))

    def _ref_name(self, source):
        return 'd5x_pin' if source == 'pin' else 'd5x_coil'

    def _printing(self):
        ps = self.printer.lookup_object('print_stats', None)
        return ps is not None and ps.get_status(self.reactor.monotonic()).get('state') == 'printing'

    def _measured(self, gcmd):
        if gcmd.get('X', None) is not None:
            return (gcmd.get_float('X'), gcmd.get_float('Y'), gcmd.get_float('Z', 0.0))
        tc = self.printer.lookup_object('tools_calibrate', None)
        if tc is None:
            raise gcmd.error('D5X_XY_EVAL: kein [tools_calibrate] und keine X/Y angegeben')
        r = tc.last_result
        return (r[0], r[1], r[2])

    # ------------------------------------------------ Befehle
    def cmd_EVAL(self, gcmd):
        t = gcmd.get_int('T', minval=0, maxval=N_TOOLS - 1)
        mode = gcmd.get('MODE', 'check').lower()
        source = gcmd.get('SOURCE', 'pin').lower()
        meas = self._measured(gcmd)
        refname = self._ref_name(source)
        ref = self._vars().get(refname)
        if mode == 'calibrate' and (ref is None or t == self.reference_tool):
            if t != self.reference_tool and ref is None:
                raise gcmd.error('Erst Referenzwerkzeug T%d kalibrieren' % self.reference_tool)
            if t == self.reference_tool:
                ref = {'x': meas[0], 'y': meas[1], 'z': meas[2]}
                self._save(refname, ref)
        if ref is None:
            raise gcmd.error('Station noch nicht kalibriert: NOZZLE_XY_CHECK CALIBRATE=1')
        refv = (ref['x'], ref['y'], ref['z'])
        old = self._offset(t)
        r = evaluate(meas, refv, old, self.ok_limit, self.fix_limit)
        if mode == 'calibrate':
            r['status'] = 'kalibriert'
            r['new_off'] = r['measured_off']
        r.update(tool=t, source=source, time=self.reactor.monotonic())
        self.results[t] = r
        self.history = (self.history + [r])[-200:]
        if r['status'] in ('korrigiert', 'kalibriert'):
            self._save('d5x_offset_t%d' % t, {k: round(v, 4) for k, v in r['new_off'].items()})
        msg = 'T%d Duesen-XY %s: dX %+.3f dY %+.3f (|%.3f| mm), dZ %+.3f' % (
            t, r['status'], r['dx'], r['dy'], r['dev'], r['dz'])
        gcmd.respond_info(msg)
        if r['status'] == 'zu_gross':
            if self._printing():
                self.gcode.run_script_from_command('%s REASON=duesen_xy HEAD=%d' % (self.pause_macro, t))
            self.gcode.run_script_from_command('%s LEVEL=error MSG="%s. Grenze %.2f mm: nicht uebernommen. Duese pruefen, dann D5X_XY_ACCEPT T=%d"'
                                               % (self.notify_macro, msg, self.fix_limit, t))
        elif r['status'] == 'korrigiert':
            self.gcode.run_script_from_command('%s LEVEL=info MSG="%s"' % (self.notify_macro, msg))

    def cmd_ACCEPT(self, gcmd):
        t = gcmd.get_int('T', minval=0, maxval=N_TOOLS - 1)
        r = self.results[t]
        if r is None:
            raise gcmd.error('Keine Messung fuer T%d' % t)
        off = dict(r['new_off'])
        off['x'], off['y'] = r['measured_off']['x'], r['measured_off']['y']
        self._save('d5x_offset_t%d' % t, {k: round(v, 4) for k, v in off.items()})
        r['status'] = 'uebernommen'
        gcmd.respond_info('T%d: Versatz uebernommen' % t)

    def cmd_RESET(self, gcmd):
        self._save(self._ref_name(gcmd.get('SOURCE', 'pin').lower()), None)

    def cmd_FLAG(self, gcmd):
        if gcmd.get('NEED_CHECK', None) is not None:
            self.need_check = bool(gcmd.get_int('NEED_CHECK'))
        if gcmd.get('NEED_HOME', None) is not None:
            self.need_home = bool(gcmd.get_int('NEED_HOME'))

    def cmd_REPORT(self, gcmd):
        lines = ['Duesen-XY (ok < %.2f, korrigieren bis %.2f mm):' % (self.ok_limit, self.fix_limit)]
        for t, r in enumerate(self.results):
            o = self._offset(t)
            lines.append('T%d  Versatz X %+.3f Y %+.3f  letzte: %s' % (
                t, o.get('x', 0), o.get('y', 0), '-' if r is None else '%s |%.3f|' % (r['status'], r['dev'])))
        gcmd.respond_info('\n'.join(lines))

    def get_status(self, eventtime):
        res = []
        for r in self.results:
            res.append({} if r is None else {'status': r['status'], 'dx': round(r['dx'], 4), 'dy': round(r['dy'], 4),
                                             'dz': round(r['dz'], 4), 'dev': round(r['dev'], 4), 'source': r['source']})
        return {'results': res, 'need_check': self.need_check, 'need_home': self.need_home,
                'ok_limit': self.ok_limit, 'fix_limit': self.fix_limit, 'check_every': self.check_every,
                'reference_tool': self.reference_tool}


def load_config(config):
    return D5xDuesenXY(config)
