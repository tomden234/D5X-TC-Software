"""Exercise physical tool numbers through the actual Orca profile templates."""
import json
from pathlib import Path
import re
import runpy


def test_all_mixed_nozzle_transitions(tmp_path):
    root = Path(__file__).resolve().parents[2]
    gen = runpy.run_path(str(root / "src/d5x/tools/make_testgcode.py"))
    doc = json.loads(Path(gen["PROFILE"]).read_text(encoding="utf-8"))
    mixed = json.loads(Path(gen["MIXED"]).read_text(encoding="utf-8"))
    nozzles = list(map(float, mixed["nozzle_diameter"]))
    assert nozzles == [0.25] + [0.5] * 6 + [1.0]
    docks = [0, 1, 2, 3, 6, 7, 8, 9]
    for i, first in enumerate(docks):
        for j, second in enumerate(docks):
            slots = [i] if i == j else [i, j]
            path = gen["make"]("probe", slots, slots, 60, 0, [215] * 8,
                               nozzles, doc, tmp_path, layers=2)
            text = Path(path).read_text(encoding="utf-8")
            expected = [first] if i == j else [first, second]
            assert list(map(int, re.findall(r"^T(\d+)\b", text, re.M))) == expected
            start = next(line for line in text.splitlines() if line.startswith("PRINT_START "))
            assert f" TOOL={first} " in start
            assert set(re.search(r" TOOLS=([\d,]+)", start)[1].split(",")) == set(map(str, expected))
            assert "{" not in text and "}" not in text
