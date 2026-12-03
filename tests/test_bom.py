# SPDX-License-Identifier: AGPL-3.0-or-later
import json

import openpyxl
import pytest

from d5x_twin.bom import analyse, parse_drives, read_bom, update_bom
from d5x_twin.kinematics import Kinematics
from d5x_twin.machine import Machine, default_machine_path
from d5x_twin.machine import tilt_machine_path

TILT = tilt_machine_path()   # these tests cover the tilting bed and head (archived I1 1.1, before 2026-12-03)

HEAD = ["Baugruppe", "Pos.", "Stueck", "Benennung", "Typ / Norm / Bestell-Nr.", "Mass / Hinweis", "Werkstoff", "CAD-Quelle"]


def _bom(path, delta_ncm=83, bed_text="Schrittmotor NEMA 17, 48 mm, mit Federkraftbremse 24 V"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Stueckliste CAD"
    ws.append(HEAD)
    ws.append(["BG1 Rahmen und Tuerme", 30, 6, f"Schrittmotor NEMA 17, 60 mm, 2 A, {delta_ncm} Ncm", "NEMA 17", "", "", ""])
    ws.append(["BG1 Rahmen und Tuerme", 45, 6, "Zahnriemenscheibe AT3, 22 Zaehne, fuer Riemen 10", "", "", "Aluminium", ""])
    ws.append(["BG4a Rundbett", 18, 3, "Kugelgewindespindel SFU1204, Gewinde 316", "SFU1204 C7", "", "", ""])
    ws.append(["BG4a Rundbett", 27, 3, bed_text, "NEMA 17 mit Bremse", "", "", ""])
    ws.append(["BG3 Filamentbox", 31, 8, "Schrittmotor NEMA 14 rund, 20 mm, 1 A", "", "", "", ""])
    wb.save(path)


def test_parse(tmp_path):
    p = tmp_path / "bom.xlsx"
    _bom(p)
    d = parse_drives(read_bom(p))
    assert d["delta"]["holding_torque"] == pytest.approx(0.83)
    assert d["delta"]["rated_current"] == pytest.approx(2.0)
    assert d["delta"]["travel_per_rev"] == pytest.approx(66.0)
    assert d["bed"]["travel_per_rev"] == pytest.approx(4.0)
    assert d["bed"]["brake"] is True
    assert "holding_torque" not in d["bed"]            # not in the text -> placeholder stays


def test_update_bom_recomputes(tmp_path):
    p = tmp_path / "bom.xlsx"
    _bom(p, bed_text="Schrittmotor NEMA 17, 48 mm, 1,5 A, 55 Ncm, mit Federkraftbremse 24 V")
    mach = tmp_path / "m.json"
    mach.write_text(TILT.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "derived.json"
    rep = update_bom(p, mach, None, out, lambda d: Kinematics(Machine(d)))
    d = json.loads(mach.read_text(encoding="utf-8"))
    assert d["drives"]["bed"]["holding_torque"] == pytest.approx(0.55)
    assert "holding_torque_assumed" not in d["drives"]["bed"]
    assert any(c["key"] == "holding_torque" for c in rep["changes"])
    assert out.exists() and rep["bom"]["sha256_16"]
    # stronger motor -> more payload
    pl55 = [x["max_payload_kg"] for x in rep["results"]["payload_limit_motor"]]
    d["drives"]["bed"]["holding_torque"] = 0.30
    pl30 = [x["max_payload_kg"] for x in analyse(Kinematics(Machine(d)))["results"]["payload_limit_motor"]]
    assert all((a == ">200") or (a >= b) for a, b in zip(pl55, pl30))


def test_accuracy_figures():
    from d5x_twin import load_machine
    r = analyse(Kinematics(load_machine(TILT)))["results"]
    assert r["slider_step_um"] == pytest.approx(1.25)
    for a in r["tilt_accuracy"]:
        assert 0 < a["resolution_deg"] < 0.01
        assert a["error_deg"] > a["resolution_deg"]
