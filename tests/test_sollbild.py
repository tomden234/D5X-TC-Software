"""Soll-Bild: Kamera, G-Code, Umriss-Score und Fremdfilament (synthetische Bilder)."""
import numpy as np

from d5x_soak import sollbild as sb

CAM = {"pos": [350.0, -153.0, 880.0], "target": [0.0, 0.0, 60.0], "hfov": 75.0, "k": 0.04}


def gcode(layers=20):
    out, e = ["M82"], 0.0
    for k in range(1, layers + 1):
        out += [f"G1 Z{k * 0.2:.1f}", "EXCLUDE_OBJECT_START NAME=a", "G0 X-20 Y-20"]
        for x, y in ((20, -20), (20, 20), (-20, 20), (-20, -20)):
            e += 1
            out.append(f"G1 X{x} Y{y} E{e}")
        out.append("EXCLUDE_OBJECT_END NAME=a")
    return "\n".join(out)


def picture(mask, level=200):
    img = np.full(mask.shape + (3,), 90, np.uint8)
    img[mask] = level
    return img


def test_camera_projects_target_to_centre():
    cam = sb.Camera(CAM)
    px, z = cam.project([CAM["target"]])
    assert np.allclose(px[0], (640, 360), atol=0.5) and z[0] > 0


def test_parse_gcode_layers_and_parts():
    parts = sb.parse_gcode(gcode(3))
    assert list(parts) == ["A"] and max(s[5] for s in parts["A"].segments) == 3
    assert len(parts["A"].segments) == 12


def test_part_alarm_only_when_outline_is_gone():
    cam, parts = sb.Camera(CAM), sb.parse_gcode(gcode())
    soll = sb.expected(cam, parts, 20)
    there, gone = picture(soll["A"][0]), picture(np.zeros_like(soll["A"][0]))
    hidden = np.zeros_like(soll["A"][0])
    mon = sb.PartMonitor()
    assert not any(mon.add(there, soll, hidden, 20) for _ in range(10))
    assert not any(mon.add(gone, soll, hidden, 20, busy=True) for _ in range(10))
    assert set().union(*(mon.add(gone, soll, hidden, 20) for _ in range(10))) == {"A"}


def test_hidden_outline_is_not_judged():
    cam = sb.Camera(CAM)
    soll = sb.expected(cam, sb.parse_gcode(gcode()), 20)
    hidden = sb.head_mask(cam, [(x, y, z) for x in (-60, 60) for y in (-60, 60) for z in (3, 60)], (0, 0, 4))
    near = sb.edges(picture(soll["A"][0]))
    assert sb.outline_score(near, soll["A"][1], hidden) is None


def test_foreign_needs_to_stay_and_ignores_shadow():
    cam = sb.Camera(CAM)
    bed, none = sb.bed_mask(cam), np.zeros((720, 1280), bool)
    empty = picture(none)
    blob = none.copy()
    blob[400:440, 600:660] = True
    mon = sb.ForeignMonitor()
    assert sb.foreign_mask(picture(blob, 40), empty, none, none, bed).sum() == 0
    hits = [mon.add(sb.foreign_mask(picture(blob), empty, none, none, bed), none) for _ in range(8)]
    assert hits[:5] == [0] * 5 and hits[-1] > 2000


def test_guard_pauses_once_and_warns_when_blind():
    paused, warned = [], []
    g = sb.Guard(paused.append, warned.append, timeout=60)
    g.found()
    g.found({"A"})
    g.found({"A"}, 500)
    assert paused == ["Teil A: Umriss weg"]
    g.tick(0, True)
    g.tick(59, False)
    assert not warned
    g.tick(61, False)
    g.tick(90, False)
    assert len(warned) == 1
    g.tick(91, True)
    g.tick(200, False)
    assert len(warned) == 2
