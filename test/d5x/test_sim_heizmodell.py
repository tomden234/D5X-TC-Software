"""Tom 21.12. (Twin, "5x im Aufheizen haengt, keine Linien"): Das Heizmodell der Sim-MCU (deploy/d5x/sim/gpio.c)
multiplizierte den Zeitraffer des Twins auf die ganze Regelstrecke. Klippers PID ist fuer die echte, langsame Heizung
eingestellt; mit 5x schnellerer Strecke schwang die Duese bei 220 C zwischen 216 und 224 C und M109 wurde nie fertig.

Jetzt gilt der Zeitraffer nur, solange die Heizung weit von ihrem Gleichgewicht weg ist; nahe am Ziel reagiert sie in
Echtzeit. Nur Simulation, echte PID-Werte unveraendert.

Der Test uebersetzt genau den Block zwischen "heat-model-begin" und "heat-model-end" aus gpio.c (braucht einen
C-Compiler, sonst uebersprungen) und regelt ihn mit einem Nachbau von Klippers PID (Werte aus printer.cfg der Sim,
Kp 22.2 Ki 1.08 Kd 114). M109 gilt als fertig wie in Kalico: |Ziel - Ist| < 1 K und Steigung < 0,1 K/s.
"""

import ctypes
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GPIO = ROOT / "deploy/d5x/sim/gpio.c"
RIG = ROOT / "deploy/d5x/sim/rig_octopus.txt"


def model_block():
    s = GPIO.read_text()
    m = re.search(
        r"// heat-model-begin[^\n]*\n(.*?)\n\s*// heat-model-end", s, re.DOTALL
    )
    assert m, "Marker heat-model-begin/-end fehlen in gpio.c"
    consts = dict(re.findall(r"#define (HEAT_\w+) ([0-9.]+)", s))
    return m.group(1), consts


def build(tmp_path, name, consts):
    cc = shutil.which("cc") or shutil.which("gcc")
    if not cc:
        pytest.skip("kein C-Compiler")
    body, _ = model_block()
    defs = "\n".join(f"#define {k} {v}" for k, v in consts.items())
    src = f"""#include <math.h>
{defs}
struct sim_heater {{ double gain, tau, temp, duty_avg; }};
static double factor = 1.;
static double heat_factor(void) {{ return factor; }}
void set_factor(double f) {{ factor = f; }}
double heat_step(struct sim_heater *h, double duty, double dt) {{
{body}
        return h->temp;
}}
"""
    c = tmp_path / f"{name}.c"
    so = tmp_path / f"{name}.so"
    c.write_text(src)
    subprocess.run(
        [cc, "-shared", "-fPIC", "-O2", "-o", str(so), str(c), "-lm"],
        check=True,
    )
    lib = ctypes.CDLL(str(so))
    lib.heat_step.restype = ctypes.c_double
    lib.heat_step.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_double]
    lib.set_factor.argtypes = [ctypes.c_double]
    return lib


class Heater(ctypes.Structure):
    _fields_ = [
        ("gain", ctypes.c_double),
        ("tau", ctypes.c_double),
        ("temp", ctypes.c_double),
        ("duty_avg", ctypes.c_double),
    ]


def extruder_rig():
    for line in RIG.read_text().splitlines():
        p = line.split()
        if p[:2] == ["heater", "3"]:
            return float(p[3]), float(p[4])
    raise AssertionError("heater 3 fehlt in rig_octopus.txt")


def m109(lib, factor, target=220.0, limit=400.0):
    """Klipper-PID (heaters.py ControlPID) gegen das Modell: Zeit bis M109 fertig (oder None), Maximum, Zeit bis Ziel-20 K."""
    gain, tau = extruder_rig()
    h = Heater(gain, tau, 22.0, 0.0)
    lib.set_factor(factor)
    kp, ki, kd = 22.2 / 255.0, 1.08 / 255.0, 114.0 / 255.0
    dt, smooth, min_deriv = 0.3, 1.0, 2.0
    integ, deriv, prev, smoothed, tmax = 0.0, 0.0, 22.0, 22.0, 22.0
    t = 0.0
    duty = 0.0
    t200 = None
    while t < limit:
        temp = lib.heat_step(ctypes.byref(h), duty, dt)
        t += dt
        tmax = max(tmax, temp)
        if t200 is None and temp >= target - 20:
            t200 = t
        diff = temp - prev
        deriv = (deriv * (min_deriv - dt) + diff) / min_deriv
        err = target - temp
        ni = integ + err * dt
        ni = max(0.0, min(1.0 / ki, ni))
        co = kp * err + ki * ni - kd * deriv
        duty = max(0.0, min(1.0, co))
        if duty == co:
            integ = ni
        prev = temp
        smoothed += (temp - smoothed) * min(1.0, dt / smooth)
        if abs(target - smoothed) < 1.0 and abs(deriv) < 0.1 and t > 5:
            return t, tmax, t200
    return None, tmax, t200


@pytest.fixture(scope="module")
def libs(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("heiz")
    _, consts = model_block()
    neu = build(tmp, "neu", consts)
    alt = build(
        tmp, "alt", {**consts, "HEAT_FAST_FROM": "-1e9", "HEAT_FAST_SPAN": "1."}
    )  # Zeitraffer ueberall
    return neu, alt


def test_echtzeit_unveraendert(libs):
    neu, alt = libs
    assert m109(neu, 1.0) == m109(alt, 1.0)


def test_vorher_5x_wird_nie_fertig(libs):
    _, alt = libs
    t, tmax, _ = m109(alt, 5.0)
    assert t is None, (t, tmax)
    assert tmax > 225.0, tmax  # schwingt weit ueber das Ziel


def test_nachher_5x_aufheizen_schneller_und_m109_fertig(libs):
    neu, _ = libs
    t1, max1, r1 = m109(neu, 1.0)
    t5, max5, r5 = m109(neu, 5.0)
    assert t5 is not None and t5 <= t1, (t1, t5)
    assert r5 < r1 * 0.75, (r1, r5)  # Anstieg bis Ziel-20 K deutlich schneller
    assert max5 < max1 + 0.5, (max1, max5)  # kein zusaetzliches Ueberschwingen
