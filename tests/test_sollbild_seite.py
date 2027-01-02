"""Soll-Bild mit der flachen Kamera K3: Höhe, Ecke, Fäden und Klumpen an der Düse (gemalte Bilder)."""
import numpy as np
import pytest

from d5x_soak import sollbild as sb
from d5x_soak import sollbild_seite as se

CAM = sb.Camera({"pos": [0.0, 304.0, 12.0], "target": [0.0, -200.0, 12.0], "hfov": 100.0, "k": 0.2})
BLUE = (60, 110, 190)


def cube(layers=40, x=0.0, lh=0.2):
    out, e = ["M82"], 0.0
    for k in range(1, layers + 1):
        out += [f"G1 Z{k * lh:.2f}", "EXCLUDE_OBJECT_START NAME=A"]
        for y in range(-20, 21, 1):
            e += 1
            out += [f"G0 X{x - 20} Y{y}", f"G1 X{x + 20} Y{y} E{e}"]
        out.append("EXCLUDE_OBJECT_END NAME=A")
    return sb.parse_file("\n".join(out))


def room():
    """Grey wall with a post, below it the plate with some lines."""
    img = np.full((720, 1280, 3), 150, np.uint8)
    img[:, 300:380] = 95
    img[380:] = (200, 165, 110)
    img[400:404] = img[440:445] = (235, 215, 175)
    img[380:, 500:504] = (235, 215, 175)
    return img


def paint(img, mask, colour=BLUE):
    img = img.copy()
    img[mask] = colour
    return img


NONE = np.zeros((720, 1280), bool)
PARTS, LOOSE = cube()


@pytest.fixture(scope="module")
def masks():
    return {n: sb.expected(CAM, PARTS, n) for n in range(18, 41)}


def run(shown, masks, layers=range(18, 41)):
    """shown(layer) -> picture. Returns the monitor and the layer in which each finding came first."""
    mon, first = se.SideMonitor(CAM, room(), NONE, 8.0), {}
    for n in layers:
        lower = sb.expected(CAM, se.without_top(CAM, PARTS, n, mon.HEIGHT), n)
        for _ in range(2):
            _, px = mon.add(shown(n), masks[n], NONE, NONE, begun=False)
            mon.heights(masks[n], lower, NONE)
            assert mon.usable, mon.why
            for k, v in (("fremd", px), ("steht", mon.stopped), ("ecke", mon.lifted)):
                if v:
                    first.setdefault(k, n)
    return mon, first


def test_good_print_raises_nothing(masks):
    assert run(lambda n: paint(room(), masks[n]["A"][0]), masks)[1] == {}


def test_part_that_stops_growing_is_found(masks):
    first = run(lambda n: paint(room(), masks[min(n, 24)]["A"][0]), masks)[1]
    assert 24 < first["steht"] <= 38 and set(first) == {"steht"}


def test_lifted_corner_is_found(masks):
    def shown(n):
        m = masks[n]["A"][0].copy()
        if n >= 25:                                       # the left quarter of the part bends up by 5 px
            xs = np.flatnonzero(m.any(0))
            left = slice(xs[0], xs[0] + len(xs) // 4)
            m[:, left] = np.roll(m[:, left], -5, axis=0)
        return paint(room(), m)

    first = run(shown, masks)[1]
    assert 25 <= first["ecke"] <= 28 or 25 <= first["fremd"] <= 28


def test_wall_of_a_part_that_hardly_stands_out_is_not_judged(masks, monkeypatch):
    """Beige on beige: the top stood out in 3 of 38 looks, by chance, and the wall then "vanished" (good print 75011 of the
    bench with the v24 machine). A part that did stand out and vanishes is still found."""
    def shown(n):
        if n >= 30:
            return room()
        return paint(room(), masks[n]["A"][0] if n < 20 else sb.expected(CAM, se.without_top(CAM, PARTS, n, 6.0), n)["A"][0])

    assert "ecke" not in run(shown, masks)[1]
    assert "ecke" in run(lambda n: room() if n >= 30 else paint(room(), masks[n]["A"][0]), masks)[1]
    monkeypatch.setattr(se.SideMonitor, "OFTEN", 0.0)
    assert "ecke" in run(shown, masks)[1]


def test_thread_beside_the_part_is_found(masks):
    def shown(n):
        img = paint(room(), masks[n]["A"][0])
        if n >= 25:
            img[365:367, 740:860] = BLUE
        return img

    assert 25 <= run(shown, masks)[1]["fremd"] <= 27


def nozzle_picture(tcp, clot=0.0, colour=BLUE):
    """Metal cone at the tip in front of the wall; clot: radius in mm of a blob of filament on it."""
    img, u, v = room(), *np.meshgrid(np.arange(1280) + 0.5, np.arange(720) + 0.5)
    (px, py), scale = CAM.project([tcp])[0][0], CAM.w / 2 / CAM.tan / ((np.array(tcp) - CAM.pos) @ CAM.R[2])
    x, z = (u - px) / scale, (py - v) / scale
    img[(z > 0) & (z < 3.5) & (np.abs(x) < 0.6 + 0.7 * z)] = (135, 112, 65)
    img[(z >= 3.5) & (z < 40) & (np.abs(x) < 20)] = 40
    img[np.hypot(x, z - 0.8) < clot] = colour
    return img


def test_clot_at_the_nozzle_is_found_per_tool():
    mon = se.NozzleMonitor(CAM)
    for k in range(20):                                   # two tools take turns; only the second one has a clot later
        tcp = (-40.0 + 4 * k, 10.0, 6.0)
        assert not mon.add(nozzle_picture(tcp), tcp, k % 2)
    looks = 0
    while not mon.clot and looks < 20:
        looks += 1
        tcp = (30.0 - 3 * looks, 0.0, 7.0)
        mon.add(nozzle_picture(tcp, clot=4.0 if looks % 2 else 0.0), tcp, looks % 2)
    assert looks == 2 * mon.LOOKS - 1
    mon.forget()
    assert not mon.clot


def test_clot_in_the_colour_of_the_nozzle_is_found():
    mon, brown = se.NozzleMonitor(CAM), (138, 114, 72)
    for k in range(30):
        tcp = (-40.0 + 3 * k, 10.0, 6.0)
        mon.add(nozzle_picture(tcp, clot=4.0 if k >= 20 else 0.0, colour=brown), tcp, 0)
        assert mon.clot == (k >= 20 + mon.LOOKS - 1)


def test_brass_coloured_part_beside_the_nozzle_is_no_clot():
    gold, blue = (150, 125, 60), (40, 90, 200)
    for colour, clot in ((gold, False), (blue, True)):
        mon = se.NozzleMonitor(CAM)
        for k in range(30):                               # later the metal colour stands beside the tip, on a part of `colour`
            tcp = (-40.0 + 3 * k, 10.0, 6.0)
            img, part = nozzle_picture(tcp, clot=4.0 if k >= 20 else 0.0, colour=(135, 112, 65)), np.zeros((720, 1280), bool)
            if k >= 20:
                u, v = CAM.project([tcp])[0][0].astype(int)
                part[v - 30:v + 10, u - 30:u + 30] = True
                part[300:340, 100:200] = True             # the rest of that part, away from the nozzle: it gives the colour
                img[300:340, 100:200] = colour
            mon.add(img, tcp, 0, printed=[part])
        assert mon.clot == clot, colour


def test_nozzle_behind_a_tall_part_is_not_judged():
    mon = se.NozzleMonitor(CAM)
    front = np.array([(-30.0, 60.0, 30.0, 60.0, 25.0)])
    assert mon.hidden_by((0.0, 0.0, 25.0), front).any() and not mon.hidden_by((0.0, 100.0, 25.0), front).any()
    assert not mon.hidden_by((0.0, 0.0, 6.0), front).any()        # from above the top nothing is in the way


def test_bench_faults_that_the_twin_does_not_draw():
    """Lost steps: every line from that layer on lies beside, the layers below stay. No material: nothing is drawn any more."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import sollbild_reihe as bench

    text, at, _ = bench.job_of(5, "versatz", "breit")
    moved = bench.shifted(text, at, 4.0, 0.0)
    a, b = sb.parse_file(text)[0], sb.parse_file(moved)[0]
    assert a.keys() == b.keys()
    for name in a:
        for p, q in zip(a[name].segments, b[name].segments):
            assert q[0] - p[0] == pytest.approx(4.0 if p[5] >= at else 0.0, abs=0.011) and q[1] == p[1]
    shape = bench.shapes(lambda kind, inst, running: ["wie immer"])
    assert shape("strand", {"params": {}, "anchor": {"seg": 7}}, True) == ["wie immer"]
    assert shape("strand", {"params": {"nichts_kommt": True}, "anchor": {"seg": 7}}, True) == [{"k": "cut", "seg": 7}]
