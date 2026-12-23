"""ACE 2 Pro und Filament-Ende (klippy/extras/d5x_ace.py) ohne Klipper-Lauf: Belegung, Protokoll gegen die simulierte ACE,
Pause je Werkzeug, Ersatzkopf. Der ganze Druck in der Klipper-Simulation: messung_ace_2212/ace_druck.py."""

import configparser
import contextlib
import importlib
import re
import types

import pytest
from d5x_testlib import ROOT

A = importlib.import_module("klippy.extras.d5x_ace")
M = importlib.import_module("klippy.extras.d5x_ace_mock")

NOZZLES = {0: 0.25, 1: 0.5, 2: 0.5, 3: 0.5, 4: 0.5, 5: 0.5, 6: 0.5, 7: 1.0}
CFG = ROOT / "config" / "d5x" / "d5x_ace.cfg"


class CommandError(Exception):
    pass


class Config:
    error = CommandError

    def __init__(self, printer, values, simulation=True):
        self.printer, self.values, self.simulation = printer, values, simulation

    def get_printer(self):
        return self.printer

    def has_section(self, name):
        return self.simulation and name == "d5x_sim"

    def get(self, key, default=None, **limits):
        return self.values.get(key, default)

    def getint(self, key, default=None, **limits):
        return int(self.get(key, default))

    def getfloat(self, key, default=None, **limits):
        return float(self.get(key, default))

    def getboolean(self, key, default=None):
        return str(self.get(key, default)).lower() == "true"

    def getchoice(self, key, choices, default=None):
        return choices[self.get(key, default)]

    def getfloatlist(self, key, default=None):
        v = self.get(key, default)
        return [float(x) for x in v.split(",")] if isinstance(v, str) else v


class Command:
    error = CommandError

    def __init__(self, line):
        self.name, *words = line.split()
        self.params = dict(w.replace('"', "").split("=", 1) for w in words)
        self.said = []

    def get(self, key, default=None):
        return self.params.get(key, default)

    def get_int(self, key, default=None, **limits):
        v = self.params.get(key, default)
        return v if v is None else int(v)

    def get_float(self, key, default=None, **limits):
        v = self.params.get(key, default)
        return v if v is None else float(v)

    def get_command_parameters(self):
        return self.params

    def respond_info(self, text):
        self.said.append(text)


class Printer:
    """Just enough of Klipper: the tool change, PAUSE and RESUME only note what they were asked."""

    command_error = CommandError

    def __init__(self, tmp_path, simulation=True, **options):
        self.now, self.queue, self.log, self.console = 0.0, [], [], []
        self.handlers, self.events = {}, {}
        self.kin = types.SimpleNamespace(active_tool=3, tool_known=True)
        self.stats = types.SimpleNamespace(state="standby")
        self.paused = types.SimpleNamespace(is_paused=False)
        self.move = types.SimpleNamespace(
            last_position=[0.0] * 4, saved_states={}
        )
        self.remote = []
        self.objects = {
            "gcode": self,
            "d5x_kinematics": self.kin,
            "print_stats": self.stats,
            "pause_resume": self.paused,
            "gcode_move": self.move,
            "save_variables": types.SimpleNamespace(allVariables={}),
            "webhooks": types.SimpleNamespace(
                call_remote_method=lambda name, **kw: self.remote.append(
                    (name, kw)
                )
            ),
        }
        for t in NOZZLES:
            self.register_command("T%d" % t, lambda g, t=t: self.change(t))
        for name in ("DX_PRIME_STATION", "PRINT_START", "PRINT_END"):
            self.register_command(name, self.note)
        self.register_command("RESUME", self.resume)
        self.register_command("PAUSE", self.pause)
        self.register_command("SAVE_GCODE_STATE", self.save_state)
        self.register_command("RESTORE_GCODE_STATE", self.note)
        self.register_command("_DX_ACE_SWAP", self.swap)
        cp = configparser.RawConfigParser(inline_comment_prefixes=("#",))
        cp.read(CFG, encoding="utf-8")
        values = dict(cp.items("d5x_ace"))
        values["state_file"] = str(tmp_path / "heads.json")
        values.update(options)
        self.ace = A.load_config(Config(self, values, simulation))
        self.timer = None
        self.events["klippy:ready"]()

    # reactor
    NOW = 0.0

    def get_reactor(self):
        return self

    def monotonic(self):
        return self.now

    def register_timer(self, func, when):
        self.timer = func

    def register_callback(self, func):
        self.queue.append(func)

    def wait(self, seconds=2.0):
        for _ in range(int(seconds / 0.5)):
            self.now += 0.5
            self.timer(self.now)
            while self.queue:
                self.queue.pop(0)(self.now)

    # printer and gcode
    def lookup_object(self, name, default=None):
        return self.objects.get(name, default)

    def register_event_handler(self, event, func):
        self.events[event] = func

    def send_event(self, event, *args):
        pass

    def register_command(self, name, func, desc=None):
        old = self.handlers.pop(name, None)
        if func is not None:
            assert old is None, name
            self.handlers[name] = func
        return old

    def create_gcode_command(self, name, line, params):
        return Command(line)

    @contextlib.contextmanager
    def get_mutex(self):
        yield

    def run_script_from_command(self, script):
        for line in script.split("\n"):
            self.run(line)

    def run(self, line):
        g = Command(line)
        self.handlers[g.name](g)
        return g

    def respond_raw(self, text):
        self.console.append(text)

    respond_info = respond_raw

    # the machine
    def note(self, g):
        self.log.append(
            " ".join([g.name] + ["%s=%s" % kv for kv in g.params.items()])
        )

    def change(self, tool):
        self.log.append("change T%d" % tool)
        self.kin.active_tool = tool

    def save_state(self, g):
        self.move.saved_states[g.get("NAME")] = list(self.move.last_position)

    def swap(self, g):
        self.note(g)
        self.change(g.get_int("TO"))
        if self.swap_error:
            raise CommandError("Dock klemmt")

    swap_error = False

    def pause(self, g):
        self.log.append("PAUSE")
        self.move.saved_states["PAUSE_STATE"] = None
        self.paused.is_paused, self.stats.state = True, "paused"

    def resume(self, g):
        self.log.append("RESUME")
        self.paused.is_paused, self.stats.state = False, "printing"

    def start(self, tool=3, tools=None):
        self.wait()
        self.stats.state = "printing"
        self.run(
            "PRINT_START TOOL=%d TOOLS=%s"
            % (tool, ",".join(map(str, tools or NOZZLES)))
        )
        self.kin.active_tool = tool
        self.log.clear()
        self.wait()

    def extrude(self, mm):
        self.move.last_position[3] += mm
        self.wait()

    def empty(self, tool):
        self.run("DX_ACE_MOCK HEAD=%d REMAIN=0" % tool)
        self.wait()

    def same_filament(self, *tools):
        for t in tools:
            self.run("DX_HEAD_SET HEAD=%d MATERIAL=PLA COLOR=#ff0000" % t)


@pytest.fixture
def printer(tmp_path):
    return Printer(tmp_path)


# ---------------------------------------------------------------- tool map
def test_tool_map_is_the_one_of_the_machine(printer):
    ace = printer.ace
    assert ace.lanes == [
        (0, 0), (0, 1), (0, 2), (0, 3),
        (1, 0), (1, 1), (1, 2), (1, 3),
    ]  # fmt: skip
    assert {
        t: h["nozzle"] for t, h in enumerate(ace.heads) if h["enabled"]
    } == NOZZLES
    assert A.parse_lane_map(A.DEFAULT_LANES) == ace.lanes


def test_real_printer_never_gets_the_simulated_ace(tmp_path):
    assert Printer(tmp_path).ace.backend == "mock"
    real = Printer(tmp_path, simulation=False).ace
    assert real.backend == "ace2" and not real.mock_devices


def test_no_ntfy_left():
    for path in [CFG, *(ROOT / "klippy" / "extras").glob("d5x_ace*.py")]:
        assert "ntfy" not in path.read_text(encoding="utf-8")


def test_config_is_loaded_by_the_printer():
    text = (ROOT / "config/d5x/printer_v15.cfg").read_text(encoding="utf-8")
    specs = re.findall(r"^\[include (.+?)\]", text, re.M)
    names = [p.name for s in specs for p in CFG.parent.glob(s)]
    assert names.index("d5x_ace.cfg") > names.index("d5x_station.cfg")


# ---------------------------------------------------------------- filament end
@pytest.mark.parametrize("tool", NOZZLES)
def test_filament_end_pauses_with_a_clear_message(printer, tool):
    printer.start(tool)
    printer.run("DX_ACE_MOCK HEAD=%d REMAIN=20" % tool)
    printer.extrude(10)
    assert "PAUSE" not in printer.log
    printer.extrude(15)
    assert printer.log == ["PAUSE"]
    unit, lane = printer.ace.lanes[tool]
    where = "T%d (ACE %d, Fach %d)" % (tool, unit + 1, lane + 1)
    st = printer.ace.get_status(0)
    assert st["has_alert"] and st["alert"]["pause"]
    assert st["alert"]["reason"] == "runout" and st["alert"]["head"] == tool
    assert st["alert"]["message"].startswith(where + ": Filament zu Ende.")
    assert printer.console[-1] == "!! ACE: " + st["alert"]["message"]
    assert printer.remote[-1][1]["level"] == "error"
    # not without filament
    with pytest.raises(CommandError, match="noch kein Filament"):
        printer.run("RESUME")
    assert printer.log == ["PAUSE"]
    printer.run("DX_ACE_MOCK HEAD=%d REFILL=1" % tool)
    printer.wait()
    printer.run("RESUME")
    printer.wait()
    assert printer.log == ["PAUSE", "RESUME"]
    assert not printer.ace.get_status(0)["has_alert"]


def test_retract_and_unretract_use_no_filament(printer):
    printer.start(3)
    printer.run("DX_ACE_MOCK HEAD=3 REMAIN=20")
    for _ in range(20):
        printer.extrude(-5)
        printer.extrude(5)
    assert printer.log == []


def test_forced_resume_does_not_pause_again(printer):
    printer.start(3)
    printer.empty(3)
    printer.run("RESUME FORCE=1")
    printer.wait(5)
    assert printer.log == ["PAUSE", "RESUME"]


def test_rest_in_the_tube(tmp_path):
    p = Printer(tmp_path, runout_extra_mm="300")
    p.start(3)
    p.empty(3)
    p.extrude(290)
    assert p.log == []
    p.extrude(15)
    assert p.log == ["PAUSE"]


def test_sensor_at_the_head(printer):
    printer.start(3)
    printer.run("DX_RUNOUT HEAD=3")
    printer.wait()
    assert printer.log == ["PAUSE"]
    with pytest.raises(CommandError):
        printer.run("RESUME")
    printer.run("DX_RUNOUT HEAD=3 CLEAR=1")
    printer.run("RESUME")
    assert printer.log == ["PAUSE", "RESUME"]


def test_other_lane_empty_pauses_when_the_tool_is_needed(printer):
    printer.start(1)
    printer.empty(7)
    assert printer.log == [] and printer.ace.alert["head"] == 7
    printer.run("T7")
    assert printer.log == ["PAUSE"] and printer.kin.active_tool == 1
    printer.run("DX_ACE_MOCK HEAD=7 REFILL=1")
    printer.wait()
    printer.run("RESUME")
    assert printer.log == ["PAUSE", "change T7", "RESUME"]


def test_pen_and_idle_printer_are_left_alone(printer):
    printer.wait()
    printer.empty(3)  # not printing
    assert printer.log == []
    printer.kin.active_tool = 8  # the pen: no lane
    printer.stats.state = "printing"
    printer.wait()
    assert printer.log == []
    printer.stats.state = "standby"
    printer.run("T3")  # carrying an empty tool by hand is fine
    assert printer.log == ["change T3"]


def test_print_does_not_start_without_filament(printer):
    printer.empty(6)
    printer.stats.state = "printing"
    with pytest.raises(CommandError, match=r"T6 \(ACE 2, Fach 3\)"):
        printer.run("PRINT_START TOOL=2 TOOLS=2,6")
    assert printer.log == []
    printer.run("PRINT_START TOOL=2 TOOLS=2,1")
    assert printer.log == ["PRINT_START TOOL=2 TOOLS=2,1"]


# ---------------------------------------------------------------- spare head
def test_spare_head_goes_on(printer):
    printer.same_filament(3, 6)
    printer.start(3)
    printer.empty(3)
    assert printer.log == ["_DX_ACE_SWAP FROM=3 TO=6", "change T6"]
    printer.log.clear()
    printer.run("T1")
    printer.run("T3")
    printer.run("DX_PRIME_STATION TOOL=3 TEMP=200")
    assert printer.log == [
        "change T1", "change T6", "DX_PRIME_STATION TOOL=6 TEMP=200",
    ]  # fmt: skip


def test_other_nozzle_or_colour_is_no_spare(printer):
    printer.same_filament(0, 3, 7)  # 0.25, 0.5, 1.0 mm
    printer.run("DX_HEAD_SET HEAD=6 MATERIAL=PLA COLOR=00FF00")
    printer.start(3)
    printer.empty(3)
    assert printer.log == ["PAUSE"]


def test_colour_may_differ_when_allowed(printer):
    printer.same_filament(3)
    printer.run("DX_HEAD_SET HEAD=3 SPARE=farbe")
    printer.run("DX_HEAD_SET HEAD=6 MATERIAL=PLA COLOR=00FF00")
    printer.start(3)
    printer.empty(3)
    assert printer.kin.active_tool == 6


def test_start_with_the_spare_head(printer):
    printer.same_filament(3, 6)
    printer.empty(3)
    printer.stats.state = "printing"
    printer.run("PRINT_START TOOL=3 TOOLS=3,1,6")
    assert printer.log == ["PRINT_START TOOL=6 TOOLS=6,1"]


def test_failed_change_pauses_and_goes_back_to_the_print(printer):
    printer.same_filament(3, 6)
    printer.start(3)
    printer.move.last_position[:3] = [10.0, 20.0, 0.4]
    printer.swap_error = True
    printer.empty(3)
    assert printer.log[-1] == "PAUSE"
    assert "nicht geklappt" in printer.ace.alert["message"]
    assert printer.move.saved_states["PAUSE_STATE"][:3] == [10.0, 20.0, 0.4]
    printer.kin.active_tool = 3  # the change never took T6
    printer.run("RESUME")
    assert printer.log[-2:] == ["change T6", "RESUME"]


@pytest.mark.parametrize(
    "known, stop", [(True, "PAUSE"), (False, "BASE_PAUSE")]
)
def test_failed_seat_check_keeps_the_temperature(printer, known, stop):
    """The seat check (d5x_sitz.cfg) switches the nozzle off: RESUME still has to heat it. And with a tool that may hang
    half on the head nothing moves, so no parking (PAUSE)."""
    heater = types.SimpleNamespace(target_temp=215.0)
    printer.objects["extruder"] = types.SimpleNamespace(
        get_heater=lambda: heater
    )
    printer.register_command("BASE_PAUSE", printer.note)
    printer.register_command("SET_GCODE_VARIABLE", printer.note)
    printer.same_filament(3, 6)
    printer.start(3)
    swap = printer.handlers["_DX_ACE_SWAP"]

    def failed(g):
        heater.target_temp, printer.kin.tool_known = 0.0, known
        swap(g)

    printer.handlers["_DX_ACE_SWAP"] = failed
    printer.swap_error = True
    printer.empty(3)
    assert printer.log[-2:] == [
        stop,
        "SET_GCODE_VARIABLE MACRO=PAUSE VARIABLE=hot_c VALUE=215.0",
    ]


def test_heads_file_survives_a_restart(tmp_path):
    Printer(tmp_path).same_filament(3)
    assert Printer(tmp_path).ace.heads[3]["color"] == "FF0000"


# ---------------------------------------------------------------- device trouble
def test_jam_pauses(printer):
    printer.start(3)
    printer.run("DX_ACE_MOCK HEAD=3 ERROR=tangled_error")
    printer.wait()
    assert printer.log == ["PAUSE"]
    assert "Filament verheddert" in printer.ace.alert["message"]


def test_silent_ace_pauses_and_reconnects(printer):
    printer.start(6)
    printer.run("DX_ACE_MOCK HEAD=6 SILENT=1")
    printer.wait(5)
    assert printer.log == ["PAUSE"]
    assert "ACE antwortet nicht" in printer.ace.alert["message"]
    assert printer.ace.get_status(0)["connected"] == [True, False]
    printer.run("DX_ACE_MOCK HEAD=6 SILENT=0")
    printer.wait(10)
    printer.run("RESUME")
    assert printer.log == ["PAUSE", "RESUME"]


def test_printer_without_ace_prints(tmp_path, monkeypatch):
    monkeypatch.setattr(A.ace_protocol_v2.AceProtocolV2, "discover", lambda: [])
    p = Printer(tmp_path, simulation=False)
    p.start(3)
    p.run("T6")
    p.wait(10)
    assert p.log == ["change T6"]


def test_feed_assist_follows_the_tool(printer):
    printer.start(3)
    printer.wait()
    assert printer.ace.lane_now[3]["state"] == "assisting"
    printer.run("T6")
    printer.wait()
    assert printer.ace.lane_now[3]["state"] == "ready"
    assert printer.ace.lane_now[6]["state"] == "assisting"


def test_feed_and_retract_on_the_wire():
    now = [0.0]
    dev = M.VirtualAce2(clock=lambda: now[0])
    link = A.AceLink(M.MockSerial(dev))
    dev.set_remaining(1, 100.0)
    link.request("feed_filament", index=1, length=60, speed=50)
    link.request("get_status")
    assert link.poll(0.0) == []
    assert link.slot(1) == {"present": True, "state": "feeding"}
    now[0] = 3.0
    link.request("unwind_filament", index=1, length=10, speed=50)
    now[0] = 6.0
    link.request("get_status")
    link.poll(6.0)
    assert link.slot(1)["state"] == "ready"
    assert dev.slots[1].remain_mm == pytest.approx(50.0)
