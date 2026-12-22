"""Tom 21.12.: Bett bis 5 C zu warm -> Druck startet sofort; waermer -> nur bis Ziel+5 C abkuehlen."""

import os

CFG = os.path.join(
    os.path.dirname(__file__), "..", "..", "config", "d5x", "d5x_macros.cfg"
)


def test_print_start_heisses_bett():
    s = open(CFG, encoding="utf-8").read()
    i = s.index("[gcode_macro PRINT_START]")
    blk = s[i : s.index("\n[", i + 1)]
    assert "printer.heater_bed.temperature > bed + 5" in blk
    assert "TEMPERATURE_WAIT SENSOR=heater_bed MAXIMUM={bed + 5}" in blk
    assert "M190 S{bed}" in blk
