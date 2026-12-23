# SPDX-License-Identifier: AGPL-3.0-or-later
# Flugschreiber (moonraker/d5x_flug.py). Echt ist Moonraker, NACHGEBILDET sind Drucker und Kameras (sim_drucker.py).
# Braucht für den Ablauf D5X_MOONRAKER (Quelltext) und D5X_SIM_PYTHON wie test_app_sim.py.
import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1]
KOMPONENTE = APP.parent / "moonraker" / "d5x_flug.py"
MOONRAKER = os.environ.get("D5X_MOONRAKER")
PY = os.environ.get("D5X_SIM_PYTHON", sys.executable)
sys.path.insert(0, str(KOMPONENTE.parent))
import d5x_flug  # noqa: E402


def zeile(t, kraft=None, alarm=()):
    return {"t": t, "kraft": kraft, "alarm": list(alarm), "schicht": 3}


def test_anstoss_nur_aus_messwerten():
    ruhig = [zeile(-i, 10.0 + i % 3) for i in range(60, 0, -1)]
    assert d5x_flug.anstoss(ruhig, []) is None
    stoss = [dict(p, kraft=400.0) if p["t"] == -20 else p for p in ruhig]
    assert d5x_flug.anstoss(stoss, []) == (-20, "Kraftsprung")
    assert d5x_flug.anstoss([zeile(-9), zeile(-8, alarm=["K1"])], []) == (-8, "Alarm K1")
    assert d5x_flug.anstoss([zeile(-9)], [{"t": -4, "text": "x"}]) == (-4, "Meldung der Fehlererkennung")


def test_pausen_verdraengen_keinen_fehler(tmp_path):
    for i, art in enumerate(("error", "paused", "paused", "paused")):
        d = tmp_path / f"20261223-17000{i}"
        d.mkdir()
        (d / "daten.json").write_text(json.dumps({"art": art}))
    d5x_flug.aufraeumen(tmp_path, 2)
    assert sorted(d.name for d in tmp_path.iterdir()) == ["20261223-170000", "20261223-170003"]


def test_puffer_schreiben_auf_einer_zeitachse(tmp_path):
    proben = [{"t": 100.0 + i, "kraft": None, "alarm": [], "schicht": 7} for i in range(5)]
    kopf = d5x_flug.schreiben(tmp_path, {"art": "error", "status_text": "Düse verstopft", "datei": "a.gcode"},
                              proben, [(101.0, "K1", b"x")], [], 105.0, 5)
    daten = json.loads((tmp_path / kopf["id"] / "daten.json").read_text())
    assert [p["t"] for p in daten["proben"]] == [-5, -4, -3, -2, -1]
    assert daten["bilder"]["K1"][0][0] == -4 and daten["von"] == -5 and daten["grund"] == "Düse verstopft"
    assert (tmp_path / kopf["id"] / daten["bilder"]["K1"][0][1]).read_bytes() == b"x"


def port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.mark.skipif(not MOONRAKER, reason="D5X_MOONRAKER fehlt")
def test_ablauf_mit_echtem_moonraker(tmp_path):
    mr, web = port(), port()
    ziel = Path(MOONRAKER) / "moonraker" / "components" / "d5x_flug.py"
    ziel.write_bytes(KOMPONENTE.read_bytes())
    konfig = tmp_path / "flug.conf"
    konfig.write_text(f"[d5x_flug]\nseconds: 4\ncameras: K1=http://127.0.0.1:{web}/cam/K1/snapshot,"
                      f" K2=http://127.0.0.1:{web}/cam/K2/snapshot\n")
    sim = subprocess.Popen([PY, str(APP / "test" / "sim_drucker.py"), "--moonraker", MOONRAKER, "--daten", str(tmp_path / "d"),
                            "--mr-port", str(mr), "--web-port", str(web), "--konfig", str(konfig)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    basis = f"http://127.0.0.1:{mr}"

    def ruf(pfad, post=False):
        with urllib.request.urlopen(urllib.request.Request(basis + pfad, data=b"" if post else None), timeout=10) as r:
            return r.read()

    def gcode(s):
        ruf("/printer/gcode/script?script=" + urllib.parse.quote(s), True)

    def fluege():
        return json.loads(ruf("/server/d5x/flug"))["result"]["fluege"]

    def warten(bedingung, was, s=30):
        ende = time.time() + s
        while time.time() < ende:
            try:
                wert = bedingung()
                if wert:
                    return wert
            except OSError:
                pass
            time.sleep(0.3)
        raise AssertionError(was)

    try:
        warten(lambda: json.loads(ruf("/server/info"))["result"]["klippy_state"] == "ready", "Moonraker startet nicht")
        assert fluege() == []
        gcode("SDCARD_PRINT_FILE FILENAME=Halter.gcode")
        time.sleep(6)
        gcode("SIM ALARM K1")
        time.sleep(1.5)
        gcode("SIM ZEILE // Fehlererkennung: spaghetti (K1) - Pause")
        gcode("SIM FEHLER Teil geloest")
        f = warten(fluege, "kein Flug")[0]
        daten = json.loads(ruf(f"/server/files/d5x_flug/{f['id']}/daten.json"))
        assert f["art"] == "error" and f["grund"] == "Fehlererkennung: spaghetti (K1) - Pause"
        assert f["anstoss"]["quelle"] == "Alarm K1" and -2.8 < f["anstoss"]["t"] < -0.8
        assert -4.1 <= daten["von"] <= -3.4                         # nur die letzten `seconds`
        for reihe in (daten["proben"], [{"t": t} for t, _ in daten["bilder"]["K1"]], [{"t": t} for t, _ in daten["bilder"]["K2"]]):
            zeiten = [p["t"] for p in reihe]
            assert zeiten == sorted(zeiten) and daten["von"] <= zeiten[0] < -3 and -1 < zeiten[-1] <= 0
        assert len(daten["proben"]) >= 25 and len(daten["bilder"]["K1"]) >= 6
        assert daten["proben"][-1]["x"] is not None and daten["proben"][-1]["werkzeug"] == 1
        assert ruf(f"/server/files/d5x_flug/{f['id']}/{daten['bilder']['K1'][0][1]}")[:2] == b"\xff\xd8"
    finally:
        sim.terminate()
        sim.wait(20)
        ziel.unlink(missing_ok=True)
