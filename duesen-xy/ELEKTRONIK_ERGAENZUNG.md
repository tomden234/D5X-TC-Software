# Elektronik-Doku – Ergänzung Düsen-XY (Aufgabe 2.2) · in die Schaltschrank-/Belegungsdoku übernehmen

| Signal | Quelle | Ziel | Pin / Port | Klipper | Bemerkung |
|---|---|---|---|---|---|
| Kontakt-Pin (Öffner) | Pin-Modul, JST-XH 2-pol | Octopus Pro V1.1 **PROBE**-Port | **PB7** (Signal), GND | `[tools_calibrate] pin: ^PB7` | Pull-up intern; geschlossen = Ruhe. Jumper PROBE-Spannung auf 5 V, Kontakt ist passiv. |
| Treiber-Alarm Turm A/B/C | CL57T ALM+/ALM− (Optokoppler-Ausgang) | Octopus Pro Endstop-Eingänge | **PG11 / PG12 / PG13** (DIAG3–5) | `[gcode_button alarm_a/b/c] pin: ^!PG1x` | ALM− an GND, ALM+ an Signal. Polarität am Gerät prüfen (Öffner/Schließer je DIP). Belegung v15: Endstops → 3 Türme, Lichtschranke, Schublade, Türkontakt, 3 Alarme = 9 > 8 → Lichtschranke oder Schublade auf freien Pin (z. B. PG14/PG15, falls frei) oder über Erweiterung. |
| LDC1612-Spule (Option E) | BIQU/BTT Eddy Duo | Mini-PC über USB-Hub | USB (eigene MCU RP2040) | `[mcu eddy] serial: /dev/serial/by-id/usb-Klipper_rp2040_…` + `[d5x_eddy_xy]` | Firmware: Klipper/Kalico für RP2040 flashen (Teil 3). 5 V aus USB. Betriebstemperatur ≤ 60 °C (Händlerangabe). |

Kabelweg: Station → Kabelkanal am Dockholm → Seitenkanal rechts → Schrank (wie Dockleiste). Schirmung nicht nötig (Pin), USB-Leitung geschirmt, ≤ 3 m.
