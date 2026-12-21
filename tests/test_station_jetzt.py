"""Vorlagen-Test D5X_PRIME_STATION (d5x-jetzt, fuehrender Satz seit 18.12.): das Makro gibt es, es faehrt nur senkrecht
in die Station hinein und heraus, waagrecht nur auf Freihoehe (Druckhoehe + 10, mindestens 80), nie auf Dockhoehe."""
import ast
import configparser
import os
import re
from collections import namedtuple

import jinja2
import pytest

KL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'klipper')
Coord = namedtuple('Coord', 'x y z e')


def macro(name, datei='d5x_station.cfg'):
    c = configparser.RawConfigParser()
    c.read([os.path.join(KL, datei)], encoding='utf-8')
    sec = 'gcode_macro ' + name
    var = {k[9:]: ast.literal_eval(v.split('#')[0].strip()) for k, v in c.items(sec) if k.startswith('variable_')}
    env = jinja2.Environment('{%', '%}', '{', '}', extensions=['jinja2.ext.do'])
    return env.from_string('\n'.join(l.split('#')[0] for l in c.get(sec, 'gcode').splitlines())), var


def fail(msg):
    raise ValueError(msg)


def render(head_z, gcode_z, tool=3, active=3):
    tpl, var = macro('D5X_PRIME_STATION')
    heads = [{'nozzle': n} for n in (0.25, 0.5, 0.5, 0.5, 0, 0, 0.5, 0.5, 0.5, 1.0)]
    printer = {'d5x_ace': {'active_head': active, 'heads': heads},
               'gcode_macro _D5X_VARS': {'base_offset_x': 0.0, 'base_offset_y': 50.0, 'dock_z': 520.0},
               'save_variables': {'variables': {}}, 'toolhead': {'homed_axes': 'xyz', 'position': Coord(0, 0, head_z, 0), 'extruder': 'extruder'},
               'gcode_move': {'gcode_position': Coord(10, 20, gcode_z, 0)}, 'extruder': {'target': 215.0, 'can_extrude': True}}
    out = tpl.render(params={'TOOL': str(tool), 'TEMP': '215', 'MM3': '10.5', 'TYPE': 'PLA'}, printer=printer,
                     action_raise_error=fail, **var)
    return [l.strip() for l in out.splitlines() if l.strip()]


def test_station_macro_exists_and_is_included():
    assert 'gcode_macro D5X_PRIME_STATION' in open(os.path.join(KL, 'd5x_station.cfg'), encoding='utf-8').read()
    assert '[include d5x_station.cfg]' in open(os.path.join(KL, 'printer.cfg'), encoding='utf-8').read()


def test_only_vertical_in_and_out_never_dock_height():
    out = render(head_z=1.2, gcode_z=1.2)
    zs = [float(m.group(1)) for l in out for m in [re.match(r'G1 Z(-?[\d.]+)', l)] if m]
    assert 520.0 not in zs and zs[0] == 80.0 and zs[-1] == 80.0
    i_xy = [i for i, l in enumerate(out) if l.startswith('G1 X')]
    # erste waagrechte Fahrt erst nach dem Hochfahren, letzte vor dem senkrechten Herausfahren
    assert out.index('G1 Z80.0 F3000') < i_xy[0] and i_xy[-1] < len(out) - 2
    assert out[-3:] == ['G1 Z40.0 F3000', 'G1 Z80.0 F3000', 'RESTORE_GCODE_STATE NAME=d5x_station MOVE=0']


def test_tall_print_and_wrong_tool():
    zs = [float(m.group(1)) for l in render(150.0, 150.0) for m in [re.match(r'G1 Z(-?[\d.]+)', l)] if m]
    assert zs[0] == 160.0 and zs[-1] == 160.0
    with pytest.raises(ValueError):
        render(1.2, 1.2, tool=5, active=5)        # Stift ist keine Duese
    with pytest.raises(ValueError):
        render(1.2, 1.2, tool=6, active=3)        # nicht das Werkzeug am Kopf
