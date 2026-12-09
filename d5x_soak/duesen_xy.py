"""DTC (5X) - Twin-Teil der Duesen-XY-Pruefung (Aufgabe 2.2, F5).

Eigenstaendig (nur Standardbibliothek), damit es ohne den Twin-Code (liegt nur
auf dem Laptop, C:\\dev\\d5x-twin) gebaut und getestet werden kann. Der Twin
ruft nur zwei Dinge auf:
  keyframes(cfg, tool_offset)  -> Liste (t_s, x, y, z, ereignis) fuer die Duese
  simulate_check(cfg, true_off, stored_off) -> Messwert + Bewertung fuer die Anzeige
Einbau in den Twin: siehe EINBAU_TWIN.md (Teil 3).
"""
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))


def load(path=None):
    with open(path or os.path.join(HERE, 'duesen_xy_station.json'), encoding='utf-8') as f:
        return json.load(f)


def keyframes(cfg, tool_offset=(0.0, 0.0)):
    """Bewegung der Duesenspitze beim Tasten am Pin, wie tools_calibrate:
    Z antasten, dann +X, -X, +Y, -Y (je von aussen an den Pin), Mitte, anheben.
    tool_offset: tatsaechlicher Versatz der Duese (mm) -> Kontaktpunkte verschieben sich."""
    st, pr = cfg['station'], cfg['probe']
    px, py, pz = st['pin']['center_top']
    ox, oy = tool_offset
    cx, cy = px - ox, py - oy             # wo die Steuerung den Kopf hinstellen muss, damit die Duese mittig steht
    r_touch = pr['pin_diameter'] / 2 + pr['nozzle_tip_diameter'] / 2
    t = 0.0
    out = []

    def go(x, y, z, speed, ev=''):
        nonlocal t
        if out:
            lx, ly, lz = out[-1][1:4]
            t += math.dist((lx, ly, lz), (x, y, z)) / speed
        out.append((round(t, 3), round(x, 4), round(y, 4), round(z, 4), ev))

    hz = pz + pr['hover']
    go(cx, cy, hz, pr['travel_speed'], 'ueber Pin')
    go(cx, cy, pz, pr['probe_speed'], 'Kontakt Z')
    for axis, sign in (('x', 1), ('x', -1), ('y', 1), ('y', -1)):
        sx = cx - sign * pr['spread'] if axis == 'x' else cx
        sy = cy - sign * pr['spread'] if axis == 'y' else cy
        go(cx, cy, pz + pr['lift_z'], pr['travel_speed'])
        go(sx, sy, pz + pr['lift_z'], pr['travel_speed'])
        go(sx, sy, pz - pr['lower_z'], pr['travel_speed'])
        kx = cx - sign * r_touch if axis == 'x' else cx
        ky = cy - sign * r_touch if axis == 'y' else cy
        go(kx, ky, pz - pr['lower_z'], pr['probe_speed'], 'Kontakt %s%s' % ('+' if sign > 0 else '-', axis.upper()))
    go(cx, cy, pz + pr['lift_z'], pr['travel_speed'])
    go(cx, cy, hz + 1.0, pr['travel_speed'], 'fertig')
    return out


def simulate_check(cfg, true_off, stored_off, noise=0.003, rnd=None):
    rnd = rnd or random.Random(cfg['simulation']['seed'])
    mx = true_off[0] + rnd.gauss(0, noise)
    my = true_off[1] + rnd.gauss(0, noise)
    dx, dy = mx - stored_off[0], my - stored_off[1]
    dev = math.hypot(dx, dy)
    lim = cfg['limits']
    status = 'ok' if dev < lim['ok'] else ('korrigiert' if dev <= lim['fix'] else 'zu_gross')
    return {'measured': (round(mx, 4), round(my, 4)), 'dx': round(dx, 4), 'dy': round(dy, 4),
            'dev': round(dev, 4), 'status': status,
            'anzeige': '%s  dX %+.3f  dY %+.3f  |%.3f| mm' % (status.upper(), dx, dy, dev),
            'farbe': {'ok': '#2e7d32', 'korrigiert': '#f9a825', 'zu_gross': '#c62828'}[status]}


def simulated_offsets(cfg, n=8, changes=0):
    s = cfg['simulation']
    rnd = random.Random(s['seed'])
    base = [(0.0, 0.0)] + [(rnd.gauss(0, s['offset_sigma_mm']), rnd.gauss(0, s['offset_sigma_mm'])) for _ in range(n - 1)]
    drift = s['drift_per_change_mm'] * changes
    return [(x + drift * rnd.uniform(-1, 1), y + drift * rnd.uniform(-1, 1)) for x, y in base]


if __name__ == '__main__':
    c = load()
    for k in keyframes(c, (0.08, -0.05)):
        print(k)
    print(simulate_check(c, (0.08, -0.05), (0.0, 0.0)))
