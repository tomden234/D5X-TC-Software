from d5x_soak.klipper_view import parse_toolpath
from d5x_soak.timeline import filament_info


def test_pen_and_paper_are_not_print_tools():
    rows, _, colours = parse_toolpath("D5X_PLOT_START\nPEN_DOWN\nG1 X12 Y2\nPEN_UP\n")
    assert set(rows[:, 7]) == {8, 9}
    assert colours[8] == "#1A237E" and colours[9] == "#F4F1E8"


def test_print_t7_and_filament_slots():
    header = "; filament_colour = " + ";".join("#%06d" % i for i in range(8)) + "\n"
    rows, _, colours = parse_toolpath(header + "T7\nM83\nG1 X5 Y5 E2\n")
    assert list(rows[:, 7]) == [7]
    assert colours[7] == filament_info(header)[0][7] == "#000007"
    assert filament_info(header)[0][4] == "#000004"


def test_timeline_preserves_print_docks():
    import pytest
    from d5x_twin import Kinematics, load_machine
    from d5x_soak.timeline import build, used_tools
    kin = Kinematics(load_machine())
    assert used_tools(["PRINT_START", "T6", "T7", "T8", "T9"]) == {6, 7}
    job = build("PRINT_START TOOL=7\nM83\nG1 X5 Y5 Z0.2 E1 F600\nT6\nG1 X15 E1\n", kin)
    assert list(job.path[:, 7]) == [7, 6]
    for tool in (8, 9, 10):
        with pytest.raises(ValueError, match="Druckduese"):
            build(f"PRINT_START TOOL={tool}\n", kin)
