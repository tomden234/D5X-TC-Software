"""Simulation only (called by install.sh --sim): heaters and clock survive short stalls of the PC at high time lapse.

    patch_heizen.py <gpiocmds.c of the virtual board> <clocksync.py of klippy> <sched.c of the virtual board>

1. gpiocmds.c: a software PWM without a new value for 3 s (30 ms of the PC at 100x) ends. The real firmware shuts down
   there; the simulation only stopped the timer but still marked the pin as toggling, so every later value waited for a
   timer that never came: the bed stayed at 22 C with pwm=1.000. Now the pin goes off and the next value starts again.
2. clocksync.py: 32 bit clocks of the board were resolved against the last clock answer, which is wrong once that is
   43 s old (0.43 s of the PC at 100x): times jumped by 86 s ("Tried to set PWM target before last update"). Host and
   virtual board share one clock, so they are resolved against now: up to 5 s ahead, about 80 s old.
3. clocksync.py: klippy estimates the clock of the board from the travel time of its answers. 10 ms of the PC are 1 s
   at 100x, the estimate jumped by up to half a second ("Resetting prediction variance") and steps got a time before
   the last one ("Internal error in stepcompress"). With one shared clock the offset is a constant: it lies between
   the values for the moments of sending and receiving, and every answer can only narrow that range.
4. clocksync.py, second board (octopus, it drives the extruder): klippy keeps its print time in step by changing the
   assumed frequency over the next 4 s. When the motion planner is behind after a stall, that moved step times
   backwards ("Internal error in stepcompress", laptop 22.12. at 50x and 100x). Both virtual boards count from a whole
   second of the same clock, so their difference is a whole number of seconds: it is used as it is, frequency unchanged.
5. sched.c: a board that is seconds behind after a stall gets timers beyond its last one (about 43 s ahead of its own
   periodic timer). The list walk then ran off the end and the virtual board crashed with a segfault
   ("Got EOF when reading from device", "Lost communication with MCU"). Such a timer now goes in front of the last one.
"""

import sys


def replace(path, old, new):
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if new in s:
        return
    if s.count(old) != 1:
        sys.exit("patch_heizen: text not found in " + str(path))
    with open(path, "w", encoding="utf-8") as f:
        f.write(s.replace(old, new))


SYNC_OLD = """        # Calculate: est_print_time = main_sync.estimatated_print_time()
        ser_time, ser_clock, ser_freq = self.main_sync.clock_est
        main_mcu_freq = self.main_sync.mcu_freq
"""
SYNC_NEW = (
    """        # D5X simulation: constant offset of whole seconds (deploy/d5x/sim/patch_heizen.py)
        main, freq = self.main_sync, self.mcu_freq
        lo_m, hi_m = getattr(main, "d5x_offset", (None, None))
        lo_s, hi_s = getattr(self, "d5x_offset", (None, None))
        if lo_m is not None and lo_s is not None:
            low, high = (lo_m - hi_s) / freq, (hi_m - lo_s) / freq
            offset = getattr(self, "d5x_adj", None)
            if offset is None or not low - 0.01 <= offset <= high + 0.01:
                offset = self.d5x_adj = float(round(0.5 * (low + high)))
            self.clock_adj = (offset, freq)
            return self.clock_adj
"""
    + SYNC_OLD
)
PWM_NEW = """    if (move_queue_empty(&d->mq)) {
        d->flags &= DF_DEFAULT_ON;
        gpio_out_write(d->pin, d->flags);
        return SF_DONE;
    }
"""


def main(gpiocmds, clocksync, sched):
    replace(
        sched,
        """        if (timer_is_before(waketime, pos->waketime))
            break;
""",
        """        // D5X simulation: never past the last timer (deploy/d5x/sim/patch_heizen.py)
        if (timer_is_before(waketime, pos->waketime) || pos == &sentinel_timer)
            break;
""",
    )
    replace(clocksync, SYNC_OLD, SYNC_NEW)
    replace(
        gpiocmds,
        """    if (move_queue_empty(&d->mq))
        shutdown("Missed scheduling of next digital out event");
""",
        PWM_NEW,
    )
    replace(
        clocksync,
        """        clock_delta = (params["clock"] - last_clock) & 0xFFFFFFFF
        self.last_clock = clock = last_clock + clock_delta
""",
        """        self.last_clock = clock = self.clock32_to_clock64(params["clock"])
""",
    )
    replace(
        clocksync,
        """        receive_time = params["#receive_time"]
        half_rtt =""",
        """        receive_time = params["#receive_time"]
        # D5X simulation: one shared clock, constant offset (deploy/d5x/sim/patch_heizen.py)
        lo, hi = getattr(self, "d5x_offset", (-1e30, 1e30))
        lo = max(lo, clock - receive_time * self.mcu_freq)
        hi = min(hi, clock - sent_time * self.mcu_freq)
        self.d5x_offset = (lo, hi)
        self.time_avg = sent_time
        self.clock_avg = sent_time * self.mcu_freq + 0.5 * (lo + hi)
        self.clock_est = (sent_time, self.clock_avg, self.mcu_freq)
        self.serial.set_clock_est(
            self.mcu_freq, sent_time + TRANSMIT_EXTRA, int(self.clock_avg), clock
        )
        return
        half_rtt =""",
    )
    replace(
        clocksync,
        """        clock_diff = (clock32 - last_clock) & 0xFFFFFFFF
        clock_diff -= (clock_diff & 0x80000000) << 1
        return last_clock + clock_diff
""",
        """        if self.time_avg:
            last_clock = self.get_clock(self.reactor.monotonic())
        newest = last_clock + int(5.0 * self.mcu_freq)
        return newest - ((newest - clock32) & 0xFFFFFFFF)
""",
    )


if __name__ == "__main__":
    main(*sys.argv[1:4])
