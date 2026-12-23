"""Energy per print (Issue 147, point 21) against a copy of the plug. The real run with Klipper: messung_strom_2312."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


st = load(ROOT / "moonraker/components/d5x_strom.py")
Steckdose = load(ROOT / "test/d5x/messung_strom_2312/steckdose.py").Steckdose


@pytest.fixture
def plug():
    s = Steckdose(password="geheim", watt=400.0)
    yield s
    s.ende()


def connect(plug, password="geheim"):
    return st.Plug(f"127.0.0.1:{plug.port}", password)


def test_reads_with_password(plug):
    s = connect(plug).status()
    assert s["apower"] == 400.0 and s["aenergy"]["total"] >= 1234.5
    with pytest.raises(PermissionError, match="Passwort"):
        connect(plug, "falsch").status()


def test_switching_off_is_closed(plug):
    p = connect(plug)
    plug.taste()
    assert plug.an is False  # out of the box the button switches
    plug.taste()
    plug.cloud = False
    assert p.secure() == []
    assert plug.switch["auto_off"] is False
    assert plug.switch["initial_state"] == "on"
    for _ in range(3):
        plug.taste()
        assert plug.an
    for method in ("Switch.Set", "Switch.Toggle", "Shelly.Reboot"):
        with pytest.raises(PermissionError):
            p.call(method, {"id": 0, "on": False})
    assert not {"Switch.Set", "Switch.Toggle"} & set(plug.gerufen)


def test_no_way_to_switch_in_our_files():
    """neither the component nor the page nor the shipped configuration has a command that switches the plug"""
    for f in ("moonraker/components/d5x_strom.py", "deploy/d5x/ui/strom.js"):
        code = re.sub(r"(?m)(#|//).*$", "", (ROOT / f).read_text())
        assert not re.search(r"Switch\.(Set|Toggle)\b|relay/0|RequestType\.POST|\bpost\(", code), f  # fmt: skip
    conf = (ROOT / "deploy/d5x/config/moonraker.conf").read_text()
    assert not re.search(r"(?m)^\[power", conf)
    assert not re.search(r"(?m)^\s*(address|password)", conf)


def test_open_points_are_reported():
    s = Steckdose()
    try:
        s.stur, s.plaene = True, [{"id": 1, "enable": True}]
        text = " ".join(connect(s, "").secure())
    finally:
        s.ende()
    for word in ("Timer", "Taste", "Passwort", "Cloud", "Zeitplan"):
        assert word in text


def test_energy_of_one_print():
    m = st.Meter()
    m.count(1000.0)
    m.count(1010.0)  # before the print: does not count
    m.begin("a.gcode", 100.0, True)
    m.count(1500.0)
    m = st.Meter(json.loads(json.dumps(m.stored())))  # Moonraker restarted
    m.count(2250.0)
    m.end(7300.0, True)
    m.count(3000.0)
    assert m.done == [{"datei": "a.gcode", "start": 100, "wh": 1240.0, "luecke": False, "ende": 7300}]  # fmt: skip
    assert m.total == 1240.0


def test_counter_set_back_is_marked():
    m = st.Meter()
    m.count(1000.0)
    m.begin("a.gcode", 0.0, True)
    m.count(1100.0)
    m.count(20.0)
    m.end(1.0, True)
    assert m.done[0]["wh"] == 120.0 and m.done[0]["luecke"]


def test_plug_away_at_the_start():
    """the energy between the last look (yesterday) and the first one in the print is not blamed on this print"""
    m = st.Meter({"last": 1000.0})
    m.begin("a.gcode", 0.0, False)
    m.count(5000.0)
    m.count(5100.0)
    m.end(1.0, True)
    assert m.done[0]["wh"] == 100.0 and m.done[0]["luecke"]


def test_load_table():
    """the table in ANSCHLUSS.md, rated values of the electrics v24 (#155)"""
    bed, chamber, supply, pc, ace = 850, 330, 736, 36, 330
    text = (ROOT / "deploy/d5x/ANSCHLUSS.md").read_text()
    for n, ok in ((0, True), (1, True), (2, False)):
        w = bed + chamber + supply + pc + n * ace
        assert f"{w} W, {w / 230:.1f} A".replace(".", ",") in text
        assert (w < st.LIMIT_W) is ok
    high = bed * (253 / 230) ** 2 + chamber + supply + pc + ace
    assert f"{high:.0f} W" in text and high < st.LIMIT_W
