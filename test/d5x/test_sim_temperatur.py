"""Issue 66 (22.12.): Laptop bei 20x bis 100x brach mit "Extrude below minimum temp" und "ADC out of range" ab.
In der Simulation werden die Temperaturen berechnet (klippy/extras/d5x_sim.py, IdealHeating)."""

import configparser
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from klippy.extras import d5x_sim

ROOT = Path(__file__).resolve().parents[2]


class Heater:
    def __init__(self):
        self.lock = threading.Lock()
        self.target_temp = 0.0
        self.smoothed_temp = 0.0
        self.min_extrude_temp = 170.0
        self.cold_extrude = False
        self.can_extrude = False
        self.seen = []
        self.sensor = SimpleNamespace(setup_callback=self._set)

    def _set(self, callback):
        self.sensor_callback = callback

    def temperature_callback(self, read_time, temp):
        self.seen.append((read_time, temp))


def run(sim, heater, start, seconds, step=0.3, measured=-273.0):
    t = start
    while t < start + seconds:
        t += step
        heater.sensor_callback(t, measured)
    return t


def test_temperature_follows_target_and_time_only(monkeypatch, tmp_path):
    monkeypatch.setattr(d5x_sim, "HEAT_FILE", str(tmp_path / "fehlt"))
    h = Heater()
    sim = d5x_sim.IdealHeating(h, "extruder")
    h.target_temp = 220.0
    # the reading of the virtual board does not matter, not even a wild one
    t = run(sim, h, 100.0, 60.0, measured=999.0)
    assert h.smoothed_temp == 220.0 and h.can_extrude
    assert max(temp for _, temp in h.seen) == 220.0
    # a stall (40 s without a reading) moves no further than the target
    h.sensor_callback(t + 40.0, 0.0)
    assert h.smoothed_temp == 220.0
    # late and out of order readings do not move the clock back
    h.sensor_callback(t, 0.0)
    assert h.smoothed_temp == 220.0 and h.seen[-1][0] == t + 40.0
    assert h.get_temp(1e9) == (220.0, 220.0)


def test_cooling_and_faster_heating(monkeypatch, tmp_path):
    factor = tmp_path / "heat_x"
    monkeypatch.setattr(d5x_sim, "HEAT_FILE", str(factor))
    h = Heater()
    sim = d5x_sim.IdealHeating(h, "heater_bed")
    h.target_temp = 55.0
    run(sim, h, 0.0, 9.0)
    slow = h.smoothed_temp
    assert d5x_sim.AMBIENT < slow < 40.0
    factor.write_text("5")
    t = run(sim, h, 9.0, 9.0)
    assert h.smoothed_temp == 55.0
    h.target_temp = 0.0
    run(sim, h, t, 200.0)
    assert h.smoothed_temp == d5x_sim.AMBIENT and not h.can_extrude


def test_range_check_is_off_only_in_the_simulation():
    def cfg(name):
        p = configparser.RawConfigParser(
            strict=False, inline_comment_prefixes=("#", ";")
        )
        p.read_string((ROOT / "deploy/d5x/config" / name).read_text())
        return p

    sim = cfg("printer_sim.cfg")
    assert sim.getboolean("danger_options", "temp_ignore_limits")
    assert sim.has_section("d5x_sim")
    real = cfg("printer_drucker.cfg")
    assert not real.has_section("d5x_sim")
    assert not real.has_option("danger_options", "temp_ignore_limits")


def guard(*kinds):
    mcus = [
        ("mcu %d" % i, SimpleNamespace(get_constants=lambda k=k: {"MCU": k}))
        for i, k in enumerate(kinds)
    ]
    sim = d5x_sim.D5XSim.__new__(d5x_sim.D5XSim)
    sim.printer = SimpleNamespace(
        lookup_objects=lambda module: mcus,
        lookup_object=lambda name: SimpleNamespace(heaters={}),
        config_error=ValueError,
    )
    sim.ideal_heating, sim.heating = True, []
    sim._connect()


def test_invented_temperatures_never_on_a_real_board():
    guard("linux", "linux")
    for kinds in (("stm32h723xx",), ("linux", "stm32f446xx")):
        with pytest.raises(ValueError, match="simulation only"):
            guard(*kinds)


@pytest.mark.parametrize("fault", ["sensor", "limit"])
def test_safety_test_faults_stop_the_printer_like_the_board(fault):
    """DX_SIM_FEHLER ART=fuehler and the lowered limit of d5x_sicherheit.py."""
    h, stops = Heater(), []
    h.printer = SimpleNamespace(invoke_async_shutdown=stops.append)
    sim = d5x_sim.IdealHeating(h, "heater_bed")
    h.target_temp = 60.0
    t = run(sim, h, 0.0, 10.0)
    assert not stops and h.smoothed_temp < 45.0
    if fault == "sensor":
        sim.no_sensor = True
        run(sim, h, t, 0.9)
        assert not stops and h.seen[-1][1] < 0.0
        run(sim, h, t + 0.9, 0.3)
    else:
        h.d5x_grenze = 50.0
        run(sim, h, t, 20.0)
        assert 50.0 < h.smoothed_temp < 53.0 or stops
    assert stops and "ADC out of range" in stops[0]
