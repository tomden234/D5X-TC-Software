# SPDX-License-Identifier: AGPL-3.0-or-later
"""laden.py reads large files in blocks: the result must be that of timeline.build and checks.parse_i3, bit for bit."""
import random
import sys
from pathlib import Path

import numpy as np
import pytest

from d5x_soak import checks, laden, timeline
from d5x_twin import Kinematics, load_machine

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from make_phantom_demo import demo  # noqa: E402

TOOLS = (0, 1, 2, 3, 4, 5, 6, 7)
HEAD = ["G90", "M83", "EXCLUDE_OBJECT_DEFINE NAME=a CENTER=0,0 POLYGON=[[-60,-60],[60,-60],[60,60],[-60,60]]",
        "PRINT_START TOOL=0 BED=60 HOTEND=220 PRINT_MIN=-60,-60 PRINT_MAX=60,60"]


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


def same_timeline(text, kin, **kw):
    a = timeline.build(text, kin, **kw)
    b = laden.build(laden.Gcode(text.encode()), kin, **kw)
    assert a.__dict__.keys() == b.__dict__.keys()
    for k, v in a.__dict__.items():
        w = getattr(b, k)
        if isinstance(v, np.ndarray):
            assert v.dtype == w.dtype and v.shape == w.shape, k
            assert v.tobytes() == w.tobytes(), k
        else:
            assert v == w, k
    assert a.pack({"x": 1}) == b.pack({"x": 1})
    return a


def same_program(text):
    a, b = checks.parse_i3(text), laden.parse_i3(laden.Gcode(text.encode()))
    for k, v in a.__dict__.items():
        w = getattr(b, k)
        if isinstance(v, np.ndarray):
            assert v.dtype == w.dtype and v.shape == w.shape, k
            assert np.array_equal(v, w, equal_nan=v.dtype.kind == "f"), k
        else:
            assert v == w, k
    return a


def job(seed: int, absolute_e: bool = False, moves: int = 60) -> str:
    """A file as the slicer writes it, with everything mixed in that may stand in one."""
    r = random.Random(seed)
    out = list(HEAD) + (["M82"] if absolute_e else [])
    e = 0.0

    def ext(d):
        nonlocal e
        e = e + d if absolute_e else d
        return f"E{e:.5f}" if r.random() < .5 else "E" + f"{e:.5f}".replace("0.", ".", 1) if e < 1 else f"E{e:.5f}"

    for layer in range(1, 5):
        out += [f";LAYER_CHANGE", f";Z:{layer * .2:.2f}", f"G1 Z{layer * .2:.1f} F600", f"SET_PRINT_STATS_INFO CURRENT_LAYER={layer}"]
        for t in r.sample(TOOLS, 3):
            out += [f"T{t}", f"D5X_PRIME_STATION TOOL={t} MM3=12.5 TEMP=215"] if r.random() < .8 else [f"T{t}", "G4 P200"]
            out.append("EXCLUDE_OBJECT_START NAME=" + r.choice(("a", "b")))
            for _ in range(moves * 3):
                x, y = r.uniform(-60, 60), r.uniform(-60, 60)
                k = r.random()
                if k < .70:
                    for i in range(r.randint(1, 40)):
                        x, y = x + r.uniform(-2, 2), y + r.uniform(-2, 2)
                        out.append(f"G1 X{x:.3f} Y{y:.3f} {ext(r.uniform(.001, .1))}")
                else:
                    out += r.choice((
                        [f"M204 S{r.choice((500, 4000, 90000, 0))}"], [f"M106 S{r.randint(0, 255)}"], [f"SET_VELOCITY_LIMIT ACCEL={r.randint(1, 9)}000"],
                        [f"G1 F{r.randint(600, 40000)}"], [f"G1 {ext(-.8)} F2400"], [f"G0 X{x:.3f} F30000 ; Weg zur Naht ü"], [f"G1 Y{y:.2f}"],
                        [f"G2 X{x:.3f} Y{y:.3f} I1.5 J-.25 {ext(.02)}"], [f"  g1 x{x:.2f} y{y:.2f}"], [f"G1  X{x:.2f} "], [f"G1 X{x:.2f}Y{y:.2f}"],
                        ["G91", "G1 Z.4 F6000", f"G1 X1.5 Y-2 {ext(.03)}", "G1 Z-.4", "G90"], [f"G1 X{x:.3f} Y{y:.3f}"] * 2, [";TYPE:Outer wall", ""],
                        ["G92 E0"] if not absolute_e else ["; nichts"], ["M104 S210 T1"], [f"G1 X{x:.3f} S5"], ["G4 P50"], ["M109 S215"],
                        ["G1 X+1.5 Y-0 E0"], ["G1 X10. Y.5"], ["PAUSE"] if r.random() < .1 else ["M117 hallo"], ["G1"], ["G1 ;leer"],
                        [f"G1 X{x:.9f} Y12345678901234.5"] if r.random() < .02 else ["G1 Z.6", "G1 Z.4"], [f"G1 X{x + 1e-7:.8f} Y{y:.8f} {ext(.01)}"]))
            out.append("EXCLUDE_OBJECT_END NAME=a")
    return "\n".join(out + ["PRINT_END", "; filament used [mm] = 5", "; total estimated time: 1h 2m 3s"])


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("block", [700, laden.BLOCK])
def test_random_files_give_the_same_result(kin, seed, block, monkeypatch):
    monkeypatch.setattr(laden, "BLOCK", block)
    text = job(seed, absolute_e=seed % 2 == 1, moves=15 if block < 1000 else 60)
    if seed % 3 == 0:
        text = text.replace("\n", "\r\n")
    tl = same_timeline(text, kin)
    assert len(tl.path) > 1000
    same_program(text)


def test_smooth_long_curves(kin):
    """Long runs of tiny moves: the look-ahead reaches over many segments."""
    a = np.linspace(0, 60, 40000)
    x, y = (50 + np.sin(a * 9)) * np.cos(a), (50 + np.sin(a * 9)) * np.sin(a)
    text = "\n".join(HEAD + ["T0", "M204 S700"] + [f"G1 X{p:.4f} Y{q:.4f} E.002 F{24000 if i % 9000 else 300}" for i, (p, q) in enumerate(zip(x, y))] + ["PRINT_END"])
    same_timeline(text, kin)
    same_program(text)


@pytest.mark.parametrize("text", [
    "", "G28\nG1 X5 Y5 E1 F600\n" + "G1 X9 Y5 E1\nG1 X5 Y5 E1\n" * 40, "G1 X5 Y5 E1\rG1 X6 Y5 E1", "PRINT_START TOOL=3\nG1 X10 Y0 E1\nPRINT_END",
    "\n".join(HEAD) + "\nG1 X1 Y1 Z.2 E1 F600\x0bG1 X9 Y9 E1", "T1\nT2\n" + "\n".join(HEAD) + "\nT6\nG4 S1\n; D5X_PRIME_STATION\nD5X_PRIME_STATION TOOL=6 MM3=5",
    "D5X_TILT ON\nG1 X1 Y2 A5 P10 Q90 E.5\nG1 X3 Y2\nD5X_TILT OFF\nG1 X4 E1", "G1 X1 Y1 E1\nT7\nG99\nG1 Xnan\nG1 X1 X2\n%%\nG92 E3\nG1 X2 E1"])
def test_special_files(kin, text):
    same_program(text)
    try:
        timeline.build(text, kin)
    except ValueError as e:
        with pytest.raises(ValueError, match=str(e)):
            laden.build(laden.Gcode(text.encode()), kin)
        return
    same_timeline(text, kin)


def test_demo_and_start_position(kin):
    same_timeline(demo(2), kin)
    same_timeline(demo(2), kin, start=(10.0, 20.0, 90.0), tool=2)
    same_program(demo(2))
    for f in (ROOT / "examples").glob("*.gcode"):
        same_program(f.read_text(encoding="utf-8"))


def test_unknown_tools_are_refused_like_before(kin):
    for line in ("T8", "T9", "D5X_PRIME_STATION TOOL=8 MM3=1"):
        with pytest.raises(ValueError, match="keine Druckduese"):
            laden.build(laden.Gcode("\n".join(HEAD + [line]).encode()), kin)


def test_stop_and_progress(kin, monkeypatch):
    monkeypatch.setattr(laden, "BLOCK", 20000)
    g, seen, asked = laden.Gcode(job(1).encode()), [], []
    laden.build(g, kin, progress=seen.append)
    assert len(seen) > 3 and seen[0] == 0.0 and seen == sorted(seen) and seen[-1] < 1.0
    with pytest.raises(timeline.Cancelled):
        laden.build(g, kin, stop=lambda: asked.append(1) or len(asked) > 2)


def test_file_information_from_the_text_without_moves():
    from d5x_soak.hub import file_metadata

    text = "; generated by OrcaSlicer 2.3.1 on 2026-12-22\n; total layer number: 4\n" + job(3) + "\n; filament_colour = #FFFFFF;#112233\n; filament_type = PLA;PETG\n; layer_height = 0.2\n"
    g = laden.Gcode(text.encode())
    assert len(g.rest) < len(text) / 2
    assert timeline.filament_info(g.rest) == timeline.filament_info(text)
    assert file_metadata(g.rest) == file_metadata(text) and file_metadata(text)["estimated_time"] == 3723.0


def test_upload_form_is_split_without_changing_the_file():
    from d5x_soak.phantom import _split_multipart, parse_multipart

    data = bytes(range(256)) * 5 + b"\r\n--other\r\n\r\n; \xc3\xbc\n"
    body = (b'--GR\r\nContent-Disposition: form-data; name="print"\r\n\r\ntrue\r\n--GR\r\nContent-Disposition: form-data; name="file"; '
            b'filename="t\xc3\xbcr.gcode"\r\nContent-Type: application/octet-stream\r\n\r\n' + data + b"\r\n--GR--\r\n")
    form = parse_multipart(body, 'multipart/form-data; boundary="GR"')
    assert form["print"] == "true" and bytes(form["file"][1]) == data
    plain = body.replace(data, b"G1 X1\nG1 X2\n")
    form = parse_multipart(plain, "multipart/form-data; boundary=GR")
    old = parse_multipart(b"\r\n" + plain, "multipart/form-data; boundary=GR")            # goes through the mail parser
    assert form["file"][0] == old["file"][0] and bytes(form["file"][1]) == old["file"][1] and form["print"] == old["print"]
    assert _split_multipart(body[:-8], b"GR") is None


def test_tool_change_tolerances_reach_the_timeline(kin, monkeypatch):
    calls = []

    def hook(t):                                         # as realism.py: some changes take longer
        calls.append(t)
        return {"extra_s": 1.25 * (len(calls) % 3)}
    monkeypatch.setattr(timeline, "TC_HOOK", hook)
    a = timeline.build(job(2), kin)
    n = len(calls)
    calls.clear()
    b = laden.build(laden.Gcode(job(2).encode()), kin)
    assert n > 5 and len(calls) == n and a.t1.tobytes() == b.t1.tobytes()
