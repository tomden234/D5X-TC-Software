"""Alarm of a tower driver: save the print and shut down at once."""

import shlex
import types

import d5x_testlib

d5x_alarm = d5x_testlib._load_file_module(
    "d5x_alarm", d5x_testlib.ROOT / "klippy" / "extras" / "d5x_alarm.py"
)


class Printer:
    def __init__(self, state):
        self.state, self.scripts, self.message = state, [], None
        self.callbacks = {}
        status = {
            "print_stats": {"state": state, "filename": "teil 1.gcode"},
            "virtual_sdcard": {"file_position": 12345},
            "gcode_move": {"gcode_position": types.SimpleNamespace(z=12.4)},
            "d5x_kinematics": {"tool": 6},
        }
        self.objects = {
            k: types.SimpleNamespace(get_status=lambda t, v=v: v)
            for k, v in status.items()
        }
        self.objects["gcode"] = types.SimpleNamespace(
            ready_gcode_handlers={"SAVE_VARIABLE": self._save_variable},
            create_gcode_command=lambda cmd, line, params: line,
        )

    def _save_variable(self, line):
        # like Klipper's extended parameters: from the line, shell style quotes
        params = shlex.shlex(line.split(None, 1)[1], posix=True)
        params.whitespace_split = True
        params.commenters = "#;"
        self.scripts.append(dict(p.split("=", 1) for p in params))
        assert self.message, "the stop must not wait for the file"

    def load_object(self, config, name):
        return types.SimpleNamespace(
            register_buttons=lambda pins, cb: self.callbacks.update(
                {pins[0]: cb}
            )
        )

    def lookup_object(self, name):
        return self.objects[name]

    def is_shutdown(self):
        return self.message is not None

    def invoke_shutdown(self, message):
        self.message = message


def build(state):
    printer = Printer(state)
    config = types.SimpleNamespace(get_printer=lambda: printer, get=str)
    d5x_alarm.load_config(config)
    return printer


def test_alarm_while_printing_saves_and_stops():
    printer = build("printing")
    printer.callbacks["pin_b"](1.0, 0)
    assert printer.message is None
    printer.callbacks["pin_b"](2.0, 1)
    assert "Turm B" in printer.message
    assert len(printer.scripts) == 4
    saved = {p["VARIABLE"]: p["VALUE"] for p in printer.scripts}
    assert saved["dx_ausfall_position"] == "12345"
    assert saved["dx_ausfall_datei"] == repr("teil 1.gcode")


def test_alarm_while_idle_only_stops():
    printer = build("standby")
    printer.callbacks["pin_a"](1.0, 1)
    assert "Turm A" in printer.message and not printer.scripts
