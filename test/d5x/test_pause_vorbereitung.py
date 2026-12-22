"""Pause from the slicer, Mainsail or Moonraker ("pause_resume/pause") during a start macro (print or drawing) waited
behind the macro: the head parked only after all calibrations. Now such a pause takes the instant hold and the job
reads "paused"; during plain moves PAUSE/RESUME run as before. Offline with stand-ins."""

import types

from test_pause_parken import load


class Stats:
    def __init__(self, state="printing"):
        self.state = state

    def note_pause(self):
        self.state = "paused"

    def note_start(self):
        self.state = "printing"


class Request:
    def __init__(self):
        self.sent = None

    def send(self, value):
        self.sent = value


def make(long_command, state="printing"):
    mod = load()
    calls = []
    inst = mod.D5XInstant.__new__(mod.D5XInstant)
    webhooks = types.SimpleNamespace(
        _endpoints={
            "pause_resume/pause": lambda req: calls.append("PAUSE"),
            "pause_resume/resume": lambda req: calls.append("RESUME"),
        }
    )
    stats = Stats(state)
    inst.printer = types.SimpleNamespace(
        lookup_object=lambda name, default=None: {
            "webhooks": webhooks,
            "print_stats": stats,
        }.get(name, default)
    )
    inst.hold, inst._waiting, inst._hold_hot = False, 0, {}
    inst._long_command = lambda: long_command
    inst._nozzle_standby = lambda: None
    inst._route_pause()

    def request(name):
        webhooks._endpoints["pause_resume/" + name](Request())

    return inst, stats, calls, request


def test_pause_during_a_start_macro_holds_and_reads_paused():
    inst, stats, calls, request = make(long_command=True)
    request("pause")
    assert inst.hold and stats.state == "paused" and calls == []
    request("resume")
    assert not inst.hold and stats.state == "printing" and calls == []


def test_pause_during_plain_moves_is_unchanged():
    inst, _stats, calls, request = make(long_command=False)
    request("pause")
    request("resume")
    assert calls == ["PAUSE", "RESUME"] and not inst.hold


def test_pause_when_already_paused_is_unchanged():
    inst, _stats, calls, request = make(long_command=True, state="paused")
    request("pause")
    assert calls == ["PAUSE"] and not inst.hold


def test_released_hold_reads_printing_again():
    inst, stats, _calls, request = make(long_command=True)
    request("pause")
    inst._hold_timer = None
    inst._hold_end()  # stop or error
    assert not inst.hold and stats.state == "printing"
