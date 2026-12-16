from d5x_soak.klipper_view import parse_toolpath
from d5x_soak.timeline import filament_info


def test_pen_and_paper_are_not_print_tools():
    rows, _, colours = parse_toolpath("D5X_PLOT_START\nPEN_DOWN\nG1 X12 Y2\nPEN_UP\n")
    assert set(rows[:, 7]) == {4, 5}
    assert colours[5] == "#1A237E"


def test_print_t9_and_filament_slots():
    header = "; filament_colour = " + ";".join("#%06d" % i for i in range(8)) + "\n"
    rows, _, colours = parse_toolpath(header + "T9\nM83\nG1 X5 Y5 E2\n")
    assert list(rows[:, 7]) == [9]
    assert colours[9] == filament_info(header)[0][9] == "#000007"
    assert filament_info(header)[0][6] == "#000004"


def test_timeline_preserves_print_docks():
    import pytest
    from d5x_twin import Kinematics, load_machine
    from d5x_soak.timeline import build, used_tools
    kin = Kinematics(load_machine())
    assert used_tools(["PRINT_START", "T8", "T9", "T4", "T5"]) == {8, 9}
    job = build("PRINT_START TOOL=9\nM83\nG1 X5 Y5 Z0.2 E1 F600\nT8\nG1 X15 E1\n", kin)
    assert list(job.path[:, 7]) == [9, 8]
    for tool in (4, 5, 10):
        with pytest.raises(ValueError, match="Druckduese"):
            build(f"PRINT_START TOOL={tool}\n", kin)
