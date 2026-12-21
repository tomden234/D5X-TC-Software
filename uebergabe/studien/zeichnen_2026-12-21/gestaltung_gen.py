"""Gestaltungsvorschläge Zeichnen-Reiter (Slicer): 3 Vorschläge x 3 Bilder (Skizzen, kein echter Slicer-Screenshot)."""
import json, os
from PIL import Image, ImageDraw, ImageFont
D = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(D, "gestaltung"); os.makedirs(OUT, exist_ok=True)
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"; FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
f = lambda s, b=False: ImageFont.truetype(FB if b else F, s)
W, H = 1280, 760; GR = (0, 122, 48); BG = (244, 247, 247); PAN = (255, 255, 255); TX = (30, 36, 38); MU = (110, 120, 120)
V = json.load(open(os.path.join(D, "vergleich.json")))["grace_hopper"]
MN = ["M1 Konturen", "M2 Kreuzschraffur", "M3 Wellenlinien", "M4 Spirale", "M5 TSP-Linie", "M6 XDoG-Strich"]
def img(n, w, h):
    p = os.path.join(D, "grace_hopper.jpg" if n == 0 else f"grace_hopper_M{n}.png")
    im = Image.open(p).convert("RGB"); im.thumbnail((w, h)); c = Image.new("RGB", (w, h), (255, 255, 255)); c.paste(im, ((w - im.width) // 2, (h - im.height) // 2)); return c
def rahmen(titel, sub):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 44], fill=(32, 38, 40))
    x = 16
    for r in ["Vorbereiten", "Vorschau", "Zeichnen", "Gerät"]:
        tw = d.textlength(r, font=f(16)); 
        if r == "Zeichnen": d.rectangle([x - 8, 6, x + tw + 8, 44], fill=BG); d.text((x, 14), r, font=f(16, True), fill=GR)
        else: d.text((x, 14), r, font=f(16), fill=(220, 225, 225))
        x += tw + 34
    d.text((W - 16, 14), titel, font=f(15, True), fill=(220, 225, 225), anchor="ra")
    d.text((16, H - 26), sub, font=f(14), fill=MU); return im, d
def knopf(d, x, y, t, prim=False, w=None):
    w = w or int(d.textlength(t, font=f(16))) + 28
    d.rounded_rectangle([x, y, x + w, y + 38], 8, fill=GR if prim else PAN, outline=GR, width=2)
    d.text((x + w / 2, y + 19), t, font=f(16, prim), fill=(255, 255, 255) if prim else GR, anchor="mm"); return x + w + 10
def blatt(im, d, x, y, s, n):
    w, h = int(210 * s), int(297 * s); d.rectangle([x + 5, y + 5, x + w + 5, y + h + 5], fill=(200, 205, 205)); d.rectangle([x, y, x + w, y + h], fill=(255, 255, 255), outline=(150, 150, 150))
    im.paste(img(n, w - 30, h - 30), (x + 15, y + 15)); d.text((x + w / 2, y + h + 12), "DIN A4 · Rand 15 mm", font=f(13), fill=MU, anchor="ma")
def werte(d, x, y, n):
    v = V[MN[n - 1]]
    for i, (k, s) in enumerate([("Zeichenzeit", f"{v['zeit_min']:.0f} min"), ("Strichlänge", f"{v['zeichnen_m']:.0f} m"), ("Stift hebt", f"{v['striche']}×"), ("Ähnlichkeit", f"{max(v['aehnlich'],0):.2f}")]):
        d.text((x, y + i * 28), k, font=f(15), fill=MU); d.text((x + 150, y + i * 28), s, font=f(15, True), fill=TX)
bilder = {}
# ---- A Assistent
def schritte(d, akt):
    for i, t in enumerate(["1 Bild wählen", "2 Verfahren", "3 Auf Blatt legen"]):
        x = 300 + i * 240; c = GR if i <= akt else (190, 198, 198)
        d.ellipse([x, 62, x + 30, 92], fill=c); d.text((x + 15, 77), str(i + 1), font=f(15, True), fill=(255, 255, 255), anchor="mm"); d.text((x + 40, 68), t[2:], font=f(16, i == akt), fill=TX if i == akt else MU)
        if i < 2: d.line([x + 175, 77, x + 230, 77], fill=c, width=3)
im, d = rahmen("Vorschlag A · Assistent", "A1: Schritt 1. Nur eine Aufgabe pro Bildschirm, großer Ablagebereich, zuletzt benutzte Bilder darunter."); schritte(d, 0)
d.rounded_rectangle([240, 120, 1040, 470], 16, fill=PAN, outline=(170, 180, 180), width=3)
d.text((640, 260), "Bild hierher ziehen oder klicken", font=f(26, True), fill=TX, anchor="mm"); d.text((640, 300), "JPG, PNG, SVG · Fotos und Strichzeichnungen", font=f(17), fill=MU, anchor="mm")
d.text((240, 495), "Zuletzt:", font=f(16, True), fill=TX)
for i in range(4): im.paste(img([0, 6, 3, 1][i], 150, 150), (240 + i * 170, 525))
knopf(d, 1040 - 120, 690, "Weiter", True, 120); bilder["zeichnen_A"] = [im]
im, d = rahmen("Vorschlag A · Assistent", "A2: Verfahren wird automatisch vorgeschlagen (Foto → Wellenlinien), zwei Alternativen daneben, Werte sofort sichtbar."); schritte(d, 1)
for i, (n, tag) in enumerate([(3, "Empfohlen für Fotos"), (4, "Alternative"), (6, "Für Strichbilder")]):
    x = 70 + i * 400; d.rounded_rectangle([x, 115, x + 370, 640], 12, fill=PAN, outline=GR if i == 0 else (200, 205, 205), width=4 if i == 0 else 2)
    d.text((x + 18, 128), MN[n - 1][3:], font=f(20, True), fill=TX); d.text((x + 18, 156), tag, font=f(14), fill=GR if i == 0 else MU)
    im.paste(img(n, 330, 300), (x + 20, 185)); werte(d, x + 24, 505, n)
knopf(d, 70, 690, "Zurück"); knopf(d, 1090, 690, "Weiter", True, 120); bilder["zeichnen_A"].append(im)
im, d = rahmen("Vorschlag A · Assistent", "A3: Blatt im Bett zeigen, Bild per Maus schieben/drehen, Knopf „Blatt mit Kamera ausrichten“, dann Zeichnen starten."); schritte(d, 2)
d.ellipse([90, 110, 650, 670], fill=(225, 230, 230), outline=(160, 168, 168), width=3); d.text((370, 680), "Bett Ø 440", font=f(13), fill=MU, anchor="ma")
blatt(im, d, 270, 175, 0.85, 3)
d.text((720, 130), "Platzierung", font=f(20, True), fill=TX)
for i, (k, s) in enumerate([("Größe", "180 × 240 mm"), ("Drehung", "0°"), ("Stift", "T5"), ("Papierhöhe", "wird vorher gemessen")]):
    d.text((720, 175 + i * 34), k, font=f(16), fill=MU); d.text((880, 175 + i * 34), s, font=f(16, True), fill=TX)
knopf(d, 720, 340, "Blatt mit Kamera ausrichten", w=300); knopf(d, 720, 390, "Auf Blatt einpassen", w=300)
knopf(d, 70, 690, "Zurück"); knopf(d, 1030, 690, "Zeichnen starten", True, 180); bilder["zeichnen_A"].append(im)
# ---- B eine Seite
def b_basis(akt, sub):
    im, d = rahmen("Vorschlag B · Eine Seite", sub)
    d.rectangle([0, 44, 300, H - 40], fill=PAN); d.text((20, 62), "Bild", font=f(18, True), fill=TX); im.paste(img(0, 260, 200), (20, 92))
    knopf(d, 20, 302, "Anderes Bild", w=260); d.text((20, 360), "Verfahren", font=f(18, True), fill=TX)
    for i in range(6):
        y = 390 + i * 44; sel = i + 1 == akt
        d.rounded_rectangle([20, y, 280, y + 38], 8, fill=(225, 240, 230) if sel else BG, outline=GR if sel else (210, 215, 215), width=2)
        d.text((34, y + 19), MN[i][3:], font=f(15, sel), fill=TX, anchor="lm"); d.text((268, y + 19), f"{V[MN[i]]['zeit_min']:.0f} min", font=f(13), fill=MU, anchor="rm")
    return im, d
im, d = b_basis(3, "B1: Alles auf einem Bildschirm: links Bild + Verfahren (mit Zeit), Mitte Bett mit Blatt, rechts Werte. Kein Weiter-Klicken.")
d.ellipse([340, 70, 940, 670], fill=(225, 230, 230), outline=(160, 168, 168), width=3); blatt(im, d, 540, 140, 0.95, 3)
d.text((980, 70), "Werte", font=f(18, True), fill=TX); werte(d, 980, 105, 3); knopf(d, 980, 690, "Zeichnen starten", True, 280); bilder["zeichnen_B"] = [im]
im, d = b_basis(6, "B2: Klick auf ein anderes Verfahren tauscht nur die Vorschau (Rechenzeit < 1 s), Werte rechts aktualisieren sich.")
d.ellipse([340, 70, 940, 670], fill=(225, 230, 230), outline=(160, 168, 168), width=3); blatt(im, d, 540, 140, 0.95, 6)
d.text((980, 70), "Werte", font=f(18, True), fill=TX); werte(d, 980, 105, 6)
d.text((980, 250), "Feinheit", font=f(16, True), fill=TX); d.line([980, 290, 1250, 290], fill=(190, 198, 198), width=6); d.line([980, 290, 1110, 290], fill=GR, width=6); d.ellipse([1100, 280, 1120, 300], fill=GR)
d.text((980, 320), "Linienabstand", font=f(16, True), fill=TX); d.line([980, 360, 1250, 360], fill=(190, 198, 198), width=6); d.line([980, 360, 1060, 360], fill=GR, width=6); d.ellipse([1050, 350, 1070, 370], fill=GR)
knopf(d, 980, 690, "Zeichnen starten", True, 280); bilder["zeichnen_B"].append(im)
im, d = b_basis(3, "B3: Vorher/Nachher-Schieber über dem Blatt: links Original, rechts Linien. So sieht Tom sofort, was verloren geht.")
d.rectangle([340, 70, 940, 670], fill=PAN, outline=(190, 198, 198)); a = img(0, 560, 560); b = img(3, 560, 560)
c = Image.new("RGB", (560, 560)); c.paste(a.crop((0, 0, 280, 560)), (0, 0)); c.paste(b.crop((280, 0, 560, 560)), (280, 0)); im.paste(c, (360, 90))
d.line([640, 80, 640, 660], fill=GR, width=4); d.ellipse([624, 354, 656, 386], fill=GR); d.text((640, 370), "⇆", font=f(18, True), fill=(255, 255, 255), anchor="mm")
d.text((980, 70), "Werte", font=f(18, True), fill=TX); werte(d, 980, 105, 3); knopf(d, 980, 690, "Zeichnen starten", True, 280); bilder["zeichnen_B"].append(im)
# ---- C Galerie
im, d = rahmen("Vorschlag C · Galerie", "C1: Nach dem Laden rechnet der Slicer alle 6 Verfahren (zusammen ~1,3 s) und zeigt sie als Galerie mit Zeit. Ein Klick wählt.")
for i in range(6):
    x = 40 + (i % 3) * 410; y = 64 + (i // 3) * 330; sel = i == 2
    d.rounded_rectangle([x, y, x + 390, y + 315], 12, fill=PAN, outline=GR if sel else (205, 210, 210), width=4 if sel else 2)
    im.paste(img(i + 1, 230, 230), (x + 12, y + 12)); d.text((x + 255, y + 20), MN[i][3:], font=f(15, True), fill=TX)
    v = V[MN[i]]; d.text((x + 255, y + 50), f"{v['zeit_min']:.0f} min", font=f(22, True), fill=GR); d.text((x + 255, y + 85), f"{v['striche']}× absetzen", font=f(13), fill=MU)
    if sel: d.rounded_rectangle([x + 255, y + 115, x + 378, y + 143], 6, fill=GR); d.text((x + 316, y + 129), "Empfohlen", font=f(13, True), fill=(255, 255, 255), anchor="mm")
bilder["zeichnen_C"] = [im]
im, d = rahmen("Vorschlag C · Galerie", "C2: Gewählte Kachel öffnet groß mit drei Reglern. Unten ein Streifen mit den anderen Verfahren zum schnellen Wechseln.")
d.rectangle([40, 60, 700, 580], fill=PAN, outline=(200, 205, 205)); im.paste(img(3, 620, 480), (60, 80))
d.text((740, 70), "Wellenlinien", font=f(24, True), fill=TX); werte(d, 740, 120, 3)
for i, k in enumerate(["Zeilen", "Wellenhöhe", "Kontrast"]):
    y = 270 + i * 70; d.text((740, y), k, font=f(16, True), fill=TX); d.line([740, y + 38, 1220, y + 38], fill=(190, 198, 198), width=6); xx = 740 + [260, 180, 330][i]; d.line([740, y + 38, xx, y + 38], fill=GR, width=6); d.ellipse([xx - 10, y + 28, xx + 10, y + 48], fill=GR)
for i in range(6): im.paste(img(i + 1, 110, 110), (40 + i * 125, 600)); d.rectangle([40 + i * 125, 600, 150 + i * 125, 710], outline=GR if i == 2 else (200, 205, 205), width=3)
knopf(d, 940, 670, "Weiter zum Blatt", True, 280); bilder["zeichnen_C"].append(im)
im, d = rahmen("Vorschlag C · Galerie", "C3: Kamerabild des Betts mit erkanntem Blatt (grüner Rahmen), Zeichnung liegt darüber. Twin zeigt dasselbe Blatt.")
d.rectangle([40, 60, 860, 700], fill=(70, 74, 76)); d.ellipse([90, 90, 810, 680], fill=(95, 100, 102))
d.polygon([(300, 170), (640, 200), (610, 640), (270, 610)], fill=(245, 245, 240)); d.line([(300, 170), (640, 200), (610, 640), (270, 610), (300, 170)], fill=(60, 220, 110), width=4)
t = img(3, 300, 400).rotate(-4, expand=True, fillcolor=(245, 245, 240)); im.paste(t, (305, 210))
d.text((60, 70), "K3 · Blatt erkannt: 4,2° gedreht, 12 mm verschoben", font=f(15, True), fill=(60, 220, 110))
d.text((900, 70), "Ausrichtung", font=f(20, True), fill=TX)
for i, (k, s) in enumerate([("Erkannt", "Ecken 4/4"), ("Drehung", "4,2°"), ("Versatz", "x +9 / y −8 mm"), ("Papierhöhe", "0,1 mm (Sonde)")]):
    d.text((900, 110 + i * 32), k, font=f(16), fill=MU); d.text((1050, 110 + i * 32), s, font=f(16, True), fill=TX)
knopf(d, 900, 260, "Neu erkennen", w=330); knopf(d, 900, 690, "Zeichnen starten", True, 330); bilder["zeichnen_C"].append(im)
for k, l in bilder.items():
    os.makedirs(os.path.join(OUT, k), exist_ok=True)
    for i, im in enumerate(l): im.save(os.path.join(OUT, k, f"{k}_{i+1}.png"))
print("ok", {k: len(v) for k, v in bilder.items()})
