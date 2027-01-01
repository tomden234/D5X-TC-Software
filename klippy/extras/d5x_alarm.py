# DTC (5X): alarm outputs of the three tower drivers, stop the printer at once
#
# Copyright (C) 2026  D5X-TC project (Hendrik Schuster, Tom Denner)
#
# This file may be distributed under the terms of the GNU GPLv3 license.
#
# A gcode_button would wait behind the running G-code (a long wait for a
# temperature, a dwell). One stopped tower of a delta must not wait: the
# shutdown is called from the button callback itself.

import logging
import shlex

TOWERS = ("a", "b", "c")


class D5XAlarm:
    def __init__(self, config):
        self.printer = config.get_printer()
        buttons = self.printer.load_object(config, "buttons")
        for tower in TOWERS:
            buttons.register_buttons(
                [config.get("pin_" + tower)], self._callback(tower)
            )

    def _callback(self, tower):
        def handle(eventtime, state):
            if state:
                self._stop(eventtime, tower.upper())

        return handle

    def _print_state(self, eventtime):
        stats = self.printer.lookup_object("print_stats").get_status(eventtime)
        if stats["state"] not in ("printing", "paused"):
            return ()
        card = self.printer.lookup_object("virtual_sdcard")
        move = self.printer.lookup_object("gcode_move")
        kin = self.printer.lookup_object("d5x_kinematics")
        return (
            ("dx_ausfall_datei", stats["filename"]),
            (
                "dx_ausfall_position",
                card.get_status(eventtime)["file_position"],
            ),
            (
                "dx_ausfall_z",
                round(move.get_status(eventtime)["gcode_position"].z, 3),
            ),
            ("dx_ausfall_werkzeug", int(kin.get_status(eventtime)["tool"])),
        )

    def _save(self, values):
        # the registered command, not a G-code script: it must not wait in the
        # queue. The values belong into the line, Klipper reads them from there.
        gcode = self.printer.lookup_object("gcode")
        save = gcode.ready_gcode_handlers["SAVE_VARIABLE"]
        for name, value in values:
            line = "SAVE_VARIABLE VARIABLE=%s VALUE=%s" % (
                name,
                shlex.quote(repr(value)),
            )
            save(gcode.create_gcode_command("SAVE_VARIABLE", line, {}))

    def _stop(self, eventtime, tower):
        if self.printer.is_shutdown():
            return
        # read the state first, stop, then write the file: the stop does not
        # wait for the disk
        values = ()
        try:
            values = self._print_state(eventtime)
        except Exception:
            logging.exception("d5x_alarm: could not read the print state")
        self.printer.invoke_shutdown(
            "DTC: Treiber-Alarm Turm %s. Not-Halt." % tower
        )
        try:
            self._save(values)
        except Exception:
            logging.exception("d5x_alarm: could not save the print state")


def load_config(config):
    return D5XAlarm(config)
