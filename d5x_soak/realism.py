# SPDX-License-Identifier: AGPL-3.0-or-later
"""Annahmen für die realistische Fehlererkennung (alles ANNAHMEN, keine Messwerte).

Warum das nötig ist: Der Twin spielt den Fehler selbst ein und würfelt dann pro Sekunde, ob ein Sensor ihn bemerkt.
Über 20 bis 60 Sekunden Wachstum summiert sich auch eine kleine Wahrscheinlichkeit zu fast 100 %. Echte Sensoren haben
dazu Blindstellen (Verdeckung, schlechtes Licht, Fehler, den der Sensor gar nicht sehen kann), brauchen Zeit zum
Bestätigen, melden Fehler, die es nicht gibt, und die Reaktion selbst kann ausfallen.

coverage     Anteil der Fälle, in denen der Sensor diesen Fehler überhaupt sehen kann (einmal je Fall und Sensor ausgewürfelt)
latency      mittlere Bestätigungszeit in Sekunden, bevor aus dem Treffer eine Meldung wird (0,5- bis 1,8-fach gestreut)
false_per_h  Fehlalarme je Betriebsstunde und Sensor (Druck läuft)
Alle Werte zuerst vorsichtig schätzen, dann mit den ersten echten Läufen ersetzen (siehe Prüfliste).
"""
from __future__ import annotations

ASSUMED = {
    "cam_ai": (0.65, 12.0, 0.50), "cam_health": (0.90, 10.0, 0.10), "thermistor": (0.98, 3.0, 0.02),
    "tmc_stall": (0.80, 2.0, 0.30), "accel": (0.75, 2.0, 0.20), "filament_sensor": (0.90, 5.0, 0.30),
    "flow_sensor": (0.75, 8.0, 0.20), "toolchange_sensor": (0.90, 2.0, 0.10), "load_cell": (0.85, 1.0, 0.30),
    "endstop": (0.95, 1.0, 0.05), "motion_time": (0.85, 10.0, 0.05), "fan_tach": (0.95, 5.0, 0.05),
    "power_monitor": (0.95, 1.0, 0.02), "door": (0.99, 0.0, 0.05), "host": (0.90, 20.0, 0.10),
}
REACT_FAIL = 0.03          # Annahme: die ausgelöste Reaktion geht verloren (Bus, Host, Firmware-Fehler)
OPERATOR_S = 60.0          # Annahme: so lange liegt ein Fehlalarm-Stopp, bis jemand ihn quittiert (Simulationssekunden)


def coverage(sensor: str) -> float:
    return ASSUMED.get(sensor, (0.9, 5.0, 0.1))[0]


def latency(sensor: str) -> float:
    return ASSUMED.get(sensor, (0.9, 5.0, 0.1))[1]


def false_rate(sensor: str) -> float:
    return ASSUMED.get(sensor, (0.9, 5.0, 0.1))[2]


def table() -> dict:
    return {k: {"coverage": v[0], "latency_s": v[1], "false_per_h": v[2]} for k, v in ASSUMED.items()} | \
           {"_react_fail": REACT_FAIL, "_operator_s": OPERATOR_S}
