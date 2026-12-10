"""Aufgabe 2.1 - ACE 2 Pro Treiber + Runout. Aufruf: python3 -m pytest -q tests/"""
import os

import pytest

from klipper_sim import Printer, ROOT, CommandError
import d5x_ace as A
import d5x_ace_mock as M

CFG = [os.path.join(ROOT, 'klipper', f) for f in ('d5x_ace.cfg', 'd5x_pause.cfg', 'd5x_werkzeug.cfg')]


# ------------------------------------------------------------------ Protokoll
def test_codec_roundtrip_mock():
    t = [0.0]
    dev = M.VirtualAce2(clock=lambda: t[0])
    link = A.Ace2Link(M.MockSerial(dev))
    link.request('get_info')
    link.get_status()
    link.poll()
    assert link.info['firmware'] == 'V1.1.34-mock'
    assert len(link.status['slots']) == 4
    assert link.slot(0) == {'present': True, 'state': 'ready'}
    dev.set_remaining(1, 100.0)
    link.feed(1, 60, 50)
    link.get_status(); link.poll()
    assert link.slot(1)['state'] == 'feeding'
    t[0] += 3.0
    link.get_status(); link.poll()
    assert link.slot(1)['state'] == 'ready' and dev.slots[1].remain_mm == pytest.approx(40.0)
    link.feed(1, 100, 50)
    t[0] += 5.0
    link.get_status(); link.poll()
    assert link.slot(1) == {'present': False, 'state': 'ready'}
    link.retract(1, 30, 50)
    t[0] += 1.0
    link.get_status(); link.poll()
    assert link.slot(1)['present']


def test_codec_error_state_and_assist():
    dev = M.VirtualAce2(clock=lambda: 0.0)
    link = A.Ace2Link(M.MockSerial(dev))
    link.assist_on(2, 50); link.get_status(); link.poll()
    assert link.slot(2)['state'] == 'assisting'
    dev.set_error(2, 'stuck_error')
    link.get_status(); link.poll()
    assert link.slot(2)['state'] == 'stuck_error'
    link.feed(2, 10, 50); link.poll()
    assert link.errors and link.errors[-1][1] == 3


# ------------------------------------------------------------------ reine Logik
def H(mat='PLA', col='FF0000', noz=0.5, **kw):
    d = dict(material=mat, color=col, nozzle=noz, enabled=True, spare='auto')
    d.update(kw)
    return d


def test_find_spare_rules():
    heads = [H('PLA', '#ff0000'), H('PLA', 'FF0000'), H('PLA', 'FF0000', 1.0), H('PETG', 'FF0000'),
             H('PLA', '00FF00'), H('PLA', 'FF0000', enabled=False), H('pla', 'ff0000'), H('', '')]
    empty = [False] * 8
    assert A.find_spare(0, heads, empty) == 1              # gleiche Farbe, Schreibweise egal
    assert A.find_spare(0, heads, empty, blocked=[1]) == 6  # 2: andere Duese, 3: anderes Material, 5: aus
    e2 = list(empty); e2[1] = True; e2[6] = True
    assert A.find_spare(0, heads, e2) is None
    assert A.find_spare(0, heads, empty, explicit=[6, 1]) == 6
    assert A.find_spare(0, heads, empty, remaining_g=[0, 100, 0, 0, 0, 0, 900, 0]) == 6
    assert A.find_spare(7, heads, empty) is None           # unbekanntes Filament nie ersetzen
    heads[0]['spare'] = 'none'
    assert A.find_spare(0, heads, empty) is None


def test_apply_swap_chain():
    r = list(range(8))
    r, moved = A.apply_swap(r, 3, 5)
    assert r[3] == 5 and moved == [3]
    r, moved = A.apply_swap(r, 5, 6)
    assert r[3] == 6 and r[5] == 6 and sorted(moved) == [3, 5]


def test_lane_events():
    a = [{'present': True, 'state': 'ready'}] * 3
    b = [{'present': False, 'state': 'ready'}, {'present': True, 'state': 'stuck_error'}, {'present': True, 'state': 'ready'}]
    assert A.lane_events(a, b) == [('empty', 0), ('error', 1, 'stuck_error')]
    assert A.lane_events(b, a) == [('refill', 0)]


# ------------------------------------------------------------------ Klipper-Pruefstand
@pytest.fixture
def sim(tmp_path):
    def make(**ace):
        over = {'d5x_ace': dict({'state_file': str(tmp_path / 'heads.json')}, **ace)}
        p = Printer(CFG, {'d5x_ace': A.load_config}, overrides=over)
        p.start()
        ace_obj = p.objects['d5x_ace']
        p.gcode('D5X_HEAD_SET HEAD=3 MATERIAL=PLA COLOR=FF0000\n'
                'D5X_HEAD_SET HEAD=5 MATERIAL=PLA COLOR=ff0000\n'
                'D5X_HEAD_SET HEAD=2 MATERIAL=PETG COLOR=000000\n'
                'D5X_HEAD_SET HEAD=0 MATERIAL=PLA COLOR=FF0000')   # T0: gleiche Farbe, aber Duese 1,0
        p.save_vars['d5x_offset_t5'] = {'x': 0.12, 'y': -0.08, 'z': 0.02}
        p.save_vars['d5x_offset_t2'] = {'x': -0.05, 'y': 0.03, 'z': 0.0}
        p.reactor.advance(1.0)
        p.print_state = 'printing'
        p.gcode('D5X_ACE_PRINT_START\nM83\nM140 S60\nM104 S215\nG1 X10 Y20 Z0.4 F6000')
        return p, ace_obj
    return make


def extrude(p, mm, at=(12.0, 20.0, 0.4)):
    p.gcode('G1 X%.2f Y%.2f Z%.2f E%.2f F3000' % (at[0], at[1], at[2], mm))
    p.reactor.advance(1.0)


def test_runout_spare_head_continues(sim):
    p, ace = sim()
    p.gcode('T3')
    assert ace.active_head == 3
    p.gcode('G1 X10 Y20 Z0.4')
    ace.mock_devices[0].set_remaining(3, 50.0)
    extrude(p, 60.0)
    assert ace.remap[3] == 5
    assert ace.active_head == 5 and ace.active_logical == 3
    assert not p.is_paused and p.print_state == 'printing'
    assert '_INDX_RELEASE T=3' in p.log and '_INDX_GRAB T=5' in p.log
    gp = p.gcode_position()
    assert gp[0] == pytest.approx(12.0) and gp[1] == pytest.approx(20.0) and gp[2] == pytest.approx(0.4)
    assert p.offset[0] == pytest.approx(0.12) and p.offset[1] == pytest.approx(50 - 0.08)
    assert any('Ersatzkopf T5' in kw['message'] for m, kw in p.remote_calls)
    st = p.status()['d5x_ace']
    assert st['has_alert'] and st['alert']['reason'] == 'swap' and st['alert']['spare'] == 5
    # spaeter im G-Code wieder T3 -> bleibt auf T5
    p.gcode('T2\nT3')
    assert ace.active_head == 5


def test_runout_spare_chain(sim):
    p, ace = sim()
    p.gcode('D5X_HEAD_SET HEAD=6 MATERIAL=PLA COLOR=FF0000')
    p.gcode('T3')
    ace.mock_devices[0].set_remaining(3, 10.0)
    extrude(p, 20.0)
    assert ace.active_head == 5
    ace.mock_devices[1].set_remaining(1, 10.0)       # T5 = ACE 2 / Fach 2
    extrude(p, 20.0)
    assert ace.active_head == 6 and ace.remap[3] == 6 and ace.remap[5] == 6
    assert not p.is_paused


def test_runout_no_spare_pause_park_cooldown_resume(sim):
    p, ace = sim()
    p.gcode('T2')
    p.gcode('G1 X30 Y-40 Z5.2')
    ace.mock_devices[0].set_remaining(2, 5.0)
    extrude(p, 10.0, at=(31.0, -40.0, 5.2))
    assert p.is_paused and p.print_state == 'paused'
    v = p.macros['_D5X_PAUSE_VARS']['variables']
    assert v['reason'] == 'runout' and v['head'] == 2
    gp = p.gcode_position()
    assert gp[0] == pytest.approx(0.0) and gp[1] == pytest.approx(190.0) and gp[2] == pytest.approx(25.2)
    assert p.targets['extruder'] == 215 and p.targets['heater_bed'] == 60
    assert any(m == 'd5x_notify' and kw['level'] == 'error' for m, kw in p.remote_calls)
    # E4: nach 2 min alles runter (Duese und Bett), nicht vorher
    p.reactor.advance(118.0)
    assert p.targets['extruder'] == 215
    p.reactor.advance(3.0)
    assert p.targets['extruder'] == 0 and p.targets['heater_bed'] == 0
    assert p.macros['_D5X_PAUSE_VARS']['variables']['cooled'] is True
    # Fortsetzen geht nicht, solange das Fach leer ist
    p.gcode('RESUME')
    assert p.is_paused
    assert any('noch leer' in r for r in p.responses)
    # Spule nachgelegt -> Fortsetzen heizt auf und faehrt zurueck
    p.gcode('D5X_ACE_MOCK HEAD=2 REFILL=1')
    p.reactor.advance(1.0)
    p.gcode('RESUME')
    assert not p.is_paused and p.print_state == 'printing'
    assert p.targets['extruder'] == 215 and p.targets['heater_bed'] == 60
    assert 'M190 S60.0' in p.log
    gp = p.gcode_position()
    assert gp[0] == pytest.approx(31.0) and gp[1] == pytest.approx(-40.0) and gp[2] == pytest.approx(5.2)
    assert p.offset[0] == pytest.approx(-0.05)              # Versatz von T2 bleibt
    assert p.abs_e is False                                 # M83 wiederhergestellt
    assert not ace.get_status(0)['has_alert']


def test_short_pause_no_cooldown(sim):
    p, ace = sim()
    p.gcode('T2')
    p.gcode('PAUSE')
    assert p.is_paused
    p.reactor.advance(60.0)
    p.gcode('RESUME')
    assert not p.is_paused
    assert p.targets['extruder'] == 215 and 'M190 S60.0' not in p.log
    p.reactor.advance(120.0)
    assert p.targets['extruder'] == 215          # Abkuehl-Timer wurde geloescht


def test_runout_spare_disabled(sim):
    p, ace = sim(spare_enable='False')
    p.gcode('T3')
    ace.mock_devices[0].set_remaining(3, 1.0)
    extrude(p, 5.0)
    assert p.is_paused and ace.remap[3] == 3


def test_runout_other_nozzle_is_no_spare(sim):
    p, ace = sim()
    p.gcode('D5X_HEAD_SET HEAD=5 MATERIAL=PLA COLOR=00FF00')   # T5 nicht mehr passend; T0 hat Duese 1,0
    p.gcode('T3')
    ace.mock_devices[0].set_remaining(3, 1.0)
    extrude(p, 5.0)
    assert p.is_paused


def test_inactive_head_empty_then_needed(sim):
    p, ace = sim()
    p.gcode('T3')
    ace.mock_devices[0].set_remaining(2, 0.0)    # T2 (PETG, ohne Ersatz) wird leer, waehrend T3 druckt
    p.reactor.advance(1.0)
    assert not p.is_paused and ace.alert['reason'] == 'runout'
    p.gcode('T2')                                # Slicer will T2 -> Pause, Wechsel offen
    assert p.is_paused and ace.pending_tool == 2 and ace.active_head == 3
    p.gcode('D5X_ACE_MOCK HEAD=2 REFILL=1')
    p.reactor.advance(1.0)
    p.gcode('RESUME')
    assert not p.is_paused and ace.active_head == 2 and ace.pending_tool == -1
    assert '_INDX_GRAB T=2' in p.log


def test_ace_error_pauses(sim):
    p, ace = sim()
    p.gcode('T3')
    ace.mock_devices[0].set_error(3, 'tangled_error')
    p.reactor.advance(1.0)
    assert p.is_paused and p.macros['_D5X_PAUSE_VARS']['variables']['reason'] == 'ace_error'


def test_runout_extra_mm(sim):
    p, ace = sim(runout_extra_mm='300', spare_enable='False')
    p.gcode('T3')
    ace.mock_devices[0].set_remaining(3, 1.0)
    extrude(p, 5.0)
    assert not p.is_paused                      # Rest im Filamentweg wird noch verdruckt
    extrude(p, 200.0)
    assert not p.is_paused
    extrude(p, 120.0)
    assert p.is_paused


def test_not_printing_only_alert(sim):
    p, ace = sim()
    p.gcode('T3')
    p.print_state = 'standby'
    ace.mock_devices[0].set_remaining(3, 0.0)
    p.reactor.advance(1.0)
    assert not p.is_paused and ace.alert['reason'] == 'runout' and ace.remap[3] == 3


def test_m104_t_for_inactive_tool(sim):
    p, ace = sim()
    p.gcode('T3\nM104 T4 S240')
    assert p.targets['extruder'] == 215
    assert p.macros['_D5X_TEMPS']['variables']['t'][4] == 240
    p.gcode('T4')
    assert p.targets['extruder'] == 240


def test_feed_assist_follows_tool(sim):
    p, ace = sim()
    p.gcode('T3')
    p.reactor.advance(1.0)
    assert ace.lane_now[3]['state'] == 'assisting'
    p.gcode('T4')
    p.reactor.advance(1.0)
    assert ace.lane_now[3]['state'] == 'ready' and ace.lane_now[4]['state'] == 'assisting'


def test_head_state_persists(sim, tmp_path):
    p, ace = sim()
    p2 = Printer(CFG, {'d5x_ace': A.load_config}, overrides={'d5x_ace': {'state_file': str(tmp_path / 'heads.json')}})
    assert p2.objects['d5x_ace'].heads[3]['material'] == 'PLA'
    assert p2.objects['d5x_ace'].heads[3]['color'] == 'FF0000'


def test_head_sensor_runout_uses_the_same_path(sim):
    # Abgleich STAND 12-05: harter Sensor am Kopf (D5X_RUNOUT) -> Ersatzkopf wie bei "Fach leer"
    p, ace = sim()
    p.gcode('T3')
    extrude(p, 5.0)
    p.gcode('D5X_RUNOUT TOOL=3')
    p.reactor.advance(1.0)
    assert ace.get_status(0)['active_head'] == 5 and not p.is_paused
    p.gcode('D5X_RUNOUT HEAD=3')                       # zweite Meldung: nichts doppelt
    p.gcode('D5X_RUNOUT HEAD=3 CLEAR=1')
    assert ace.runout[3] is False


def test_head_sensor_runout_without_spare_pauses(sim):
    p, ace = sim()
    p.gcode('T2')
    extrude(p, 5.0, at=(31.0, -40.0, 5.2))
    p.gcode('D5X_RUNOUT HEAD=2')
    p.reactor.advance(1.0)
    assert p.is_paused and p.macros['_D5X_PAUSE_VARS']['variables']['reason'] == 'runout'
