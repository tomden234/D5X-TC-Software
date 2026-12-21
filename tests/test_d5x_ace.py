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


def mock_fach(ace, h, was, *args):
    """Aufgabe 5 (10 Docks): Fach des Werkzeugs h ueber head_lanes finden (T1 = ACE 1 Fach 1 ...)."""
    u, s = ace.lanes[h]
    return getattr(ace.mock_devices[u], was)(s, *args)


# ------------------------------------------------------------------ Klipper-Pruefstand
@pytest.fixture
def sim(tmp_path):
    def make(**ace):
        over = {'d5x_ace': dict({'state_file': str(tmp_path / 'heads.json')}, **ace)}
        p = Printer(CFG, {'d5x_ace': A.load_config}, overrides=over)
        p.start()
        ace_obj = p.objects['d5x_ace']
        p.gcode('D5X_HEAD_SET HEAD=3 MATERIAL=PLA COLOR=FF0000\n'
                'D5X_HEAD_SET HEAD=6 MATERIAL=PLA COLOR=ff0000\n'
                'D5X_HEAD_SET HEAD=2 MATERIAL=PETG COLOR=000000\n'
                'D5X_HEAD_SET HEAD=0 MATERIAL=PLA COLOR=FF0000')   # T0: gleiche Farbe, aber Duese 0,25
        p.save_vars['d5x_offset_t6'] = {'x': 0.12, 'y': -0.08, 'z': 0.02}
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
    mock_fach(ace, 3, 'set_remaining', 50.0)
    extrude(p, 60.0)
    assert ace.remap[3] == 6
    assert ace.active_head == 6 and ace.active_logical == 3
    assert not p.is_paused and p.print_state == 'printing'
    assert '_INDX_RELEASE T=3' in p.log and '_INDX_GRAB T=6' in p.log
    gp = p.gcode_position()
    assert gp[0] == pytest.approx(12.0) and gp[1] == pytest.approx(20.0) and gp[2] == pytest.approx(0.4)
    assert p.offset[0] == pytest.approx(0.12) and p.offset[1] == pytest.approx(50 - 0.08)
    assert any('Ersatzkopf T6' in kw['message'] for m, kw in p.remote_calls)
    st = p.status()['d5x_ace']
    assert st['has_alert'] and st['alert']['reason'] == 'swap' and st['alert']['spare'] == 6
    # spaeter im G-Code wieder T3 -> bleibt auf T6
    p.gcode('T2\nT3')
    assert ace.active_head == 6


def test_runout_spare_chain(sim):
    p, ace = sim()
    p.gcode('D5X_HEAD_SET HEAD=7 MATERIAL=PLA COLOR=FF0000')
    p.gcode('T3')
    mock_fach(ace, 3, 'set_remaining', 10.0)
    extrude(p, 20.0)
    assert ace.active_head == 6
    mock_fach(ace, 6, 'set_remaining', 10.0)       # Werkzeug 6
    extrude(p, 20.0)
    assert ace.active_head == 7 and ace.remap[3] == 7 and ace.remap[6] == 7
    assert not p.is_paused


def test_runout_no_spare_pause_park_cooldown_resume(sim):
    p, ace = sim()
    p.gcode('T2')
    p.gcode('G1 X30 Y-40 Z5.2')
    mock_fach(ace, 2, 'set_remaining', 5.0)
    extrude(p, 10.0, at=(31.0, -40.0, 5.2))
    assert p.is_paused and p.print_state == 'paused'
    v = p.macros['_D5X_PAUSE_VARS']['variables']
    assert v['reason'] == 'runout' and v['head'] == 2
    gp = p.gcode_position()
    assert gp[0] == pytest.approx(0.0) and gp[1] == pytest.approx(190.0) and gp[2] == pytest.approx(25.2)
    # Wahl 18.12. (Frage 3 A): Duese sofort auf 150 C, Bett bleibt warm, auch nach langer Pause
    assert p.targets['extruder'] == 150 and p.targets['heater_bed'] == 60
    assert any(m == 'd5x_notify' and kw['level'] == 'error' for m, kw in p.remote_calls)
    p.reactor.advance(121.0)                                 # alte Regel: nach 2 min alles aus - jetzt nicht mehr
    assert p.targets['extruder'] == 150 and p.targets['heater_bed'] == 60
    assert p.macros['_D5X_PAUSE_VARS']['variables']['cooled'] is False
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
    assert 'M109 S215.0' in p.log                            # Duese wieder auf Drucktemperatur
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
    mock_fach(ace, 3, 'set_remaining', 1.0)
    extrude(p, 5.0)
    assert p.is_paused and ace.remap[3] == 3


def test_runout_other_nozzle_is_no_spare(sim):
    p, ace = sim()
    p.gcode('D5X_HEAD_SET HEAD=6 MATERIAL=PLA COLOR=00FF00')   # T6 nicht mehr passend; T0 hat Duese 0,25
    p.gcode('T3')
    mock_fach(ace, 3, 'set_remaining', 1.0)
    extrude(p, 5.0)
    assert p.is_paused


def test_inactive_head_empty_then_needed(sim):
    p, ace = sim()
    p.gcode('T3')
    mock_fach(ace, 2, 'set_remaining', 0.0)    # T2 (PETG, ohne Ersatz) wird leer, waehrend T3 druckt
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
    mock_fach(ace, 3, 'set_error', 'tangled_error')
    p.reactor.advance(1.0)
    assert p.is_paused and p.macros['_D5X_PAUSE_VARS']['variables']['reason'] == 'ace_error'


def test_runout_extra_mm(sim):
    p, ace = sim(runout_extra_mm='300', spare_enable='False')
    p.gcode('T3')
    mock_fach(ace, 3, 'set_remaining', 1.0)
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
    mock_fach(ace, 3, 'set_remaining', 0.0)
    p.reactor.advance(1.0)
    assert not p.is_paused and ace.alert['reason'] == 'runout' and ace.remap[3] == 3


def test_m104_t_for_inactive_tool(sim):
    p, ace = sim()
    p.gcode('T3\nM104 T8 S240')
    assert p.targets['extruder'] == 215
    assert p.macros['_D5X_TEMPS']['variables']['t'][8] == 240
    p.gcode('T8')
    assert p.targets['extruder'] == 240


def test_feed_assist_follows_tool(sim):
    p, ace = sim()
    p.gcode('T3')
    p.reactor.advance(1.0)
    assert ace.lane_now[3]['state'] == 'assisting'
    p.gcode('T8')
    p.reactor.advance(1.0)
    assert ace.lane_now[3]['state'] == 'ready' and ace.lane_now[8]['state'] == 'assisting'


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
    assert ace.get_status(0)['active_head'] == 6 and not p.is_paused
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


def test_reconnect_single_unit(sim, monkeypatch):
    """Aufgabe 15, B4: faellt nur ACE 2 aus, wird nur sie neu verbunden (vorher erst, wenn ALLE weg waren)."""
    p, ace = sim()
    keep = ace.links[0]
    opened = []

    def fake_open(path):
        opened.append(path)
        return M.MockSerial(M.VirtualAce2(uid=(0x11, 0x20, 0x30), clock=p.reactor.monotonic))
    monkeypatch.setattr(A, 'open_serial', fake_open)
    ace.backend = 'ace2'
    ace.serials = ['/dev/serial/by-id/ace1', '/dev/serial/by-id/ace2']
    ace.links[1] = None
    ace.connected[1] = False
    ace._poll(10.0)                                    # 10 s: Neuverbindungs-Takt (alle 5 s)
    assert opened == ['/dev/serial/by-id/ace2']        # nur die fehlende Einheit
    assert ace.links[0] is keep and ace.links[1] is not None


def test_reconnect_without_serials_needs_unique_order(sim, monkeypatch):
    p, ace = sim()
    monkeypatch.setattr(A, 'open_serial', lambda path: (_ for _ in ()).throw(AssertionError(path)))
    monkeypatch.setattr(A.PV2.AceProtocolV2, 'discover', classmethod(lambda cls: ['/dev/serial/by-path/x']))
    ace.backend = 'ace2'
    ace.serials = []
    ace.links[1] = None
    ace.connected[1] = False
    ace._poll(10.0)                                    # nur 1 von 2 gefunden -> Zuordnung unklar -> nichts oeffnen
    assert ace.links[1] is None


def test_stumme_ace_gilt_nach_zeitueberschreitung_als_getrennt(sim):
    """Aufgabe 5 (VM): ACE haengt (USB da, keine Antworten) -> nach reply_timeout getrennt, nicht ewig 'verbunden'."""
    p, ace = sim()
    p.reactor.advance(1.0)
    assert ace.connected[:2] == [True, True]
    ace.links[1].t.drop_replies = True
    p.reactor.advance(2.0)
    assert ace.connected[1] is True                    # kurze Luecke: noch verbunden
    p.reactor.advance(3.0)
    assert ace.connected[1] is False and ace.links[1] is None
    assert ace.connected[0] is True


# ------------------------------------------------------------------ Aufgabe 5: 10 Docks
def test_zehn_docks_zuordnung():
    lanes = A.parse_lane_map(A.DEFAULT_LANES)
    assert len(lanes) == 10 and lanes[4] is None and lanes[5] is None      # T4 leer, T5 Stift
    assert lanes[0] == (0, 0) and lanes[3] == (0, 3) and lanes[6] == (1, 0) and lanes[9] == (1, 3)
    assert [float(x) for x in A.DEFAULT_NOZZLES.split(',')] == [0.25, 0.5, 0.5, 0.5, 0, 0, 0.5, 0.5, 0.5, 1.0]
    assert A.DEFAULT_PEN_TOOL == 5 and A.DEFAULT_EMPTY_TOOLS == '4'


def test_alte_zustandsdatei_wird_umgezaehlt():
    alt = {'heads': [dict(material='M%d' % i) for i in range(8)]}       # Version 1: 8 Koepfe T0-T7
    neu = A.migrate_heads(alt, 10)
    assert neu[4] is None and neu[5] is None
    assert neu[0]['material'] == 'M0' and neu[9]['material'] == 'M7'
    # Version 2 (T0 Stift, T1-T8 Duesen, T9 Reserve): T1-T8 nach ACE-Fach zuordnen
    v2 = {'version': 2, 'heads': [dict(material='S')] + [dict(material='V%d' % i) for i in range(1, 9)] + [dict(material='R')]}
    neu = A.migrate_heads(v2, 10)
    assert neu[0]['material'] == 'V1' and neu[9]['material'] == 'V8' and neu[4] is None and neu[5] is None
    assert A.migrate_heads({'version': 3, 'heads': [{'material': 'X'}] * 10}, 10)[0] == {'material': 'X'}


def test_reserve_und_stift_ohne_fach(sim):
    p, ace = sim()
    st = p.status()['d5x_ace']
    assert st['lanes'][4] is None and st['lanes'][5] is None and st['lanes'][0] == [0, 0]
    assert st['lane_state'][5] == 'none' and st['empty'][5] is False
    assert st['pen_tool'] == 5 and st['empty_tools'] == [4]
    assert st['heads'][4]['nozzle'] == 0 and st['heads'][5]['nozzle'] == 0 and st['heads'][4]['enabled'] is False
    with pytest.raises(Exception, match='kein ACE-Fach'):
        p.gcode('D5X_ACE_FEED HEAD=5 LENGTH=10')
    with pytest.raises(Exception, match='kein ACE-Fach'):
        p.gcode('D5X_ACE_FEED HEAD=4 LENGTH=10')
    p.gcode('T3')
    assert ace.active_head == 3
    assert not any('nicht abgeschaltet' in r for r in p.responses)
    with pytest.raises(Exception, match='Stift'):          # T5 = Stift: nur ueber d5x_pen.cfg
        p.gcode('T5')
    with pytest.raises(Exception, match='leer'):           # T4 = leeres Dock
        p.gcode('T4')
    assert ace.active_head == 3


def test_kein_ersatz_auf_getrennter_ace(sim):
    p, ace = sim()                                   # T3 und T6 PLA rot; T6 haengt an ACE 2
    p.gcode('T3')
    ace.links[1] = None                              # ACE 2 getrennt
    p.reactor.advance(1.0)
    mock_fach(ace, 3, 'set_remaining', 1.0)
    extrude(p, 10.0)
    assert ace.remap[3] == 3 and p.is_paused         # vorher: Ersatz T6 trotz getrennter ACE
    assert ace.alert['reason'] == 'runout'


def test_stift_und_leeres_dock_nie_ersatz(sim):
    p, ace = sim(spare_T3='T4, T5')              # selbst fest eingetragen: kein Ersatz (Stift/leer ohne Duese)
    with pytest.raises(Exception, match='keine Duese'):
        p.gcode('D5X_HEAD_SET HEAD=5 MATERIAL=PLA COLOR=FF0000')
    with pytest.raises(Exception, match='keine Duese'):
        p.gcode('D5X_HEAD_SET HEAD=4 MATERIAL=PLA COLOR=FF0000')
    p.gcode('T3')
    mock_fach(ace, 3, 'set_remaining', 1.0)
    extrude(p, 10.0)
    assert ace.remap[3] == 3 and p.is_paused

def test_v3_lane_migration():
    saved = [dict(spool_id=i + 1, nozzle=1.0) for i in range(10)]
    new = A.migrate_heads({'version': 3, 'heads': saved}, 10)
    assert [h and h['spool_id'] for h in new] == [1, 2, 3, 4, None, None, 5, 6, 7, 8]
    assert all(not h or 'nozzle' not in h for h in new)
    assert A.migrate_heads({'version': 4, 'heads': new}, 10) == new


def test_find_spare_other_colour_only_when_allowed():
    """Wahl 18.12. (Frage 4 C): andere Farbe nur, wenn fuer den Kopf freigegeben; Material und Duese immer gleich."""
    heads = [H('PLA', 'FF0000'), H('PLA', '00FF00'), H('PETG', 'FF0000'), H('PLA', '0000FF', 1.0)]
    empty = [False] * 4
    assert A.find_spare(0, heads, empty) is None                         # nur andere Farben da -> Pause
    assert A.find_spare(0, heads, empty, any_color=True) == 1           # freigegeben: gruenes PLA 0,5
    heads[0]['spare'] = 'farbe'
    assert A.find_spare(0, heads, empty) == 1                           # dasselbe per D5X_HEAD_SET SPARE=farbe
    heads[1]['material'] = 'PETG'
    assert A.find_spare(0, heads, empty) is None                        # anderes Material nie, andere Duese nie


def test_runout_other_colour_needs_release(sim):
    p, ace = sim()
    p.gcode('D5X_HEAD_SET HEAD=6 MATERIAL=PLA COLOR=00FF00')            # T6 jetzt gruen
    p.gcode('T3')
    mock_fach(ace, 3, 'set_remaining', 1.0)
    extrude(p, 5.0)
    assert p.is_paused and ace.remap[3] == 3                             # nicht freigegeben -> Pause + Warnung


def test_runout_other_colour_released(sim):
    p, ace = sim(spare_any_color='T3')
    p.gcode('D5X_HEAD_SET HEAD=6 MATERIAL=PLA COLOR=00FF00')
    p.gcode('T3')
    mock_fach(ace, 3, 'set_remaining', 1.0)
    extrude(p, 5.0)
    assert not p.is_paused and ace.remap[3] == 6
    assert any('ANDERE Farbe' in kw['message'] for m, kw in p.remote_calls)

def test_long_pause_keeps_standby_and_bed(sim):
    """Wahl 18.12. (Frage 3 A): auch nach 10 min Pause Duese 150 C, Bett warm, kein Abschalten."""
    p, ace = sim()
    p.gcode('T2')
    p.gcode('PAUSE')
    assert p.is_paused and p.targets['extruder'] == 150 and p.targets['heater_bed'] == 60
    p.reactor.advance(600.0)
    assert p.targets['extruder'] == 150 and p.targets['heater_bed'] == 60
    p.gcode('RESUME')
    assert not p.is_paused and p.targets['extruder'] == 215