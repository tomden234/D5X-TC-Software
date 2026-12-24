"""Paket Q (Issue 85): Wartungszähler und Spulenrest, offline mit Attrappen (ohne MCU).
Der Vergleich mit einem ganzen Druck steht in messung_wartung_2212/."""

import configparser
import importlib.util
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CFG = ROOT / "config/d5x/d5x_wartung.cfg"


def load():
    spec = importlib.util.spec_from_file_location(
        "d5x_wartung_t", ROOT / "klippy/extras/d5x_wartung.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class GcodeError(Exception):
    pass


class Gcmd:
    error = GcodeError

    def __init__(self, **params):
        self.params, self.out = params, []

    def get(self, name, *default):
        if name not in self.params and not default:
            raise GcodeError("missing " + name)
        return self.params.get(name, *default)

    def get_int(self, name, *default):
        v = self.get(name, *default)
        return v if v is None else int(v)

    def get_float(self, name, *default, **limits):
        return float(self.get(name, *default))

    def respond_info(self, msg):
        self.out.append(msg)


class Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class Gcode:
    def __init__(self):
        self.cmds, self.told = {}, []

    def register_command(self, name, func, desc=None):
        if func is None:
            return self.cmds.pop(name, None)
        self.cmds[name] = func

    def respond_info(self, msg):
        self.told.append(msg)


class Toolhead:
    def __init__(self):
        self.commanded_pos = [0.0] * 4

    def move(self, newpos, speed):
        if newpos[3] - self.commanded_pos[3] > 1000:
            raise GcodeError("too long")
        self.commanded_pos[:] = newpos


class Printer:
    def __init__(self, path):
        self.args = {"config_file": str(path / "config/printer.cfg")}
        self.events, self.duration = {}, 0.0
        macro = Obj(
            variables={"dock_xs": [-189.0 + 42.0 * i for i in range(10)]}
        )
        self.objs = {
            "gcode": Gcode(),
            "toolhead": Toolhead(),
            "d5x_kinematics": Obj(active_tool=0, tool_known=True),
            "save_variables": Obj(allVariables={"dx_tool_docked": 1}),
            "virtual_sdcard": Obj(
                d5x_deposition_line=None, file_path=lambda: "/g/teil.gcode"
            ),
            "print_stats": Obj(
                get_status=lambda now: {"print_duration": self.duration}
            ),
            "gcode_macro _TOOLCHANGE": macro,
        }
        self.reactor = Obj(
            monotonic=lambda: 0.0, register_timer=lambda cb, t: None
        )

    def get_reactor(self):
        return self.reactor

    def get_start_args(self):
        return self.args

    def lookup_object(self, name, default=None):
        return self.objs.get(name, default)

    def register_event_handler(self, name, cb):
        self.events[name] = cb


class Config:
    def __init__(self, printer, options):
        self.printer, self.options = printer, options

    def get_printer(self):
        return self.printer

    def get(self, name, default=None):
        return self.options.get(name, default)

    def getfloat(self, name, default=None, **limits):
        return float(self.options.get(name, default))


class Rig:
    """Printer with the counter module; toolchange() does what the macro does."""

    def __init__(self, path, **options):
        self.printer = Printer(path)
        self.gcode = self.printer.objs["gcode"]
        self.toolhead = self.printer.objs["toolhead"]
        self.kin = self.printer.objs["d5x_kinematics"]
        self.sv = self.printer.objs["save_variables"].allVariables
        self.break_after_put = False
        self.gcode.cmds["_TOOLCHANGE"] = self._macro
        self.w = load().load_config(Config(self.printer, options))
        self.printer.events["klippy:connect"]()
        self.printer.events["klippy:ready"]()

    def _macro(self, gcmd):
        tool = gcmd.get_int("T")
        docked = self.sv["dx_tool_docked"] == 1
        if gcmd.get("PUT_ONLY", "0") == "1":
            self.sv["dx_tool_docked"] = 1
            return
        if tool == self.kin.active_tool and not docked:
            return
        self.sv["dx_tool_docked"] = 1
        if self.break_after_put:
            raise GcodeError("stop")
        self.kin.active_tool = tool
        self.sv["dx_tool_docked"] = 0

    def change(self, tool, **params):
        self.gcode.cmds["_TOOLCHANGE"](Gcmd(T=tool, **params))

    def extrude(self, mm, from_file=True):
        self.printer.objs["virtual_sdcard"].d5x_deposition_line = (
            {} if from_file else None
        )
        pos = list(self.toolhead.commanded_pos)
        pos[3] += mm
        self.toolhead.move(pos, 10.0)

    def cmd(self, name, **params):
        gcmd = Gcmd(**params)
        self.gcode.cmds[name](gcmd)
        return "\n".join(gcmd.out)

    def tool(self, t):
        return self.w.get_status(0.0)["werkzeuge"]["T%d" % t]

    def dock(self, t):
        return self.w.get_status(0.0)["docks"][str(t)]["besuche"]

    def hints(self):
        return [h["text"] for h in self.w.get_status(0.0)["hinweise"]]


def test_changes_and_dock_visits(tmp_path):
    r = Rig(tmp_path)
    r.change(1)  # empty head: only picked up
    r.change(1)  # already there: nothing
    r.change(2)
    r.change(2, PUT_ONLY="1")
    r.change(2)  # the same tool again out of its dock is a change
    assert [r.tool(t)["wechsel"] for t in (0, 1, 2)] == [0, 1, 2]
    assert [r.dock(t) for t in (0, 1, 2)] == [0, 2, 3]


def test_error_between_put_down_and_pick_up(tmp_path):
    r = Rig(tmp_path)
    r.change(1)
    r.break_after_put = True
    with pytest.raises(GcodeError):
        r.change(2)
    assert r.dock(1) == 2 and r.dock(2) == 0
    assert r.tool(2)["wechsel"] == 0


def test_dock_follows_swapped_positions(tmp_path):
    r = Rig(tmp_path)
    r.sv.update(d5x_dock_t1_x=-189.0 + 42 * 6 + 0.4, d5x_dock_t6_x=-147.0)
    r.change(1)
    assert r.dock(6) == 1 and r.dock(1) == 0
    assert r.tool(1)["wechsel"] == 1 and r.tool(1)["dock"] == 6


def test_filament_net_per_tool_file_and_macro(tmp_path):
    r = Rig(tmp_path)
    r.change(1)
    r.extrude(100.0)
    r.extrude(-2.0)
    r.extrude(2.0)
    r.extrude(5.0, from_file=False)
    r.toolhead.commanded_pos[3] = 0.0  # position reset is no filament
    with pytest.raises(GcodeError):
        r.extrude(2000.0)  # refused move is not counted
    r.change(5)
    r.extrude(3.0)  # the pen has no filament
    job = r.w.get_status(0.0)["druck"]
    assert r.tool(1)["filament_mm"] == pytest.approx(105.0)
    assert job["datei_mm"]["T1"] == pytest.approx(100.0)
    assert job["makro_mm"]["T1"] == pytest.approx(5.0)
    assert r.tool(5)["filament_mm"] == 0.0


def test_print_time_goes_to_the_tool_on_the_head(tmp_path):
    r = Rig(tmp_path)
    r.change(1)
    r.printer.duration = 60.0
    r.change(2)
    r.printer.duration = 90.0
    r.w._tick(0.0)
    r.printer.duration = 0.0  # next print
    r.w._tick(0.0)
    r.printer.duration = 10.0
    r.w._tick(0.0)
    assert r.tool(1)["druck_s"] == 60.0 and r.tool(2)["druck_s"] == 40.0


def test_spool_rest_and_warning(tmp_path):
    r = Rig(tmp_path, spule_warnung_g="100")
    r.change(1)
    r.cmd("DX_SPULE", T=1, GRAMM=101, NAME="weiss")
    mm_per_g = r.tool(1)["spule"]["voll_mm"] / 101
    assert mm_per_g == pytest.approx(335.28, abs=0.1)  # 1.75 mm, 1.24 g/cm3
    assert r.hints() == []
    for _ in range(2):  # told once, not after every save
        r.extrude(mm_per_g)
        r.w._save_tick(0.0)
    told = [m for m in r.gcode.told if "fast leer" in m]
    assert len(told) == 1
    r.printer.events["virtual_sdcard:load_file"]()  # and again for a new print
    assert len([m for m in r.gcode.told if "fast leer" in m]) == 2
    for _ in range(99):
        r.extrude(mm_per_g + 0.01)
    assert "Spule T1 ist rechnerisch leer" in r.hints()
    with pytest.raises(GcodeError):
        r.cmd("DX_SPULE", T=4, GRAMM=1000)
    with pytest.raises(GcodeError):
        r.cmd("DX_SPULE", T=5, GRAMM=1000)
    r.cmd("DX_SPULE", T=1, GRAMM=0)
    assert r.tool(1)["spule"] is None and r.hints() == []


def test_maintenance_thresholds_and_done(tmp_path):
    r = Rig(tmp_path, kupplung_wechsel="10", kupplung_wechsel_t2="0")
    for _ in range(9):
        r.change(1)
        r.change(2)
    assert r.hints() == ["T1 Kupplung: Wartung bald fällig (9 von 10 Wechsel)"]
    r.change(1)
    assert r.hints() == ["T1 Kupplung: Wartung fällig (10 von 10 Wechsel)"]
    r.cmd("DX_WARTUNG_ERLEDIGT", T=1, TEIL="KUPPLUNG")
    assert r.hints() == []
    assert r.tool(1)["wechsel"] == 10  # the total goes on
    assert "T1: 10 Wechsel" in r.cmd("DX_WARTUNG")


def test_survives_restart(tmp_path):
    r = Rig(tmp_path)
    r.change(1)
    r.cmd("DX_SPULE", T=1, GRAMM=500)
    r.extrude(321.5)
    r.printer.events["klippy:disconnect"]()
    n = Rig(tmp_path)
    assert n.tool(1) == r.tool(1)
    assert n.dock(1) == 1


def test_damaged_file_is_kept_and_reported(tmp_path):
    f = tmp_path / "d5x_wartung.json"
    f.write_text('{"format": 1, "werkzeuge": ')
    r = Rig(tmp_path)
    assert r.tool(1)["wechsel"] == 0
    assert any("beschädigt" in h for h in r.hints())
    assert len(list(tmp_path.glob("d5x_wartung.json.defekt-*"))) == 1


def test_older_save_never_replaces_newer(tmp_path):
    r = Rig(tmp_path)
    r.w._write(2, json.dumps({"n": 2}))
    r.w._write(1, json.dumps({"n": 1}))
    assert json.loads((tmp_path / "d5x_wartung.json").read_text()) == {"n": 2}


def test_cfg_uses_known_options_only():
    cp = configparser.RawConfigParser(inline_comment_prefixes=("#",))
    cp.read(CFG, encoding="utf-8")
    r = load()
    known = {"spule_warnung_g", "dichte", "vorwarnung", "speichern_s"}
    known |= {"datei", "filament_durchmesser"}
    parts = list(r.TOOL_PARTS) + [r.DOCK_PART]
    known |= set(parts)
    known |= {"%s_t%d" % (p, t) for p in parts for t in r.TOOLS}
    assert set(cp.options("d5x_wartung")) <= known
    text = (ROOT / "config/d5x/printer.cfg").read_text(encoding="utf-8")
    assert len(re.findall(r"^\[include d5x_wartung\.cfg\]", text, re.M)) == 1


def test_real_printer_loads_the_counters():
    """printer_v15.cfg is what the printer and the simulation load"""
    text = (ROOT / "config/d5x/printer_v15.cfg").read_text(encoding="utf-8")
    assert len(re.findall(r"^\[include d5x_wartung\*\.cfg\]", text, re.M)) == 1
