# SPDX-License-Identifier: GPL-3.0-or-later
"""Pressure advance per nozzle and filament (d5x_druckausgleich, Issue 147, 17): which value is set when, what is
refused, and that the head reaches the place over the chute with the measures of v23 and v24. The measurement itself
runs in the Klipper simulation (messung_druckausgleich_2312), its arithmetic in test_pa_rechnung.py."""

import configparser
import importlib
import json
import math
import re
from types import SimpleNamespace

import pytest
from d5x_testlib import ROOT, geometry_module, make_geometry_v15
from test_ace import Command, CommandError, Config
from test_wechsel_tempo import macro

D = importlib.import_module("klippy.extras.d5x_druckausgleich")
CFG = ROOT / "config/d5x"
RED, BLACK = "FF0000", "000000"


def read(*names):
    cp = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#",)
    )
    cp.read([CFG / name for name in names], encoding="utf-8")
    return cp


class Settings(Config):
    def getfloatlist(self, key, default=None, count=None):
        return super().getfloatlist(key, default)

    def getlists(self, key, seps, count):
        rows = [r for r in self.get(key).split(seps[1]) if r.strip()]
        return [[v.strip() for v in r.split(seps[0])] for r in rows]


class Printer:
    command_error = CommandError

    def __init__(self, tmp_path, loaded=(), saved=None, **options):
        self.events, self.scripts, self.later = {}, [], []
        self.nozzles = [0.25, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1.0]
        self.heads = [
            {"material": "", "color": "", "nozzle": n, "enabled": n > 0}
            for n in self.nozzles
        ]
        for tool, color in loaded:
            self.heads[tool].update(material="PLA", color=color)
        self.stepper = SimpleNamespace(
            pressure_advance=0.0, config_pa=0.0, config_smooth_time=0.04
        )
        self.kin = SimpleNamespace(active_tool=1, dry_run=False)
        self.job = SimpleNamespace(state="standby")
        self.homed = "xyz"
        self.objects = {
            "gcode": self,
            "toolhead": self,
            "d5x_kinematics": self.kin,
            "d5x_ace": SimpleNamespace(heads=self.heads),
            "print_stats": self.job,
            "extruder": SimpleNamespace(extruder_stepper=self.stepper),
            "save_variables": SimpleNamespace(allVariables=saved or {}),
            "load_cell_probe": SimpleNamespace(
                _load_cell=SimpleNamespace(add_client=lambda client: None)
            ),
        }
        values = dict(
            read("d5x_druckausgleich.cfg").items("d5x_druckausgleich")
        )
        self.file = tmp_path / "werte.json"
        values["state_file"] = str(self.file)
        values.update(options)
        self.module = D.load_config(Settings(self, values))
        self.events["klippy:ready"]()
        self.run_later()

    def run_later(self):
        while self.later:
            self.later.pop(0)(0.0)

    def get_reactor(self):
        return self

    def register_callback(self, func):
        self.later.append(func)

    def monotonic(self):
        return 0.0

    def lookup_object(self, name, default=None):
        return self.objects.get(name, default)

    def register_event_handler(self, name, func):
        self.events[name] = func

    def register_command(self, name, func, desc=None):
        pass

    def respond_info(self, text):
        self.scripts.append("say " + text)

    def get_kinematics(self):
        return SimpleNamespace(purge_spot=None)

    def get_status(self, eventtime):
        return {"homed_axes": self.homed}

    def run_script_from_command(self, script):
        self.scripts.append(script)
        m = re.search(r"SET_PRESSURE_ADVANCE ADVANCE=(\S+)", script)
        if m:
            self.stepper.pressure_advance = float(m[1])

    run_script = run_script_from_command

    # what the tests do
    def value(self, tool, pa, color=RED, nozzle=0.5):
        self.module.values.append(
            {
                "werkzeug": tool,
                "duese": nozzle,
                "material": "PLA",
                "farbe": color,
                "temp": 215.0,
                "pa": pa,
                "tempo": 20.0,
                "tempo_ende": "kraft",
                "zeit": "2026-12-23 23:00",
            }
        )

    def change(self, tool):
        self.kin.active_tool = tool
        self.events["d5x:tool_changed"]()
        return self.stepper.pressure_advance

    def command(self, line):
        g = Command(line)
        g.respond_info = g.said.append
        self.module.cmd_DRUCKAUSGLEICH(g)
        return "\n".join(g.said)


@pytest.fixture
def printer(tmp_path):
    p = Printer(tmp_path, [(1, RED), (2, RED), (3, BLACK), (7, RED)])
    p.value(1, 0.041)
    p.value(3, 0.052, BLACK)
    return p


def test_every_change_sets_the_value_of_the_tool(printer):
    assert printer.change(3) == 0.052
    assert printer.change(1) == 0.041
    # no value: the one of the last tool must not stay
    assert printer.change(7) == 0.0


def test_same_filament_on_the_same_nozzle_size_is_shared(printer):
    assert printer.change(2) == 0.041
    assert printer.command("DX_DRUCKAUSGLEICH").count("von T1") == 1
    # its own value is better
    printer.value(2, 0.037)
    assert printer.change(2) == 0.037
    assert printer.change(1) == 0.041


def test_other_filament_forgets_the_value(printer):
    printer.change(1)
    printer.heads[1]["color"] = BLACK
    printer.events["d5x:heads_changed"]()
    # black was measured on T3, also 0.5
    assert printer.stepper.pressure_advance == 0.052
    printer.heads[1]["material"] = "PETG"
    printer.events["d5x:heads_changed"]()
    assert printer.stepper.pressure_advance == 0.0


def test_a_print_starts_with_the_measured_value(printer):
    printer.change(1)
    printer.stepper.pressure_advance = 0.02  # left over from the last file
    printer.events["print_stats:start_printing"]()
    assert printer.stepper.pressure_advance == 0.041


def test_off_uses_the_config_again(printer):
    printer.change(1)
    printer.command("DX_DRUCKAUSGLEICH AN=0")
    assert printer.stepper.pressure_advance == 0.0
    assert printer.change(3) == 0.0
    printer.command("DX_DRUCKAUSGLEICH AN=1")
    assert printer.stepper.pressure_advance == 0.052


def test_values_survive_a_restart(printer, tmp_path):
    printer.module._store()
    assert len(json.loads(printer.file.read_text())["werte"]) == 2
    again = Printer(tmp_path, [(1, RED)])
    assert again.stepper.pressure_advance == 0.041
    again.command("DX_DRUCKAUSGLEICH VERGESSEN=1")
    assert again.stepper.pressure_advance == 0.0
    assert [v["werkzeug"] for v in Printer(tmp_path).module.values] == [3]


def test_a_broken_file_does_not_stop_klipper(tmp_path):
    (tmp_path / "werte.json").write_text("{")
    assert Printer(tmp_path).module.values == []


@pytest.mark.parametrize(
    "options,fits",
    [
        ({}, True),
        ({"advance_times": "2.0, 0.5"}, False),
        ({"flows": "1.0, 60, 35"}, False),
        # the flow test ends at 40: the advance test never gets faster than 24
        ({"flows": "0.5, 40, 35"}, True),
    ],
)
def test_the_to_and_fro_stays_over_the_chute(tmp_path, options, fits):
    if fits:
        Printer(tmp_path, **options)
    else:
        with pytest.raises(CommandError, match="only 2.0 mm are free"):
            Printer(tmp_path, **options)


@pytest.mark.parametrize("missing", [None, "d5x_prime_x", "d5x_prime_y"])
def test_the_place_needs_a_taught_station(missing):
    saved = {
        "d5x_prime_x": -198.5,
        "d5x_prime_y": -148.6,
        "d5x_wipe_start_x": -175.6,
        "d5x_wipe_end_x": -158.9,
    }
    saved.pop(missing, None)

    def fail(text):
        raise ValueError(text)

    template, _ = macro("d5x_druckausgleich.cfg", "_DX_DRUCKAUSGLEICH_PLATZ")
    values = {
        "params": {"HOEHE": "12"},
        "printer": {
            "save_variables": {"variables": saved},
            "gcode_macro DX_PRIME_STATION": macro(
                "d5x_station.cfg", "DX_PRIME_STATION"
            )[1],
            "gcode_macro _TOOLCHANGE": macro("d5x_macros.cfg", "_TOOLCHANGE")[
                1
            ],
        },
        "action_raise_error": fail,
    }
    if missing:
        with pytest.raises(ValueError, match="noch nicht eingelernt"):
            template.render(**values)
    else:
        assert "G1 X-198.5 Y-148.6" in template.render(**values)


@pytest.mark.parametrize("state", ["printing", "paused"])
def test_never_during_a_print(printer, state):
    printer.job.state = state
    with pytest.raises(CommandError, match="nur vor dem Druck"):
        printer.command("DX_DRUCKAUSGLEICH ALLE=1")
    with pytest.raises(CommandError, match="nur vor dem Druck"):
        printer.module.cmd_MESSEN(Command("_DX_DRUCKAUSGLEICH_MESSEN T=1"))
    assert not printer.scripts


def test_refuses_what_cannot_be_measured(printer):
    printer.heads[4]["nozzle"] = 0
    for tool, why in ((4, "keine Düse"), (6, "Filament")):
        with pytest.raises(CommandError, match=why):
            printer.command("DX_DRUCKAUSGLEICH T=%d" % tool)
    printer.homed = ""
    with pytest.raises(CommandError, match="G28"):
        printer.command("DX_DRUCKAUSGLEICH T=1")
    printer.homed, printer.module.connected = "xyz", False
    with pytest.raises(CommandError, match="Waage"):
        printer.command("DX_DRUCKAUSGLEICH T=1")


def measured(printer):
    return [
        int(re.search(r"T=(\d)", s)[1])
        for s in printer.scripts
        if s.startswith("_DX_DRUCKAUSGLEICH_MESSEN")
    ]


def test_all_tools_with_filament_one_after_the_other(printer):
    printer.kin.active_tool = 2
    printer.command("DX_DRUCKAUSGLEICH ALLE=1")
    assert printer.module.get_status(0.0)["laeuft"]
    with pytest.raises(CommandError, match="läuft schon"):
        printer.command("DX_DRUCKAUSGLEICH T=1")
    printer.run_later()
    # the tool in the head first, that saves a change
    assert measured(printer) == [2, 1, 3, 7]
    assert "M104 S0" in printer.scripts
    assert not printer.module.get_status(0.0)["laeuft"]


def test_only_missing_values(printer):
    printer.command("DX_DRUCKAUSGLEICH ALLE=1 NUR_FEHLENDE=1")
    printer.run_later()
    assert measured(printer) == [2, 7]


@pytest.mark.parametrize("how", ["stop", "print", "error"])
def test_stops_between_two_tools(printer, how):
    run = printer.run_script

    def first(script):
        run(script)
        if how == "stop":
            printer.command("DX_DRUCKAUSGLEICH STOPP=1")
        elif how == "print":
            printer.job.state = "printing"
        else:
            raise CommandError("kaputt")

    printer.run_script = lambda script: (
        first(script) if script.startswith("_DX") else run(script)
    )
    printer.command("DX_DRUCKAUSGLEICH ALLE=1")
    printer.run_later()
    assert measured(printer) == [1]
    # a print that has started keeps its temperature
    assert ("M104 S0" in printer.scripts) == (how != "print")
    assert "abgebrochen" in printer.scripts[-1]
    assert not printer.module.running


# ---------------------------------------------------------------- the place over the chute
def geometry_v23():
    kin = read("printer_v15.cfg", "d5x_cad_v23.cfg")["d5x_kinematics"]
    values = {}
    for name in """towers_center tower_radius_extra carriage_joint_radius
        arm_length joint_plane_height effector_joints""".split():
        v = [float(x) for x in kin[name].split(",")]
        values[name] = v[0] if len(v) == 1 else v
    return make_geometry_v15(values)[1]


def geometry_v24():
    """Form B, joints from the table of 23.12.2026: carriage A -181.55/-138.94, C 0/216, head A -38.97/2.5, C 0/68, half
    distance of the balls 34.5. The ball axes stand at 210/330/90 degrees."""
    radius = 181.55 / math.cos(math.radians(30))
    middle = -138.94 + radius / 2.0
    head = []
    for (x, y), angle in (
        ((-38.97, 2.5), 210.0),
        ((38.97, 2.5), 330.0),
        ((0.0, 68.0), 90.0),
    ):
        w = math.radians(angle)
        for s in (-34.5, 34.5):
            head += [x - s * math.sin(w), y + s * math.cos(w)]
    return make_geometry_v15(
        {
            "tower_angles": [210.0, 330.0, 90.0],
            "towers_center": [0.0, middle],
            "carriage_joint_radius": radius,
            "tower_radius_extra": [0.0, 0.0, 216.0 - middle - radius],
            "carriage_joint_tangential_offset": 34.5,
            "arm_length": 465.0,
            "joint_plane_height": 164.0,
            "effector_joints": head,
        }
    )[1]


@pytest.mark.parametrize("build", [geometry_v23, geometry_v24])
def test_the_head_reaches_the_place(build):
    """From the height of the docks down to the measuring height, with the to and fro."""
    mod, geo = geometry_module(), build()
    station = read("d5x_station.cfg")["gcode_macro DX_PRIME_STATION"]
    x, y, z = (
        float(station["variable_eject_%s" % axis].split("#")[0])
        for axis in "xyz"
    )
    place = z + read("d5x_druckausgleich.cfg").getfloat(
        "d5x_druckausgleich", "height"
    )
    flags = mod.CF_AMPLIFICATION | mod.CF_BED_COND | mod.CF_COLLISION
    heights = [510.0 - 25.0 * i for i in range(20)] + [place]
    for height in heights:
        for dx in (-D.REACH_MM, 0.0, D.REACH_MM):
            pose = geo.pose7(x + dx, y, height, 0.0, 0.0, 0.0, 0.0)
            bits, _ = geo.check_pose(pose, flags)
            assert not mod.violation_codes(bits), (height, dx)
            if build is geometry_v24:
                # joints of the carriages, stroke of v24 (v24/masse_v24.md)
                assert all(382.0 <= c <= 1139.0 for c in geo.joints(pose)[:6])


def test_only_the_place_over_the_chute_may_take_filament():
    """Outside the build volume no head move may extrude. During the measurement one spot of a few mm may."""
    kinematics = importlib.import_module("klippy.kinematics.d5x")
    mod = geometry_module()
    kin = SimpleNamespace(volume_check_always=False, purge_spot=None)
    kin._at_purge_spot = lambda *a: kinematics.D5XKinematics._at_purge_spot(
        kin, *a
    )

    def checked(x0, x1, e=1.0, tilt=0.0):
        start, end = ([x, -148.6, 35.0, tilt, 0.0, 0.0, 0.0] for x in (x0, x1))
        move = SimpleNamespace(axes_d=[x1 - x0, 0.0, 0.0, e])
        flags = kinematics.D5XKinematics._pose_flags(kin, move, start, end)
        assert flags & mod.CF_COLLISION
        return bool(flags & mod.CF_VOLUME)

    assert checked(-199.0, -198.0)
    kin.purge_spot = (-198.5, -148.6, D.REACH_MM)
    assert not checked(-199.5, -197.5)
    assert checked(-199.5, -190.0)
    assert checked(-199.5, -197.5, tilt=5.0)
    assert checked(0.0, 1.0)
