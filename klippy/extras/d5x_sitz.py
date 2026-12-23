# DTC: readings of the INDX load cell for the seat check of a tool change (config/d5x/d5x_sitz.cfg)
#
# A macro could read printer.load_cell_probe only after M400: that empties the motion queue, and each stop costs
# about 0.6 s, several times per change. Here the head stands still for a moment (dwell) and the reading is taken at
# the end of it while the next moves are already queued.
#
#   DX_WAAGE_LESEN WAS=voll|leer|jetzt MS=250   stand still, read at the end
#   DX_WAAGE_WARTEN                             wait until every ordered reading is there
#
# Status: voll, leer, jetzt in grams and voll_ok ...: 1 reading, 0 no calibrated load cell, -1 calibrated, no value.
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: AGPL-3.0-or-later

NAMEN = ("voll", "leer", "jetzt")
VORHER = 0.02  # s before the end of the standstill
GEDULD = 5.0  # s without a reading: give up, "no value"


class D5XSitz:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        self.werte = dict.fromkeys(NAMEN, 0.0)
        self.ok = dict.fromkeys(NAMEN, 0)
        self.offen = set()
        self.gesagt = False
        self.gcode.register_command("DX_WAAGE_LESEN", self.cmd_lesen)
        self.gcode.register_command("DX_WAAGE_WARTEN", self.cmd_warten)

    def _waage(self, eventtime):
        w = self.printer.lookup_object("load_cell_probe", None)
        return w.get_status(eventtime) if w is not None else {}

    def cmd_lesen(self, gcmd):
        name = gcmd.get("WAS")
        if name not in NAMEN:
            raise gcmd.error("WAS=%s" % "|".join(NAMEN))
        self.offen.discard(name)
        if not self._waage(self.reactor.monotonic()).get("is_calibrated"):
            self.ok[name] = 0
            if not self.gesagt:
                self.gesagt = True
                self.gcode.respond_raw(
                    "!! DTC: Waage im Kopf nicht kalibriert, der Sitz der Werkzeuge"
                    " wird nicht geprueft (CALIBRATE_LOAD_CELL)"
                )
            return
        toolhead = self.printer.lookup_object("toolhead")
        toolhead.dwell(gcmd.get_float("MS", 250.0, minval=50.0) / 1000.0)
        ziel = toolhead.get_last_move_time() - VORHER
        mcu = self.printer.lookup_object("mcu")
        self.ok[name] = -1
        self.offen.add(name)

        def lesen(eventtime):
            fehlt = ziel - mcu.estimated_print_time(eventtime)
            if fehlt > 0.0:
                return eventtime + max(0.005, fehlt)
            g = self._waage(eventtime).get("force_g")
            if g is not None:
                self.werte[name], self.ok[name] = float(g), 1
            self.offen.discard(name)
            return self.reactor.NEVER

        self.reactor.register_timer(lesen, self.reactor.NOW)

    def cmd_warten(self, gcmd):
        if not self.offen:
            return
        toolhead = self.printer.lookup_object("toolhead")
        mcu = self.printer.lookup_object("mcu")
        now = self.reactor.monotonic()
        # without a flush the queued moves would wait for more moves and the reading would never come
        rest = toolhead.get_last_move_time() - mcu.estimated_print_time(now)
        ende = now + max(0.0, rest) + GEDULD
        while self.offen and now < ende and not self.printer.is_shutdown():
            now = self.reactor.pause(now + 0.01)
        self.offen.clear()

    def get_status(self, eventtime):
        res = dict(self.werte)
        res.update((n + "_ok", v) for n, v in self.ok.items())
        return res


def load_config(config):
    return D5XSitz(config)
