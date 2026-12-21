# Fortschritt nach „Fortsetzen“ (Tom 21.12., Issue 43: ja). Vorher stand nach dem Druck auf „Fortsetzen“ rund 40 s lang
# nur „Pause“ da, während der Drucker die Düse wieder heizte und reinigte. Jetzt zeigt der Knopf Phase und Prozent.
from test_app_phantom import APP, http, phantom, page   # noqa: F401  (Fixtures)

RECHNE = """async ([ist, soll, sek, heiss]) => {
  const m = await import('./js/modules/uebersicht.js');
  const w = {t0: 0, start: 150, heiss};
  return m.weiterFortschritt(w, ist, soll, sek * 1000);
}"""


def test_heizen_zaehlt_bis_65_prozent(page):
    f = page.evaluate(RECHNE, [150, 220, 1, 0])
    assert f["phase"] == "heizt" and f["anteil"] == 0
    f = page.evaluate(RECHNE, [185, 220, 12, 0])
    assert f["phase"] == "heizt" and abs(f["anteil"] - 0.325) < 1e-6


def test_danach_reinigen_bis_95_prozent(page):
    f = page.evaluate(RECHNE, [219, 220, 25, 0])          # eben warm geworden
    assert f["phase"] == "reinigt" and abs(f["anteil"] - 0.65) < 1e-6
    f = page.evaluate(RECHNE, [220, 220, 40, 25000])      # 15 s nach dem Warmwerden
    assert f["phase"] == "reinigt" and abs(f["anteil"] - 0.95) < 1e-6

