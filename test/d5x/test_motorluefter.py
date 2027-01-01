"""Motor fans of the three towers: always on while the chamber is heated (Issue 147, Tom 24.12.2026)"""

import configparser
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
FANS = ["heater_fan motor_%s" % t for t in "abc"]


def cfg(name):
    cp = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#", ";")
    )
    cp.read(ROOT / name, encoding="utf-8")
    return cp


def test_three_fans_follow_the_chamber():
    c = cfg("config/d5x/printer_v15.cfg")
    for name in FANS:
        assert c.get(name, "heater") == "chamber"
        # off at room temperature, on well before the 50 C of the motor data sheet
        assert 35 <= c.getfloat(name, "heater_temp") <= 45
        # full speed, also after a shutdown (both are the defaults)
        assert set(c[name]) == {"pin", "heater", "heater_temp"}


@pytest.mark.parametrize(
    "names",
    [
        ["config/d5x/printer_v15.cfg"],
        ["config/d5x/printer_v15.cfg", "deploy/d5x/config/printer_sim.cfg"],
    ],
)
def test_every_fan_has_its_own_pin(names):
    c = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#", ";")
    )
    c.read([ROOT / n for n in names], encoding="utf-8")
    pins = [
        c[s][o].lstrip("^~!")
        for s in c.sections()
        for o in c[s]
        if o == "pin" or o.endswith("_pin")
    ]
    for name in FANS:
        assert pins.count(c.get(name, "pin")) == 1
    if len(names) > 1:
        assert all("gpio" in c.get(name, "pin") for name in FANS)


def test_on_while_heating_and_until_the_chamber_is_cool():
    heater_fan = pytest.importorskip("klippy.extras.heater_fan")
    limit = cfg("config/d5x/printer_v15.cfg").getfloat(FANS[0], "heater_temp")
    now = {}
    speeds = []
    fan = heater_fan.PrinterHeaterFan.__new__(heater_fan.PrinterHeaterFan)
    fan.heaters = [SimpleNamespace(get_temp=lambda t: (now["is"], now["to"]))]
    fan.heater_temp, fan.fan_speed, fan.last_speed = limit, 1.0, 0.0
    fan.fan = SimpleNamespace(set_speed=speeds.append)
    for temp, target, want in [
        (22, 0, 0.0),  # PLA: chamber cold, not heated
        (22, 45, 1.0),  # heating starts: on at once
        (45, 45, 1.0),
        (45, 0, 1.0),  # heater off, chamber still warm
        (limit - 1, 0, 0.0),
        (limit + 1, 0, 1.0),  # warmed by the bed alone
    ]:
        now.update({"is": temp, "to": target})
        fan.callback(0.0)
        assert fan.last_speed == want, (temp, target)
    assert speeds == [1.0, 0.0, 1.0]
