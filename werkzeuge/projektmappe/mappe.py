#!/usr/bin/env python3
"""Projektmappe: alle Änderungen von GitHub als Word-Datei mit Lücken für eigene Sätze.

Nichts wird dazuerfunden. Titel und Messwerte stehen so da wie auf GitHub (grau, KI-Text).
Eigene Sätze schreibt ihr in die orangen Zeilen, sie bleiben beim nächsten Lauf erhalten.
"""
import argparse
import datetime
import io
import json
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_BREAK
from docx.oxml.ns import qn
from docx.oxml.shared import OxmlElement
from docx.shared import Cm, Pt, RGBColor

HIER = Path(__file__).resolve().parent
REPO = "tomden234/D5X-TC-Software"
HENDRIK, TOM = "Hendrik Schuster", "Tom Denner"
KONTEN = {"heschu-005": HENDRIK, "tomden234": TOM}
ZWEIGE = {"hendrik/": HENDRIK, "tom/": TOM}
BERLIN = ZoneInfo("Europe/Berlin")
ORANGE, PETROL, GRAU = RGBColor(0xC2, 0x54, 0x00), RGBColor(0x0E, 0x5A, 0x60), RGBColor(0x6B, 0x74, 0x72)
LUECKE_SATZ = "Hier fehlt dein Satz."
LUECKE_KAPITEL = "Hier fehlt dein Satz zum Kapitel."
LUECKE_NAME = "Name fehlt:"
BILDENDUNGEN = (".png", ".jpg", ".jpeg", ".webp", ".gif")
MESSWERT = re.compile(
    r"\d[\d.,]*\s?(?:ms|s|min|h|mm/s²|mm/s|mm|cm|°C|°|%|MB|GB|kB|Bilder/s|fps|×)(?![A-Za-zÄÖÜäöü0-9])")


def gh(pfad):
    ergebnis, seite = [], 1
    while True:
        trenner = "&" if "?" in pfad else "?"
        aus = subprocess.run(["gh", "api", f"{pfad}{trenner}per_page=100&page={seite}"],
                             check=True, capture_output=True, text=True).stdout
        teil = json.loads(aus)
        ergebnis += teil
        if len(teil) < 100:
            return ergebnis
        seite += 1


def laden(repo=REPO):
    """Alle offenen und eingebauten Änderungen. Verworfene zählen nicht."""
    def eine(p):
        n = p["number"]
        dateien = gh(f"repos/{repo}/pulls/{n}/files")
        commits = gh(f"repos/{repo}/pulls/{n}/commits")
        return {
            "nummer": n, "titel": p["title"], "text": p["body"] or "", "url": p["html_url"],
            "konto": p["user"]["login"], "zweig": p["head"]["ref"], "sha": p["head"]["sha"],
            "eingebaut": p["merged_at"],
            "autoren": sorted({c["commit"]["author"]["name"] for c in commits}),
            "ki": any(re.search(r"co-authored-by:\s*claude", c["commit"]["message"], re.I) for c in commits),
            "bilder": [f["filename"] for f in dateien
                       if f["filename"].lower().endswith(BILDENDUNGEN) and f["status"] != "removed"],
        }

    pulls = [p for p in gh(f"repos/{repo}/pulls?state=all") if p["state"] == "open" or p["merged_at"]]
    with ThreadPoolExecutor(8) as viele:
        return list(viele.map(eine, pulls))


def person(a):
    """(Name, '') oder ('', Grund). Widersprechen sich die Spuren, bleibt der Name offen."""
    spuren = {}
    if a["konto"] in KONTEN:
        spuren.setdefault(KONTEN[a["konto"]], []).append(f"Konto {a['konto']}")
    for vorne, name in ZWEIGE.items():
        if a["zweig"].startswith(vorne):
            spuren.setdefault(name, []).append(f"Zweig {a['zweig']}")
    for autor in a["autoren"]:
        for wort, name in (("hendrik", HENDRIK), ("heschu", HENDRIK), ("tomden", TOM)):
            if wort in autor.lower():
                spuren.setdefault(name, []).append(f"Commit von {autor}")
    if len(spuren) == 1:
        return next(iter(spuren)), ""
    if not spuren:
        return "", "GitHub nennt keine bekannte Person."
    return "", "Die Spuren widersprechen sich: " + " und ".join(
        f"{n} ({spuren[n][0]})" for n in (HENDRIK, TOM) if n in spuren) + "."


def messwerte(text, hoechstens=2):
    """Zeilen mit Zahl und Einheit, wörtlich aus der Beschreibung."""
    funde = []
    for zeile in text.splitlines():
        z = zeile.strip()
        if not z or z[0] in "|#<>`_" or z.endswith(":") or "http" in z or "Belegung" in z:
            continue
        z = re.sub(r"^(?:[-*+]|\d+\.)\s+(?:\[.\]\s*)?", "", z).replace("**", "").replace("`", "")
        if len(z) <= 220 and MESSWERT.search(z):
            funde.append(z)
        if len(funde) == hoechstens:
            break
    return funde


def bild_holen(a, eigene, repo=REPO):
    """Bild als PNG-Bytes und seine Herkunft, sonst None."""
    from PIL import Image

    def als_png(roh):
        im = Image.open(io.BytesIO(roh))
        im.seek(0)
        if im.width < 200 or im.height < 150:
            return None
        im = im.convert("RGB")
        im.thumbnail((1200, 1200))
        aus = io.BytesIO()
        im.save(aus, "PNG", optimize=True)
        aus.seek(0)
        return aus

    if eigene:
        for datei in sorted(Path(eigene).glob(f"{a['nummer']}.*")):
            if datei.suffix.lower() in BILDENDUNGEN:
                png = als_png(datei.read_bytes())
                if png:
                    return png, f"eigenes Bild {datei.name}"
    for pfad in a["bilder"][:6]:
        url = f"https://raw.githubusercontent.com/{repo}/{a['sha']}/{urllib.parse.quote(pfad)}"
        try:
            with urllib.request.urlopen(url, timeout=30) as antwort:
                png = als_png(antwort.read())
        except OSError:
            continue
        if png:
            mehr = len(a["bilder"]) - 1
            return png, pfad + (f" (dazu {mehr} weitere im Link)" if mehr else "")
    return None


def gerettet(alt):
    """Eigene Sätze und Namen aus der letzten Fassung: {Schlüssel: [Zeilen]}."""
    behalten, schluessel = {}, None
    for p in Document(alt).paragraphs:
        stil, text = p.style.name, p.text.strip()
        if stil == "Heading 1":
            schluessel = "kap:" + re.sub(r"^\d+\s+", "", text)
        elif stil == "Heading 2" and (m := re.match(r"#(\d+)\b", text)):
            schluessel = "pr:" + m.group(1)
        elif stil in ("Euer Satz", "Euer Name") and schluessel:
            if stil == "Euer Name":
                rest = "" if text.startswith(LUECKE_NAME) else text
                art = "name"
            else:
                rest = text.replace(LUECKE_KAPITEL, "").replace(LUECKE_SATZ, "").strip()
                art = "satz"
            if rest:
                behalten.setdefault(f"{art}:{schluessel}", []).append(rest)
    return behalten


def vorlage():
    d = Document()
    for s in d.sections:
        s.page_height, s.page_width = Cm(29.7), Cm(21)
        s.left_margin = s.right_margin = Cm(2.2)
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(10.5)
    for name, groesse in (("Heading 1", 18), ("Heading 2", 12)):
        d.styles[name].font.size = Pt(groesse)
        d.styles[name].font.color.rgb = PETROL
    for name, farbe in (("KI Text", GRAU), ("Luecke", ORANGE), ("Euer Satz", PETROL), ("Euer Name", ORANGE)):
        s = d.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        s.base_style = d.styles["Normal"]
        s.next_paragraph_style = s
        s.font.color.rgb = farbe
    return d


def link(absatz, url, text):
    rid = absatz.part.relate_to(
        url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rid)
    r = absatz.add_run(text)
    r.font.color.rgb, r.font.underline = PETROL, True
    h.append(r._r)
    absatz._p.append(h)


def fuellen(zelle, farbe):
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear")
    s.set(qn("w:fill"), farbe)
    zelle._tc.get_or_add_tcPr().append(s)


def balken(d, eigene, ki):
    """Anteil eigener Wörter (Petrol) und KI-Wörter (Orange), offen gezeigt."""
    anteil = eigene / (eigene + ki) if eigene + ki else 0
    teile = [(anteil, "0E5A60"), (1 - anteil, "FF7A1A")]
    teile = [(t, f) for t, f in teile if t > 0]
    tab = d.add_table(rows=1, cols=len(teile))
    tab.alignment, tab.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    for i, (t, farbe) in enumerate(teile):
        breite = Cm(max(0.3, 16.4 * t))
        tab.columns[i].width = tab.cell(0, i).width = breite
        fuellen(tab.cell(0, i), farbe)
    prozent = round(100 * anteil)
    d.add_paragraph(f"Ihr {prozent} % ({eigene} Wörter) · KI, offen gezeigt {100 - prozent} % ({ki} Wörter)")


def tag(zeit):
    return datetime.datetime.fromisoformat(zeit.replace("Z", "+00:00")).astimezone(BERLIN).strftime("%d.%m.%Y")


def bauen(daten, kapitel, ziel, eigene_bilder=None, bild=bild_holen):
    ziel = Path(ziel)
    behalten = {}
    if ziel.exists():
        behalten = gerettet(ziel)
        shutil.copy2(ziel, ziel.with_suffix(".alt.docx"))
    nach_nummer = {a["nummer"]: a for a in daten}
    plan, vergeben = [], set()
    for k in kapitel:
        liste = [n for n in k["aenderungen"] if n in nach_nummer and n not in vergeben]
        vergeben.update(liste)
        plan.append((k["titel"], sorted(liste)))
    rest = sorted(set(nach_nummer) - vergeben)
    if rest:
        plan.append(("Noch nicht einsortiert", rest))
    plan = [(t, liste) for t, liste in plan if liste]

    namen = {}
    for a in daten:
        satz = behalten.get(f"name:pr:{a['nummer']}")
        namen[a["nummer"]] = (" ".join(satz), "") if satz else person(a)

    with ThreadPoolExecutor(8) as viele:
        bilder = dict(zip(nach_nummer, viele.map(lambda a: bild(a, eigene_bilder), nach_nummer.values())))

    d = vorlage()
    d.add_paragraph("DTC (5X)", style="Title")
    d.add_paragraph(f"Delta-Drucker mit Werkzeugwechsler\n{HENDRIK} und {TOM}\n"
                    "Technikerprojekt, Rudolf-Diesel-Fachschule Nürnberg")
    d.add_paragraph(f"Stand {datetime.datetime.now(BERLIN):%d.%m.%Y}. {len(daten)} Änderungen, davon "
                    f"{sum(bool(a['eingebaut']) for a in daten)} eingebaut und "
                    f"{sum(not a['eingebaut'] for a in daten)} noch offen.")
    d.add_paragraph(f"KI: Bei {sum(a['ki'] for a in daten)} von {len(daten)} Änderungen nennt GitHub Claude als "
                    "Mitautor. Graue Texte stammen von dort. Vor der Abgabe mit der Lehrkraft klären, "
                    "ob das erlaubt ist.", style="Luecke")
    d.add_paragraph("Schreibt in die grünen und orangen Zeilen. Beim nächsten Lauf bleiben sie erhalten. "
                    "Diesen Absatz und die KI-Zeile vor der Abgabe anpassen.", style="KI Text")

    tab = d.add_table(rows=1, cols=5)
    tab.style = "Light List Accent 1"
    for zelle, t in zip(tab.rows[0].cells, ("Kapitel", "Alle", HENDRIK, TOM, "Name fehlt")):
        zelle.text = t
    for i, (titel, liste) in enumerate(plan, 1):
        werte = [namen[n][0] for n in liste]
        for zelle, t in zip(tab.add_row().cells, (
                f"{i} {titel}", len(liste), sum(HENDRIK in w for w in werte), sum(TOM in w for w in werte),
                sum(not w for w in werte))):
            zelle.text = str(t)

    for spalte, breite in enumerate((7.6, 1.4, 2.9, 2.6, 2.1)):
        for zelle in tab.columns[spalte].cells:
            zelle.width = Cm(breite)

    luecken = {"bild": 0, "name": 0, "messwert": 0}
    for i, (titel, liste) in enumerate(plan, 1):
        d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        d.add_heading(f"{i} {titel}", 1)
        satz = behalten.get(f"satz:kap:{titel}")
        for zeile in satz or [LUECKE_KAPITEL]:
            d.add_paragraph(zeile, style="Euer Satz")
        eigen = len(" ".join(satz or []).split())
        ki = 0
        for n in liste:
            a = nach_nummer[n]
            eigen += len(" ".join(behalten.get(f"satz:pr:{n}", [])).split())
            ki += len(a["titel"].split()) + sum(len(z.split()) for z in messwerte(a["text"]))
        balken(d, eigen, ki)

        for n in liste:
            a = nach_nummer[n]
            d.add_heading(f"#{n} {a['titel']}", 2)
            name, grund = namen[n]
            stand = f"eingebaut am {tag(a['eingebaut'])}" if a["eingebaut"] else "noch offen"
            p = d.add_paragraph(f"{name or 'Name fehlt'} · {stand} · ")
            link(p, a["url"], f"GitHub #{n}")
            if behalten.get(f"name:pr:{n}"):
                d.add_paragraph(name, style="Euer Name")
            elif not name:
                luecken["name"] += 1
                d.add_paragraph(f"{LUECKE_NAME} {grund} Diese Zeile durch den Namen ersetzen.", style="Euer Name")
            werte = messwerte(a["text"])
            for zeile in werte:
                d.add_paragraph("Messwert laut GitHub: " + zeile, style="KI Text")
            if not werte:
                luecken["messwert"] += 1
                d.add_paragraph("Messwert fehlt.", style="Luecke")
            gefunden = bilder[n]
            if gefunden:
                png, herkunft = gefunden
                d.add_picture(png, width=Cm(9))
                d.add_paragraph("Bild: " + herkunft, style="KI Text")
            else:
                luecken["bild"] += 1
                d.add_paragraph("Bild fehlt.", style="Luecke")
            for zeile in behalten.get(f"satz:pr:{n}") or [LUECKE_SATZ]:
                d.add_paragraph(zeile, style="Euer Satz")
    d.save(ziel)
    return {"aenderungen": sum(len(liste) for _, liste in plan), "nicht_einsortiert": len(rest),
            "behalten": sum(map(len, behalten.values())), **{f"ohne_{k}": v for k, v in luecken.items()}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ziel", nargs="?", default="Projektmappe.docx")
    ap.add_argument("--bilder", help="Ordner mit eigenen Bildern, Name = Nummer, z. B. 136.png")
    args = ap.parse_args()
    kapitel = json.loads((HIER / "kapitel.json").read_text(encoding="utf-8"))
    print(bauen(laden(), kapitel, args.ziel, args.bilder))


if __name__ == "__main__":
    main()
