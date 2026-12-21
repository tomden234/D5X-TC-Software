"""Tom 21.12. 15:10 (Issue 43): "5x beschleunigt das Aufheizen nicht". Vorher gab die Stufenleiter 20/6/2 bei jeder
Wiedergabe > 1x nur kurz Zeitraffer, M109 dauerte 100 s statt 108 s (1x). Jetzt heizt die Sim mit dem Wiedergabe-
Faktor, hoechstens HEAT_X_MAX (5x), sobald alle Heizer innerhalb 2 K vom Ziel sind Echtzeit. Nur Simulation."""
from d5x_twin.klipper_view import HEAT_X_MAX, heat_factor_for


def test_wiedergabe_5x_heizt_5x():
    assert heat_factor_for([200.0, 40.0], 5.0) == 5.0
    assert heat_factor_for([15.0], 5.0) == 5.0  # auch kurz vor dem Ziel, solange > 2 K


def test_ueber_5x_gedeckelt():
    assert HEAT_X_MAX == 5.0
    assert heat_factor_for([200.0], 20.0) == 5.0
    assert heat_factor_for([200.0], 100.0) == 5.0


def test_bett_am_ziel_bremst_duese_nicht():
    # vorher: Bett bei 60/60 setzte den Faktor auf 0, 5x heizte die Duese nie schneller
    assert heat_factor_for([0.3, 197.0], 5.0) == 5.0


def test_am_ziel_echtzeit():
    assert heat_factor_for([1.5, 0.4], 5.0) == 0.0
    assert heat_factor_for([], 5.0) == 0.0
    assert heat_factor_for([-30.0], 5.0) == 0.0  # zu heiss: nicht schneller abkuehlen


def test_1x_ueberspringen_bleibt_leiter():
    assert [heat_factor_for([g], 1.0) for g in (100.0, 20.0, 5.0, 1.0)] == [20.0, 6.0, 2.0, 0.0]
