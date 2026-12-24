import pruefen
import zwei_schichten as z


def wuerfel(schichten=12, flecken=((0, 1), (30, 2), (60, 1), (90, 2))):
    """Kleine Datei wie aus dem DTC-Profil: je Schicht vier getrennte Quadrate, abwechselnd T1 und T2."""

    def wechsel(t):
        return [
            "; DTC (5X) tool change extruder x -> %d" % t,
            "T%d" % t,
            "D5X_PRIME_STATION TOOL=%d TEMP=220 MM3=10.5" % t,
            "M106 S255",
            "T%d" % t,
        ]

    aus, t_jetzt = ["M83", "G90", "PRINT_START"] + wechsel(1), 1
    for k in range(schichten):
        hoehe = 0.25 * (k + 1)
        aus += [
            ";LAYER_CHANGE",
            ";Z:%g" % hoehe,
            ";HEIGHT:0.25",
            "G92 E0",
            "SET_PRINT_STATS_INFO CURRENT_LAYER=%d" % (k + 1),
            "G1 Z%g F48000" % hoehe,
        ]
        for nr, (x, t) in enumerate(flecken):
            if t != t_jetzt:
                aus += wechsel(t)
                t_jetzt = t
            aus += [
                "EXCLUDE_OBJECT_START NAME=teil%d" % nr,
                "G1 X%d Y0 F48000" % x,
                "G1 E.8 F1800",
                ";TYPE:Outer wall",
                "G1 F6000",
                "G1 X%d Y0 E.5" % (x + 10),
                "G1 X%d Y10 E.5" % (x + 10),
                "G1 X%d Y10 E.5" % x,
                "G1 X%d Y0 E.5" % x,
                "G1 E-.8 F1800",
                "EXCLUDE_OBJECT_END NAME=teil%d" % nr,
            ]
    return "\n".join(aus + ["PRINT_END", ""])


def test_aus_laesst_alles_wie_es_ist():
    text = wuerfel()
    assert z.umsortieren(text, "aus")[0] == text


def test_zwei_schichten_weniger_wechsel_nichts_fehlt(tmp_path):
    alt = wuerfel()
    neu, info = z.umsortieren(alt, "2")
    assert info["wechsel_nachher"] <= info["wechsel_vorher"] * 0.7
    (tmp_path / "a").write_text(alt)
    (tmp_path / "b").write_text(neu)
    erg = pruefen.pruefen(tmp_path / "a", tmp_path / "b")
    assert (
        erg["abweichungen"] == 0
        and erg["zu_frueh"] == 0
        and erg["wechsel_neu"] < erg["wechsel_original"]
    )
    assert neu.count("EXCLUDE_OBJECT_START") == neu.count("EXCLUDE_OBJECT_END")
    assert (
        "; vorheizen" in neu and "M73 P50" in neu and neu.rstrip().endswith("PRINT_END")
    )


def test_inseln_noch_weniger(tmp_path):
    alt = wuerfel()
    neu, info = z.umsortieren(alt, "inseln")
    assert info["wechsel_nachher"] < z.umsortieren(alt, "2")[1]["wechsel_nachher"]
    (tmp_path / "a").write_text(alt)
    (tmp_path / "b").write_text(neu)
    erg = pruefen.pruefen(
        tmp_path / "a", tmp_path / "b", fenster=4
    )  # bis 4 Schichten voraus
    assert erg["abweichungen"] == 0 and erg["zu_frueh"] == 0


def test_nachbarn_verschiedener_farbe_warten(tmp_path):
    """Liegen die Quadrate direkt nebeneinander, darf keins eine Schicht voraus laufen: nichts wird umsortiert."""
    alt = wuerfel(flecken=((0, 1), (10, 2)))
    neu, info = z.umsortieren(alt, "2")
    assert info["wechsel_nachher"] >= info["wechsel_vorher"] * 0.45
    (tmp_path / "b").write_text(neu)
    assert pruefen.zu_frueh(*pruefen.lesen(tmp_path / "b")[:2], 1) == 0


def test_temperatur_bleibt_unbekanntes_wird_abgelehnt():
    zusatz = (
        "CURRENT_LAYER=2\nM140 S55\nM104 S215 T2\nM104 S220 T1 ; preheat T1 time: 3s"
    )
    neu = z.umsortieren(wuerfel().replace("CURRENT_LAYER=2", zusatz), "2")[0]
    assert "M140 S55" in neu and "M104 S215 T2" in neu and "; preheat" not in neu
    try:
        z.umsortieren(
            wuerfel().replace(
                "CURRENT_LAYER=3", "CURRENT_LAYER=3\nSET_PRESSURE_ADVANCE ADVANCE=0.02"
            ),
            "2",
        )
    except ValueError as e:
        assert "SET_PRESSURE_ADVANCE" in str(e)
    else:
        raise AssertionError("Befehl ging still verloren")


def test_bogen_wird_abgelehnt():
    text = wuerfel().replace("G1 X10 Y0 E.5", "G2 X10 Y0 I1 J1 E.5", 3)
    try:
        z.umsortieren(text, "2")
    except ValueError as e:
        assert "G2/G3" in str(e)
    else:
        raise AssertionError("Bögen nicht erkannt")
