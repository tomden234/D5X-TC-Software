"""Aufgabe 2.4 - error_detect_mode (Klipper) und Kamera-Bewertung (Moonraker)."""
import asyncio
import importlib
import os
import shutil
import sys

import pytest

from klipper_sim import Printer, ROOT, CommandError
import d5x_fehlererkennung as FE

KL = os.path.join(ROOT, 'klipper')


def test_cam_alarm_votes():
    assert FE.cam_alarm([0.9, 0.1, 0.9, 0.9], 0.6, 3, 5)
    assert not FE.cam_alarm([0.9, 0.1, 0.9, 0.1], 0.6, 3, 5)
    assert not FE.cam_alarm([0.9, 0.9, 0.9, 0.1, 0.1, 0.1], 0.6, 3, 3)   # nur die letzten n


def test_decide_modes():
    on2 = {'K1': True, 'K2': True}
    one = {'K1': True, 'K2': False}
    a1 = {'K1': True, 'K2': False}
    both = {'K1': True, 'K2': True}
    assert FE.decide('off', both, on2) is None
    assert FE.decide('warn', both, on2) == 'warn'
    assert FE.decide('pause_1cam', a1, on2) == 'pause'
    assert FE.decide('pause_2cam', a1, on2) == 'warn'
    assert FE.decide('pause_2cam', a1, on2, both) == 'pause'                 # lockerer 2-Kamera-Wert
    assert FE.decide('pause_2cam', a1, one, {'K1': True, 'K2': False}) == 'warn'   # K2 offline -> nur Meldung
    assert FE.decide('warn', {'K1': False, 'K2': False}, on2) is None
    assert FE.decide('pause_1cam', {'K1': False, 'K2': True}, one) is None   # Alarm nur von Offline-Kamera


@pytest.fixture
def p():
    cfg = [os.path.join(KL, f) for f in ('d5x_ace.cfg', 'd5x_pause.cfg', 'd5x_werkzeug.cfg', 'd5x_fehlererkennung.cfg')]
    import d5x_ace as A
    pr = Printer(cfg, {'d5x_ace': A.load_config, 'd5x_fehlererkennung': FE.load_config},
                 overrides={'d5x_ace': {'state_file': '/tmp/d5x_fe_test.json'}})
    pr.start()
    pr.gcode('G28')
    pr.print_state = 'printing'
    return pr


def feed(p, cam, scores, dt=10.0):
    for s in scores:
        p.gcode('D5X_ERROR_SCORE CAM=%s SCORE=%.2f CLASS=spaghetti' % (cam, s))
        p.reactor.advance(dt / 2)


def test_start_delay_and_warn_mode(p):
    fe = p.objects['d5x_fehlererkennung']
    assert fe.mode == 'warn'
    p.gcode('D5X_ERROR_DETECT_START')
    feed(p, 'K1', [0.95] * (fe.k - 2))               # innerhalb der ersten 120 s -> nichts
    assert fe.events == []
    p.reactor.advance(130)
    feed(p, 'K1', [0.95])
    assert fe.events == []                           # k - 1 von n reicht nicht (Bilder der Startzeit zaehlen mit)
    feed(p, 'K1', [0.95])
    assert fe.events and fe.events[-1]['action'] == 'warn'
    assert not p.is_paused
    assert any('Fehlererkennung: spaghetti' in r for r in p.responses)


def test_pause_2cam_needs_both(p):
    fe = p.objects['d5x_fehlererkennung']
    p.gcode('D5X_ERROR_DETECT_MODE MODE=pause_2cam')
    p.gcode('D5X_ERROR_DETECT_START')
    p.reactor.advance(130)
    for _ in range(5):                               # K1 Alarm, K2 ruhig
        feed(p, 'K1', [0.75], dt=5)
        feed(p, 'K2', [0.2], dt=5)
    assert not p.is_paused
    for _ in range(5):                               # beide >= 0,7 -> Pause
        feed(p, 'K1', [0.75], dt=5)
        feed(p, 'K2', [0.72], dt=5)
    assert p.is_paused and fe.events[-1]['action'] == 'pause'
    assert set(fe.events[-1]['cams']) == {'K1', 'K2'}


def test_pause_1cam_and_ack(p):
    fe = p.objects['d5x_fehlererkennung']
    p.gcode('D5X_ERROR_DETECT_MODE MODE=pause_1cam')
    p.gcode('D5X_ERROR_DETECT_START')
    p.reactor.advance(130)
    feed(p, 'K2', [0.9] * fe.k)
    assert p.is_paused
    p.gcode('D5X_ERROR_ACK')
    assert fe.get_status(p.reactor.t)['alarm'] == {'K1': False, 'K2': False}
    with pytest.raises(CommandError):
        p.gcode('D5X_ERROR_DETECT_MODE MODE=immer')
    with pytest.raises(CommandError):
        p.gcode('D5X_ERROR_SCORE CAM=K9 SCORE=0.5')


def test_not_printing_no_action(p):
    fe = p.objects['d5x_fehlererkennung']
    p.print_state = 'standby'
    p.gcode('D5X_ERROR_DETECT_MODE MODE=pause_1cam')
    p.gcode('D5X_ERROR_DETECT_START')
    p.reactor.advance(130)
    feed(p, 'K1', [0.99] * 20)
    assert fe.events == [] and not p.is_paused


def test_pause_even_if_notify_fails(p):
    """Aufgabe 15, B3: fehlt das Melde-Makro, muss trotzdem pausiert werden."""
    fe = p.objects['d5x_fehlererkennung']
    fe.notify_macro = '_D5X_GIBT_ES_NICHT'
    p.gcode('D5X_ERROR_DETECT_MODE MODE=pause_1cam')
    p.gcode('D5X_ERROR_DETECT_START')
    p.reactor.advance(130)
    for _ in range(fe.k):
        p.gcode('D5X_ERROR_SCORE CAM=K1 SCORE=0.95 CLASS=Spa-ghetti!')
        p.reactor.advance(5)
    assert p.is_paused and fe.events[-1]['action'] == 'pause'
    assert fe.events[-1]['class'] == 'spaghetti'                  # B2: nur a-z, 0-9, _
    assert any('Fehlererkennung: spaghetti' in r for r in p.responses)


def test_clean_class():
    assert FE.clean_class('Spa"ghetti') == 'spaghetti'
    assert FE.clean_class('') == 'fehler' and FE.clean_class('"";') == 'fehler'
    assert FE.clean_class('layer_shift') == 'layer_shift'


# ---------------------------------------------------------------- Moonraker d5x_fehler
@pytest.fixture(scope='module')
def M(tmp_path_factory):
    root = tmp_path_factory.mktemp('mr2')
    pkg = root / 'mrfake2' / 'components'
    pkg.mkdir(parents=True)
    (root / 'mrfake2' / '__init__.py').write_text('')
    (pkg / '__init__.py').write_text('')
    shutil.copy(os.path.join(ROOT, 'moonraker', 'd5x_fehler.py'), pkg / 'd5x_fehler.py')
    sys.path.insert(0, str(root))
    return importlib.import_module('mrfake2.components.d5x_fehler')


def test_parse_detections(M):
    assert M.parse_detections({'detections': [['failure', 0.42, [1, 2, 3, 4]], ['failure', 0.81, [0, 0, 1, 1]]]}) == (0.81, 'fehler')
    assert M.parse_detections({'detections': []}) == (0.0, 'ok')
    assert M.parse_detections({'detections': [['spaghetti', 0.1, []]]}, min_conf=0.2) == (0.0, 'ok')
    assert M.parse_detections(None) == (0.0, 'ok')
    assert M.score_gcode('K1', 0.8123, 'spa ghetti;') == 'D5X_ERROR_SCORE CAM=K1 SCORE=0.812 CLASS=spaghetti'
    u = M.detector_url('http://127.0.0.1:3333/', 'http://127.0.0.1/webcam/?action=snapshot')
    assert u.startswith('http://127.0.0.1:3333/p/?img=http%3A%2F%2F')
    assert M.parse_cameras('K1=http://a/s1,\n k2=http://b/s2') == {'K1': 'http://a/s1', 'K2': 'http://b/s2'}


def test_detections_in_mask_ignored(M):
    m = M.parse_masks('0.4,0.1,0.75,0.4')
    dets = {'detections': [['failure', 0.9, [1100, 300, 80, 60]], ['failure', 0.5, [960, 800, 100, 100]]]}
    assert M.parse_detections(dets, 0.2, m, (1920, 1080)) == (0.5, 'fehler')      # 0.9 liegt in der Dockreihe
    assert M.parse_detections(dets, 0.2) == (0.9, 'fehler')                         # ohne Zonen wie bisher
    assert M.parse_detections({'detections': [['spaghetti', 0.8, [0.5, 0.2, 0.1, 0.1]]]}, 0.2, m) == (0.0, 'ok')   # Anteile
    assert M.parse_detections({'detections': [['spaghetti', 0.8, []]]}, 0.2, m) == (0.8, 'spaghetti')   # d5x-Bewerter: leere Box


def test_poll_once_sends_scores(M):
    sent = []

    class Resp:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    class Http:
        async def get(self, url):
            if 'webcam2' in url:
                raise IOError('Kamera weg')
            return Resp({'detections': [['failure', 0.66, [0, 0, 1, 1]]]})

    class Kapis:
        async def run_gcode(self, s):
            sent.append(s)

    class Srv:
        def register_event_handler(self, *a):
            pass

        def lookup_component(self, n):
            return {'http_client': Http(), 'klippy_apis': Kapis()}[n]

    class Cfg:
        def get_server(self):
            return Srv()

        def get(self, k, d=None):
            return d

        def getfloat(self, k, d=None):
            return d

    c = M.D5xFehler(Cfg())
    asyncio.new_event_loop().run_until_complete(c.poll_once())
    assert sent == ['D5X_ERROR_SCORE CAM=K1 SCORE=0.660 CLASS=fehler']    # K2 ohne Bild -> nichts (offline)


# ---------------------------------------------------------------- CPU-Grundmodell (Rauchtest, synthetische Bilder)
def _bild(rng, fehler):
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (160, 120), (40, 40, 45))
    d = ImageDraw.Draw(im)
    d.rectangle([20, 70, 140, 110], fill=(70, 70, 75))                    # Bett
    d.rectangle([60, 50, 100, 90], fill=(200, 60, 50))                    # Teil
    if fehler:                                                            # Faeden ("Spaghetti")
        for _ in range(25):
            x, y = rng.integers(30, 130), rng.integers(30, 100)
            pts = [(int(x + rng.normal(0, 12)), int(y + rng.normal(0, 8))) for _ in range(5)]
            d.line([(x, y)] + pts, fill=(210, 70, 60), width=1)
    return im


def test_train_cpu_smoke(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, 'fehlererkennung'))
    import numpy as np
    import train_cpu as T
    rng = np.random.default_rng(3)
    for k, fehler in (('ok', False), ('spaghetti', True)):
        (tmp_path / 'daten' / k).mkdir(parents=True)
        for i in range(30):
            _bild(rng, fehler).save(tmp_path / 'daten' / k / ('%02d.png' % i))
    rep = T.cmd_train(str(tmp_path / 'daten'), str(tmp_path / 'm.npz'))
    assert rep['spaghetti']['erkannt'] >= 0.8 and rep['fehlalarm_ok'] <= 0.2
    m, kl = T.lade_modell(str(tmp_path / 'm.npz'))
    s, k = T.bewerte(m, kl, _bild(rng, True))
    assert k == 'spaghetti' and 0.0 <= s <= 1.0


# ---------------------------------------------------------------- Aufgabe 6 (JETZT2): Totzeit, Ausblendzonen
def test_parse_masks():
    assert FE.parse_masks('') == []
    m = FE.parse_masks('0.1,0.2,0.3,0.4; 0,0,0.5,0.1')
    assert m == [(0.1, 0.2, 0.3, 0.4), (0.0, 0.0, 0.5, 0.1)]
    assert abs(FE.masked_share(m) - (0.04 + 0.05)) < 1e-9
    for bad in ('0.1,0.2,0.3', '0.5,0.2,0.3,0.4', '0,0,1.2,0.5', 'a,b,c,d'):
        with pytest.raises(ValueError):
            FE.parse_masks(bad)


def test_masks_from_cfg_in_status(p):
    fe = p.objects['d5x_fehlererkennung']
    st = fe.get_status(p.reactor.t)
    assert len(st['masks']['K1']) == 2 and len(st['masks']['K2']) == 2
    assert all(FE.masked_share(fe.masks[c]) < 0.5 for c in fe.cameras)      # nie mehr als das halbe Bild


def test_deadtime_drops_scores_after_toolchange(p):
    fe = p.objects['d5x_fehlererkennung']
    p.gcode('D5X_ERROR_DETECT_MODE MODE=pause_1cam')
    p.gcode('D5X_ERROR_DETECT_START')
    p.reactor.advance(130)
    feed(p, 'K1', [0.95] * 10)                       # 10 Treffer im Fenster
    p.gcode('D5X_ERROR_DEADTIME REASON=wechsel')      # Wechsel beginnt: Fenster leer, 45 s nichts zaehlen
    assert list(fe.scores['K1']) == []
    feed(p, 'K1', [0.99] * 8)                         # 8 x 5 s = 40 s < 45 s: verworfen
    assert fe.ignored == 8 and list(fe.scores['K1']) == [] and not p.is_paused
    assert fe.get_status(p.reactor.t)['online']['K1']  # Kamera bleibt online
    p.reactor.advance(10)
    feed(p, 'K1', [0.95] * (fe.k - 1))
    assert not p.is_paused                            # k - 1 nach der Totzeit: noch nichts (alte Treffer geloescht)
    feed(p, 'K1', [0.95])
    assert p.is_paused                                # echter Fehler wird nach der Totzeit erkannt


def test_deadtime_called_by_macros(p):
    fe = p.objects['d5x_fehlererkennung']
    p.gcode('D5X_ERROR_DETECT_START')
    p.reactor.advance(130)
    p.gcode('T3')                                     # Werkzeugwechsel ruft D5X_ERROR_DEADTIME REASON=wechsel
    assert fe.dead_reason == 'wechsel' and fe.get_status(p.reactor.t)['deadtime'] > 0
    p.reactor.advance(100)
    p.gcode('D5X_ERROR_DEADTIME REASON=fortsetzen')
    assert 55 < fe.get_status(p.reactor.t)['deadtime'] <= 60
    with pytest.raises(CommandError):
        p.gcode('D5X_ERROR_DEADTIME S=9999')
