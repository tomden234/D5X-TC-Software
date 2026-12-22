"""Aufgabe 2.2 - Duesen-XY-Pruefung (Kontakt-Pin + Bewertung, Wirbelstrom-Auswertung)."""
import math
import os
import random

import pytest

from klipper_sim import Printer, ROOT, FakeToolsCalibrate
import d5x_ace as A
import d5x_duesen_xy as D
import d5x_eddy_xy as E

CFG = [os.path.join(ROOT, 'klipper', f) for f in
       ('d5x_ace.cfg', 'd5x_pause.cfg', 'd5x_werkzeug.cfg', 'd5x_duesen_xy.cfg')]


def test_classify_limits():
    assert D.classify(0.049) == 'ok'
    assert D.classify(0.05) == 'korrigiert'
    assert D.classify(0.15) == 'korrigiert'
    assert D.classify(0.151) == 'zu_gross'
    r = D.evaluate((10.08, 5.0, 1.02), (10.0, 5.0, 1.0), {'x': 0.0, 'y': 0.0, 'z': 0.0})
    assert r['status'] == 'korrigiert' and r['new_off']['x'] == pytest.approx(0.08)
    assert r['new_off']['z'] == 0.0                   # Z wird nur angezeigt


@pytest.fixture
def sim(tmp_path):
    p = Printer(CFG, {'d5x_ace': A.load_config, 'd5x_duesen_xy': D.load_config},
                overrides={'d5x_ace': {'state_file': str(tmp_path / 'h.json')}})
    tc = FakeToolsCalibrate(p)
    random.seed(1)
    # Belegung 15.12.: T0 Referenz, T1..T3 und T6..T9 mit Versatz; T4 leer und T5 Stift werden nicht gemessen
    tc.true_off = [[0.0, 0.0, 0.0]] + [[random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), random.uniform(-0.1, 0.1)] for _ in range(9)]
    p.start()
    p.gcode('G28\nM83')
    p.gcode('NOZZLE_XY_CHECK CALIBRATE=1')
    return p, tc


def test_calibrate_all(sim):
    p, tc = sim
    assert tc.count == 8                              # T0..T3 und T6..T9, T4 leer und T5 Stift nicht
    assert 'd5x_offset_t4' not in p.save_vars and 'd5x_offset_t5' not in p.save_vars
    for t in (1, 2, 3, 6, 7, 8, 9):
        o = p.save_vars['d5x_offset_t%d' % t]
        assert o['x'] == pytest.approx(tc.true_off[t][0] - tc.true_off[0][0], abs=1e-4)
        assert o['y'] == pytest.approx(tc.true_off[t][1] - tc.true_off[0][1], abs=1e-4)
    assert p.save_vars['d5x_pin']['x'] == pytest.approx(-97.5)   # Station CAD v20
    # aktives Werkzeug T9 (zuletzt gemessen): Versatz = Grundversatz + gemessen
    assert p.offset[1] == pytest.approx(50.0 + tc.true_off[9][1], abs=1e-4)


def test_stift_wird_nicht_gemessen(sim):
    p, tc = sim
    with pytest.raises(Exception, match='Stift'):
        p.gcode('NOZZLE_XY_CHECK T=5')
    with pytest.raises(Exception, match='Stift'):
        p.gcode('NOZZLE_XY_CHECK T=4')
    with pytest.raises(Exception, match='Stift'):
        p.gcode('T5')


@pytest.mark.parametrize('drift,status', [(0.03, 'ok'), (0.10, 'korrigiert'), (0.30, 'zu_gross')])
def test_check_thresholds(sim, drift, status):
    p, tc = sim
    old = dict(p.save_vars['d5x_offset_t3'])
    tc.true_off[3] = [tc.true_off[3][0] + drift, tc.true_off[3][1], tc.true_off[3][2]]
    p.print_state = 'printing'
    p.gcode('T3\nNOZZLE_XY_CHECK T=cur')
    r = p.objects['d5x_duesen_xy'].results[3]
    assert r['status'] == status
    new = p.save_vars['d5x_offset_t3']
    if status == 'korrigiert':
        assert new['x'] == pytest.approx(old['x'] + drift, abs=1e-4)
        assert p.offset[0] == pytest.approx(new['x'], abs=1e-4)
        assert not p.is_paused
    else:
        assert new['x'] == pytest.approx(old['x'], abs=1e-4)
    assert p.is_paused == (status == 'zu_gross')
    if status == 'zu_gross':
        assert any(kw['level'] == 'error' and 'T3' in kw['message'] for m, kw in p.remote_calls)
        p.gcode('D5X_XY_ACCEPT T=3')
        assert p.save_vars['d5x_offset_t3']['x'] == pytest.approx(old['x'] + drift, abs=1e-4)


def test_no_check_in_the_middle_of_a_print(sim):
    # Tom 22.12. (Issue 66, A3): kalibriert wird nur vor dem Druck
    p, tc = sim
    p.print_state = 'printing'
    n0 = tc.count
    for i in range(25):
        p.gcode('T%d' % (i % 2 + 1))
    assert tc.count == n0


def test_check_after_10_changes_if_enabled(sim):
    p, tc = sim
    p.lookup_object('d5x_duesen_xy').check_every = 10
    p.print_state = 'printing'
    n0 = tc.count
    for i in range(9):
        p.gcode('T%d' % (i % 2 + 1))
    assert tc.count == n0
    p.gcode('T8')                                  # 10. Wechsel
    assert tc.count == n0 + 1
    assert p.macros['_D5X_VARS']['variables']['changes_since_check'] == 0


def test_collision_resume_checks_all(sim):
    p, tc = sim
    p.print_state = 'printing'
    p.gcode('T2\nG1 X20 Y30 Z3')
    n0 = tc.count
    p.gcode('D5X_COLLISION TOWER=B')
    assert p.is_paused
    assert p.objects['d5x_duesen_xy'].need_check
    p.gcode('RESUME')
    assert not p.is_paused
    assert tc.count == n0 + 8                     # alle Werkzeuge mit Duese: T0-T3, T6-T9
    assert p.objects['d5x_ace'].active_head == 2
    gp = p.gcode_position()
    assert (gp[0], gp[1], gp[2]) == pytest.approx((20.0, 30.0, 3.0), abs=1e-6)
    assert not p.objects['d5x_duesen_xy'].need_check


# ---------------------------------------------------------------- Wirbelstrom
def synth_pass(xc, start, direction, L, v, a, delay, fs=250.0, sigma=0.9, noise=0.002, seed=0):
    rnd = random.Random(seed)
    T = 2 * v / a + (L - v * v / a) / v
    ts, vals = [], []
    n = int(T * fs)
    for k in range(n + 1):
        t = k / fs
        x = start + direction * E.trapezoid_s(t - delay, L, v, a)
        f = 3.2e6 - 4000.0 * math.exp(-(x - xc) ** 2 / (2 * sigma ** 2)) + rnd.gauss(0, noise * 4000)
        ts.append(t)
        vals.append(f)
    return dict(start=start, dir=direction, L=L, v=v, a=a, ts=ts, vals=vals)


@pytest.mark.parametrize('xc,delay', [(0.0, 0.0), (0.37, 0.008), (-1.1, 0.015)])
def test_eddy_center_and_delay(xc, delay):
    L, a = 6.0, 5000.0

    def measure(c):
        data = []
        for i, v in enumerate((20.0, 30.0)):
            for d in (1, -1):
                data.append(synth_pass(xc, c - d * L / 2, d, L, v, a, delay, seed=i * 2 + (d > 0)))
        return data
    r = E.scan_axis(measure, 0.0)
    assert r['center'] == pytest.approx(xc, abs=0.01)
    assert r['delay'] == pytest.approx(delay, abs=0.002)
    assert r['confidence'] > 0.9


def test_trapezoid():
    assert E.trapezoid_s(10, 6, 20, 5000) == 6
    assert E.trapezoid_s(0.002, 6, 20, 5000) == pytest.approx(0.5 * 5000 * 0.002 ** 2)
