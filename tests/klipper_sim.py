"""DTC (5X) - kleiner Klipper/Kalico-Pruefstand fuer pytest (ohne Hardware, ohne VM).

Bildet das nach, was die D5X-Module und -Makros von Klipper brauchen:
  - Reactor mit Uhr von Hand (advance), Timern und Callbacks
  - G-Code-Dispatcher mit Kalico-Parameterregeln (shlex), Befehlen der Module
  - gcode_macro / delayed_gcode / save_variables aus den echten .cfg-Dateien,
    gerendert mit Jinja2 wie in Klipper (Klammern { } und {% %})
  - gcode_move (Position, absolut/relativ, Versatz), PAUSE_BASE/RESUME_BASE,
    print_stats, Heizungen (Soll), toolhead (homed, Extruder-Position)
Es ist KEIN Bewegungssimulator: Fahrten setzen nur die Position und werden
protokolliert (self.moves). Der echte Test in der Klipper-VM folgt in Teil 3.
"""
import ast
import configparser
import json
import math
import os
import shlex
import sys

import jinja2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXTRAS = os.path.join(ROOT, 'klipper', 'extras')
if EXTRAS not in sys.path:
    sys.path.insert(0, EXTRAS)


class CommandError(Exception):
    pass


class Reactor(object):
    NOW = 0.0
    NEVER = 9.9e99

    def __init__(self):
        self.t = 1000.0
        self.timers = []      # [callback, waketime]
        self.callbacks = []

    def monotonic(self):
        return self.t

    def register_timer(self, cb, waketime=NEVER):
        tm = [cb, waketime if waketime != self.NOW else self.t]
        self.timers.append(tm)
        return tm

    def update_timer(self, tm, waketime):
        tm[1] = waketime

    def unregister_timer(self, tm):
        if tm in self.timers:
            self.timers.remove(tm)

    def register_callback(self, cb):
        self.callbacks.append(cb)

    def run_pending(self):
        while self.callbacks:
            cb = self.callbacks.pop(0)
            cb(self.t)

    def advance(self, dt, step=0.1):
        end = self.t + dt
        while True:
            self.run_pending()
            due = [tm for tm in self.timers if tm[1] <= self.t]
            for tm in due:
                tm[1] = tm[0](self.t)
            self.run_pending()
            if self.t >= end - 1e-9:
                break
            self.t = min(end, self.t + step)


class GCmd(object):
    def __init__(self, gcode, cmd, params, raw):
        self.gcode = gcode
        self.cmd = cmd
        self.params = params
        self.raw = raw
        self.error = CommandError

    def get_command(self):
        return self.cmd

    def get_command_parameters(self):
        return dict(self.params)

    def get_raw_command_parameters(self):
        return self.raw

    def get(self, name, default=Ellipsis, parser=str, minval=None, maxval=None, above=None, below=None):
        v = self.params.get(name.upper())
        if v is None:
            if default is Ellipsis:
                raise CommandError('Error on %s: missing %s' % (self.cmd, name))
            return default
        try:
            v = parser(v)
        except ValueError:
            raise CommandError('Error on %s: unable to parse %s' % (self.cmd, v))
        if minval is not None and v < minval:
            raise CommandError('%s must have minimum of %s' % (name, minval))
        if maxval is not None and v > maxval:
            raise CommandError('%s must have maximum of %s' % (name, maxval))
        if above is not None and v <= above:
            raise CommandError('%s must be above %s' % (name, above))
        return v

    def get_int(self, name, default=Ellipsis, minval=None, maxval=None):
        return self.get(name, default, lambda s: int(float(s)), minval, maxval)

    def get_float(self, name, default=Ellipsis, minval=None, maxval=None, above=None, below=None):
        return self.get(name, default, float, minval, maxval, above, below)

    def respond_info(self, msg, log=True):
        self.gcode.respond_info(msg)


class Config(object):
    error = CommandError

    def __init__(self, printer, name, values):
        self.printer = printer
        self.name = name
        self.values = values

    def get_printer(self):
        return self.printer

    def get_name(self):
        return self.name

    def _get(self, key, default, conv):
        if key in self.values:
            return conv(self.values[key])
        if default is Ellipsis:
            raise CommandError('Option %s fehlt in [%s]' % (key, self.name))
        return default

    def get(self, key, default=Ellipsis):
        return self._get(key, default, str)

    def getint(self, key, default=Ellipsis, minval=None, maxval=None):
        return self._get(key, default, int)

    def getfloat(self, key, default=Ellipsis, minval=None, maxval=None, above=None, below=None):
        return self._get(key, default, float)

    def getboolean(self, key, default=Ellipsis):
        return self._get(key, default, lambda s: str(s).strip().lower() in ('1', 'true', 'yes', 'on'))

    def getchoice(self, key, choices, default=Ellipsis):
        v = self._get(key, default, str)
        return choices[v]


class _SaveVars(object):
    def __init__(self, p):
        self.p = p

    @property
    def allVariables(self):
        return self.p.save_vars


class FakeToolsCalibrate(object):
    """Ersatz fuer [tools_calibrate]: liefert die 'wahre' Duesenmitte am Pin.
    true_off[t]: tatsaechlicher Versatz des Werkzeugs t (mm), pin: Pin-Lage (Kinematik)."""
    def __init__(self, printer, pin=(194.0, -151.6, 33.0)):   # Station CAD v18 (Aufgabe 5)
        self.p = printer
        self.pin = pin
        self.true_off = [[0.0, 0.0, 0.0] for _ in range(10)]   # 10 Docks
        self.noise = 0.0
        self.last_result = [0.0, 0.0, 0.0]
        self.count = 0
        printer.objects['tools_calibrate'] = self
        printer.register_command('TOOL_LOCATE_SENSOR', self.cmd)

    def cmd(self, gcmd):
        h = self.p.objects['d5x_ace'].active_head
        o = self.true_off[h]
        self.count += 1
        self.last_result = [self.pin[i] + o[i] for i in range(3)]
        # wie tools_calibrate: Kopf ruht danach ueber der Mitte
        self.p.pos[0], self.p.pos[1] = self.last_result[0], self.last_result[1]


class Printer(object):
    """Klipper-Drucker im Kleinen mit Makro-Engine."""

    def __init__(self, cfg_files, module_sections=None, tmpdir=None, overrides=None):
        self.reactor = Reactor()
        self.objects = {}
        self.events = {}
        self.commands = {}
        self.log = []            # ausgefuehrte G-Code-Zeilen (nach Rendern)
        self.responses = []
        self.moves = []
        self.remote_calls = []
        self.tmpdir = tmpdir or '/tmp'
        # Zustand
        self.pos = [0.0, 0.0, 0.0, 0.0]    # Werkzeugposition (Kinematik-Koordinaten + E)
        self.offset = [0.0, 0.0, 0.0]
        self.abs_xyz = True
        self.abs_e = True
        self.speed = 25.0
        self.homed = 'xyz'
        self.print_state = 'standby'
        self.filename = ''
        self.is_paused = False
        self.saved_states = {}
        self.targets = {'extruder': 0.0, 'heater_bed': 0.0, 'heater_generic chamber': 0.0,
                        'heater_generic bed_zone2': 0.0}
        self.temps = {'extruder': 22.0, 'heater_bed': 22.0, 'heater_generic chamber': 22.0,
                      'heater_generic bed_zone2': 22.0}
        self.sensor_temps = {'temperature_sensor dock': 25.0}
        self.config_settings = {'input_shaper': {'shaper_freq_x': 0.0, 'shaper_freq_y': 0.0}}
        self.velocity_limit = {}
        self.save_vars = {}
        self.macros = {}         # name -> dict(template, variables, rename)
        self.delayed = {}        # id -> dict(template, timer)
        self.env = jinja2.Environment('{%', '%}', '{', '}', extensions=['jinja2.ext.do'])
        self.objects['gcode'] = self
        self.objects['toolhead'] = self
        self.objects['print_stats'] = self
        self.objects['save_variables'] = _SaveVars(self)
        self.error = CommandError
        self.sections = {}
        for f in cfg_files:
            self._load_cfg(f)
        self.module_objs = {}
        for sec, factory in (module_sections or {}).items():
            vals = dict(self.sections.get(sec, {}))
            vals.update((overrides or {}).get(sec, {}))
            obj = factory(Config(self, sec, vals))
            self.objects[sec] = obj
            self.module_objs[sec] = obj

    # ---------------------------------------------------- Klipper-API
    def get_reactor(self):
        return self.reactor

    def lookup_object(self, name, default=Ellipsis):
        if name in self.objects:
            return self.objects[name]
        if default is Ellipsis:
            raise CommandError('Objekt %s fehlt' % name)
        return default

    def register_event_handler(self, event, cb):
        self.events.setdefault(event, []).append(cb)

    def send_event(self, event, *args):
        for cb in self.events.get(event, []):
            cb(*args)

    def register_command(self, name, fn, desc=None):
        self.commands[name.upper()] = fn

    def respond_info(self, msg, log=True):
        self.responses.append(msg)

    def get_status(self, eventtime):   # print_stats und toolhead teilen sich das Objekt
        return {'state': self.print_state, 'position': list(self.pos)}

    # ---------------------------------------------------- Konfiguration
    def _load_cfg(self, path):
        cp = configparser.RawConfigParser(strict=False, inline_comment_prefixes=(';', '#'))
        cp.optionxform = str
        with open(path) as f:
            cp.read_file(f)
        for sec in cp.sections():
            vals = dict(cp.items(sec))
            self.sections[sec] = vals
            if sec.startswith('gcode_macro '):
                name = sec.split(None, 1)[1].upper()
                variables = {k[9:]: ast.literal_eval(v) for k, v in vals.items() if k.startswith('variable_')}
                tpl = self.env.from_string(vals.get('gcode', ''))
                rename = vals.get('rename_existing')
                self.macros[name] = dict(template=tpl, variables=variables, rename=rename and rename.upper(), src=sec)
            elif sec.startswith('delayed_gcode '):
                name = sec.split(None, 1)[1]
                self.delayed[name] = dict(template=self.env.from_string(vals.get('gcode', '')), wake=None)

    # ---------------------------------------------------- Status fuer Templates
    def gcode_position(self):
        return [self.pos[i] - self.offset[i] for i in range(3)]

    def status(self):
        gp = self.gcode_position()
        st = {
            'gcode_move': {'gcode_position': {'x': gp[0], 'y': gp[1], 'z': gp[2], 'e': self.pos[3]},
                           'position': {'x': self.pos[0], 'y': self.pos[1], 'z': self.pos[2], 'e': self.pos[3]},
                           'homing_origin': {'x': self.offset[0], 'y': self.offset[1], 'z': self.offset[2]},
                           'absolute_coordinates': self.abs_xyz, 'absolute_extrude': self.abs_e,
                           'speed': self.speed, 'speed_factor': 1.0, 'extrude_factor': 1.0},
            'toolhead': {'homed_axes': self.homed, 'extruder': 'extruder', 'position': list(self.pos),
                         'axis_maximum': {'z': 581.0}},
            'print_stats': {'state': self.print_state, 'filename': self.filename},
            'pause_resume': {'is_paused': self.is_paused},
            'extruder': {'target': self.targets['extruder'], 'temperature': self.temps['extruder'], 'can_extrude': True},
            'heater_bed': {'target': self.targets['heater_bed'], 'temperature': self.temps['heater_bed']},
            'heater_generic chamber': {'target': self.targets['heater_generic chamber'], 'temperature': self.temps['heater_generic chamber']},
            'save_variables': {'variables': dict(self.save_vars)},
            'heater_generic bed_zone2': {'target': self.targets['heater_generic bed_zone2'],
                                         'temperature': self.temps['heater_generic bed_zone2']},
            'configfile': {'settings': self.config_settings},
        }
        for k, v in self.sensor_temps.items():
            st[k] = {'temperature': v}
        for name, m in self.macros.items():
            st['gcode_macro ' + name] = dict(m['variables'])
            st['gcode_macro ' + m['src'].split(None, 1)[1]] = dict(m['variables'])
        for sec, obj in self.module_objs.items():
            if hasattr(obj, 'get_status'):
                st[sec] = obj.get_status(self.reactor.t)
        for k, v in self.objects.items():
            if k.startswith('virtual:') and hasattr(v, 'get_status'):
                st[k[8:]] = v.get_status(self.reactor.t)
        return st

    # ---------------------------------------------------- G-Code ausfuehren
    def run_script(self, script):
        for line in script.split('\n'):
            self._line(line)

    run_script_from_command = run_script

    def _line(self, line):
        line = line.strip()
        if not line or line.startswith('#') or line.startswith(';'):
            return
        if ';' in line:
            line = line.split(';', 1)[0].strip()
        parts = line.split(None, 1)
        cmd = parts[0].upper()
        raw = parts[1] if len(parts) > 1 else ''
        params = self._params(cmd, raw)
        self.log.append(line)
        if cmd in self.macros and not self._is_renamed_base(cmd):
            return self._run_macro(cmd, params, raw)
        base = self._base_of(cmd)
        if base:
            cmd = base
        if cmd in self.commands:
            return self.commands[cmd](GCmd(self, cmd, params, raw))
        h = getattr(self, 'cmd_' + cmd.replace('.', '_'), None)
        if h is None:
            raise CommandError('Unknown command:"%s"' % cmd)
        return h(params)

    def _params(self, cmd, raw):
        if cmd[0] in 'GMT' and cmd[1:].replace('.', '').isdigit():
            out = {}
            for tok in raw.split():
                out[tok[0].upper()] = tok[1:]
            return out
        s = shlex.shlex(raw, posix=True)
        s.whitespace_split = True
        s.commenters = '#;'
        out = {}
        for tok in s:
            k, v = tok.split('=', 1)
            out[k.upper()] = v
        return out

    def _is_renamed_base(self, cmd):
        return False

    def _base_of(self, cmd):
        for name, m in self.macros.items():
            if m['rename'] == cmd:
                return 'BASE:' + name
        return None

    def _run_macro(self, name, params, raw):
        m = self.macros[name]
        ctx = dict(m['variables'])
        ctx.update(self._tpl_ctx())
        ctx['params'] = params
        ctx['rawparams'] = raw
        out = m['template'].render(**ctx)
        self.run_script(out)

    def _tpl_ctx(self):
        return {'printer': self.status(),
                'action_respond_info': lambda msg: self.responses.append(msg) or '',
                'action_raise_error': self._raise,
                'action_call_remote_method': lambda method, **kw: self.remote_calls.append((method, kw)) or '',
                'action_emergency_stop': self._raise,
                'math': math}

    def _raise(self, msg='Fehler'):
        raise CommandError(msg)

    # ---------------------------------------------------- eingebaute Befehle
    def __getattr__(self, item):
        if item.startswith('cmd_BASE:'):
            name = item[9:]
            return lambda params: self._builtin_base(name, params)
        raise AttributeError(item)

    def _builtin_base(self, macro_name, params):
        # rename_existing: urspruenglicher Klipper-Befehl
        orig = self.macros[macro_name]['rename']
        h = getattr(self, 'base_' + orig.replace('.', '_'))
        return h(params)

    def base_PAUSE_BASE(self, p):
        if not self.is_paused:
            self.saved_states['PAUSE_STATE'] = self._save_state()
            self.is_paused = True
            if self.print_state == 'printing':
                self.print_state = 'paused'

    def base_RESUME_BASE(self, p):
        if self.is_paused:
            self._restore_state(self.saved_states['PAUSE_STATE'], move=True)
            self.is_paused = False
            if self.print_state == 'paused':
                self.print_state = 'printing'

    def base_CANCEL_PRINT_BASE(self, p):
        self.is_paused = False
        self.print_state = 'cancelled'

    def base_M104_1(self, p):
        self.targets['extruder'] = float(p.get('S', 0))

    def base_M109_1(self, p):
        self.base_M104_1(p)

    def _save_state(self):
        return dict(pos=list(self.pos), offset=list(self.offset), abs_xyz=self.abs_xyz, abs_e=self.abs_e, speed=self.speed)

    def _restore_state(self, s, move=False):
        gp = [s['pos'][i] - s['offset'][i] for i in range(3)]
        self.offset = list(s['offset'])
        self.abs_xyz, self.abs_e, self.speed = s['abs_xyz'], s['abs_e'], s['speed']
        if move:
            target = [gp[i] + self.offset[i] for i in range(3)]
            if any(abs(target[i] - self.pos[i]) > 1e-6 for i in range(3)):
                self.moves.append(('restore', tuple(round(t, 3) for t in target)))
            self.pos[:3] = target

    def cmd_SAVE_GCODE_STATE(self, p):
        self.saved_states[p.get('NAME', 'default')] = self._save_state()

    def cmd_RESTORE_GCODE_STATE(self, p):
        self._restore_state(self.saved_states[p.get('NAME', 'default')], move=p.get('MOVE', '0') == '1')

    def cmd_G90(self, p):
        self.abs_xyz = True

    def cmd_G91(self, p):
        self.abs_xyz = False

    def cmd_M82(self, p):
        self.abs_e = True

    def cmd_M83(self, p):
        self.abs_e = False

    def cmd_G1(self, p):
        if 'F' in p:
            self.speed = float(p['F']) / 60.0
        moved = False
        for i, a in enumerate('XYZ'):
            if a in p:
                v = float(p[a])
                self.pos[i] = v + self.offset[i] if self.abs_xyz else self.pos[i] + v
                moved = True
        if 'E' in p:
            v = float(p['E'])
            self.pos[3] = v if self.abs_e else self.pos[3] + v
        if moved:
            self.moves.append(('G1', tuple(round(x, 3) for x in self.gcode_position())))

    cmd_G0 = cmd_G1

    def cmd_G4(self, p):
        pass

    def cmd_M400(self, p):
        pass

    def cmd_G28(self, p):
        self.homed = 'xyz'

    def cmd_SET_GCODE_OFFSET(self, p):
        for i, a in enumerate('XYZ'):
            if a in p:
                self.offset[i] = float(p[a])

    def cmd_RESPOND(self, p):
        self.responses.append(p.get('MSG', ''))

    def cmd_M140(self, p):
        self.targets['heater_bed'] = float(p.get('S', 0))

    def cmd_M190(self, p):
        self.cmd_M140(p)
        self.temps['heater_bed'] = self.targets['heater_bed']

    def cmd_TEMPERATURE_WAIT(self, p):
        sensor = p.get('SENSOR', 'extruder')
        if sensor in self.targets:
            self.temps[sensor] = self.targets[sensor]
        self.waits = getattr(self, 'waits', []) + [(sensor, p.get('MINIMUM'))]

    def cmd_TURN_OFF_HEATERS(self, p):
        for k in self.targets:
            self.targets[k] = 0.0

    def cmd_SET_HEATER_TEMPERATURE(self, p):
        self.targets['heater_generic ' + p['HEATER']] = float(p.get('TARGET', 0))

    def cmd_SET_GCODE_VARIABLE(self, p):
        m = self.macros[p['MACRO'].upper()]
        if p['VARIABLE'] not in m['variables']:
            raise CommandError("Unknown gcode_macro variable '%s'" % p['VARIABLE'])
        val = ast.literal_eval(p['VALUE'])
        json.dumps(val)
        m['variables'][p['VARIABLE']] = val

    def cmd_SAVE_VARIABLE(self, p):
        self.save_vars[p['VARIABLE']] = ast.literal_eval(p['VALUE'])

    def cmd_UPDATE_DELAYED_GCODE(self, p):
        d = self.delayed[p['ID']]
        dur = float(p.get('DURATION', 0))
        if d.get('timer') is not None:
            self.reactor.unregister_timer(d['timer'])
            d['timer'] = None
        if dur > 0:
            def fire(t, d=d):
                d['timer'] = None
                ctx = self._tpl_ctx()
                self.run_script(d['template'].render(**ctx))
                return self.reactor.NEVER
            d['timer'] = self.reactor.register_timer(fire, self.reactor.t + dur)

    def cmd_SDCARD_PRINT_FILE(self, p):
        self.filename = p.get('FILENAME', '')
        self.print_state = 'printing'

    def cmd_BED_MESH_CLEAR(self, p):
        pass

    # --- fuer printer.cfg / macros.cfg (2.5)
    def base_M140_1(self, p):
        self.targets['heater_bed'] = float(p.get('S', 0))

    def base_M190_1(self, p):
        self.base_M140_1(p)
        self.temps['heater_bed'] = self.targets['heater_bed']

    def cmd_CLEAR_PAUSE(self, p):
        self.is_paused = False

    def cmd_SET_VELOCITY_LIMIT(self, p):
        self.velocity_limit = dict(p)

    def cmd_M106(self, p):
        pass

    def cmd_M107(self, p):
        pass

    def cmd_G92(self, p):
        if 'E' in p:
            self.pos[3] = float(p['E'])

    # ---------------------------------------------------- Hilfen fuer Tests
    def start(self):
        self.send_event('klippy:ready')
        self.reactor.advance(0.0)

    def gcode(self, script):
        self.run_script(script)
        self.reactor.run_pending()
