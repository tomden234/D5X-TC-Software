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


# ======================================================================================================================
# Toleranzen und Störungen des Phantom-Druckers (04: alles ANNAHMEN, geschätzt, nicht gemessen).
# Zweck: Der Twin soll nicht zu perfekt laufen. Die Werte unten sind vorsichtige Schätzungen für einen Selbstbau mit
# Kugelgewindetrieb/Spindel, Aluminiumprofilen und Klemm-Werkzeugwechsel. Mit ersten echten Messungen ersetzen.
# ======================================================================================================================
import math
import os

import numpy as np

TOL = {
    # 1 Kalibrierung / Endschalter / Tastung
    "endstop_sigma_mm": 0.008,        # Wiederholbarkeit eines mechanischen Tasters je Antastung
    "endstop_hyst_mm": 0.02,          # Schaltpunktunterschied je nach Anfahrrichtung
    "tower_sigma_mm": 0.03,           # Turm-Referenz: Streuung der Einzelantastung (Montage, Biegung)
    "tower_spread_ok_mm": 0.10,       # größter Unterschied der drei Türme, ab dem die Referenz als schlecht gilt
    "probe_sigma_mm": 0.010,          # Düse setzt auf dem Bett auf (Kontaktfühler)
    "probe_outlier_p": 0.02,          # Wahrscheinlichkeit einer Fehlantastung (Schmutz, Faden an der Düse)
    "probe_outlier_mm": 0.15,         # Größe einer Fehlantastung
    "bed_warp_mm": 0.12,              # Wölbung der Druckplatte (kalt), Mitte gegen Rand
    "bed_warp_hot_extra_mm": 0.08,    # zusätzliche Wölbung bei 100 K über Raumtemperatur
    "mesh_noise_mm": 0.012,           # Rauschen je Netzpunkt
    "tool_offset_sigma_mm": 0.012,    # Messwiederholbarkeit des Werkzeugversatzes (X, Y; Z mal 0,7)
    "tool_offset_outlier_p": 0.03,    # Fehlmessung des Werkzeugversatzes
    "tool_offset_outlier_mm": 0.20,
    "tool_offset_drift_mm_per_k": 0.003,   # Versatz wandert mit der Düsentemperatur (kalt gemessen, heiß gedruckt)
    # 2 Werkzeugwechsel
    "tc_repeat_sigma_mm": 0.015,      # Lagestreuung nach dem Andocken (Konen, Magnete, Spiel)
    "tc_wear_mm_per_1000": 0.004,     # Zusatzstreuung je 1000 Wechsel (Verschleiß)
    "tc_clamp_fail_p": 0.012,         # Klemmung greift im ersten Versuch nicht (Schmutz, Faden, Kantung)
    "tc_retry_s": (2.0, 5.0),         # Dauer eines Wiederholversuchs
    "tc_max_retries": 3,
    "tc_hard_fail_p": 0.25,           # Chance je Wiederholversuch NICHT zu klemmen, wenn der erste Versuch schon fehlschlug
    "tc_extra_s": (0.0, 1.2),         # zusätzliche Wechselzeit (Einrasten, Beruhigen)
    # 3 Mechanik
    "stiffness_n_per_mm": 900.0,      # Steifigkeit Werkzeugkopf an der Düse (Turm, Wagen, Werkzeugdock)
    "alpha_al": 23e-6,                # 1/K, Aluminium
    "tower_height_mm": 520.0,         # Länge der Aluprofil-Türme, die sich ausdehnen
    "frame_warm_k_per_chamber_k": 0.45,   # Rahmen folgt der Kammertemperatur zu 45 %
    "frame_tau_s": 1800.0,            # Zeitkonstante, mit der sich der Rahmen erwärmt
    "resonance_hz": 38.0,             # Eigenfrequenz Kopf auf dem Turm
    "resonance_zeta": 0.06,           # Dämpfung
    "ringing_mm_at_resonance": 0.35,  # Wellenamplitude an der Düse bei Anregung genau auf Resonanz und 3000 mm/s²
    # 4 Heizen
    "nozzle_zeta": 0.75,              # Dämpfung der Regelung -> Überschwingen ca. 3 %
    "bed_zeta": 0.9,
    "hold_ripple_nozzle_k": 0.35,     # Regelschwingen im Halten (± K)
    "hold_ripple_nozzle_s": 14.0,
    "hold_ripple_bed_k": 0.5,
    "hold_ripple_bed_s": 70.0,
    "sensor_noise_nozzle_k": 0.18,    # Fühlerrauschen (1 Sigma)
    "sensor_noise_bed_k": 0.08,
    "sensor_offset_k": 1.5,           # Fühlerfehler je Heizer (fest, einmal gewürfelt, ± gleichverteilt) - Anzeige gegen Wahrheit
    "draft_w_per_k": 0.06,            # Zugluft: Zusatzkühlung in Bruchteil von (T - Raum) je Sekunde, mit Lüfter/Tür offen größer
    "draft_fan_factor": 2.5,          # Bauteillüfter an
    # 5 Extrusion
    "filament_d_nominal_mm": 1.75,
    "filament_d_sigma_mm": 0.025,     # Durchmesserstreuung Spule gegen Spule
    "filament_d_ripple_mm": 0.015,    # Durchmesserschwankung entlang der Spule
    "wet_p": 0.20,                    # Anteil feuchter Spulen
    "wet_flow_loss": 0.05,            # feuchte Spule fördert bis 5 % weniger (Blasen, Dampf), mit Knacken und Fäden
    "pa_true_s": 0.045,               # echte Pressure-Advance-Zeit des Hotends
    "pa_set_error_s": 0.020,          # Fehler der eingestellten PA-Zeit (± gleichverteilt)
    "flow_cal_sigma": 0.015,          # Fehler der Durchflusskalibrierung (Extrusionsfaktor)
}

RNG_SEED_ENV = "D5X_REALISM_SEED"
_UNSET = object()


class Machine:
    """Würfelt und hält die Toleranzen des einen Phantom-Druckers. mode ideal = keine Störungen (alter Zustand)."""

    def __init__(self, seed: int | None = None, mode: str | None = None):
        env = os.environ.get("D5X_REALISM", "")
        self.mode = mode or ("ideal" if env == "ideal" else "realistic")
        s = seed if seed is not None else (int(os.environ[RNG_SEED_ENV]) if os.environ.get(RNG_SEED_ENV) else None)
        self.rng = np.random.default_rng(s)
        self.seed = s
        self._fixed = np.random.default_rng(self.rng.integers(1 << 31))     # feste Eigenschaften dieses einen Druckers
        self.tc_count = 0
        self.tc_log: list[dict] = []
        self.tc_fail = 0
        self.sensor_off: dict[str, float] = {}
        self.spools: dict[int, dict] = {}
        self.frame_k = 0.0
        self.pa_set_s = TOL["pa_true_s"]
        if self.mode == "realistic":
            self.pa_set_s = max(0.0, TOL["pa_true_s"] + self._fixed.uniform(-1, 1) * TOL["pa_set_error_s"])
            self.flow_factor_err = float(self._fixed.normal(0.0, TOL["flow_cal_sigma"]))
        else:
            self.flow_factor_err = 0.0
        self.heater_state: dict[str, dict] = {}

    @property
    def on(self) -> bool:
        return self.mode == "realistic"

    def set_mode(self, mode: str):
        if mode in ("ideal", "realistic"):
            self.mode = mode

    # ---------------------------------------------------------------- 1 Kalibrierung / Taster / Netz
    def endstop(self, approach: int = 1) -> float:
        """Eine Antastung eines Tasters: Streuung plus Richtungsunterschied (mm Abweichung vom wahren Schaltpunkt)."""
        if not self.on:
            return 0.0
        return float(self.rng.normal(0.0, TOL["endstop_sigma_mm"]) + approach * TOL["endstop_hyst_mm"] / 2)

    def tower_touch(self) -> float:
        if not self.on:
            return float(self.rng.normal(0.0, 0.03))
        return float(self.rng.normal(0.0, TOL["tower_sigma_mm"]) + self.endstop())

    def probe(self) -> float:
        """Düse setzt auf dem Bett auf. Selten Fehlantastung."""
        if not self.on:
            return float(self.rng.normal(0.0, 0.01))
        v = float(self.rng.normal(0.0, TOL["probe_sigma_mm"]))
        if self.rng.random() < TOL["probe_outlier_p"]:
            v += float(self.rng.choice([-1, 1]) * TOL["probe_outlier_mm"])
        return v

    def bed_mesh(self, n: int = 37, bed_k: float = 0.0, radius: float = 150.0) -> dict:
        """Netz: schüsselförmige Wölbung (fest je Drucker, wächst mit der Bettwärme), Kippung, Rauschen je Punkt."""
        if not self.on:
            return {"min_mm": round(float(-0.12 + self.rng.normal(0, 0.01)), 3), "max_mm": round(float(0.14 + self.rng.normal(0, 0.01)), 3), "points": n}
        warp = TOL["bed_warp_mm"] * (0.6 + 0.8 * self._fixed.random()) + TOL["bed_warp_hot_extra_mm"] * max(bed_k, 0.0) / 100.0
        tilt = self._fixed.normal(0.0, 0.04, 2)
        ang = np.linspace(0, 2 * np.pi * 4, n, endpoint=False)
        rr = np.sqrt(np.linspace(0.0, 1.0, n))
        x, y = rr * np.cos(ang), rr * np.sin(ang)
        z = warp * (x * x + y * y - 0.5) + tilt[0] * x + tilt[1] * y + self.rng.normal(0.0, TOL["mesh_noise_mm"], n)
        return {"min_mm": round(float(z.min()), 3), "max_mm": round(float(z.max()), 3), "points": n,
                "range_mm": round(float(z.max() - z.min()), 3), "warp_mm": round(float(warp), 3)}

    def tool_offset(self, true, tool_temp: float = 25.0) -> tuple[np.ndarray, bool]:
        """Gemessener Werkzeugversatz (X, Y, Z mm) und ob die Messung ein Ausreißer war. Kalt gemessen, heiß gedruckt (Drift)."""
        true = np.asarray(true, float)
        if not self.on:
            return true + self.rng.normal(0.0, 0.004, 3), False
        sig = TOL["tool_offset_sigma_mm"] * np.array([1.0, 1.0, 0.7])
        v = true + self.rng.normal(0.0, sig)
        bad = bool(self.rng.random() < TOL["tool_offset_outlier_p"])
        if bad:
            v = v + self.rng.choice([-1, 1], 3) * TOL["tool_offset_outlier_mm"] * self.rng.uniform(0.4, 1.0, 3)
        return v, bad

    def tool_offset_drift(self, tool_temp: float) -> float:
        """Z-Drift (mm) des Versatzes, wenn die Düse heiß ist gegenüber der kalt gemessenen."""
        if not self.on:
            return 0.0
        return float(TOL["tool_offset_drift_mm_per_k"] * max(tool_temp - 25.0, 0.0) / 10.0)

    # ---------------------------------------------------------------- 2 Werkzeugwechsel
    def toolchange(self, tool: int) -> dict:
        """Ein Werkzeugwechsel: Wiederholversuche, Zusatzzeit, Lagestreuung. Hält NIE mitten im Wechsel an; ein hartes
        Scheitern wird erst nach dem Wechsel gemeldet (failed=True)."""
        self.tc_count += 1
        out = {"tool": tool, "n": self.tc_count, "retries": 0, "extra_s": 0.0, "err_mm": [0.0, 0.0, 0.0], "failed": False}
        if not self.on:
            return out
        r = self.rng
        sig = TOL["tc_repeat_sigma_mm"] + TOL["tc_wear_mm_per_1000"] * self.tc_count / 1000.0
        out["err_mm"] = [round(float(v), 4) for v in r.normal(0.0, [sig, sig, sig * 0.6])]
        out["extra_s"] = float(r.uniform(*TOL["tc_extra_s"]))
        if r.random() < TOL["tc_clamp_fail_p"]:
            n = 1
            while n < TOL["tc_max_retries"] and r.random() < TOL["tc_hard_fail_p"]:
                n += 1
            out["retries"] = n
            out["extra_s"] += float(sum(r.uniform(*TOL["tc_retry_s"]) for _ in range(n)))
            out["failed"] = n >= TOL["tc_max_retries"] and r.random() < TOL["tc_hard_fail_p"]
            self.tc_fail += int(out["failed"])
        self.tc_log.append(out)
        del self.tc_log[:-50]
        return out

    # ---------------------------------------------------------------- 3 Mechanik
    def mechanics(self, accel: float = 3000.0, speed: float = 100.0, chamber_k: float = 0.0, z_mm: float = 0.0, dt_s: float = 0.0,
                  tool_force_n: float = 0.0, freq_hz: float | None = None) -> dict:
        """Fehler der Düsenlage durch Elastizität, Wärmeausdehnung und Resonanz (mm). Ideal: alles 0."""
        if not self.on:
            return {"deflect_mm": 0.0, "thermal_mm": 0.0, "ringing_mm": 0.0, "frame_k": 0.0, "total_mm": 0.0}
        if dt_s:
            target = TOL["frame_warm_k_per_chamber_k"] * chamber_k
            self.frame_k += (target - self.frame_k) * (1.0 - math.exp(-dt_s / TOL["frame_tau_s"]))
        mass_kg = 0.8                                        # Kopf mit Werkzeug (Annahme)
        force = mass_kg * accel / 1000.0 + tool_force_n      # N (Trägheit + Extrusionsdruck)
        deflect = force / TOL["stiffness_n_per_mm"] * (1.0 + z_mm / 500.0)      # höher am Turm = weicher
        thermal = TOL["alpha_al"] * TOL["tower_height_mm"] * self.frame_k
        f = freq_hz if freq_hz is not None else speed / 4.0       # Anregung: Vorschub / (typisch 4 mm Strukturgröße) in Hz
        w, w0, z = f, TOL["resonance_hz"], TOL["resonance_zeta"]
        gain = 1.0 / math.sqrt((1 - (w / w0) ** 2) ** 2 + (2 * z * w / w0) ** 2) * (2 * z)     # 1 auf Resonanz
        ring = TOL["ringing_mm_at_resonance"] * gain * min(accel / 3000.0, 2.0)
        return {"deflect_mm": round(deflect, 4), "thermal_mm": round(thermal, 4), "ringing_mm": round(ring, 4), "frame_k": round(self.frame_k, 3),
                "total_mm": round(math.hypot(deflect, thermal) + ring, 4), "excite_hz": round(f, 1)}

    # ---------------------------------------------------------------- 4 Heizen
    def heater_off(self, name: str) -> float:
        if name not in self.sensor_off:
            self.sensor_off[name] = float(self._fixed.uniform(-1, 1) * TOL["sensor_offset_k"]) if self.on else 0.0
        return self.sensor_off[name]

    def heat_step(self, name: str, true_t: float, target: float, amb: float, tau: float, dt: float, fan: float = 0.0, door_open: bool = False) -> tuple[float, float]:
        """Ein Zeitschritt eines Heizers: zweiter Ordnung (Überschwingen), Zugluft, Regelschwingen im Halten.
        Gibt (wahre Temperatur, angezeigte Temperatur) zurück. dt in Simulationssekunden."""
        if not self.on:
            goal = max(target, amb)
            k = 1.0 - math.exp(-dt / tau)
            t = true_t + (goal - true_t) * k
            return t, t
        st = self.heater_state.setdefault(name, {"v": 0.0, "i": 0.0, "ph": float(self._fixed.uniform(0, 6.283)), "clock": 0.0})
        is_bed = "bed" in name or "chamber" in name
        zeta = TOL["bed_zeta"] if is_bed else TOL["nozzle_zeta"]
        wn = 1.0 / (tau * 0.62)
        draft = TOL["draft_w_per_k"] / 1000.0 * (1.0 + (TOL["draft_fan_factor"] - 1.0) * fan + (1.5 if door_open else 0.0)) * (0.2 if is_bed else 1.0)
        # 1.1 (12-09) Fühler: Klipper regelt auf den Fühlerwert, nicht auf die wahre Temperatur. Der feste Fühlerfehler
        # verschiebt die wahre Temperatur, die Anzeige läuft aufs Soll. Vorher lag die Anzeige um bis zu 1,5 K neben dem
        # Soll, M190 (Toleranz 1 K) bzw. M109 wartete dann ewig und der Testdruck hing.
        goal = max(target - self.heater_off(name), amb) if target > 0 else amb
        t, v, integ = true_t, st["v"], st["i"]
        ki = 0.12 * wn ** 3                                  # Integralanteil: gleicht Zugluft im Halten aus
        n = max(1, min(400, int(dt / max(0.05 * tau, 0.05)) + 1))
        h = dt / n
        for _ in range(n):
            if abs(goal - t) < 40.0 or target <= 0:
                integ = integ + (goal - t) * h if target > 0 else 0.0
            a = wn * wn * (goal - t) + ki * integ - 2.0 * zeta * wn * v - draft * (t - amb)
            v += a * h
            t += v * h
        st["v"], st["i"] = v, integ
        st["clock"] += dt
        rip = 0.0
        if target > 0 and abs(goal - t) < 2.0:
            amp, per = (TOL["hold_ripple_bed_k"], TOL["hold_ripple_bed_s"]) if is_bed else (TOL["hold_ripple_nozzle_k"], TOL["hold_ripple_nozzle_s"])
            rip = amp * math.sin(2 * math.pi * st["clock"] / per + st["ph"])
        noise = float(self.rng.normal(0.0, TOL["sensor_noise_bed_k"] if is_bed else TOL["sensor_noise_nozzle_k"]))
        return t, t + rip + noise + self.heater_off(name)

    # ---------------------------------------------------------------- 5 Extrusion
    def spool(self, tool: int) -> dict:
        """Eigenschaften der Spule am Werkzeug: Durchmesser, Feuchte (fest je Spule)."""
        if tool not in self.spools:
            if self.on:
                wet = bool(self._fixed.random() < TOL["wet_p"])
                self.spools[tool] = {"d_mm": round(float(TOL["filament_d_nominal_mm"] + self._fixed.normal(0.0, TOL["filament_d_sigma_mm"])), 3),
                                     "wet": wet, "wetness": round(float(self._fixed.uniform(0.3, 1.0)), 2) if wet else 0.0}
            else:
                self.spools[tool] = {"d_mm": TOL["filament_d_nominal_mm"], "wet": False, "wetness": 0.0}
        return self.spools[tool]

    def extrusion(self, tool: int, e_mm_per_s: float = 0.0, accel_e: float = 0.0, pos_mm: float = 0.0) -> dict:
        """Wirkliche Förderung gegen die gewünschte: Durchmesser (Fläche), Feuchte, Pressure-Advance-Fehler.
        flow = tatsächlicher/gewünschter Durchfluss (1,0 = genau)."""
        sp = self.spool(tool)
        if not self.on:
            return {"flow": 1.0, "pa_error_s": 0.0, "d_mm": sp["d_mm"], "wet": False, "corner_mm3": 0.0}
        n = TOL["filament_d_nominal_mm"]
        d = sp["d_mm"] + TOL["filament_d_ripple_mm"] * math.sin(pos_mm / 180.0 + 0.7 * tool)
        flow = (d / n) ** 2 * (1.0 + self.flow_factor_err) * (1.0 - TOL["wet_flow_loss"] * sp["wetness"])
        pa_err = self.pa_set_s - TOL["pa_true_s"]
        corner = pa_err * e_mm_per_s * (math.pi * n * n / 4.0)          # mm³ zu viel (PA zu groß) bzw. zu wenig in der Ecke
        return {"flow": round(flow, 4), "pa_error_s": round(pa_err, 4), "d_mm": round(d, 3), "wet": sp["wet"], "corner_mm3": round(corner, 3),
                "pops": bool(sp["wet"] and self.rng.random() < 0.15 * sp["wetness"])}

    def table(self) -> dict:
        return {"mode": self.mode, "seed": self.seed, "tol": {k: v for k, v in TOL.items()}, "toolchanges": self.tc_count, "toolchange_failures": self.tc_fail,
                "last_toolchanges": self.tc_log[-5:], "spools": {str(k): v for k, v in self.spools.items()}, "pa_set_s": round(self.pa_set_s, 4),
                "sensor_offset_k": {k: round(v, 2) for k, v in self.sensor_off.items()}, "assumed": True}
