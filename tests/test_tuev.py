"""CAD-TUEV: V23 reaches every dock but the two outer ones; V21 reaches all."""

from d5x_twin import load_machine, tuev
from d5x_twin.machine import default_machine_path


def rows(name="d5x_machine_v23.json"):
    path = default_machine_path().with_name(name)
    return {q["name"]: q for q in tuev.pruefen(load_machine(path))}


def v23():
    return load_machine(default_machine_path().with_name("d5x_machine_v23.json"))


def test_v23_lights():
    r = rows()
    lights = {n: q["ampel"] for n, q in r.items()}
    assert lights == {"T4": "rot", "T5": "rot", "T0": "gelb", "T9": "gelb",
                      **{f"T{i}": "gruen" for i in (1, 2, 3, 6, 7, 8)}}
    assert abs(r["T5"]["reserve"] + 5.57) < 0.02
    assert abs(r["T0"]["reserve"] - 0.40) < 0.02


def test_v23_changes():
    r = rows()["T4"]
    # arm angle alone (as estimated before), and with the joint at the carriage
    assert (r["arm_geht"], r["arm_gruen"]) == (16.5, 27.5)
    assert (r["vor_geht"], r["vor_gruen"]) == (25.5, 59.0)


def test_the_proposal_works():
    m = v23()
    hexa = tuev.Kinematics(m).hexa
    r = tuev.reserven(hexa, m, 189.0, -271.0 + 59.0, 510.0)
    assert tuev.winkel(r) >= tuev.GRUEN


def test_report(tmp_path):
    m = v23()
    q = tuev.pruefen(m)
    page = tuev.bericht(m, q)
    assert "T4 und T5" in page or "T5 und T4" in page
    assert "Zusammenstöße, Schläuche und Kabel" in page
    assert page.count('class="kachel"') == 40
    assert "T5 " in tuev.text(q)


def test_v21_reaches_every_dock():
    assert "rot" not in {q["ampel"] for q in rows("d5x_machine_v21.json").values()}


def test_print_volume():
    r23 = tuev.druckraum(v23())
    assert r23["bis_radius"] == 187.5 and r23["radius"] == 210.0
    assert r23["arm"]["reserve"] > 5.0 and r23["kopf"]["reserve"] > 20.0
    assert abs(r23["wagen"]["reserve"] + 2.54) < 0.05 and r23["wagen"]["y"] > 200     # back rim
    v21 = tuev.druckraum(load_machine(default_machine_path().with_name("d5x_machine_v21.json")))
    assert v21["bis_radius"] == 210.0
