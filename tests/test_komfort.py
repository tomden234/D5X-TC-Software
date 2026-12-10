"""Aufgabe 2.3 - Komfort: gefuehrter Filamentwechsel, Nochmal drucken, Vorheizen."""
import os

import pytest

from klipper_sim import Printer, ROOT, CommandError
import d5x_ace as A
import d5x_filament_wechsel as F

CFG = [os.path.join(ROOT, 'klipper', f) for f in ('d5x_ace.cfg', 'd5x_pause.cfg', 'd5x_werkzeug.cfg', 'd5x_komfort.cfg')]


@pytest.fixture
def p(tmp_path):
    pr = Printer(CFG, {'d5x_ace': A.load_config, 'd5x_filament_wechsel': F.load_config},
                 overrides={'d5x_ace': {'state_file': str(tmp_path / 'h.json')}})
    pr.start()
    pr.gcode('G28')
    return pr


def prompts(p):
    return [r for r in p.responses if r.startswith('action:prompt')]


def test_guided_change_happy_path(p):
    fw = p.objects['d5x_filament_wechsel']
    u, fach = p.objects['d5x_ace'].lanes[2]          # 10 Docks: T2 = ACE 1 Fach 2
    dev = p.objects['d5x_ace'].mock_devices[u]
    p.gcode('D5X_FILAMENT_WECHSEL HEAD=2 TEMP=240')
    assert fw.state == 'SPULE'
    assert p.objects['d5x_ace'].active_head == 2 and p.targets['extruder'] == 240
    assert any(l.startswith('D5X_ACE_RETRACT HEAD=2 LENGTH=1000') for l in p.log)
    assert any('action:prompt_button Fertig|D5X_FW_WEITER' in r for r in prompts(p))
    p.reactor.advance(21.0)                   # Rueckzug 1000 mm mit 50 mm/s
    dev.set_remaining(fach, 0.0)                 # Spule raus, noch keine neue drin
    p.reactor.advance(1.0)
    p.gcode('D5X_FW_WEITER')
    assert fw.state == 'SPULE'                # Sensor sieht nichts -> bleibt stehen
    dev.refill(fach)
    p.reactor.advance(1.0)
    p.gcode('D5X_FW_WEITER')
    assert fw.state == 'TEST'
    assert any(l.startswith('D5X_ACE_FEED HEAD=2 LENGTH=940') for l in p.log)
    p.gcode('D5X_FW_WEITER ANTWORT=nein')
    assert fw.state == 'TEST' and fw.test_tries == 1
    p.gcode('D5X_FW_WEITER ANTWORT=ja')
    assert fw.state == 'SPOOLMAN'
    p.gcode('D5X_FW_WEITER SPOOL=12 MATERIAL=PETG COLOR=00FF00')
    assert fw.state == 'FERTIG'
    h = p.objects['d5x_ace'].heads[2]
    assert h['material'] == 'PETG' and h['color'] == '00FF00' and h['spool_id'] == 12
    assert fw.history == ['HOLEN_HEIZEN', 'ENTLADEN', 'SPULE', 'SPULE', 'LADEN', 'TEST', 'TEST', 'SPOOLMAN', 'FERTIG']


def test_guided_change_abort_and_guards(p):
    fw = p.objects['d5x_filament_wechsel']
    p.print_state = 'printing'
    with pytest.raises(CommandError):
        p.gcode('D5X_FILAMENT_WECHSEL HEAD=1')
    p.print_state = 'standby'
    p.gcode('D5X_FILAMENT_WECHSEL HEAD=1')
    with pytest.raises(CommandError):
        p.gcode('D5X_FILAMENT_WECHSEL HEAD=3')
    p.gcode('D5X_FW_ABBRUCH')
    assert fw.state == 'ABBRUCH' and p.targets['extruder'] == 0
    p.gcode('D5X_FILAMENT_WECHSEL HEAD=3 ENTLADEN=0')
    assert fw.state == 'SPULE' and not any(l.startswith('D5X_ACE_RETRACT HEAD=3') for l in p.log)


def test_three_failed_tests_abort(p):
    fw = p.objects['d5x_filament_wechsel']
    p.gcode('D5X_FILAMENT_WECHSEL HEAD=4\nD5X_FW_WEITER')
    for _ in range(3):
        p.gcode('D5X_FW_WEITER ANTWORT=nein')
    assert fw.state == 'ABBRUCH'


def test_nochmal_drucken(p):
    p.gcode('D5X_NOCHMAL')
    assert any('keine letzte Datei' in r for r in p.responses)
    p.filename = 'teil.gcode'
    p.print_state = 'complete'
    p.gcode('D5X_NOCHMAL')
    assert any('Bett frei' in r for r in prompts(p))
    assert p.print_state == 'complete'               # startet erst nach Bestaetigung
    p.gcode('_D5X_NOCHMAL_GO')
    assert p.print_state == 'printing' and p.filename == 'teil.gcode'


def test_vorheizen(p):
    p.gcode('D5X_VORHEIZEN BED=70 EXTRUDER=240 CHAMBER=45')
    assert p.targets['heater_bed'] == 70 and p.targets['extruder'] == 150 and p.targets['heater_generic chamber'] == 45
    p.gcode('D5X_VORHEIZEN FILE=teil.gcode AT=06:30')
    assert p.remote_calls[-1] == ('d5x_preheat', {'filename': 'teil.gcode', 'at': '06:30'})


def test_stift_und_reserve_ohne_fach_abgelehnt(p):
    """Aufgabe 5 (10 Docks): T0 Stift und T9 Reserve haben kein ACE-Fach."""
    for h in (0, 9):
        with pytest.raises(Exception, match='kein ACE-Fach'):
            p.gcode('D5X_FILAMENT_WECHSEL HEAD=%d TEMP=230' % h)
    assert p.objects['d5x_filament_wechsel'].state == 'BEREIT'
