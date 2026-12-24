"""„Alles überspringen“ (klippy/extras/d5x_instant.py): beim Start wird nichts aus der Datei übersprungen, und nichts
bewegt E bei kalter Düse (23.12.: „Extrude below minimum temp“ am ersten Rückzug G1 E-.8)."""

import sys
from pathlib import Path
from types import SimpleNamespace

# d5x_instant imports chelper the way klippy does at run time: from the klippy folder
sys.path.append(str(Path(__file__).resolve().parents[2] / "klippy"))

from klippy.extras import d5x_instant as mod  # noqa: E402


def lauf(jumped, key, **params):
    scripts = []
    gcode = SimpleNamespace(run_script_from_command=scripts.append)
    heater = SimpleNamespace(
        target_temp=220.0, get_temp=lambda t: (30.0, 220.0)
    )
    extruder = SimpleNamespace(get_heater=lambda: heater)
    obj = mod.D5XInstant.__new__(mod.D5XInstant)
    obj.printer = SimpleNamespace(
        lookup_object=lambda name, default=None: {
            "gcode": gcode,
            "extruder": extruder,
        }[name]
    )
    obj.reactor = SimpleNamespace(monotonic=lambda: 0.0)
    obj._after_skip = {"ext": 220.0, "jumped": jumped, "active": True}
    gcmd = SimpleNamespace(get_float=lambda n, d=0.0: params.get(n, d))
    gcode._get_extended_params = lambda g: g
    obj._after_skip_run(key, lambda g: scripts.append(key))(gcmd)
    return scripts


def test_gesprungen_liest_die_zeile_wie_klipper():
    """Die Tabelle übergibt den Befehl unzerlegt: TEMP=215 kam als „=215“ an, der Druck brach ab."""
    from klippy import gcode as gcode_mod

    scripts = []
    gcode = gcode_mod.GCodeDispatch.__new__(gcode_mod.GCodeDispatch)
    gcode.run_script_from_command = scripts.append
    obj = mod.D5XInstant.__new__(mod.D5XInstant)
    obj.printer = SimpleNamespace(lookup_object=lambda name: gcode)
    obj._after_skip = {"ext": 0.0, "jumped": True, "active": True}
    line = "DX_PRIME_STATION TOOL=3 TEMP=215 MM3=10.5 TYPE=PLA"
    parts = gcode.args_r.split(line)
    raw = {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}
    assert raw["TEMP"] == "=215"
    gcmd = gcode_mod.GCodeCommand(
        gcode, "DX_PRIME_STATION", line, raw, None, None
    )
    obj._after_skip_run("DX_PRIME_STATION", None)(gcmd)
    assert scripts == ["M109 S215.0"]


def test_rueckzug_wartet_auf_die_duese():
    assert lauf(False, "G1", E=-0.8) == [
        "TEMPERATURE_WAIT SENSOR=extruder MINIMUM=218.0",
        "G1",
    ]


def test_gesprungen_heizt_statt_zu_wischen():
    assert lauf(True, "D5X_PRIME_STATION", TEMP=220.0) == ["M109 S220.0"]


def test_beim_start_laeuft_die_station():
    assert lauf(False, "D5X_PRIME_STATION", TEMP=220.0) == ["D5X_PRIME_STATION"]


def test_mitte_antasten_bleibt():
    assert (
        "DX_CAL_CENTER" not in mod.D5XInstant.SKIP_OUT
    )  # sonst faehrt die erste Schicht am Rand ins Bett


def test_antasten_faehrt_genau_auf_das_bett():
    pos = [10.0, 20.0, 8.0, 0.0]

    def manual_move(coord, speed):
        pos[2] = coord[2]

    toolhead = SimpleNamespace(
        get_position=lambda: list(pos),
        manual_move=manual_move,
        wait_moves=lambda: None,
    )
    probe = SimpleNamespace()
    obj = mod.D5XInstant.__new__(mod.D5XInstant)
    obj.printer = SimpleNamespace(
        lookup_object=lambda name, default=None: (
            toolhead if name == "toolhead" else probe
        )
    )
    obj._ideal_probe()
    epos, is_good = probe.probing_move(4, None)
    assert is_good and epos[2] == mod.D5XInstant.bed_surface(10.0, 20.0)
