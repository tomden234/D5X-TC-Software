# Düsen-XY-Station – Spezifikation (Aufgabe 2.2, F1–F5) · DTC (5X)
Stand 2026-12-09. Skizze: `Station_Skizze.png`. Maße aus v15/fw18 (CAD-Basis nach `CAD_AUSWAHL.md`), **nicht im CAD geprüft** (CAD war nachts nicht erreichbar).

## Lage (eine gemeinsame Station, nur oben, F1 + Korrektur 09:46)
| Teil | x | y | z | Grund |
|---|---|---|---|---|
| Pin-Mitte | +225 | −225 | Oberkante 512 | 50 rechts der Düse T7 im Dock (x 175), 56,5 vor der Dockreihe (y −281,5) |
| Spule LDC1612 (Option E) | +225 | −195 | Oberfläche 512 | 30 vor dem Pin, gleiche Höhe |
| Düse beim Tasten | – | – | 511,5 | 0,5 unter Pin-Oberkante (`lower_z`) |

Warum rechts: Am linken Reihenende plant das Kamera-Paket die Kamera K4 (Bild 2). Erreichbarkeit nachgerechnet (fw18-Kinematik, Arme 540): Armwinkel am Pin 59,1°, an der Spule 54,1° (Grenze 68°, Docks 66°), höchster Wagen 1232 mm (Hub bis 1249), Kalico-Radius 288 bzw. 266 mm (print_radius 295). Unterhalb `cone_start_z` 530 → keine Kegel-Begrenzung.

## Aufbau
- **Ausleger** am Dockholm (rechtes Ende): Alu-Winkel 20×20×3 (Kaufteil), 2× M5 in Nutensteine, waagrecht nach vorn auf z 500. Muss steif sein (Ziel < 0,01 mm Federweg bei 2 N Tastkraft): Länge 120 mm → Winkel 20×20×3 reicht rechnerisch (Durchbiegung ~ 0,004 mm), Annahme.
- **Grundplatte** PA-CF gedruckt 75 × 60 × 8 mit Einschmelzmuttern; trägt Pin-Modul (Steckplatz) und Spulenhalter.
- **Pin-Modul (abnehmbar, Tom 09:45):** 40 × 30 × 14, Nudge-/Sexball-Bauart: gehärteter Zylinderstift Ø3 auf Sternplatte, die über 3 Stahlkugeln Ø3 auf 3 Kontaktflächen liegt (Öffner, in Reihe), Feder ~2 N. Jede seitliche oder senkrechte Berührung hebt eine Kugel ab → Kontakt offen. Befestigung: 2 Zentrierstifte Ø4 + 2× M3×10, Stecker JST-XH 2-pol. Abnehmen ohne Umbau der Station.
- **Spule (Option E, F4):** BIQU/BTT Eddy Duo (LDC1612 + RP2040, USB) im gedruckten Halter, Spulenfläche bündig z 512, nach oben. Nichts unten (Korrektur 09:46).
- Kabel: Pin → Kabelkanal Dockholm → Schrank (PROBE-Port), Eddy → USB-Hub.

## Ablauf (Klipper, `d5x_duesen_xy.cfg`)
1. Werkzeug am Kopf, retract 2 mm, Versatz nur Grundversatz, Düse über den Pin (mit gespeichertem Versatz vorgehalten), 3 mm darüber.
2. `TOOL_LOCATE_SENSOR`: Z antasten, dann 4 Tastungen (+X, −X, +Y, −Y) je 3 Proben, Median, zweite Runde um die neue Mitte.
3. `D5X_XY_EVAL`: Versatz = Düsenmitte − Pin-Lage. Abweichung zum gespeicherten Versatz (XY-Betrag): **< 0,05 ok · 0,05–0,15 korrigieren und speichern · > 0,15 nicht übernehmen, Pause (im Druck) + Meldung** (F3). Z nur anzeigen.
4. Auslöser (F2): jeder 10. Werkzeugwechsel (das gerade geholte Werkzeug, beim Wechsel ohnehin auf Dockhöhe), Druckstart (`NOZZLE_XY_CHECK T=<genutzte>` im PRINT_START), Kollision (Treiber-Alarm → Pause; RESUME referenziert neu und prüft alle 8).
5. Erst-Einmessen: `NOZZLE_XY_CHECK CALIBRATE=1` (T0 legt die Pin-Lage fest, dann T1…T7).

Geschätzte Dauer je Werkzeug am Pin: 15–25 s (2 Runden × 4 Seiten × 3 Proben bei 2 mm/s). Mit Spule (Prusa-Verfahren, 2 Achsen × 4 Durchgänge): ~8–10 s.

## Grenzen / Risiken
- Lage und Ausleger gegen Arme, Kopf, Werkzeuge T6/T7, Licht (Dockleiste 420) und Filamentweg im CAD prüfen (`modell15 pruef` + `arme16`).
- Eddy Duo: Betriebstemperatur laut Händler ≤ 60 °C. Kammer 55 °C, oben am Dock eher wärmer → Fühler „Kammer am Dock“ beobachten; ggf. nur Spule in der Kammer und Platine außen (Eddy Coil + I²C-Leitung, kürzer als 30 cm empfohlen).
- Heiße Düse im Druck (Tastung bei Drucktemperatur nach 10 Wechseln): Ausfließen kann den Kontakt verfälschen → retract 2 mm; außerhalb des Drucks mit 150 °C tasten (`probe_temp`).
