"""Aufgabe 2.5 - printer.cfg / macros.cfg: Aufbau, Pins, Delta-Grenzen, Druckstart."""
import configparser
import math
import os
import re

import pytest

from klipper_sim import Printer, ROOT, CommandError
import d5x_ace as A
import d5x_duesen_xy as DX

KL = os.path.join(ROOT, 'klipper')


def load(path):
    cp = configparser.RawConfigParser(strict=False, inline_comment_prefixes=('#', ';'))
    cp.optionxform = str
    with open(path) as f:
        cp.read_file(f)
    return cp


def all_sections():
    """printer.cfg mit allen [include]s; doppelte Abschnitte melden."""
    seen, dup = {}, []
    main = load(os.path.join(KL, 'printer.cfg'))
    files = ['printer.cfg'] + [s.split(None, 1)[1] for s in main.sections() if s.startswith('include ')]
    for fn in files:
        cp = load(os.path.join(KL, fn))
        for s in cp.sections():
            if s.startswith('include '):
                continue
            if s in seen:
                dup.append((s, seen[s], fn))
            seen[s] = (fn, dict(cp.items(s)))
    return files, seen, dup


def test_includes_exist_and_no_duplicate_sections():
    files, seen, dup = all_sections()
    for fn in files:
        assert os.path.exists(os.path.join(KL, fn)), fn
    assert dup == []


def test_octopus_pins_unique():
    _, seen, _ = all_sections()
    used = {}
    for sec, (fn, opts) in seen.items():
        for k, v in opts.items():
            if not k.endswith('pin') or ':' in v:
                continue
            pin = re.sub(r'^[\^~!]+', '', v.strip())
            if re.fullmatch(r'P[A-G]\d{1,2}', pin):
                assert pin not in used, '%s doppelt: %s und %s' % (pin, used[pin], sec)
                used[pin] = sec
    # Motorplaetze 0-2 belegt, 3-7 frei fuer E-Plan 2
    for p in ('PG4', 'PF9', 'PC13', 'PE2', 'PE6'):
        assert p not in used


def test_delta_geometry():
    _, seen, _ = all_sections()
    pr = seen['printer'][1]
    a = seen['stepper_a'][1]
    R, L = float(pr['delta_radius']), float(a['arm_length'])
    pe = float(a['position_endstop'])
    assert abs(pe - (1261 - 191 - math.sqrt(L * L - R * R))) < 0.01
    limit_z = pe + math.sqrt(L * L - R * R) - L        # Kegelbeginn wie klippy/kinematics/delta.py
    pr_r = float(pr['print_radius'])
    # Docks und Station in Kinematik-Koordinaten (Bett + 0/50)
    v = Printer([os.path.join(KL, 'd5x_werkzeug.cfg')]).macros['_D5X_VARS']['variables']
    for x in v['dock_x']:
        r = math.hypot(x + v['base_offset_x'], v['dock_y'] + v['base_offset_y'])
        assert r < pr_r
        assert v['dock_z'] < limit_z - 5          # Dockhoehe unter dem Kegel (Reserve 5 mm)
    # Druckraum Bett-Radius 210
    assert math.hypot(0, 210 + v['base_offset_y']) < pr_r
    assert float(pr['max_velocity']) == 1000 and float(pr['max_accel']) == 12000
    for s in 'abc':
        st = seen['stepper_' + s][1]
        assert float(st['rotation_distance']) == 66 and int(st['microsteps']) == 16


@pytest.fixture
def p(tmp_path):
    cfg = [os.path.join(KL, f) for f in ('d5x_ace.cfg', 'd5x_pause.cfg', 'd5x_werkzeug.cfg',
                                         'd5x_duesen_xy.cfg', 'd5x_pen.cfg', 'macros.cfg')]
    pr = Printer(cfg, {'d5x_ace': A.load_config, 'd5x_duesen_xy': DX.load_config},
                 overrides={'d5x_ace': {'state_file': str(tmp_path / 'h.json')}})
    from klipper_sim import FakeToolsCalibrate
    pr.objects['tools_calibrate'] = FakeToolsCalibrate(pr)
    for c in ('D5X_ERROR_DETECT_START', 'D5X_ERROR_DETECT_STOP'):
        pr.commands.setdefault(c, lambda g, c=c: pr.responses.append(c))
    pr.start()
    pr.homed = ''
    return pr


def test_print_start_without_station_warns(p):
    with pytest.raises(CommandError, match='Messpunkt'):    # Messprotokoll 15.12.: nicht still weiterlaufen
        p.gcode('PRINT_START BED=60 EXTRUDER=220 TOOL=1')
    p.gcode('PRINT_START BED=60 EXTRUDER=220 TOOL=1 SKIP_XY_CHECK=1')
    assert not any(l.startswith('NOZZLE_XY_CHECK') for l in p.log)
    assert any('nicht eingemessen' in r for r in p.responses)
    assert p.objects['d5x_ace'].active_head == 1


def test_print_start_flow(p):
    p.gcode('G28')
    p.gcode('NOZZLE_XY_CHECK CALIBRATE=1')
    p.log.clear()
    p.gcode('PRINT_START BED=65 CHAMBER=70 EXTRUDER=245 TOOL=3 TOOLS=3,6')
    assert p.homed == 'xyz'
    assert p.targets['heater_bed'] == 65 and p.targets['heater_generic bed_zone2'] == 65
    assert p.targets['heater_generic chamber'] == 55          # auf Dock-Grenze begrenzt
    assert p.objects['d5x_ace'].active_head == 3
    assert p.targets['extruder'] == 245
    assert p.macros['_D5X_TEMPS']['variables']['t'][3] == 245
    log = '\n'.join(p.log)
    assert 'NOZZLE_XY_CHECK T=3,6' in log
    assert log.index('M190 S65') < log.index('NOZZLE_XY_CHECK') < log.index('_D5X_PURGE')
    assert 'D5X_ERROR_DETECT_START' in p.responses
    # nach dem Start: Werkzeugversatz = Grundversatz (+ Messwert), y ~ 50
    assert abs(p.offset[1] - 50.0) < 0.2


def test_print_end_keeps_motors_and_heaters_off(p):
    p.gcode('PRINT_START BED=60 EXTRUDER=220 TOOL=1 SKIP_XY_CHECK=1')   # 10 Docks: T0-T3 und T6-T9 Duesen, T4 leer, T5 Stift
    p.gcode('PRINT_END')
    assert p.targets['extruder'] == 0 and p.targets['heater_bed'] == 0
    assert p.targets['heater_generic bed_zone2'] == 0
    assert not any(l.startswith('M84') for l in p.log)


def test_dock_guard(p):
    p.gcode('M141 S50')
    p.sensor_temps['temperature_sensor dock'] = 56.0
    p.gcode('UPDATE_DELAYED_GCODE ID=_D5X_DOCK_GUARD DURATION=1')
    p.reactor.advance(1.5)
    assert p.targets['heater_generic chamber'] == 0
    assert not p.is_paused
    p.print_state = 'printing'
    p.gcode('G28')
    p.sensor_temps['temperature_sensor dock'] = 61.0
    p.reactor.advance(6.0)
    assert p.is_paused


def test_tempo_needs_shaper(p):
    with pytest.raises(CommandError):
        p.gcode('D5X_TEMPO STUFE=voll')
    p.config_settings['input_shaper']['shaper_freq_x'] = 52.0
    p.gcode('D5X_TEMPO STUFE=voll')
    assert p.velocity_limit['ACCEL'] == '20000'


def test_licht_und_notaus(tmp_path):
    # Abgleich STAND: LICHT / LICHT_UMSCHALTEN / D5X_NOTAUS (Handy-App, Touchscreen)
    pr = Printer([os.path.join(KL, 'd5x_bedienung.cfg')], {})
    pins = []
    pr.commands['SET_PIN'] = lambda g: pins.append((g.get('PIN'), g.get_float('VALUE')))
    pr.commands['M112'] = lambda g: pins.append(('M112', 1.0))
    pr.start()
    pr.gcode('LICHT')
    assert pins == [('licht_dock', 0.6), ('licht_ring', 0.6), ('licht_decke', 0.6)]
    pins.clear()
    pr.gcode('LICHT_UMSCHALTEN')
    assert pins == [('licht_dock', 0.0), ('licht_ring', 0.0), ('licht_decke', 0.0)]
    pins.clear()
    pr.gcode('LICHT KANAL=ring VALUE=1.5')
    assert pins == [('licht_ring', 1.0)]
    pins.clear()
    pr.gcode('D5X_NOTAUS')
    assert pins == [('M112', 1.0)]


def test_print_start_rejects_non_nozzle_tool(p):
    # Messprotokoll 15.12.: T5 (Stift) / T4 (leer) sind keine Duesen -> Abbruch vor dem Heizen
    for t in (4, 5):
        with pytest.raises(CommandError, match='keine Duese'):
            p.gcode('PRINT_START BED=60 EXTRUDER=220 TOOL=%d SKIP_XY_CHECK=1' % t)


def test_purge_goes_via_z40_not_z5(p):
    p.gcode('G28')
    p.gcode('G1 Z520')
    p.log.clear()
    p.gcode('_D5X_PURGE')
    zs = [l for l in p.log if l.startswith('G1 Z')]
    assert zs and zs[0].startswith('G1 Z40')


GCODE_DIR = os.path.join(os.environ.get('D5X_SLICER', 'C:/dev/D5XSlicer'), 'docs', 'd5x', 'testgcode')


@pytest.mark.skipif(not os.path.isdir(GCODE_DIR), reason='Slicer-Test-G-Codes nicht vorhanden')
@pytest.mark.parametrize('name', ['test_T0_einfarbig', 'test_T0_T1_zweifarbig', 'test_T3_T0_fein', 'test_T3_T7_fein', 'test_T9_T6_grob'])
def test_slicer_testgcode_runs_in_macros(p, name):
    """Messprotokoll 15.12.: die vom Slicer-Profil erzeugten Test-G-Codes laufen durch PRINT_START (kein Abbruch bei T0)."""
    for c in ('SET_PRINT_STATS_INFO', 'D5X_PRIME_STATION'):
        p.commands.setdefault(c, lambda g, c=c: p.responses.append(c))
    p.gcode('G28')
    p.gcode('NOZZLE_XY_CHECK CALIBRATE=1')
    lines = [l.split(';')[0].strip() for l in open(os.path.join(GCODE_DIR, name + '.gcode'), encoding='utf-8')]
    for l in lines:
        if l and not l.startswith(('G1', 'G90', 'M83')):
            p.gcode(l)
    assert any(r == 'D5X_ERROR_DETECT_START' for r in p.responses)


@pytest.mark.parametrize('dock', [4, 5])
def test_reserved_docks_cannot_print_or_heat(p, dock):
    for line in (f'PRINT_START TOOL=0 TOOLS=0,{dock}', f'M104 T{dock} S215',
                 f'M109 T{dock} S210', f'D5X_HEAD_SET HEAD={dock} NOZZLE=0.5'):
        with pytest.raises(CommandError, match='Duese|Heizduese'):
            p.gcode(line)
    assert p.objects['d5x_ace'].heads[dock]['nozzle'] == 0
    assert not p.targets.get('extruder', 0)
    assert not p.homed


def test_pen_and_coarse_nozzle(p):
    p.gcode('G28')
    p.commands['M302'] = lambda g: p.responses.append('M302 P' + g.get('P'))
    p.gcode('T5')
    assert 'M302 P0' in p.responses
    ace = p.objects['d5x_ace']
    assert ace.active_head == 5 and not p.targets.get('extruder', 0)
    with pytest.raises(CommandError, match='Heizduese'):
        p.gcode('M104 S215')
    p.gcode('T9')
    assert ace.active_head == 9 and ace.heads[9]['nozzle'] == 1.0
    assert not p.macros['_D5X_PEN_VARS']['variables']['aktiv']
