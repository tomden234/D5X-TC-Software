Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

# Zeitraffer: 5× = eine Uhr für alles (nur Simulation)

**Ergebnis:** Bei 5× läuft die ganze Simulation (virtuelle Platinen, Klipper, Heizmodell, PID, Bewegung) auf einer Uhr, die 5-mal schneller geht. Die Heizkurve über Sim-Zeit ist bei 1×, 5× und 20× deckungsgleich (Bild).

- Weg: `zeitraffer.so` (LD_PRELOAD) verzerrt CLOCK_MONOTONIC für MCU-Prozesse und klippy. Faktor in `/dev/shm/d5x_zeit`, gesetzt über dtc_watch `POST /instant/zeit?x=5` (Twin macht das bei Tempo 5).
- Kein M220-Tempo, kein Heizfaktor mehr. Echte PID und echte Firmware unverändert; nur `install.sh --sim` baut und setzt das.
- Messung Cloud-Sim, M109 S220 aus kalt: 1× 106 s echt, 5× 28,7 s, 20× 5,0 s; 0 PWM-/Timer-Fehler.
- „Alles überspringen“: springt in PRINT_START zum ersten Werkzeugwechsel, im Druck zum nächsten. Vor dem ersten Extrudieren wartet Klipper auf die Düse (Soll − 2 °C), Heizen/Reinigen startet nicht neu. skip_e2e.py bei 5×: 2 Sprünge, Düse 219,6–220,4 °C über 240 s, kein Fehler.
- Neu einspielen: `deploy/d5x/install.sh --sim` (setzt LD_PRELOAD in die Dienste).
