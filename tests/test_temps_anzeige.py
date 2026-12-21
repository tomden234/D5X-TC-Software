# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tom 21.12. ("Temperaturen im Twin falsch"): only boxes with a source, the nozzle that heats in its dock is shown,
tool tiles show actual / target, no "-0". The values themselves: tests/messung_temp_2112 (Twin = Klipper)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "d5x_soak" / "phantom_view.html").read_text(encoding="utf-8")
VIEW = (ROOT / "d5x_twin" / "klipper_view.py").read_text(encoding="utf-8")


def body(name):
    a = PAGE.index(f"function {name}(")
    return PAGE[a:PAGE.index("\n}\n", a)]


def test_outer_bed_only_with_a_source():
    b = body("temps")
    assert "if (outer) list.push(box('Bett außen', outer))" in b
    assert "box('Bett außen', by('heater_generic bed_outer'))" not in b
    assert "outer ? 'Bett innen' : 'Bett'" in b


def test_nozzle_heating_in_the_dock_is_shown():
    b = body("temps")
    assert "noz.find(h => h.active) || noz.find(h => h.target > 0)" in b and "' im Dock'" in b


def test_tiles_show_actual_and_target_and_no_minus_zero():
    assert "fmt(h.temperature, 0) + '/' + fmt(h.target, 0) + '°'" in PAGE
    assert ".replace(/^-(0[.,]?0*)$/, '$1')" in PAGE


def test_klipper_view_does_not_call_an_empty_head_t0():
    assert '"T%d" % tool if tool >= 0 else ""' in VIEW
