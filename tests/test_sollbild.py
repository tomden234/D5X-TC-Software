"""Soll-Bild: Kamera, G-Code, Umriss-Score und Fremdfilament (synthetische Bilder)."""
import numpy as np
import pytest

from d5x_soak import sollbild as sb

CAM = {"pos": [350.0, -153.0, 880.0], "target": [0.0, 0.0, 60.0], "hfov": 75.0, "k": 0.04}


def gcode(layers=20, fill=False):
    out, e = ["M82"], 0.0
    for k in range(1, layers + 1):
        out += [f"G1 Z{k * 0.2:.1f}", "EXCLUDE_OBJECT_START NAME=a", "G0 X-20 Y-20"]
        for x, y in ((20, -20), (20, 20), (-20, 20), (-20, -20)):
            e += 1
            out.append(f"G1 X{x} Y{y} E{e}")
        for y in range(-18, 20, 2) if fill else ():
            e += 1
            out += [f"G0 X-20 Y{y}", f"G1 X20 Y{y} E{e}"]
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


def test_one_lucky_moment_does_not_set_the_mark(monkeypatch):
    """Noise once gave a part a very good score; measured against that, the good part later counted as gone."""
    scores = [0.6] * 30 + [0.95] * 8 + [0.6, 0.5, 0.45, 0.6] * 8
    mon = sb.PartMonitor()
    monkeypatch.setattr(sb, "outline_score", lambda *a, **k: scores.pop(0))
    while scores:
        assert not mon.add(None, {"A": (None, None)}, None, 20, near=0)


def test_dimmed_light_is_no_missing_outline():
    """A beige part on the beige plate has weak edges. When the chamber light went down they fell below the fixed limit
    (good print 73004 of the bench with the v24 machine)."""
    cam = sb.Camera(CAM)
    soll = sb.expected(cam, sb.parse_gcode(gcode()), 12)
    none = np.zeros((cam.h, cam.w), bool)
    weak = np.repeat(100.0 + 26.0 * soll["A"][0][..., None], 3, 2)
    img = lambda light: (weak * light).astype(np.uint8)

    def run(told):
        mon = sb.PartMonitor()
        for layer in range(11, 31):
            mon.add(img(1.0), soll, none, layer)
        for layer in range(31, 51):
            mon.add(img(0.62), soll, none, layer, light=0.62 if told else 1.0)
        return mon.failed

    assert run(told=False) == {"A"} and run(told=True) == set()


def test_head_mask_covers_the_head_of_v15_and_v24():
    """A piece of the head outside the mask counts as filament on the plate."""
    import json
    from pathlib import Path

    from scipy.spatial import ConvexHull

    folder = Path(sb.__file__).with_name("firmware")
    points = lambda name: np.array(json.loads((folder / name).read_text(encoding="utf-8"))["points"])
    plane = ConvexHull(points(sb.HEAD_HULL)).equations
    v24 = np.array([(2.2, 26.3, 216.0), (22.6, 34.0, 214.5), (33.0, 68.0, 20.0), (-33.0, 68.0, 20.0)])      # outermost corners of the CAD v24
    for p in (points("head_hull_v15.json"), v24):
        assert (p @ plane[:, :3].T + plane[:, 3]).max() < 0.1


def test_hidden_outline_is_not_judged():
    cam = sb.Camera(CAM)
    soll = sb.expected(cam, sb.parse_gcode(gcode()), 20)
    hidden = sb.head_mask(cam, [(x, y, z) for x in (-60, 60) for y in (-60, 60) for z in (3, 60)], (0, 0, 4))
    near = sb.edges(picture(soll["A"][0]))
    assert sb.outline_score(near, soll["A"][1], hidden) is None


def plate(level=1.0):
    """Beige plate with a grid, as float picture scaled by `level`."""
    img = np.zeros((720, 1280, 3), np.float32) + (190, 158, 104)
    img[::24] = img[:, ::24] = (225, 200, 150)
    return np.clip(img * level, 0, 255).astype(np.uint8)


def solid(mask):
    """The test part is a hollow frame; here it counts as filled."""
    return np.logical_or.accumulate(mask, 1) & np.logical_or.accumulate(mask[:, ::-1], 1)[:, ::-1]


def scene():
    cam = sb.Camera(CAM)
    none = np.zeros((720, 1280), bool)
    soll = {n: (solid(m), line) for n, (m, line) in sb.expected(cam, sb.parse_gcode(gcode()), 20).items()}
    return sb.SceneMonitor(plate(), none, sb.bed_mask(cam)), soll, none


def with_part(img, mask, colour=(51, 140, 230)):
    img = img.copy()
    img[mask] = colour
    return img


def test_scene_foreign_needs_four_looks_and_ignores_shadow_and_light():
    mon, soll, none = scene()
    good = with_part(plate(), soll["A"][0])
    blob = none.copy()
    blob[520:560, 600:660] = True
    dim = with_part(plate(0.7), soll["A"][0])
    shadow = good.copy()
    shadow[blob] = shadow[blob] // 2
    for img in (good, dim, shadow) * 4:
        assert mon.add(img, soll, none) == (set(), 0) and mon.usable
    for colour in ((51, 140, 230), (20, 20, 20), (242, 242, 242)):          # blue, black, white filament
        mon, soll, none = scene()
        hits = [mon.add(with_part(good, blob, colour), soll, none)[1] for _ in range(4)]
        assert hits[:3] == [0] * 3 and hits[3] > 2000, colour


def test_scene_sees_threads_that_look_like_a_shadow():
    """Brown filament has the hue of the plate, only darker: by colour it is a shadow. A shadow has no threads."""
    mon, soll, none = scene()
    good, threads = with_part(plate(), soll["A"][0]), none.copy()
    for k in range(12):
        threads[500 + 5 * k:502 + 5 * k, 560 + 3 * k:700 + 2 * k] = True
    brown = good.copy()
    brown[threads] = (brown[threads] * 0.75).astype(np.uint8)
    assert [mon.add(brown, soll, none)[1] for _ in range(4)][3] > 500
    mon, soll, none = scene()
    soft = good.copy()
    soft[480:600, 540:740] = (soft[480:600, 540:740] * 0.97).astype(np.uint8)
    assert not any(mon.add(soft, soll, none)[1] for _ in range(6))


def test_scene_hidden_pixels_keep_their_memory():
    mon, soll, none = scene()
    blob = none.copy()
    blob[520:560, 600:660] = True
    img = with_part(with_part(plate(), soll["A"][0]), blob)
    for _ in range(3):
        assert mon.add(img, soll, none)[1] == 0
        assert mon.add(img, soll, blob)[1] == 0                             # the head stands in front: no vote, no reset
    assert mon.add(img, soll, none)[1] > 2000


def test_scene_names_the_part_that_left_its_place():
    mon, soll, none = scene()
    there, gone = with_part(plate(), soll["A"][0]), plate()
    assert not any(mon.add(there, soll, none)[0] for _ in range(6))
    looks = [mon.add(gone, soll, none)[0] for _ in range(4)]                 # one bad picture is not enough, four are
    assert looks[:2] == [set(), set()] and looks[3] == {"A"}


def test_scene_vouches_for_a_part_that_plainly_stands():
    mon, soll, none = scene()
    there, half = with_part(plate(), soll["A"][0]), soll["A"][0].copy()
    half[:, :640] = False
    assert not mon.stands("A")                                              # nothing seen yet
    for _ in range(6):
        mon.add(there, soll, none)
    assert mon.stands("A") and mon.vouches("A")
    for _ in range(4):
        mon.add(with_part(plate(), half), soll, none)
    assert not mon.stands("A")


def test_scene_names_the_part_that_never_came():
    """First layer did not stick: nothing was ever seen there, so there is nothing to miss. The grid of the plate tells it."""
    mon, soll, none = scene()
    assert [mon.add(plate(0.8), soll, none)[0] for _ in range(6)] == [set()] * 5 + [{"A"}]
    mon, soll, none = scene()
    assert not any(mon.add(plate(), soll, none, begun=False)[0] for _ in range(12))      # still heating or in the first layer
    mon, soll, none = scene()
    beige = with_part(plate(), soll["A"][0], (190, 158, 104))                 # filament in the colour of the plate, but no grid
    assert not any(mon.add(beige, soll, none)[0] for _ in range(12))
    assert mon.vouches("A") and not mon.stands("A")


def test_scene_reports_useless_pictures():
    mon, soll, none = scene()
    rng = np.random.default_rng(1)
    burnt = np.maximum(plate(1.4), np.uint8(230))                                # the lamp of the camera fails to the bright side
    for img in (plate(0.03), burnt, rng.integers(0, 255, (720, 1280, 3), dtype=np.uint8)):
        assert mon.add(img, soll, none) == (set(), 0) and not mon.usable and mon.why
    mon.add(plate(), soll, ~none)
    assert not mon.usable and mon.why == "Platte verdeckt"


def test_a_print_that_fills_the_plate_is_no_camera_failure():
    mon, _, none = scene()
    bed = sb.bed_mask(sb.Camera(CAM))
    most = bed.copy()
    most[:, 760:] = False                                                    # a strip stays free: enough to compare
    assert mon.add(with_part(plate(), most), {"A": (most, none)}, none) == (set(), 0) and mon.usable
    mon.add(with_part(plate(), bed), {"A": (bed, none)}, none)
    assert not mon.usable and mon.full
    mon.add(plate(), {}, ~none)                                              # head in front of everything: that one is a failure
    assert not mon.usable and not mon.full


def test_skirt_and_tower_are_not_foreign():
    text = "M83\nG1 Z0.2\nG0 X60 Y60\nG1 X90 Y60 E1\nG1 X90 Y90 E1\n" + gcode(3).replace("M82", "M82")
    parts, loose = sb.parse_file(text)
    assert list(parts) == ["A"] and len(loose.segments) == 2


def test_grow_is_a_square_window():
    m = np.zeros((40, 50), bool)
    m[10, 12] = m[0, 49] = True
    for px in (1, 2, 3, 8):
        want = np.zeros_like(m)
        want[max(0, 10 - px):11 + px, 12 - px:13 + px] = want[:px + 1, 49 - px:] = True
        assert (sb.grow(m, px) == want).all()
        assert (sb.shrink(~m, px) == ~want).all()


# ------------------------------------------------------------------ watchdog of the running check (sollbild_live.Monitor)
class FakeHub:
    def __init__(self, layer):
        self.pauses, self.logs, self.stopped, self.fault_msg = [], [], False, None
        self.pr = type("P", (), {"print_state": "printing"})()
        self.ph = type("Q", (), {"current": {"name": "a.gcode", "layer": layer}})()

    def paused(self):
        return self.stopped

    def log(self, text):
        self.logs.append(text)

    def pause(self):
        self.stopped = True
        self.pauses.append(self.ph.current["layer"])


@pytest.fixture(autouse=True)
def only_k2(monkeypatch):
    """These prints deliver pictures of K2 alone; K3 has its own tests (test_sollbild_seite.py)."""
    monkeypatch.setenv("D5X_SOLLBILD_SEITE", "")


def live(tmp_path, broken, layers=20, per_layer=3, head=None, on_pause=None, fill=False, wait=99):
    """Runs the live check over a print; from layer 12 on `broken(monitor, picture)` says what the camera delivers.
    head(layer): where the printer says the head is; on_pause(hub, monitor): the user reacts and the print goes on.
    wait: the printer stays in this layer."""
    import io

    from PIL import Image

    from d5x_soak.phantom import CameraFeeds
    from d5x_soak.sollbild_live import Monitor
    from d5x_twin import Kinematics, load_machine

    (tmp_path / "a.gcode").write_text(gcode(fill=fill))
    hub, feeds, clock = FakeHub(0), CameraFeeds(), [0.0]
    mon = Monitor(hub, feeds, {**CAM, "id": "K2"}, Kinematics(load_machine()), tmp_path, clock=lambda: clock[0])
    rng = np.random.default_rng(2)

    def jpeg(img):
        out = io.BytesIO()
        Image.fromarray(np.clip(img + rng.normal(0, 2, img.shape), 0, 255).astype(np.uint8)).save(out, "JPEG", quality=90)
        return out.getvalue()

    parts, n = sb.parse_gcode(gcode(fill=fill)), 0
    for layer in range(0, layers):
        layer = min(layer, wait)
        hub.ph.current["layer"] = layer
        if head:
            place = {"p": head(layer)}
            hub.pr.player = type("Player", (), {"now": lambda self: 0.0, "tl": type("Line", (), {"at": lambda self, t: place})()})()
        mask = sb.expected(mon.cam, parts, layer)["A"][0] if layer else np.zeros((720, 1280), bool)
        for _ in range(per_layer):
            n += 1
            clock[0] += 5.0
            data = jpeg(with_part(plate(), mask))
            if layer >= 12:
                data = broken(mon, data)
            if data:
                feeds.tcp["K2"] = "-100,120,200"
                feeds.put("K2", data)
            try:
                mon.step()
            except ZeroDivisionError as err:
                mon._blind(str(err))                       # what run() does with an error
            if hub.stopped:
                if not on_pause:
                    return hub, mon
                mon.step()                                  # the check sees the pause
                on_pause(hub, mon)
                hub.stopped = False
    return hub, mon


def test_live_good_print_is_not_stopped(tmp_path):
    hub, mon = live(tmp_path, lambda m, d: d)
    assert not hub.pauses and not mon.info["warnings"], hub.logs


def test_live_watchdog_warns_then_pauses_within_three_layers(tmp_path):
    last = []

    def frozen(m, d):
        last.append(d)
        return last[0]

    def crash(m, d):
        m.scene.add = lambda *a, **k: 1 / 0
        return d

    def dark(m, d):
        import io

        from PIL import Image
        out = io.BytesIO()
        Image.fromarray(np.array(Image.open(io.BytesIO(d))) // 30).save(out, "JPEG")
        return out.getvalue()

    for name, broken, word in (("kein Bild", lambda m, d: None, "kein Kamerabild"), ("eingefroren", frozen, "Kamerabild steht"),
                               ("dunkel", dark, "zu dunkel"), ("absturz", crash, "division")):
        hub, mon = live(tmp_path, broken)
        assert hub.pauses and hub.pauses[0] <= 12 + 3, (name, hub.pauses)
        assert len(mon.info["warnings"]) == 1 and word in hub.fault_msg, (name, hub.fault_msg)


def test_watchdog_notices_a_dead_check(tmp_path):
    hub, mon = live(tmp_path, lambda m, d: d, layers=13)      # the thread was never started: nobody calls step() any more
    t = mon.clock()
    now = [t]
    mon.clock = lambda: now[0]
    for layer in range(13, 17):
        hub.ph.current["layer"] = layer
        now[0] += 15.0
        mon.watch()
    assert hub.pauses and hub.pauses[0] <= 15 and "antwortet nicht" in hub.fault_msg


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
    assert len(paused) == 1                                  # already stopped: no second pause


def test_guard_blind_pauses_after_seconds_or_layers():
    paused, warned = [], []
    g = sb.Guard(paused.append, warned.append, timeout=30, pause_after=120, warn_layers=2, pause_layers=3)
    g.tick(0, True, layer=20)
    g.tick(10, False, layer=21)
    assert not warned and not paused                        # one layer without a picture: still waiting
    g.tick(12, False, layer=22)
    assert len(warned) == 1 and not paused                  # two blind layers: warning (fast playback)
    g.tick(14, False, layer=23)
    assert len(paused) == 1 and "ohne Bild" in paused[0]    # three blind layers: the print stops, even after 14 s
    g2p, g2w = [], []
    g2 = sb.Guard(g2p.append, g2w.append, timeout=30, pause_after=120)
    g2.tick(0, True, layer=5)
    g2.tick(31, False, layer=5)
    assert len(g2w) == 1 and not g2p                         # slow print: 30 s blind = warning
    g2.tick(121, False, layer=5)
    assert len(g2p) == 1                                     # 120 s blind = pause
    g3p = []
    g3 = sb.Guard(g3p.append, lambda m: None, timeout=30, pause_after=120)
    g3.tick(0, True, layer=5)
    g3.tick(500, False, printing=False, layer=9)             # paused/idle does not count as blind
    g3.tick(501, False, layer=9)
    assert not g3p


def test_monitor_reuses_the_edge_picture():
    cam, parts = sb.Camera(CAM), sb.parse_gcode(gcode())
    soll = sb.expected(cam, parts, 20)
    img, hidden = picture(soll["A"][0]), np.zeros_like(soll["A"][0])
    a, b = sb.PartMonitor(), sb.PartMonitor()
    near = sb.grow(sb.edges(img), 2)
    for _ in range(9):
        assert a.add(img, soll, hidden, 20) == b.add(img, soll, hidden, 20, near=near)
    assert a.base == b.base and a.base["A"] > 0.45


def test_only_the_monitored_camera_is_rendered():
    from pathlib import Path

    from d5x_soak.phantom import CameraFeeds
    f = CameraFeeds()
    assert not f.wanted() and f.wanted_ids() == []
    f.want_cam("K2")
    assert f.wanted() and f.wanted_ids() == ["K2"]
    f.want()                                                 # a webcam stream or the watch asks for all
    assert f.wanted_ids() is None
    page = (Path(sb.__file__).parent / "phantom_view.html").read_text(encoding="utf-8")
    assert "last.cams_ids" in page and "pool[camSlot % pool.length]" in page


def test_live_same_picture_is_normal_while_the_head_waits(tmp_path):
    first = []

    def hang(mon, data):
        first.append(data)
        return first[0]

    hub, mon = live(tmp_path, hang, layers=30, head=lambda layer: (1.0, 0.0, 5.0), wait=12)      # nothing moves, no new layer
    assert not hub.pauses and not mon.info["warnings"]
    for path in (lambda layer: (5.0 * layer, 0.0, 5.0), lambda layer: (5.0, 0.0, 5.0 + 0.2 * layer)):     # also back at the same place every layer
        first.clear()
        hub, mon = live(tmp_path, hang, layers=30, head=path)
        assert hub.pauses and hub.pauses[0] <= 15 and "steht" in hub.fault_msg


def test_live_goes_on_checking_after_a_pause(tmp_path):
    """The user looks, leaves the first thing where it is and resumes: no second alarm for it, but one for the next thing."""
    import io

    from PIL import Image

    def add(data, *boxes):
        img = np.array(Image.open(io.BytesIO(data)))
        for y, x in boxes:
            img[y:y + 40, x:x + 60] = (51, 140, 230)
        out = io.BytesIO()
        Image.fromarray(img).save(out, "JPEG", quality=90)
        return out.getvalue()

    one, two = (480, 560), (300, 500)
    hub, mon = live(tmp_path, lambda m, d: add(d, one, two) if hub_layer(m) >= 22 else add(d, one), layers=28, on_pause=lambda h, m: None)
    assert len(hub.pauses) == 2 and hub.pauses[0] <= 14 and 22 <= hub.pauses[1] <= 25, hub.pauses


def hub_layer(mon):
    return mon.hub.ph.current["layer"]


def test_live_skipped_part_is_not_missed(tmp_path):
    empty = lambda m, d: jpeg_of(plate())
    hub, _ = live(tmp_path, empty, fill=True)
    assert hub.pauses and "Teil A" in hub.fault_msg
    FakeHub.excluded = [{"name": "A"}]
    try:
        hub, _ = live(tmp_path, empty, fill=True)
        assert not [t for t in [hub.fault_msg] if t and "Teil" in t]
    finally:
        del FakeHub.excluded


def jpeg_of(img):
    import io

    from PIL import Image
    out = io.BytesIO()
    Image.fromarray(np.clip(img + np.random.default_rng().normal(0, 2, img.shape), 0, 255).astype(np.uint8)).save(out, "JPEG", quality=90)
    return out.getvalue()
