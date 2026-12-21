"""Vorlagen-Tests der aus dem Twin-Satz (D5X-Klipper) uebernommenen Teile in d5x-jetzt (fuehrend seit 18.12.):
Bremse/DC-OK, Papierhoehe des Stifts, Input Shaping (LIS2DW, Punkte Richtung Tuerme), Pause (Frage 3 A)."""
import ast
import configparser
import math
import os
from collections import namedtuple

import jinja2
import pytest

KL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'klipper')
Coord = namedtuple('Coord', 'x y z e')


def cfg(datei):
    c = configparser.RawConfigParser(strict=False)
    c.read([os.path.join(KL, datei)], encoding='utf-8')
    return c


def macro(datei, name):
    c = cfg(datei)
    sec = name if name.startswith(('gcode_macro ', 'delayed_gcode ')) else 'gcode_macro ' + name
    var = {k[9:]: ast.literal_eval(v.split('#')[0].strip()) for k, v in c.items(sec) if k.startswith('variable_')}
    env = jinja2.Environment('{%', '%}', '{', '}', extensions=['jinja2.ext.do'])
    return env.from_string('\n'.join(l.split('#')[0] for l in c.get(sec, 'gcode').splitlines())), var


def run(datei, name, params=None, printer=None):
    def fail(msg):
        raise ValueError(msg)
    tpl, var = macro(datei, name)
    out = tpl.render(params=params or {}, rawparams=' '.join('%s=%s' % kv for kv in (params or {}).items()),
                     printer=printer or {}, action_raise_error=fail, **var)
    return [l.strip() for l in out.splitlines() if l.strip()]


def test_bremse_loesen_schliessen_stromausfall():
    c = cfg('d5x_bremse.cfg')
    assert c.get('output_pin dx_bremse', 'shutdown_value').split('#')[0].strip() == '0'
    assert run('d5x_bremse.cfg', 'G28') == ['_DX_BREMSE AUF=1', '_DX_BASE_G28']
    assert run('d5x_bremse.cfg', 'M84') == ['_DX_BREMSE AUF=0', '_DX_BASE_M84']
    p = {'print_stats': {'state': 'printing', 'filename': 'a.gcode'}, 'virtual_sdcard': {'file_position': 7},
         'gcode_move': {'gcode_position': Coord(0, 0, 3.0, 0)}, 'd5x_ace': {'active_head': 6}}
    out = run('d5x_bremse.cfg', '_DX_STROMAUSFALL', printer=p)
    assert out[-1] == 'M112' and 'SAVE_VARIABLE VARIABLE=dx_ausfall_werkzeug VALUE=6' in out
    assert '[include d5x_bremse.cfg]' in open(os.path.join(KL, 'printer.cfg'), encoding='utf-8').read()


def test_papierhoehe_drei_punkte_und_ohne_taster():
    out = run('d5x_pen.cfg', 'D5X_PAPIER_MESSEN', {'PRINT_MIN': '-50,-40', 'PRINT_MAX': '50,40'}, {'probe': {}})
    assert out.count('PROBE SAMPLES=1') == 3
    with pytest.raises(ValueError):
        run('d5x_pen.cfg', 'D5X_PAPIER_MESSEN', {}, {})                 # ohne [probe]: klare Meldung
    m = dict(macro('d5x_pen.cfg', 'D5X_PAPIER_MESSEN')[1], z0=2.1, z1=2.12, z2=2.08)
    out = run('d5x_pen.cfg', '_D5X_PAPIER_AUSWERTEN', printer={'gcode_macro D5X_PAPIER_MESSEN': m,
                                                                'gcode_move': {'homing_origin': Coord(0, 0, 2.0, 0)}})
    assert 'SET_GCODE_VARIABLE MACRO=_D5X_PEN_VARS VARIABLE=paper_offset VALUE=0.100' in out


def test_input_shaper_lis2dw_punkte_richtung_tuerme():
    c = cfg('printer.cfg')
    assert c.has_section('lis2dw') and c.get('lis2dw', 'i2c_mcu') == 'indxmcu' and not c.has_section('adxl345')
    pts = [tuple(float(v) for v in l.split(',')) for l in c.get('resonance_tester', 'probe_points').splitlines() if l.strip()]
    assert pts[0] == (0.0, 50.0, 20.0)                                   # Bettmitte in Kinematik-Koordinaten
    for (x, y, z), a in zip(pts[1:], (210, 330, 90)):
        assert abs(math.degrees(math.atan2(y - 50, x)) % 360 - a) < 0.5 and abs(math.hypot(x, y - 50) - 150) < 0.5
    assert float(c.get('input_shaper', 'shaper_freq_x').split('#')[0]) == 0


def test_pause_standby_bett_bleibt_kein_abschalten():
    c = macro('d5x_pause.cfg', '_D5X_PARK_CFG')[1]
    assert c['standby_c'] == 150.0 and c['cooldown_s'] == 0
