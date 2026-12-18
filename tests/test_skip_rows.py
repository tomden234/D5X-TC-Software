# SPDX-License-Identifier: AGPL-3.0-or-later
"""Skipping a part (EXCLUDE_OBJECT) in the phantom: the timeline knows the rows of every object, and the
entry for the page carries the fields applySkips reads (ranges, from, height). Without these fields the page
threw in poll() every 250 ms and the playback stopped (stutter, lines of skipped parts stayed)."""
import re
from pathlib import Path

import numpy as np

from d5x_soak import timeline
from d5x_twin import Kinematics, load_machine

PAGE = Path(__file__).parents[1] / "d5x_soak" / "phantom_view.html"

GCODE = """
EXCLUDE_OBJECT_DEFINE NAME=A CENTER=-20,0 POLYGON=[[-30,-10],[-10,-10],[-10,10],[-30,10]]
EXCLUDE_OBJECT_DEFINE NAME=b_klein CENTER=20,0 POLYGON=[[10,-10],[30,-10],[30,10],[10,10]]
PRINT_START BED=60 EXTRUDER=210 TOOL=0 TOOLS=0
D5X_PRIME_STATION TOOL=0 TEMP=210 MM3=5 TYPE=PLA
G90
M83
{layers}
PRINT_END
"""


def layer(z):
    s = [f"G1 Z{z:.2f} F600"]
    for name, x0 in (("A", -30), ("b_klein", 10)):
        s += [f"EXCLUDE_OBJECT_START NAME={name}", f"G1 X{x0} Y-10 F6000",
              f"G1 X{x0 + 20} Y-10 E1", f"G1 X{x0 + 20} Y10 E1", f"G1 X{x0} Y10 E1", f"G1 X{x0} Y-10 E1",
              f"EXCLUDE_OBJECT_END NAME={name}"]
    return "\n".join(s)


def build():
    text = GCODE.format(layers="\n".join(layer(0.2 * (i + 1)) for i in range(3)))
    return timeline.build(text, Kinematics(load_machine()))


def test_rows_of_each_object():
    tl = build()
    assert set(tl.obj_ranges) == {"A", "B_KLEIN"}          # names as Klipper uses them (upper case)
    rows = {k: sum(e - s for s, e in v) for k, v in tl.obj_ranges.items()}
    assert rows == {"A": 12, "B_KLEIN": 12}                  # 4 lines x 3 layers each
    for name, ranges in tl.obj_ranges.items():
        for s, e in ranges:                                  # every row of the object lies in its square
            xs = tl.path[s:e, [0, 3]]
            assert ((xs <= -9.999) if name == "A" else (xs >= 9.999)).all()


def test_skip_entry_hides_from_the_cut_on():
    tl = build()
    first_b = tl.obj_ranges["B_KLEIN"][1][0]               # second layer of b_klein
    seg = int(tl.path[first_b, 6])
    e = tl.skip_entry("b_klein", seg)
    assert e["height"] is None and e["ranges"] == tl.obj_ranges["B_KLEIN"]
    assert e["from"] == first_b
    assert tl.skip_entry("gibt_es_nicht", seg)["ranges"] == []
    assert tl.skip_entry("A", -1)["from"] == 0


def test_page_tolerates_entries_without_ranges():
    page = PAGE.read_text(encoding="utf-8")
    body = page[page.index("function applySkips"):page.index("function dropPart")]
    assert "Array.isArray(e.ranges)" in body                # no TypeError for {name, seg} entries
    assert re.search(r"try \{ applySkips\(s\.excluded\); \} catch", page)
