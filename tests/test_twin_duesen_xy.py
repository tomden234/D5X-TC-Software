"""Twin-Patch Duesen-XY (F5): Keyframes und Anzeige."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'twin-patch'))
import twin_duesen_xy as T


def test_keyframes_touch_pin_from_4_sides():
    c = T.load()
    k = T.keyframes(c, (0.1, -0.05))
    ev = [e[4] for e in k if e[4].startswith('Kontakt')]
    assert ev == ['Kontakt Z', 'Kontakt +X', 'Kontakt -X', 'Kontakt +Y', 'Kontakt -Y']
    times = [e[0] for e in k]
    assert times == sorted(times)
    px, py, pz = c['station']['pin']['center_top']
    for e in k:
        if e[4] in ('Kontakt +X', 'Kontakt -X'):
            assert abs(abs(e[1] - (px - 0.1)) - 2.0) < 1e-6       # Pin-Radius 1,5 + Duese 0,5
        assert e[3] >= pz - c['probe']['lower_z'] - 1e-9


def test_simulated_display():
    c = T.load()
    assert T.simulate_check(c, (0.01, 0.0), (0.0, 0.0), noise=0)['status'] == 'ok'
    assert T.simulate_check(c, (0.10, 0.0), (0.0, 0.0), noise=0)['status'] == 'korrigiert'
    r = T.simulate_check(c, (0.30, 0.0), (0.0, 0.0), noise=0)
    assert r['status'] == 'zu_gross' and r['farbe'] == '#c62828'
    offs = T.simulated_offsets(c, changes=10)
    assert len(offs) == 8 and abs(offs[0][0]) <= 0.02
