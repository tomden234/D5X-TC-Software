"""Issue 85, Paket P: Restzeit aus gemessenem Tempo und gemessener Wechselzeit."""

import importlib.util
import math
import random
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rz = load(ROOT / "moonraker/components/d5x_restzeit.py", "d5x_restzeit")


def klipper_seconds(moves, scv, accel, ratio):
    """The same moves through Klipper's own look-ahead."""
    from klippy.toolhead import LookAheadQueue, Move

    extruder = SimpleNamespace(
        calc_junction=lambda p, m, i: (
            (1.0 / abs(m.axes_r[i] - p.axes_r[i])) ** 2
            if m.axes_r[i] != p.axes_r[i]
            else m.max_cruise_v2
        )
    )
    th = SimpleNamespace(
        max_accel=accel,
        max_velocity=1000.0,
        junction_deviation=scv**2 * (math.sqrt(2.0) - 1.0) / accel,
        max_accel_to_decel=accel * ratio,
        extra_axes=[extruder],
    )
    queue, pos = LookAheadQueue(), (0.0, 0.0, 0.0, 0.0)
    for x, y, e, v in moves:
        end = (x, y, 0.0, pos[3] + e)
        queue.add_move(Move(th, pos, end, v))
        pos = end
    return sum(m.accel_t + m.cruise_t + m.decel_t for m in queue.flush())


@pytest.mark.parametrize("step", [0.4, 5.0, 60.0])
def test_plan_is_klippers_plan(tmp_path, step):
    rnd = random.Random(1)
    moves, x, y = [], 0.0, 0.0
    for i in range(400):
        x += rnd.uniform(-step, step)
        y += rnd.uniform(-step, step)
        travel = i % 9 == 0
        moves.append(
            (
                round(x, 3),
                round(y, 3),
                0.0 if travel else 0.1,
                300.0 if travel else 120.0,
            )
        )
    f = tmp_path / "a.gcode"
    f.write_text(
        "M83\nM204 S8000\n"
        + "".join(f"G1 X{x} Y{y} E{e} F{v * 60}\n" for x, y, e, v in moves)
    )
    table = rz.read_gcode(
        f,
        {
            "max_accel": 18000,
            "square_corner_velocity": 8,
            "minimum_cruise_ratio": 0.5,
        },
    )
    assert table["plan"][-1] == pytest.approx(
        klipper_seconds(moves, 8.0, 8000.0, 0.5), rel=0.005
    )


def make_print(path, layers, changes_from=0, change_until=10**9):
    tools = [0, 7]
    out = [
        "; HEADER",
        "PRINT_START BED=60 EXTRUDER=220 TOOL=0 TOOLS=0,7",
        "M83",
    ]
    for n in range(layers):
        if changes_from <= n < change_until:
            t = tools[(n + 1) % 2]
            out += [
                f"T{t}",
                f"D5X_PRIME_STATION TOOL={t} TEMP=220 MM3=10",
                "M109 S220",
                "G1 X0 Y0 F30000",
                "G1 E.8 F1800",
            ]
        for k in range(20):
            out.append(f"G1 X{100 if k % 2 else -100} Y{k} E5 F6000")
    out += ["PRINT_END", ""]
    path.write_text("\n".join(out))


def test_blocks(tmp_path):
    f = tmp_path / "a.gcode"
    make_print(f, 6)
    table = rz.read_gcode(f, {})
    kinds = [b[2] for b in table["blocks"]]
    assert kinds == ["start"] + ["change"] * 6 + ["end"]
    text = f.read_bytes()
    for start, end, kind, tool, _ in table["blocks"][1:-1]:
        assert text[start:end].startswith(b"T%d\n" % tool) and text[
            :end
        ].endswith(b"E.8 F1800\n")
    assert table["blocks"][-1][1] == len(text)


def run(table, speed, change, end, known):
    """Plays the print with its true speed; returns [(progress, forecast, truth)]."""
    est = rz.Estimator(table, **known)
    steps, t, before = [], 0.0, 0.0
    for p in sorted({*table["pos"], *(b[1] for b in table["blocks"])}):
        plan = est.plan_at(p)
        t += (plan - before) * speed
        before = plan
        steps.append((p, t))
        for b in table["blocks"]:
            if b[0] == p and b[2] in ("change", "end"):
                for _ in range(10):
                    t += {"change": change, "end": end}[b[2]] / 10
                    steps.append((p, t))
    out = []
    for p, t in steps:
        est.update(p, t)
        out.append((t / steps[-1][1], est.rest(p), steps[-1][1] - t))
    return est, out


@pytest.mark.parametrize("changes", [(0, 10**9), (30, 10**9), (0, 30)])
def test_five_percent_from_ten_percent_progress(tmp_path, changes):
    f = tmp_path / "a.gcode"
    make_print(f, 60, *changes)
    table = rz.read_gcode(f, {})
    # wrong start values: speed 15 % off, change as in the slicer profile when changes come early
    known = {
        "speed": 1.0,
        "change": 14.0 if changes[0] == 0 else 36.0,
        "end": 20.0,
    }
    est, out = run(table, 1.15, 37.0, 22.0, known)
    total = max(truth for _, _, truth in out)
    worst = max(abs(a - b) / total for done, a, b in out if done >= 0.1)
    assert worst < 0.05
    assert est.changes and est.changes[0][1] == pytest.approx(37.0, abs=0.01)
    assert out[-1][1] < 1.0


def test_speed_factor_and_pause_do_not_spoil_the_measurement(tmp_path):
    f = tmp_path / "a.gcode"
    make_print(f, 20, 99)
    table = rz.read_gcode(f, {})
    est = rz.Estimator(table)
    t, last = 0.0, 0.0
    for p, plan in zip(table["pos"], table["plan"]):
        t += (plan - last) / 2.0  # M220 S200: twice as fast
        last = plan
        est.update(p, t, 2.0)
    assert est.speed == pytest.approx(1.0)
    assert est.rest(0, 2.0) == pytest.approx(table["plan"][-1] / 2.0 + est.end)


def test_started_in_the_middle_of_a_change_is_not_measured(tmp_path):
    f = tmp_path / "a.gcode"
    make_print(f, 6)
    table = rz.read_gcode(f, {})
    b = table["blocks"][2]
    est = rz.Estimator(table)
    est.update(b[0], 100.0)
    est.update(b[0], 105.0)
    est.update(b[1], 106.0)
    assert est.changes == []


def test_relative_moves_and_extruder_only(tmp_path):
    f = tmp_path / "a.gcode"
    f.write_text("G91\nM83\nG1 X100 F6000\nG1 X-100\nG1 E5 F300\nG4 P2000\n")
    # 2 x 100 mm at 100 mm/s, 5 mm at 5 mm/s, 2 s waiting
    assert rz.read_gcode(f, {})["plan"][-1] == pytest.approx(5.0, abs=0.05)


def test_change_time_depends_on_the_height(tmp_path):
    f = tmp_path / "a.gcode"
    make_print(f, 300)
    table = rz.read_gcode(f, {})
    for n, b in enumerate(b for b in table["blocks"] if b[2] == "change"):
        b[4] = float(n)  # 1 mm per layer
    est = rz.Estimator(table, change=40.0, slope=0.0)
    est.changes = [(float(z), 40.0 - 0.05 * z) for z in range(60)]
    est.fit = est.change()
    assert est.fit[1] == pytest.approx(-0.05, rel=0.15)
    p = table["blocks"][60][0]
    left = est.changes_left(p)
    assert left * est.fit[0] + est.height_left[left] * est.fit[
        1
    ] == pytest.approx(
        sum(40.0 - 0.05 * z for z in range(300 - left, 300)), rel=0.03
    )


def test_install_adds_the_component_to_an_existing_config(tmp_path):
    sh = (ROOT / "deploy/d5x/install.sh").read_text()
    snippet = re.search(
        r"# restzeit-begin[^\n]*\n(.*?)# restzeit-end", sh, re.DOTALL
    ).group(1)
    components = tmp_path / "moonraker/moonraker/components"
    components.mkdir(parents=True)
    (tmp_path / "klipper").symlink_to(ROOT)
    conf = tmp_path / "moonraker.conf"
    conf.write_text("[server]\nport: 7125\n")
    for _ in range(2):
        subprocess.run(
            ["bash", "-euo", "pipefail", "-c", snippet],
            env={
                "HOME": str(tmp_path),
                "C": str(conf),
                "PATH": "/usr/bin:/bin",
            },
            check=True,
        )
    assert conf.read_text().count("[d5x_restzeit]") == 1
    assert (components / "d5x_restzeit.py").exists()
    assert (
        "[d5x_restzeit]"
        in (ROOT / "deploy/d5x/config/moonraker.conf").read_text()
    )
