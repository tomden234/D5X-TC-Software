"""python -m pytest werkzeuge/projektmappe (braucht python-docx, keinen GitHub-Zugriff)."""
import json
from pathlib import Path

from docx import Document

import mappe

KAPITEL = [{"titel": "Eins", "aenderungen": [1, 2]}, {"titel": "Zwei", "aenderungen": [2, 99]}]


def aenderung(n, konto="heschu-005", zweig="hendrik/x", text="- Ladezeit 3,8 s statt 14 s\nohne Zahl"):
    return {"nummer": n, "titel": f"Titel {n}", "text": text, "url": f"https://example.org/{n}", "konto": konto,
            "zweig": zweig, "sha": "0", "eingebaut": None, "autoren": ["Claude"], "ki": True, "bilder": []}


DATEN = [aenderung(1), aenderung(2, konto="tomden234", text=""), aenderung(3, konto="tomden234", zweig="claude/x")]


def bauen(ziel):
    return mappe.bauen(DATEN, KAPITEL, ziel, bild=lambda a, eigene: None)


def texte(ziel, stil=None):
    return [p.text for p in Document(ziel).paragraphs if stil in (None, p.style.name)]


def test_jede_aenderung_genau_einmal_und_luecken_sichtbar(tmp_path):
    ziel = tmp_path / "m.docx"
    ergebnis = bauen(ziel)
    assert ergebnis == {"aenderungen": 3, "nicht_einsortiert": 1, "behalten": 0,
                        "ohne_bild": 3, "ohne_name": 1, "ohne_messwert": 1}
    ueberschriften = texte(ziel, "Heading 2")
    assert [u.split()[0] for u in ueberschriften] == ["#1", "#2", "#3"]
    assert "2 Noch nicht einsortiert" in texte(ziel, "Heading 1")
    assert texte(ziel).count("Bild fehlt.") == 3
    assert any(t.startswith("Name fehlt: Die Spuren widersprechen sich: Hendrik") for t in texte(ziel))
    assert "Messwert laut GitHub: Ladezeit 3,8 s statt 14 s" in texte(ziel)
    kopf = [c.text for c in Document(ziel).tables[0].rows[0].cells]
    assert kopf.index(mappe.HENDRIK) < kopf.index(mappe.TOM)


def test_eigene_saetze_und_namen_bleiben(tmp_path):
    ziel = tmp_path / "m.docx"
    bauen(ziel)
    d = Document(ziel)
    saetze = [p for p in d.paragraphs if p.style.name == "Euer Satz"]
    saetze[0].text = "Unser Kapitelsatz."
    saetze[1].text = mappe.LUECKE_SATZ + " Mein Satz zu eins."
    next(p for p in d.paragraphs if p.style.name == "Euer Name").text = mappe.TOM
    d.save(ziel)
    for _ in range(2):
        ergebnis = bauen(ziel)
        assert ergebnis["behalten"] == 3 and ergebnis["ohne_name"] == 0
        assert texte(ziel, "Euer Satz")[:2] == ["Unser Kapitelsatz.", "Mein Satz zu eins."]
        assert texte(ziel, "Euer Name") == [mappe.TOM]
    assert (tmp_path / "m.alt.docx").exists()


def test_kapitelliste_nennt_keine_nummer_doppelt():
    kapitel = json.loads(Path(mappe.HIER / "kapitel.json").read_text(encoding="utf-8"))
    nummern = [n for k in kapitel for n in k["aenderungen"]]
    assert len(nummern) == len(set(nummern))
