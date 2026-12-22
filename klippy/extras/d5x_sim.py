# DTC simulation only: homing that survives short stalls of the PC around the virtual board
#
# Never load this on the real printer (it belongs in printer_sim.cfg only).
#
# 1. Time lapse: the homing watchdog runs on the simulated clock. At 100x its 20 s are only 0.2 s of the PC, so one
#    short stall ended the homing with "Communication timeout during homing". It cannot be made longer (the board
#    counts in 32 bits, about 42 s), so homing and probing moves run at most at max_factor.
# 2. Late steps: after a stall the virtual board runs its steps late. Klipper then assigns the end stop trigger to a
#    place where the carriage never was and the reference is off by millimetres, differently per tower. The virtual
#    board knows where its carriages really are (~/.dtc-sim/tower_steps), so the reference is taken from there.
#    (The board itself stops a carriage at its switch, see set_line in deploy/d5x/sim/gpio.c.)
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: GPL-3.0-or-later
import logging
import mmap
import os
import struct
import time

logger = logging.getLogger(__name__)

ZEIT_FILE = os.environ.get("D5X_ZEIT", "/dev/shm/d5x_zeit")
ZEIT_MAGIC = 0x5A524431
TOWER_FILE = os.path.expanduser("~/.dtc-sim/tower_steps")


def swap_factor(new, path=ZEIT_FILE):
    """Set the time lapse factor without a jump of the clock (same rule as zr_set in deploy/d5x/sim/zeitraffer.c).
    new(x) returns the new factor or None for no change. Returns the factor before, None without time lapse."""
    try:
        with open(path, "r+b") as f, mmap.mmap(f.fileno(), 32) as m:
            seq, magic, real0, virt0, x = struct.unpack_from("<IIddd", m, 0)
            if magic != ZEIT_MAGIC or seq & 1 or not x > 0.0:
                return None
            target = new(x)
            if target is None or target == x:
                return x
            # time.monotonic() of this process already is the virtual clock (LD_PRELOAD): real = real0 + (v - virt0) / x
            virt = time.monotonic()
            real = real0 + (virt - virt0) / x
            struct.pack_into("<I", m, 0, seq + 1)
            struct.pack_into("<ddd", m, 8, real, virt, float(target))
            struct.pack_into("<I", m, 0, seq + 2)
            return x
    except (OSError, ValueError, struct.error):
        return None


class D5XSim:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.max_factor = config.getfloat("max_factor", 10.0, minval=1.0)
        self.before = None  # factor to go back to after the homing move
        reg = self.printer.register_event_handler
        reg("homing:homing_move_begin", self._slow)
        reg("homing:homing_move_end", self._fast)
        reg("gcode:command_error", self._fast)
        reg("klippy:disconnect", self._fast)
        reg("homing:home_rails_end", self._true_reference)

    def _slow(self, *args):
        cap = self.max_factor
        x = swap_factor(lambda x: cap if x > cap else None)
        if x is not None and x > cap:
            self.before = x

    def _fast(self, *args):
        before, self.before = self.before, None
        if before is not None:
            # a factor chosen by the user during the move wins
            swap_factor(lambda x: before if x == self.max_factor else None)

    def _true_reference(self, homing_state, rails):
        if not homing_state.homing_successful or len(rails) != 3:
            return
        try:
            with open(TOWER_FILE, "rb") as f:
                below = struct.unpack("<3q", f.read(24))
        except (OSError, struct.error):
            return
        for rail, steps in zip(rails, below):
            s = rail.get_steppers()[0]
            z = (
                rail.get_homing_info().position_endstop
                - steps * s.get_step_dist()
            )
            off = z - s.get_commanded_position()
            if abs(off) > s.get_step_dist():
                logger.info(
                    "d5x_sim: %s corrected by %.3f mm (late steps),"
                    " carriage is %d steps below its switch",
                    s.get_name(),
                    off,
                    steps,
                )
                homing_state.set_stepper_adjustment(s.get_name(), off)


def load_config(config):
    return D5XSim(config)
