"""Aufgabe 6: Skripte der Fehlererkennung auf synthetischen Bildern (keine echten Daten).

    cd fehlererkennung && python -m pytest -q tests
"""
import csv
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import auswertung as AW  # noqa: E402
import daten_pruefen  # noqa: E402
import datensaetze_laden as DL  # noqa: E402
import split  # noqa: E402
import synth  # noqa: E402
from gemeinsam import KLASSEN, lies_manifest  # noqa: E402

torch = pytest.importorskip("torch")


@pytest.fixture(scope="module")
def daten(tmp_path_factory):
    w = tmp_path_factory.mktemp("d6")
    bilder = w / "bilder"
    synth.erzeuge_ordner(bilder, drucke=7, bilder=6, seed=3, g=64)
    # Fehlerfälle für die Prüfung: Duplikat, kaputtes Bild, unbekannter Ordner, Bild in zwei Klassen
    erst = next((bilder / "ok").rglob("*.png"))
    (bilder / "ok" / "ok000" / "K1_999990.png").write_bytes(erst.read_bytes())
    (bilder / "klumpen" / "klu000" / "K1_999999.png").write_bytes(b"kein bild")
    (bilder / "stringing" / "x").mkdir(parents=True)
    (bilder / "stringing" / "x" / "K1_000000.png").write_bytes(erst.read_bytes())
    (bilder / "spaghetti" / "spa000" / "K2_999990.png").write_bytes(erst.read_bytes())
    arbeit = w / "arbeit"
    rc = daten_pruefen.main([str(bilder), "--out", str(arbeit), "--min-bilder", "10"])
    assert split.main([str(arbeit / "manifest.csv"), "--out", str(arbeit / "split.csv"), "--seed", "5"]) == 0
    return w, arbeit, rc


def test_daten_pruefen_findet_fehler(daten):
    w, arbeit, rc = daten
    ber = json.loads((arbeit / "daten_pruefung.json").read_text(encoding="utf-8"))
    assert rc == 1                                            # Warnungen, aber nutzbar
    assert ber["bilder_gueltig"] == 6 * 7 * 6
    assert len(ber["kaputt"]) == 1 and len(ber["doppelt"]) == 1 and len(ber["in_zwei_klassen"]) == 1
    assert ber["unbekannte_ordner"] == {"stringing": 1}
    assert all(ber["drucke_je_klasse"][k] == 7 for k in KLASSEN)
    assert ber["aufloesungen"] == {"64x64": 6 * 7 * 6 + 2}    # Duplikat und Bild in zwei Klassen sind lesbar und zählen hier mit


def test_split_nach_druck_ohne_leck(daten):
    _, arbeit, _ = daten
    z = lies_manifest(arbeit / "split.csv")
    assert split.leck_pruefung(z) == []
    for t in ("train", "val", "test"):
        assert {r["klasse"] for r in z if r["teil"] == t} == set(KLASSEN)      # jede Klasse in jedem Teil
    n = {t: sum(1 for r in z if r["teil"] == t) for t in ("train", "val", "test")}
    assert n["train"] > n["val"] and n["train"] > n["test"]
    z2 = split.teile_auf(lies_manifest(arbeit / "manifest.csv"), seed=5)
    assert [r["teil"] for r in z2] == [r["teil"] for r in z]                    # gleicher Seed -> gleiche Aufteilung


@pytest.fixture(scope="module")
def modell(daten):
    import train
    _, arbeit, _ = daten
    out = arbeit / "lauf"
    gem = ["--groesse", "64", "--stapel", "16", "--threads", "2", "--geduld", "30", "--lr", "0.005"]
    assert train.main([str(arbeit / "split.csv"), "--out", str(out), "--epochen", "3"] + gem) == 0
    # Fortsetzen nach "Abbruch" (letzter.pt): weiter bis Epoche 16
    assert train.main([str(arbeit / "split.csv"), "--out", str(out), "--epochen", "16", "--weiter"] + gem) == 0
    return out


def test_train_lernt_und_setzt_fort(modell):
    ber = json.loads((modell / "train_bericht.json").read_text(encoding="utf-8"))
    v = ber["verlauf"]
    assert [x["epoche"] for x in v] == list(range(1, 17))          # 3 + 13 nach dem Fortsetzen, keine doppelt
    assert v[-1]["verlust"] < v[0]["verlust"]
    assert max(x["val_genauigkeit"] for x in v) > 0.3               # Zufall wäre 1/6
    assert ber["threads"] <= 2                                 # niedrige Last
    assert (modell / "modell.pt").exists() and (modell / "verlauf.csv").exists()


def test_eval_konfusion_roc_und_drucke(daten, modell, tmp_path):
    import eval as EV
    w, arbeit, _ = daten
    folgen = w / "drucke"
    if not folgen.exists():
        synth.erzeuge_folgen(folgen, folgen=4, dauer_s=200, dt=10, seed=4, g=64)
    out = tmp_path / "ev"
    assert EV.main([str(modell / "modell.pt"), str(arbeit / "split.csv"), "--drucke", str(folgen), "--out", str(out),
                    "--mask-k1", "0,0,0.2,0.2"]) == 0
    ber = json.loads((out / "eval_bericht.json").read_text(encoding="utf-8"))
    n_test = sum(1 for r in lies_manifest(arbeit / "split.csv") if r["teil"] == "test")
    assert sum(map(sum, ber["konfusion"])) == n_test == ber["bilder"]
    assert ber["auc_fehler"] is not None and 0.0 <= ber["auc_fehler"] <= 1.0
    assert len(ber["schwellen"]) == 13 and (out / "konfusion.png").exists() and (out / "roc.png").exists()
    with open(out / "bewertungen.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 4 * 20 * 2 and {r["kamera"] for r in rows} == {"K1", "K2"}
    r = AW.main(["--csv", str(out / "bewertungen.csv")])                         # weiter in die Druck-Auswertung
    assert r["drucke"] == 4


def test_roc_grenzfaelle():
    import eval as EV
    fpr, tpr, _, auc = EV.roc(np.array([0.9, 0.8, 0.2, 0.1]), np.array([1, 1, 0, 0], bool))
    assert auc == pytest.approx(1.0)
    _, _, _, auc = EV.roc(np.array([0.1, 0.2, 0.8, 0.9]), np.array([1, 1, 0, 0], bool))
    assert auc == pytest.approx(0.0)
    assert EV.roc(np.array([0.5, 0.6]), np.array([1, 1], bool))[3] is None


def test_export_numpy_gleich_torch_und_bewerter(daten, modell, tmp_path):
    import bewerten as BW
    import export as EX
    out = tmp_path / "exp"
    assert EX.main([str(modell / "modell.pt"), "--out", str(out), "--onnx"]) == 0          # ohne onnx: Hinweis, kein Abbruch
    info = json.loads((out / "modell.json").read_text(encoding="utf-8"))
    assert info["abweichung_numpy_torch"] < 1e-4
    w, _, _ = daten
    bild = next((w / "bilder" / "spaghetti").rglob("K1_*.png"))
    gew, inf = BW.lade(out)
    kl, p, score = BW.bewerte_bild(gew, inf, str(bild))
    assert kl in KLASSEN and 0 <= score <= 1
    _, _, score_schwarz = BW.bewerte_bild(gew, inf, str(bild), [(0, 0, 1, 1)])
    assert score_schwarz != pytest.approx(score)                 # Ausblendzone wirkt vor dem Modell
    # Server mit Obico-Schnittstelle: Schnappschuss von einem kleinen Bild-Server
    srv = HTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(bild.parent)))
    bsrv = BW.baue_server(gew, inf, 0, {"K1": [(0, 0, 0.5, 0.5)]})
    for s in (srv, bsrv):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        snap = f"http://127.0.0.1:{srv.server_address[1]}/{bild.name}"
        url = f"http://127.0.0.1:{bsrv.server_address[1]}/p/?cam=K1&img=" + urllib.request.quote(snap, safe="")
        with urllib.request.urlopen(url, timeout=10) as r:
            d = json.load(r)
        assert "detections" in d and all(det[2] == [] for det in d["detections"])
        with pytest.raises(urllib.error.HTTPError):                              # Kamera weg -> 502
            urllib.request.urlopen(url.replace(bild.name, "fehlt.png"), timeout=10)
    finally:
        srv.shutdown()
        bsrv.shutdown()


# ------------------------------------------------------------------ Auswertung: gleiche Logik wie das Klipper-Modul
def _bild_fuer_bild(d, scores, mode, einzel, zwei, totzeit):
    """Gegenprobe ohne numpy-Trick: Bild für Bild mit cam_alarm/decide und Totzeit wie cmd_DEADTIME."""
    import collections
    hist = {c: collections.deque(maxlen=max(einzel[2], zwei[2])) for c in ("K1", "K2")}
    ev = list(d.get("ereignisse", []))
    tot_bis = -1.0
    tm = tp = None
    for i, t in enumerate(d["t"]):
        while totzeit and ev and ev[0][0] <= t:
            te, art, _ = ev.pop(0)
            tot_bis = max(tot_bis, te + AW.TOT.get(art, AW.TOT["wechsel"]))
            for c in hist:
                hist[c].clear()
        if t < tot_bis:
            continue
        on = {}
        for c in hist:
            s = scores[c][i]
            on[c] = not np.isnan(s)
            if on[c]:
                hist[c].append(s)
        if t < AW.START_DELAY:
            continue
        a1 = {c: AW.cam_alarm(hist[c], *einzel) for c in hist}
        a2 = {c: AW.cam_alarm(hist[c], *zwei) for c in hist}
        act = AW.decide(mode, a1, on, a2)
        if act and tm is None:
            tm = t
        if act == "pause" and tp is None:
            tp = t
    return tm, tp


def test_auswertung_vektor_gleich_klipper_logik():
    drucke = AW.simuliere(40, seed=9)
    for i, d in enumerate(drucke):
        sc = AW.scores_fuer(d, masken=i % 2 == 0)
        if i % 5 == 0:
            sc["K2"][10:40] = np.nan                                         # Kamera kurz weg
        for mode in ("pause_2cam", "pause_1cam", "warn"):
            for tz in (False, True):
                a = AW.spiele(d, sc, mode, (0.6, 18, 24), (0.7, 3, 5), tz)
                b = _bild_fuer_bild(d, sc, mode, (0.6, 18, 24), (0.7, 3, 5), tz)
                assert a == b, (i, mode, tz, a, b)


def test_simulation_totzeit_und_zonen_senken_fehlalarme():
    drucke = AW.simuliere(150, seed=21)
    c = {}
    vor = AW.auswerten(drucke, "pause_2cam", totzeit=False, masken=False, cache=c)
    nach = AW.auswerten(drucke, "pause_2cam", totzeit=True, masken=True, cache=c)
    assert nach["fehlalarm"] < vor["fehlalarm"] / 3
    assert nach["treffer_10min"] >= vor["treffer_10min"]


# ------------------------------------------------------------------ Datensätze
def test_datensaetze_liste_und_lizenz(capsys):
    L = DL.lade_liste()
    ids = [e["id"] for e in L["datensaetze"]]
    assert len(ids) == len(set(ids)) >= 8
    for e in L["datensaetze"]:
        assert e["name"] and e["lizenz"] and e["klassen"] and "laden" in e
    assert DL.lizenz_urteil("CC BY 4.0")[0] == "ja"
    assert DL.lizenz_urteil("CC BY-NC 4.0")[0] == "nur_nichtkommerziell"
    assert DL.lizenz_urteil("unbekannt – prüfen")[0] == "pruefen"
    assert DL.lizenz_urteil("")[0] == "pruefen"
    urteile = {r["id"]: r["urteil"] for r in DL.pruefen(L, online=False)}
    assert urteile["rf_chang"] == "ja" and urteile["rf_errors2"] == "pruefen"
    assert set(L["klassen_zuordnung"].values()) - {None} <= set(KLASSEN)


def test_laden_nur_mit_ja_tom(tmp_path, capsys):
    assert DL.main(["--laden", "rf_chang", "--ziel", str(tmp_path)]) == 3
    assert "nur mit --ja-tom" in capsys.readouterr().out
    assert not any(tmp_path.iterdir())


def test_umsortieren_yolo(tmp_path):
    q = tmp_path / "rf_x"
    (q / "train" / "images").mkdir(parents=True)
    (q / "train" / "labels").mkdir(parents=True)
    (q / "data.yaml").write_text("names: ['spaghetti', 'stringing', 'warping']\nnc: 3\n", encoding="utf-8")
    for n, lab in (("a", "0 0.5 0.5 0.1 0.1\n2 0.2 0.2 0.1 0.1\n"), ("b", "2 0.5 0.5 0.2 0.2\n"), ("c", "1 0.5 0.5 0.1 0.1\n")):
        (q / "train" / "images" / f"{n}.jpg").write_bytes(b"x")
        (q / "train" / "labels" / f"{n}.txt").write_text(lab, encoding="utf-8")
    z = DL.umsortieren(q, tmp_path / "ziel", DL.lade_liste()["klassen_zuordnung"])
    assert z == {"spaghetti": 1, "abloesung": 1}                 # stringing allein: übersprungen
    assert (tmp_path / "ziel" / "spaghetti" / "rf_x__a.jpg").exists()
