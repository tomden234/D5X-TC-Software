#!/bin/bash
# Nur Simulation: dieselben Aenderungen an der virtuellen Platine und an Klippers Uhr wie in
# deploy/d5x/install.sh --sim (Zweig klipper). Mehrfach ausfuehrbar.
#   sim_patches.sh <klipper-sim-mcu> <klipper>
set -euo pipefail
B=$1; K=$2; Q=$(cd "$(dirname "$0")" && pwd)
grep -q -- '-lm' "$B/src/linux/Makefile" || echo 'CFLAGS_klipper.elf += -lm' >> "$B/src/linux/Makefile"
# eine VM liefert Timer zu spaet: dafuer nicht abschalten
sed -i -E 's/(try_)?shutdown\("(Stepper too far in past|Timer too close|Rescheduled timer in the past)"\);/;/' \
    "$B/src/stepper.c" "$B/src/sched.c" "$B/src/linux/timer.c"
sed -i 's/shutdown("Missed scheduling of next digital out event");/return SF_DONE;/
        s/shutdown("Scheduled digital out event will exceed max_duration");/;/' "$B/src/gpiocmds.c"
sed -i 's/dynmem_pool\[20 \* 1024\]/dynmem_pool[1024 * 1024]/' "$B/src/generic/alloc.c"
sed -i 's/alloc_chunks(move_item_size, 1024, &move_count)/alloc_chunks(move_item_size, 16384, \&move_count)/
        s/sched_is_shutdown(), move_count);/sched_is_shutdown(), move_count \/ 16);/' "$B/src/basecmd.c"
sed -i 's/queries_pending <= 4$/queries_pending <= 40/' "$K/klippy/clocksync.py"
sed -i 's|new_freq = self.clock_covariance / self.time_variance|new_freq = self.mcu_freq|' "$K/klippy/clocksync.py"
# Timer mehr als 2,1 s entfernt (nach einem Haenger): die Platine blieb fuer immer stehen, Temperaturen eingefroren
python3 "$Q/patch_timer.py" "$B/src/linux/timer.c"
