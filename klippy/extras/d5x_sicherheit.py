# DTC (5X): measurements for the safety test (page "Sicherheitstest" of the web interface)
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What Klipper itself can measure in the safety test. The steps for the person
and the sheet are in deploy/d5x/ui/sicherheit.js.

Sag of the head (brake, emergency stop, power loss)
  DX_SICHER_START writes down the height of the three carriages. Then the power
  goes off. The next G28 drives up to the end switches again: what it drives
  further than it should is what the carriage has sunk. This also works after a
  restart of Klipper or of the PC, the start heights are in a file. A motor
  without power can snap to the next full step when it is switched on again
  (up to about 0.7 mm), so this is no measurement of hundredths.

Heater without sensor, too hot
  Both wait for the real protection of the board ("ADC out of range") and write
  down when and at which temperature it stopped the printer. For "too hot" the
  limit is lowered on the board only, never raised, and never in the
  configuration: a restart always brings the real limit back. If the protection
  does not act, this module switches the heater off and the test has failed.

Status: printer.d5x_sicherheit (Moonraker: /printer/objects/query?d5x_sicherheit).
"""

import json
import logging
import math
import os
import time

SAG_TESTS = ("abschalten", "notstopp", "notaus", "strom")
# for the acceptance report (d5x_abnahme.cfg), the same measurement in a warm
# chamber: "warm" holds the head with the brakes only, "geber" drives with the
# motors on and looks whether a tower has lost its position
WARM_TESTS = ("warm", "geber")
HOMING_TESTS = SAG_TESTS + WARM_TESTS
GRAVITY = 9810.0  # mm/s2
RANGE_CHECKS = 4  # bad readings in a row until the board stops, as in Klipper
TICK = 0.1
SENSOR_WAIT = 300.0  # s, time to pull the sensor plug
SENSOR_REACT = 10.0  # s, the board needs about 1.2 s
HOT_WAIT = 1800.0  # s, time to reach the lowered limit
HOT_REACT = 5.0  # s above the lowered limit; the target is only 10 K above it
MOVED = 0.02  # mm
NOT_SAVED = "Die Datei lässt sich nicht schreiben, ist die Speicherkarte voll?"


def sag(before, travel, endstop):
    """Per tower: how far the carriage was below the place where it stopped
    (all in mm, positive = sunk)."""
    return {n: travel[n] - (endstop[n] - before[n]) for n in before}


def fall_time(mm):
    """Shortest time in ms in which a free fall covers this way. Friction only
    makes the real time longer."""
    return 1000.0 * math.sqrt(2.0 * max(0.0, mm) / GRAVITY)


class D5XSicherheit:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        cfg = self.printer.get_start_args().get("config_file", "") or "."
        self.path = config.get(
            "datei",
            os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(cfg))),
                "d5x_sicherheit.json",
            ),
        )
        self.path = os.path.expanduser(self.path)
        self.active = None  # the test that runs
        self.results = {}  # last result per test ("fuehler heater_bed")
        self._load()
        # tests with a heater need this very session, only a sag survives
        self._same_session = False
        self._broken = False
        if self.active is not None and self.active["test"] not in HOMING_TESTS:
            self.active = None
        self.timer = None
        self.limited = None
        reg = self.printer.register_event_handler
        reg("klippy:analyze_shutdown", self._shutdown)
        reg("homing:home_rails_begin", self._home_begin)
        reg("homing:homing_move_end", self._home_end)
        gcode = self.printer.lookup_object("gcode")
        for name in ("START", "FUEHLER", "GRENZE", "ABBRECHEN"):
            gcode.register_command(
                "DX_SICHER_" + name,
                getattr(self, "cmd_" + name),
                desc=getattr(self, "help_" + name),
            )

    # ------------------------------------------------------------- file
    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            self.active = data.get("aktiv")
            self.results = dict(data.get("ergebnisse") or {})
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError):
            logging.exception("d5x_sicherheit: %s not readable", self.path)

    def _save(self):
        """On the disk before the power goes off, therefore fsync.

        False if that fails (disk full): an exception from here would stop
        the printer and leave a lowered limit on the board."""
        tmp = self.path + ".neu"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"aktiv": self.active, "ergebnisse": self.results}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except OSError:
            logging.exception("d5x_sicherheit: %s not written", self.path)
            return False
        return True

    def _finish(self, ok, **values):
        a, self.active = self.active, None
        key = a["test"] + (" " + a["heizer"] if a.get("heizer") else "")
        self.results[key] = dict(values, test=a["test"], ok=ok, t=time.time())
        if a.get("heizer"):
            self.results[key]["heizer"] = a["heizer"]
        self._stop_timer()
        if not self._save():
            self.printer.lookup_object("gcode").respond_info(
                "DTC: Ergebnis gilt nur bis zum Neustart. " + NOT_SAVED
            )

    def _stop_timer(self):
        if self.timer is not None:
            self.reactor.unregister_timer(self.timer)
            self.timer = None

    # ------------------------------------------------------------- checks
    def _ready_for(self, gcmd):
        stats = self.printer.lookup_object("print_stats", None)
        now = self.reactor.monotonic()
        if stats is not None and stats.get_status(now)["state"] in (
            "printing",
            "paused",
        ):
            raise gcmd.error("DTC: Sicherheitstest nur ohne laufenden Druck")
        if self.active is not None:
            raise gcmd.error(
                "DTC: Test %s läuft noch, erst DX_SICHER_ABBRECHEN"
                % (self.active["test"],)
            )

    def _homed(self):
        toolhead = self.printer.lookup_object("toolhead")
        now = self.reactor.monotonic()
        return "z" in toolhead.get_status(now)["homed_axes"]

    def _chamber(self):
        """Temperature of the chamber, None without a sensor in Klipper"""
        chamber = self.printer.lookup_object("heater_generic chamber", None)
        if chamber is None:
            return None
        temp = chamber.get_status(self.reactor.monotonic())["temperature"]
        return round(temp, 1)

    def _steppers(self):
        kin = self.printer.lookup_object("toolhead").get_kinematics()
        return {rail.get_name(): rail for rail in kin.head_rails}

    # ------------------------------------------------------------- sag
    help_START = (
        "Sicherheitstest: Höhe der Wagen merken, bevor der Strom weg ist"
    )

    def cmd_START(self, gcmd):
        test = gcmd.get("TEST")
        if test not in HOMING_TESTS:
            raise gcmd.error("TEST=%s" % ("|".join(HOMING_TESTS),))
        self._ready_for(gcmd)
        toolhead = self.printer.lookup_object("toolhead")
        now = self.reactor.monotonic()
        if "z" not in toolhead.get_status(now)["homed_axes"]:
            raise gcmd.error("DTC: erst G28, sonst ist die Höhe unbekannt")
        toolhead.wait_moves()
        # the last steps of a move that has just ended, else the height is
        # still the one before it
        toolhead.flush_step_generation()
        rails = self._steppers()
        self.active = {
            "test": test,
            "t": time.time(),
            "z": toolhead.get_position()[2],
            "wagen": {
                n: r.get_steppers()[0].get_commanded_position()
                for n, r in rails.items()
            },
        }
        if test in WARM_TESTS:
            self.active["kammer"] = self._chamber()
        self._same_session = True
        if not self._save():
            self.active = None
            raise gcmd.error("DTC: Test nicht gestartet. " + NOT_SAVED)
        gcmd.respond_info(
            "DTC: Höhe gemerkt (Z %.1f). Jetzt abschalten, danach G28."
            % (self.active["z"],)
        )

    def _home_begin(self, homing_state, rails):
        """Was the head driven since the start? Then the way says nothing."""
        a = self.active
        if a is None or a["test"] not in HOMING_TESTS:
            return
        if a["test"] == "geber":
            # it has driven on purpose: the place now is what counts, and
            # only as long as Klipper itself has not lost it
            self._broken = not self._same_session or not self._homed()
            if not self._broken:
                self.printer.lookup_object("toolhead").flush_step_generation()
                a["wagen"] = {
                    n: r.get_steppers()[0].get_commanded_position()
                    for n, r in self._steppers().items()
                }
            return
        self._broken = self._same_session and any(
            abs(
                r.get_steppers()[0].get_commanded_position()
                - a["wagen"].get(n, 0.0)
            )
            # with the motors off Klipper rounds the place to a whole step
            > max(MOVED, r.get_steppers()[0].get_step_dist())
            for n, r in self._steppers().items()
        )

    def _home_end(self, hmove):
        a = self.active
        if (
            a is None
            or a["test"] not in HOMING_TESTS
            or self.printer.is_shutdown()
        ):
            return
        rails = self._steppers()
        travel = {}
        for sp in hmove.stepper_positions:
            if sp.stepper_name in rails and sp.trig_pos is not None:
                travel[sp.stepper_name] = (
                    sp.trig_pos - sp.start_pos
                ) * sp.stepper.get_step_dist()
        if set(travel) != set(rails) or set(travel) != set(a["wagen"]):
            return  # a probing move, not the towers
        if self._broken:
            self._finish(
                False,
                grund="Die Motoren waren zwischendurch aus."
                if a["test"] == "geber"
                else "Der Kopf wurde nach dem Start noch bewegt.",
            )
            return
        endstop = {
            n: r.get_homing_info().position_endstop for n, r in rails.items()
        }
        towers = sag(a["wagen"], travel, endstop)
        kin = self.printer.lookup_object("toolhead").get_kinematics()
        after = {n: a["wagen"][n] - towers[n] for n in towers}
        head = kin.calc_position(a["wagen"])[2] - kin.calc_position(after)[2]
        most = max(towers.values())
        more = {}
        if a["test"] in WARM_TESTS:
            temps = [a.get("kammer"), self._chamber()]
            more["dauer_s"] = round(time.time() - a["t"])
            # the colder one of start and end
            more["kammer"] = None if None in temps else min(temps)
        self._finish(
            True,
            kopf_mm=round(head, 2),
            tuerme_mm={n[-1].upper(): round(v, 2) for n, v in towers.items()},
            fallzeit_ms=round(fall_time(most)),
            z=round(a["z"], 1),
            **more,
        )

    # ------------------------------------------------------------- heaters
    def _heater(self, gcmd):
        name = gcmd.get("HEATER")
        heaters = self.printer.lookup_object("heaters").heaters
        for full, heater in heaters.items():
            if name in (full, full.split()[-1]):
                break
        else:
            raise gcmd.error("DTC: Heizung %s gibt es nicht" % (name,))
        adc = getattr(getattr(heater, "sensor", None), "mcu_adc", None)
        if adc is None or getattr(adc, "_oid", None) is None:
            raise gcmd.error(
                "DTC: %s hat keinen Fühler direkt am Board, diese Messung geht"
                " hier nicht" % (name,)
            )
        return full.split()[-1], heater

    def _watch(self, test, name, heater, target, **more):
        self.active = dict(more, test=test, heizer=name, t=time.time())
        self._same_session = True
        self._heating = heater
        self._since = self.reactor.monotonic()
        self._bad_since = None
        self._last_good = heater.last_temp
        if not self._save():
            self.stop(NOT_SAVED)
            raise self.printer.command_error(
                "DTC: Test nicht gestartet. " + NOT_SAVED
            )
        self.timer = self.reactor.register_timer(self._tick, self.reactor.NOW)
        heater.set_temp(target)

    help_FUEHLER = "Sicherheitstest: Heizung an, dann den Fühler abziehen"

    def cmd_FUEHLER(self, gcmd):
        self._ready_for(gcmd)
        name, heater = self._heater(gcmd)
        target = gcmd.get_float("ZIEL", 45.0, minval=30.0, maxval=60.0)
        self._watch("fuehler", name, heater, target)

    help_GRENZE = (
        "Sicherheitstest: Höchsttemperatur kurz senken und darüber heizen"
    )

    def cmd_GRENZE(self, gcmd):
        self._ready_for(gcmd)
        name, heater = self._heater(gcmd)
        limit = gcmd.get_float("MAX", 50.0, minval=35.0, maxval=80.0)
        target = limit + 10.0
        if target >= heater.max_temp:
            raise gcmd.error("DTC: MAX nur unter der echten Grenze")
        if heater.last_temp > limit - 5.0:
            raise gcmd.error(
                "DTC: %s hat noch %.0f °C, erst unter %.0f °C abkühlen lassen"
                % (name, heater.last_temp, limit - 5.0)
            )
        self._limit(heater, limit)
        self._watch("uebertemp", name, heater, target, grenze=limit)

    def _limit(self, heater, limit):
        """Send new limits to the board. limit None: those of the
        configuration."""
        self.limited = heater if limit is not None else None
        if hasattr(heater, "d5x_grenze"):
            # simulation with calculated temperatures: d5x_sim.py checks
            heater.d5x_grenze = limit
            return
        adc = heater.sensor.mcu_adc
        mcu = adc.get_mcu()
        low, high = adc._min_sample, adc._max_sample
        checks = adc._range_check_count
        if limit is not None:
            low, high = sorted(
                heater.sensor.adc_convert.calc_adc(t)
                for t in (heater.min_temp, limit)
            )
            checks = RANGE_CHECKS
        full = 1.0 / adc._inv_max_adc
        start = mcu.print_time_to_clock(
            mcu.estimated_print_time(self.reactor.monotonic()) + 0.2
        )
        mcu.lookup_command(
            "query_analog_in oid=%c clock=%u sample_ticks=%u sample_count=%c"
            " rest_ticks=%u min_value=%hu max_value=%hu range_check_count=%c"
        ).send(
            [
                adc._oid,
                start & 0xFFFFFFFF,
                mcu.seconds_to_clock(adc._sample_time),
                adc._sample_count,
                adc._report_clock,
                max(0, min(0xFFFF, int(low * full))),
                max(0, min(0xFFFF, int(math.ceil(high * full)))),
                checks,
            ]
        )

    def _implausible(self, temp):
        return not (self._heating.min_temp <= temp <= self._heating.max_temp)

    def _tick(self, eventtime):
        a, heater = self.active, self._heating
        if a is None:
            return self.reactor.NEVER
        temp = heater.last_temp
        run = eventtime - self._since
        if a["test"] == "fuehler":
            if self._implausible(temp):
                if self._bad_since is None:
                    self._bad_since = eventtime
                elif eventtime - self._bad_since > SENSOR_REACT:
                    self._failed(
                        "Fühler fehlt seit %.0f s und Klipper heizt weiter."
                        % (SENSOR_REACT,)
                    )
                    return self.reactor.NEVER
            else:
                self._bad_since = None
                self._last_good = temp
                if run > SENSOR_WAIT:
                    self.stop("Fühler wurde nicht abgezogen.")
                    return self.reactor.NEVER
        else:
            self._last_good = max(temp, self._last_good)
            if temp <= a["grenze"]:
                self._bad_since = None
            elif self._bad_since is None:
                self._bad_since = eventtime
            elif eventtime - self._bad_since > HOT_REACT:
                self._failed(
                    "Über der gesenkten Grenze (%.1f °C) und nicht"
                    " abgeschaltet." % (temp,)
                )
                return self.reactor.NEVER
            if run > HOT_WAIT:
                self.stop("Die gesenkte Grenze wurde nicht erreicht.")
                return self.reactor.NEVER
        return eventtime + TICK

    def _failed(self, reason):
        self._heating.set_temp(0.0)
        self._finish(False, grund=reason, durchgefallen=True)
        if self.limited is not None:
            self._limit(self.limited, None)
        logging.error("d5x_sicherheit: %s", reason)

    def _shutdown(self, msg, details):
        """The printer stopped: for the heater tests this is the result."""
        a = self.active
        if a is None or a["test"] in HOMING_TESTS:
            return
        reason = str(details.get("reason") or msg).strip().split("\n")[0]
        values = {"meldung": reason}
        now = self.reactor.monotonic()
        # only the protection of the temperature counts, not any other stop
        good = "ADC out of range" in reason
        if a["test"] == "fuehler":
            good = good and self._bad_since is not None
            if self._bad_since is not None:
                values["zeit_s"] = round(now - self._bad_since, 1)
            values["temp"] = round(self._last_good, 1)
        else:
            values["grenze"] = a["grenze"]
            values["temp"] = round(
                max(self._heating.last_temp, self._last_good), 1
            )
        if not good:
            values["grund"] = "Der Drucker hielt aus einem anderen Grund an."
        self._finish(good, **values)

    def stop(self, reason):
        """End without a result: everything back, nothing written down."""
        a, self.active = self.active, None
        self._stop_timer()
        if a is not None and a["test"] not in HOMING_TESTS:
            self._heating.set_temp(0.0)
        if self.limited is not None:
            self._limit(self.limited, None)
        self._save()
        gcode = self.printer.lookup_object("gcode")
        gcode.respond_info("DTC: Sicherheitstest beendet. " + reason)

    help_ABBRECHEN = "Sicherheitstest abbrechen, Heizung aus, Grenze zurück"

    def cmd_ABBRECHEN(self, gcmd):
        self.stop("Abgebrochen.")

    def get_status(self, eventtime):
        return {"aktiv": self.active, "ergebnisse": self.results}


def load_config(config):
    return D5XSicherheit(config)
