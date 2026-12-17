# DTC (5X) - Duesen-XY mit Wirbelstrom-Spule LDC1612 (Option E, Tom F4) - Aufgabe 2.2
#
# Verfahren nach Prusa-Firmware-Buddy (GPL-3.0), lib/Marlin/.../contactless_offset/
# contactless_offset.cpp (Stand 26.11.2026): die Duese faehrt in kleiner Hoehe
# (0,2 mm) ueber die Spule, je Achse 4 Durchgaenge (langsam hin/zurueck,
# schnell hin/zurueck). Das Signal ist um die Ueberdeckung Duese/Spule
# symmetrisch; je Durchgang wird die Symmetrie-Zeit per Korrelation gesucht.
# Weil die Verzoegerung des Sensors unbekannt ist, wird aus den 4 Zeiten per
# kleinster Quadrate gleichzeitig Spulenmitte und Verzoegerung bestimmt.
# Eigene Python-Umsetzung (kein Prusa-Code kopiert); Lizenz GNU GPL v3.
#
# Reine Funktionen (pytest): trapezoid_s, symmetry_time, solve_center, analyse_axis.
# Klipper-Teil: [d5x_eddy_xy] nutzt Klipper/Kalico ldc1612.LDC1612 direkt
# (kein [probe_eddy_current], damit kein zweiter Z-Taster entsteht).
# Der Klipper-Teil ist ohne Geraet NICHT getestet (Teil 3).
import math


def trapezoid_s(t, L, v, a):
    """Weg nach Zeit t fuer eine Fahrt der Laenge L aus dem Stand in den Stand
    (Hoechstgeschwindigkeit v, Beschleunigung a)."""
    if t <= 0:
        return 0.0
    ta = v / a
    if a * ta * ta >= L:            # Dreieck
        ta = math.sqrt(L / a)
        v = a * ta
        tc = 0.0
    else:
        tc = (L - a * ta * ta) / v
    T = 2 * ta + tc
    if t >= T:
        return L
    if t < ta:
        return 0.5 * a * t * t
    if t < ta + tc:
        return 0.5 * a * ta * ta + v * (t - ta)
    td = t - ta - tc
    return 0.5 * a * ta * ta + v * tc + v * td - 0.5 * a * td * td


def _symcorr(x, c, w):
    """normierte Symmetrie-Korrelation um Index c mit Halbbreite w"""
    num = 0.0
    den1 = 0.0
    for k in range(1, w + 1):
        a, b = x[c - k], x[c + k]
        num += a * b
        den1 += 0.5 * (a * a + b * b)
    return num / den1 if den1 > 0 else 0.0


def symmetry_time(ts, vals, trim=0.5):
    """Zeitpunkt der Symmetrieachse eines Durchgangs (gleichmaessige Abtastung).
    Signal wird um den Mittelwert der Raender bereinigt."""
    n = len(vals)
    if n < 9:
        raise ValueError('zu wenige Messpunkte (%d)' % n)
    edge = max(2, n // 10)
    base = (sum(vals[:edge]) + sum(vals[-edge:])) / (2.0 * edge)
    x = [v - base for v in vals]
    best = None
    w_max = int(n * trim / 2)
    for c in range(w_max, n - w_max):
        s = _symcorr(x, c, w_max)
        if best is None or s > best[0]:
            best = (s, c)
    if best is None:
        raise ValueError('kein Symmetriepunkt')
    s1, c = best
    # Unterabtastung: Parabel durch die Nachbarn
    if 0 < c - w_max and c + w_max < n - 1:
        y0, y1, y2 = _symcorr(x, c - 1, w_max - 1), _symcorr(x, c, w_max - 1), _symcorr(x, c + 1, w_max - 1)
        den = (y0 - 2 * y1 + y2)
        frac = 0.5 * (y0 - y2) / den if den != 0 else 0.0
        frac = max(-0.5, min(0.5, frac))
    else:
        frac = 0.0
    dt = (ts[-1] - ts[0]) / (n - 1)
    return ts[c] + frac * dt, s1


def solve_center(passes):
    """passes: Liste dict(start, dir (+1/-1), L, v, a, t_sym (ab Fahrtbeginn)).
    Modell: Ort beim Symmetrie-Zeitpunkt (ohne Verzoegerung) x_i = xc + dir_i * v_i * d
    (bei konstanter Geschwindigkeit im Messbereich). Kleinste Quadrate -> (xc, d)."""
    A = []
    b = []
    for p in passes:
        x_i = p['start'] + p['dir'] * trapezoid_s(p['t_sym'], p['L'], p['v'], p['a'])
        A.append((1.0, p['dir'] * p['v']))
        b.append(x_i)
    s11 = sum(r[0] * r[0] for r in A)
    s12 = sum(r[0] * r[1] for r in A)
    s22 = sum(r[1] * r[1] for r in A)
    t1 = sum(r[0] * y for r, y in zip(A, b))
    t2 = sum(r[1] * y for r, y in zip(A, b))
    det = s11 * s22 - s12 * s12
    if abs(det) < 1e-12:
        raise ValueError('Durchgaenge reichen nicht (hin und zurueck noetig)')
    xc = (s22 * t1 - s12 * t2) / det
    d = (s11 * t2 - s12 * t1) / det
    res = [y - (xc + r[1] * d) for r, y in zip(A, b)]
    rms = math.sqrt(sum(e * e for e in res) / len(res))
    return xc, d, rms


def analyse_axis(pass_data):
    """pass_data: Liste dict(start, dir, L, v, a, ts (ab Fahrtbeginn), vals)"""
    passes = []
    conf = []
    for p in pass_data:
        t_sym, s = symmetry_time(p['ts'], p['vals'])
        q = dict(p)
        q['t_sym'] = t_sym
        passes.append(q)
        conf.append(s)
    xc, d, rms = solve_center(passes)
    return dict(center=xc, delay=d, rms=rms, confidence=min(conf))


def scan_axis(measure, center, recenter=0.5, max_rounds=3):
    """measure(center) -> pass_data. Liegt die Mitte mehr als 'recenter' mm neben
    der Fahrtmitte, wird mit der neuen Mitte wiederholt (Fenster sonst unsymmetrisch)."""
    r = None
    for _ in range(max_rounds):
        r = analyse_axis(measure(center))
        if abs(r['center'] - center) <= recenter:
            return r
        center = r['center']
    return r


# ====================================================================
# Klipper-Teil (ohne Geraet ungetestet)
# ====================================================================
def simulated_trace(plan, coil_center):
    # Model the frequency peak and a small transport delay of the samples.
    duration = plan['t1'] - plan['t0']
    times = [i / 400.0 for i in range(math.floor(duration * 400) + 1)]
    values = []
    for t in times:
        distance = trapezoid_s(t - 0.008, plan['L'], plan['v'], plan['a'])
        position = plan['start'] + plan['dir'] * distance
        values.append(3000000 + 30000 * math.exp(-((position - coil_center) / 0.75) ** 2))
    return times, values


class D5xEddyXY(object):
    def __init__(self, config):
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object('gcode')
        try:
            from . import ldc1612
        except ImportError:
            ldc1612 = None
        self.simulation = config.getboolean('simulation', False)
        if self.simulation and not config.getsection('d5x_instant').getboolean('sim_probe', False):
            raise config.error('d5x_eddy_xy: simulation requires [d5x_instant] sim_probe')
        self.sim_center = {
            'X': config.getfloat('sim_center_x'),
            'Y': config.getfloat('sim_center_y'),
        } if self.simulation else {}
        self.sensor = ldc1612.LDC1612(config) if ldc1612 and not self.simulation else None
        self.sweep = {'X': config.getfloat('sweep_x', 6.0), 'Y': config.getfloat('sweep_y', 12.0)}
        self.speeds = (config.getfloat('speed_slow', 20.0), config.getfloat('speed_fast', 30.0))
        self.rest = config.getfloat('rest_time', 0.35)
        self.min_conf = config.getfloat('min_confidence', 0.9)
        self.samples = []
        self.collecting = False
        self.last = None
        if self.sensor is not None:
            self.sensor.add_client(self._on_samples)
        self.gcode.register_command('DX_EDDY_XY_SCAN', self.cmd_SCAN,
                                    desc='Duese ueber der Spule vermessen (X und Y), Ergebnis an D5X_XY_EVAL SOURCE=eddy')

    def _on_samples(self, msg):
        if self.collecting:
            self.samples.extend((s[0], s[1]) for s in msg.get('data', []))
        return True

    def _sweep(self, axis, center, other, z):
        toolhead = self.printer.lookup_object('toolhead')
        a = toolhead.max_accel
        i = 0 if axis == 'X' else 1
        half = self.sweep[axis] / 2.0
        out = []
        for v in self.speeds:
            for direction in (1, -1):
                start = center - direction * half
                p = [None, None, z]
                p[i] = start
                p[1 - i] = other
                toolhead.manual_move(p, 50.0)
                toolhead.dwell(self.rest)
                t0 = toolhead.get_last_move_time()
                p2 = [None, None, None]
                p2[i] = center + direction * half
                toolhead.manual_move(p2, v)
                t1 = toolhead.get_last_move_time()
                out.append(dict(start=start, dir=direction, L=2 * half, v=v, a=a, t0=t0, t1=t1))
        toolhead.wait_moves()
        return out

    def cmd_SCAN(self, gcmd):
        if self.sensor is None and not self.simulation:
            raise gcmd.error('ldc1612 nicht verfuegbar')
        toolhead = self.printer.lookup_object('toolhead')
        cx = gcmd.get_float('X')
        cy = gcmd.get_float('Y')
        z = gcmd.get_float('Z')
        res = {}
        for axis, center, other in (('X', cx, cy), ('Y', cy, None)):
            if axis == 'Y':
                other = res['X']['center']

            def measure(c, axis=axis, other=other):
                self.samples = []
                self.collecting = not self.simulation
                try:
                    plan = self._sweep(axis, c, other, z)
                finally:
                    self.collecting = False
                data = []
                for p in plan:
                    if self.simulation:
                        times, values = simulated_trace(p, self.sim_center[axis])
                    else:
                        pts = [(t - p['t0'], f) for t, f in self.samples if p['t0'] <= t <= p['t1']]
                        times, values = [q[0] for q in pts], [q[1] for q in pts]
                    data.append(dict(p, ts=times, vals=values))
                return data
            res[axis] = scan_axis(measure, center)
            if res[axis]['confidence'] < self.min_conf:
                raise gcmd.error('Spule %s: Signal unsicher (%.2f)' % (axis, res[axis]['confidence']))
        self.last = res
        pos = toolhead.get_position()
        gcmd.respond_info(('D5X Simulation Wirbelstrom: ' if self.simulation else 'D5X Wirbelstrom: ') + 'X %.4f Y %.4f (Verzoegerung %.1f ms / %.1f ms)' % (
            res['X']['center'], res['Y']['center'], res['X']['delay'] * 1e3, res['Y']['delay'] * 1e3))
        if self.simulation:
            return
        self.gcode.run_script_from_command('D5X_XY_EVAL T=%d SOURCE=eddy MODE=%s X=%.5f Y=%.5f Z=%.4f' % (
            gcmd.get_int('T'), gcmd.get('MODE', 'check'), res['X']['center'], res['Y']['center'], pos[2]))

    def get_status(self, eventtime):
        return {'last': self.last or {}}


def load_config(config):
    return D5xEddyXY(config)
