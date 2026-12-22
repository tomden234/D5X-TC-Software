"""Tom 21.12. ("Haenger nach Druckabbruch"): Stopp aus Slicer/Mainsail (Moonraker pause_resume/cancel) wartete hinter
einem laufenden Makro (z. B. M109, das in der Simulation nie innerhalb 1 Grad zur Ruhe kam). Jetzt nimmt so ein
Abbruch den Sofort-Stopp (d5x/stop); ohne laufendes Makro bleibt alles wie bisher. Offline mit Attrappen."""

import importlib.util
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load():
    for name in ("chelper", "klippy", "klippy.mathutil", "klippy.gcode"):
        sys.modules.setdefault(name, types.ModuleType(name))
    g = sys.modules["klippy.gcode"]
    if not hasattr(g, "WaitInterruption"):
        g.WaitInterruption = type("WaitInterruption", (Exception,), {})
    sys.modules["klippy"].mathutil = sys.modules["klippy.mathutil"]
    spec = importlib.util.spec_from_file_location(
        "d5x_instant_abbruch", ROOT / "klippy/extras/d5x_instant.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Mutex:
    def __init__(self, busy):
        self.busy = busy

    def test(self):
        return self.busy


class Printer:
    def __init__(self, busy, plain):
        self.webhooks = types.SimpleNamespace(
            _endpoints={"pause_resume/cancel": plain}
        )
        self.gcode = types.SimpleNamespace(get_mutex=lambda: Mutex(busy))

    def lookup_object(self, name):
        return {"webhooks": self.webhooks, "gcode": self.gcode}[name]


def make(busy):
    mod = load()
    calls = []
    inst = mod.D5XInstant.__new__(mod.D5XInstant)
    inst.printer = Printer(
        busy, lambda req: calls.append("CANCEL_PRINT wartet in der Schlange")
    )
    inst._handle_stop = lambda req: calls.append("Sofort-Stopp")
    inst._route_cancel()
    return inst, calls


def test_cancel_during_a_macro_takes_the_instant_stop():
    inst, calls = make(busy=True)
    inst.printer.webhooks._endpoints["pause_resume/cancel"](object())
    assert calls == ["Sofort-Stopp"]


def test_cancel_while_printing_plain_moves_is_unchanged():
    inst, calls = make(busy=False)
    inst.printer.webhooks._endpoints["pause_resume/cancel"](object())
    assert calls == ["CANCEL_PRINT wartet in der Schlange"]


def test_routed_once_only():
    inst, calls = make(busy=True)
    first = inst.printer.webhooks._endpoints["pause_resume/cancel"]
    inst._route_cancel()
    assert inst.printer.webhooks._endpoints["pause_resume/cancel"] is first
