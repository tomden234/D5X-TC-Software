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

    def _save_state(self, eventtime):
        stats = self.printer.lookup_object("print_stats").get_status(eventtime)
        if stats["state"] not in ("printing", "paused"):
            return
        card = self.printer.lookup_object("virtual_sdcard")
        move = self.printer.lookup_object("gcode_move")
        kin = self.printer.lookup_object("d5x_kinematics")
        values = (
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
        # the registered command, not a G-code line: file names may hold quotes
        gcode = self.printer.lookup_object("gcode")
        save = gcode.ready_gcode_handlers["SAVE_VARIABLE"]
        for name, value in values:
            params = {"VARIABLE": name, "VALUE": repr(value)}
            line = "SAVE_VARIABLE VARIABLE=" + name
            save(gcode.create_gcode_command("SAVE_VARIABLE", line, params))

    def _stop(self, eventtime, tower):
        if self.printer.is_shutdown():
            return
        message = "DTC: Treiber-Alarm Turm %s. Not-Halt." % tower
        try:
            self._save_state(eventtime)
        except Exception:
            logging.exception("d5x_alarm: could not save the print state")
        self.printer.invoke_shutdown(message)


def load_config(config):
    return D5XAlarm(config)
