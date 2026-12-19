"""D5X-TC v15 - Bericht (Markdown) aus den Rechen- und Pruefergebnissen in out/delta15.json.   python3 -m v12.bericht15"""
import os, json
from . import delta15 as D, frame12 as F, anbau15 as AN, g15 as G
c = lambda v, n=1: f"{v:.{n}f}".replace(".", ",")
def main():
    j = json.load(open(D.JS)); b = j["bau"]; g = j["gewicht15"]; w = j["waerme"]; e = j["elektrik"]; du = j.get("durch", {}); pr = j.get("pruefung", {}); info = j.get("pruefung_info", {}); st = j.get("stoesse", []); dk = j.get("dock", {})
    nk = sum(r["kontakt"] for a in pr.values() for r in a.values()); q = w["quellen"]
    nw = sum(r[4] for r in st if r[3] == "Winkel"); nsb = sum(1 for r in st if r[3] == "Stirnblock"); nax = sum(r[4] for r in st if r[3] == "Stirnblock"); noh = sum(r[5] for r in st if r[3] == "Stirnblock")
    def eng(art, n=6):
        rows = [kv for kv in sorted(pr.get(art, {}).items(), key=lambda kv: kv[1]["min"]) if not kv[0].startswith(("Wagen -> Antrieb: Zahnriemen", "Wagen -> Tuerme"))][:n]
        return "\n".join(f"| {G.de(k.replace('->', '→').replace(' (bewegt)', ''))} | {c(r['min'], 1)} | {r['kontakt']} | {G.de(r['bei'])} |" for k, r in rows)
    dmin = min((v["min"] for t in dk.values() for v in t.values()), default=None)
    seats = "\n".join(f"| {G.de(t['a'])} | {G.de(t['b'])} | {c(t['mm3'], 0)} |" for t in du.get("treffer", [])[:30])
    t = f"""# D5X-TC v15 – Vollversion nach eurem Auftrag vom 04.12.2026

Stand 04.12.2026. Grundlage ist die v14 als Vollversion im CAD. Der kippende Kopf bleibt im Hinterkopf (Blatt 15 / 16 des Zeichnungssatzes, unverändert aus v13o) und ist hier nicht verfolgt.

## Kennwerte

| Größe | v15 | v14 |
|---|---|---|
| Breite × Tiefe × Höhe | {c(b['gesamt'][0])} × {c(b['gesamt'][1])} × {c(b['gesamt'][2])} mm | 795,5 × 1316 × 1589 mm |
| Teile im Modell | {b['teile']} (davon {b['gruppen']['Schrauben']} Schrauben, Muttern, Nutensteine) | 2024 |
| Gewicht leer / mit 8 Spulen | {c(g['gesamt_leer'])} / {c(g['mit_8_spulen'])} kg | – |
| Profile 40 × 40 / 40 × 80 / 80 × 80 | {c(g['profil_m']['p40'], 2)} / {c(g['profil_m']['p80'], 2)} / {c(g['profil_m'].get('p8080', 0), 2)} m | – |
| Wärmeverlust der Kammer | {c(w['UA_W_je_K'])} W/K | 20,6 W/K |
| Heizbedarf für 55 °C (Raum 22 °C) | {w['bedarf_55']} W | rund 680 W |
| Kollisionsprüfung | {info.get('lagen', '–')} Lagen, {info.get('abstaende', '–')} Abstände, {nk} Kontakte | – |
| Durchdringung fester Teile | {len(du.get('treffer', []))} Paare: gewollte Sitze und 1 Rest (Kamera K2, 24 mm³) | – |

## Was umgesetzt ist

### Hülle, Wände, Tür
- **Wände unten durchsichtig, doppelt:** außen Polycarbonat 4 mm wie bisher, innen eine zweite Scheibe Polycarbonat 3 mm auf den Innenflächen der Profile, dazwischen 40 mm stehende Luft. Die Innenscheibe steht unten in einem Alu-Winkel auf der Bodenplatte und ist oben am Ring 570 verschraubt.
- **Wände oben gedämmt:** außen Alu-Verbundplatte 4 mm (anthrazit), 40 mm Steinwolle (nicht brennbar), innen Alu-Blech 1 mm. Die Fuge in Höhe 590 schließt ein H-Stoßprofil.
- **Decke:** Alu-Blech 1 mm unter den Dachholmen, 40 mm Steinwolle zwischen den Holmen, Deckel aus Alu-Verbund.
- **Boden:** Bodenplatte wie bisher, darunter 80 mm Steinwolle im Sockel auf einem Bodenblech Alu 1,5 mm. Der Sockel ist damit unten geschlossen (Ausschnitte für Schublade, Fallschacht und Rollen).
- **Tür:** eine Klappe über die ganze Front, links 3 Aushängescharniere, rechts 2 Kompressionsverschlüsse mit Knebel, die den Flügel auf ein umlaufendes Silikon-Hohlprofil ziehen, dazu ein Bügelgriff. Die Klappe ist ebenfalls doppelt (Polycarbonat 6 + 20 mm Luft + Polycarbonat 3 auf einem verklebten Alu-Abstandsrahmen).

### Rahmen und Füße
- **Bodenstrebe zwischen den vorderen Türmen:** jetzt ein Profil 80 × 80 (Bosch 3 842 993 133), flach unter den Turmfüßen A und B.
- **Füße:** 4 Heberollen FOOT MASTER GD-80F (Rolle zum Fahren, Stellfuß per Rändelrad zum Abstellen) auf Stahlplatten 8 mm unter den Ecken.
- **Verbindungen neu:** alle Profile sind gerade geschnitten und stoßen stumpf aneinander.
  - Rechtwinklige Stöße: {nw} Bosch-Winkel 40 × 40 mit Befestigungssatz (3 842 529 383), automatisch gesetzt und einzeln auf freien Sitz geprüft.
  - Schräge Stöße: {nsb} gedruckte Stirnblöcke. Sie füllen genau den Keil zwischen Profilende und schrägem Träger, es bleibt keine Lücke. Befestigung: {nax} × M12 axial in die Kernbohrung des Profils und {noh} × M6 durch Ohren in Nutensteine.
  - Turmfüße: 3 lasergeschnittene Stahlplatten 8 mm, der Turm steht stumpf darauf (2 × M12 von unten, Senkschrauben M8 in die Holme).
  - Jede Schraube ist als Körper im Modell und in der Stückliste; die Liste aller {len(st)} Stöße steht im Stücklistenblatt „Stöße“.

### Zubehör
- **Kameras:** 3 Stück. Halter mit Fußplatte und M5 in den Nutenstein der Strebe. K3 ist neu: sie steht tief hinter dem Bett und blickt waagrecht nach vorn, die optische Achse liegt 12 mm über der Druckfläche.
- **Kammerheizung:** ein Gerät unten an der Rückwand rechts neben Turm C (siehe „Abweichungen“).
- **Deckel der Filamentbox:** je 2 Friktionsscharniere Ganter GN 437 (Reibmoment einstellbar, Deckel bleibt in jeder Stellung stehen) und ein Bügelgriff.
- **Düsenwischer:** ja, der Drucker kommt hin. Alle 7 Lagen der Reinigungsfahrt sind mit den Körpern geprüft. Wagen C steht dort bei z {c(D.lage((AN.Y0S, -AN.STATION_X[0], 23.0))['zc'][2], 0)} – 2 mm unter der untersten Lage des Druckraums ({D.ZC_LO:.0f}), aber noch rund 10 mm vor dem Schienenende (wie in v14).
- **Bett:** in v14 gab es die Stifte noch nicht. Jetzt sitzen hinten 2 Anschlagstifte D 3 (bei 50° und 130°), das Federstahlblech hat dort 2 Kerben und vorn eine Grifflasche.
- **Mobiler Not-Halt:** Einbaubuchse M12 an der rechten Schrankseite, Bedienteil mit 5 m Leitung (Schlegel SIL mit M12-Anschluss), Parkhalter an der Schrankseite. Ist das Bedienteil abgezogen, schließt ein Brückenstecker die Kette. Der feste Not-Halt an der Filamentbox bleibt.

### Licht
- Dockleiste 420 mm unter dem Dockholm über die ganze Dockreihe.
- Je eine Leiste am Ring 570 links (190 mm) und rechts (168 mm), also auf den unteren Querstreben, im hinteren Teil der schrägen Wände. Länger nach vorn geht nicht: dort kommen die Arme bis auf 6 mm an die Leiste heran.
- Deckenleuchte aus 2 Leisten je 334 mm unter dem Dach-Längsholm (20 W/m).
- 3 Kanäle an der Hauptplatine, zusammen rund {q['licht']} W.

### Bewegungssystem
- **Riemenspanner:** Spannschraube M8 statt M5; die Umlenkscheibe läuft auf einer Welle 8 mm in 2 Kugellagern 688 im Schlitten (beidseitig gelagert).
- **Riemenenden am Wagen:** je Ende eine gezahnte Klemmplatte vor einer glatten Anlage, 4 × M4 je Platte, von vorn erreichbar. Der Riemen lässt sich nachsetzen, ohne den Wagen auszubauen.
- **Motoren:** je Motor ein 60-mm-Lüfter mit Haube, der Kammerluft über Geber und Motor bläst (Umluft, kein Loch nach außen).

## Abweichungen vom Wunsch – und warum

1. **Heizer ist nicht der Panda Breath.** Zwischen Turm C und dem Eckpfosten sind an der Rückwand 200 mm frei, der Panda ist 220 mm breit. Nach eurer Regel deshalb ein anderes Gerät: STEGO CSL 028 (Schaltschrank-Heizlüfter mit PTC, 400 W, 230 V, bis 70 °C Umgebung). Er sitzt quer auf einer Alu-Konsole (90 mm in den Raum) unten an der Rückwand, 5 bis 134 mm über der Druckfläche und 112 mm rechts der Mitte. In Höhe des Rings 570 streifen ihn die Kugelachse C des Kopfes und der Arm C, weiter links der Kopfträger – beides hat die Kollisionsprüfung gezeigt. An der engsten Stelle bleiben 10,4 mm (Kopfträger, Düse bei x 75 / y 196 am hinteren Bettrand, auf dem Rand in Schritten von 3° eigens nachgerechnet).
2. **Station bleibt 65 mm vor der Bettkante.** Unter der Bettkante liegt jetzt der Querholm 80 × 80; der Fallschacht muss davor durch den Boden.
3. **K3 steht {c(AN.KAM['K3'][0][1] - 220.0, 0)} mm hinter der Bettkante,** auf der Fußplatte von Turm C. Näher geht nicht: am hinteren Bettrand reicht der Kopf bis 52 mm hinter die Bettkante.
4. **Schublade der Station ist schmaler** (2,7 statt 3,5 l), weil die Heberolle vorn links mehr Platz braucht als die alte Lenkrolle.
5. **Maße:** rund 44 mm höher (Heberolle 102 + Platte 8 statt Lenkrolle 65). Die Rückwand sitzt 8 mm weiter vorn, damit die hinteren Streben stumpf auf die Nut von Turm C treffen.
6. **Lichtleisten am Ring 570 sind kurz** (190 und 168 mm) und sitzen hinten; rechts endet die Leiste vor dem Fuß des Kamerahalters K2.

## Prüfungen

**Kollision bewegter Teile** (Kopf, Arme, Wagen, Federn gegen alle festen Teile im Innenraum): {info.get('lagen', '–')} Lagen, {info.get('abstaende', '–')} Körperabstände, **{nk} Kontakte**. Die Klemmplatten der Wagen laufen gewollt 1 mm neben dem Riemen und 3 mm vor dem Turm; davon abgesehen sind die engsten Stellen im Druckraum:

| Paarung | Abstand mm | Kontakte | bei |
|---|---|---|---|
{eng('druck', 8)}

An der Reinigungsstation:

| Paarung | Abstand mm | Kontakte | bei |
|---|---|---|---|
{eng('station', 5)}

**Werkzeugwechsel:** alle 8 Docks über den ganzen Anfahrweg, kleinster Abstand {c(dmin, 1) if dmin is not None else '–'} mm (wie v14).

**Durchdringung fester Teile:** {du.get('teile', '–')} Teile, {du.get('paare', '–')} Paare. Nach den Korrekturen bleiben {len(du.get('treffer', []))} Paare. Bis auf eines sind es gewollte Sitze (Welle in der Kupplung, Werkzeug im Führungsbogen, Kugelfuß im Kamerahalter, Stellschraube in der Bettplatte). **Ein echter Rest:** der Kugelfuß der Kamera K2 taucht 24 mm³ (rund 0,3 mm) in das Innenblech der rechten Wand. Die Kamera muss noch 3 mm von der Wand weg; der Abstand zum Arm C (15,5 mm) lässt das zu. Im gelieferten Modell ist das nicht mehr korrigiert.

| Teil | Teil | mm³ |
|---|---|---|
{seats}

Die erste Prüfung der v15 hatte 102 Paare gefunden; die echten Fehler sind behoben (u. a. Schublade gegen Heberolle, Innenhaut vor Turm C, Verschlusszunge im Pfosten, Kabelverschraubungen gegen Winkel, Kamera K2 in der Innenwand).

## Wärme

| Fläche | m² | U W/m²K | W/K |
|---|---|---|---|
""" + "\n".join(f"| {f['name']} | {c(f['m2'], 2)} | {c(f['U'], 2)} | {c(f['W_je_K'], 2)} |" for f in w["flaechen"]) + f"""
| Luftwechsel 1,5 je Stunde | | | {c(w['leckage_W_je_K'], 2)} |
| **Summe** | | | **{c(w['UA_W_je_K'])}** |

- Bedarf für 55 °C: {w['bedarf_55']} W. Bett (100 °C), Motoren, Düse, Licht und Lüfter liefern davon rund {q['bett_100'] + q['motoren'] + q['duese'] + q['licht'] + q['motorluefter']} W.
- Ohne Heizer mit Bett auf 100 °C: {c(w['ohne_heizer_bett100'])} °C. Mit Heizer: Gleichgewicht bei {c(w['mit_heizer_bett100'])} °C, also geregelt 55 °C mit {w['reserve_55_W']} W Reserve. **Ein Heizer reicht.**
- Aufheizen, bis das Gerüst durchgewärmt ist: rund {w['aufheizen_50_min']} min bis 50 °C, {w['aufheizen_55_min']} min bis 55 °C. Die Luft ist früher warm.
- {c(100 * w['anteil_waermebruecken'], 0)} % des Verlusts gehen über die Alu-Profile, die innen und außen nur von der Haut bedeckt sind. Wer mehr will: 3 mm Dämmstreifen zwischen Profil und Innenhaut (später nachrüstbar).

Annahmen: {w['annahmen']}. Nicht gemessen.

## Elektrik

- F2 ist jetzt C10 (der PTC-Heizer zieht beim Einschalten bis 15 A), K4 entfällt.
- Netzteil G4 eine Stufe größer (MEAN WELL LRS-350-24, gleiche Bauform) wegen der 3 Motorlüfter und der größeren Beleuchtung.
- Leitung des Heizers geht durch eine Tülle im Boden in den Sockelkanal und mit den Bettleitungen zum Schrank.
- Aufnahme am Netz: im Mittel {e['netz_mittel_W']} W ({c(e['strom_mittel_A'])} A), alles gleichzeitig auf Maximum {e['netz_max_W']} W ({c(e['strom_max_A'])} A).

## Offen und angenommen

- **Kamera K2:** im Modell 3 mm von der Wand abrücken (siehe Durchdringung).
- **Gewinde M12 in der Kernbohrung der Profile:** braucht ein Kernloch von 10,2 mm. Am Reststück prüfen, bevor die Stirnblöcke gedruckt werden.
- **Tür:** bei 780 mm Breite liegt der Flügel oben und unten in der Mitte nur über seine Steifigkeit an der Dichtung an. Beim Bau prüfen, notfalls ein dritter Verschluss oben.
- **Heizer:** Leistung bei 55 °C Ansaugluft mit 300 W angesetzt (Kennlinie im Datenblatt prüfen). Das Ausblasgitter wird über 100 °C warm; der Wandschenkel der Konsole steht als Hitzeschild vor der Innenscheibe. Die warme Luft steigt an Turm C hoch – Riemenspanner und Wagen C (Druckteile) beim ersten Heizen mit dem Fühler prüfen.
- **Tragkraft der Heberolle:** TENTE nennt 500 kg, andere Quellen 275 kg je Rolle. Gebraucht werden rund 60 kg je Rolle.
- **Alu-Verbund** hat einen Kunststoffkern (bis rund 70–80 °C). Er liegt außen hinter der Dämmung; 4 mm Dicke beim Händler anfragen.
- Katalogmaße angenommen für: Scharniere, Verschlüsse, LED-Profile, Not-Halt-Gehäuse, Mini-PC, USB-Hub, Düsenwischer.
- Steifigkeit des Rahmens mit Winkeln und Stirnblöcken ist nicht gerechnet. Motortemperatur mit Lüfter (rund 65 °C) ist geschätzt.
- Preise in der Stückliste sind nicht eingetragen (gelbe Zellen).

## Dateien

| Datei | Inhalt |
|---|---|
| `D5X-TC_v15_Modell_mit_Werkstoffen.step` | Gesamtmodell, jedes Teil mit Werkstoff |
| `D5X-TC_v15_Zeichnungen.pdf` | 16 Blätter A3 |
| `D5X-TC_v15_Stueckliste.xlsx` | Kaufteile, Elektrik, Normteile, Druckteile, Fertigungsteile, Profile, Stöße, Durchgänge, Zusatz, Gewicht, DXF-Liste, Teileliste |
| `D5X-TC_v15_Teileliste_Werkstoffe.csv` | alle Teile mit Werkstoff, Volumen, Masse |
| `Scheiben_DXF/` | Platten, Bleche, Fuß- und Rollenplatten mit Bohrbild |
| `Code/` | Python-Module der v15 (`python3 -m v12.modell15 bau`) |
"""
    fn = os.path.join(F.OUT, "ENTWURF_v15_0412.md"); open(fn, "w", encoding="utf-8").write(t); print(fn, len(t))
if __name__ == "__main__": main()
