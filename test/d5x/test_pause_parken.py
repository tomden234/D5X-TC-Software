"""Tom 21.12. (Issue 17, "seit 5.12."): Pause parkt auch in der Vorbereitung und im Werkzeugwechsel.
Gehalten = erst hoch, dann nach hinten (wie _PARK_HEAD), Duese 150 C, nach 10 min aus; Weiter = ueber die alte
Stelle auf Parkhoehe, dann hinunter, dann der naechste Zug des Auftrags. Offline mit Attrappen (ohne MCU)."""

import importlib.util
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load():
    for name in ("chelper", "klippy", "klippy.mathutil", "klippy.gcode"):
        sys.modules.setdefault(name, types.ModuleType(name))
    g = sys.modules["klippy.gcode"]
    if not hasattr(g, "InterruptToken"):
        g.WaitInterruption = type("WaitInterruption", (Exception,), {})
        g.InterruptToken = type(
            "InterruptToken", (), {"wait_while": lambda self, cb, *a, **k: None}
        )
    sys.modules["klippy"].mathutil = sys.modules["klippy.mathutil"]
    spec = importlib.util.spec_from_file_location(
        "d5x_instant_t", ROOT / "klippy/extras/d5x_instant.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Toolhead:
    def __init__(self, pos, homed="xyz"):
        self.pos, self.homed, self.moves = list(pos), homed, []

    def get_position(self):
        return list(self.pos)

    def get_status(self, eventtime):
        return {"homed_axes": self.homed}

    def move(self, newpos, speed):
        self.moves.append((tuple(round(v, 3) for v in newpos[:3]), speed))
        self.pos = list(newpos)


class Macro:
    variables = {"lift": 20.0, "park_y": 150.0, "park_z": 150.0}


class Reactor:
    def __init__(self, inst):
        self.inst, self.pauses = inst, 0

    def monotonic(self):
        return 0.0

    def pause(self, t):
        self.pauses += 1
        if self.pauses >= 3:  # "Weiter" after a moment
            self.inst.hold = False

    def register_callback(self, cb):
        cb(0.0)


class Printer:
    def __init__(self, toolhead):
        self.objs = {"toolhead": toolhead, "gcode_macro _PARK_HEAD": Macro()}

    def lookup_object(self, name, default=None):
        return self.objs.get(name, default)

    def command_error(self, msg):
        return RuntimeError(msg)


def make(pos, homed="xyz", line="DX_CAL_RIM"):
    mod = load()
    inst = mod.D5XInstant.__new__(mod.D5XInstant)
    th = Toolhead(pos, homed)
    inst.printer, inst.reactor = Printer(th), None
    inst.reactor = Reactor(inst)
    inst.hold, inst._stop, inst._stopped, inst._reheat, inst._speed_base = (
        True,
        False,
        False,
        {},
        None,
    )
    inst._park_from, inst._plain_move, inst._waiting = None, None, 0
    inst._hold_hot, inst._hold_timer = {}, None
    inst._line_word = lambda: line
    inst._wrap_moves()
    return inst, th


def test_held_in_start_macro_parks_up_then_back_and_returns():
    inst, th = make([194.0, 80.4, 10.0, 0.0])
    th.move(
        [150.0, 100.0, 10.0, 0.0], 100.0
    )  # the job's next move (wrapped): held here
    path = [m[0] for m in th.moves]
    assert path[0] == (
        194.0,
        80.4,
        150.0,
    )  # 1. straight up (+20 mm, at least 150 mm), same x/y
    assert path[1] == (0.0, 150.0, 150.0)  # 2. to the back at that height
    assert path[2] == (
        194.0,
        80.4,
        path[1][2],
    )  # 3. over the old spot at park height
    assert path[3] == (194.0, 80.4, 10.0)  # 4. down to it
    assert path[4] == (150.0, 100.0, 10.0)  # 5. then the job goes on from there
    assert inst._park_from is None


def test_park_height_at_least_150_and_below_dock_area():
    inst, th = make([0.0, 0.0, 200.0, 0.0])
    th.move([0.0, 10.0, 200.0, 0.0], 100.0)
    assert th.moves[0][0][2] == 220.0
    inst, th = make([0.0, 0.0, 465.0, 0.0])
    th.move([0.0, 10.0, 465.0, 0.0], 100.0)
    assert th.moves[0][0][2] == 480.0  # capped like _PARK_HEAD


def test_in_dock_area_and_not_homed_the_head_stays():
    for pos, homed in (
        ([0.0, -290.0, 560.0, 0.0], "xyz"),
        ([0.0, 0.0, 10.0, 0.0], ""),
    ):
        inst, th = make(pos, homed)
        th.move([0.0, -280.0, pos[2], 0.0], 100.0)
        assert [m[0] for m in th.moves] == [(0.0, -280.0, pos[2])]


def test_hold_during_temperature_wait_parks_at_once():
    inst, th = make([10.0, 20.0, 5.0, 0.0], line="PRINT_START")
    inst.hold = False
    inst._waiting = 1  # M109 inside the start macro waits
    inst._nozzle_standby = lambda: None

    class Req:
        def get_int(self, k, d):
            return 1

        def send(self, r):
            self.r = r

    inst._long_command = lambda: True
    inst._handle_hold(Req())
    assert [m[0] for m in th.moves] == [
        (10.0, 20.0, 150.0),
        (0.0, 150.0, 150.0),
    ]
