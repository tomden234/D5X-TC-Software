#!/bin/bash
# DTC: install Klipper (D5X fork), Moonraker and Mainsail on the printer PC.
# Same script for the real mini PC and for the simulation VM:
#   ./deploy/d5x/install.sh          real printer
#   ./deploy/d5x/install.sh --sim    virtual board, no hardware needed
# Run as the normal user (uses sudo). Needs internet. Can be run again.
set -euo pipefail

SIM=0
[ "${1:-}" = "--sim" ] && SIM=1
SRC="$(cd "$(dirname "$0")/../.." && pwd)"
ME="$(id -un)"
DATA="$HOME/printer_data"
# lines that only the simulation writes into klippy/clocksync.py
CLOCK_SIM='D5X simulation|queries_pending <= 400|new_freq = self\.mcu_freq'

sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git unzip curl rsync nginx \
    build-essential python3-venv python3-dev libffi-dev libncurses-dev libopenjp2-7 \
    libsodium-dev zlib1g-dev libjpeg-dev liblmdb-dev libcurl4-openssl-dev libssl-dev ffmpeg

# --- Klipper ---------------------------------------------------------------
if [ "$SRC" != "$HOME/klipper" ]; then
    rsync -a --exclude .git --exclude out --exclude .config "$SRC/" "$HOME/klipper/"
fi
[ -d "$HOME/klippy-env" ] || python3 -m venv "$HOME/klippy-env"
"$HOME/klippy-env/bin/pip" install -q -r "$HOME/klipper/scripts/klippy-requirements.txt"
mkdir -p "$DATA"/{config,logs,gcodes,comms,database}

# sim-reste-begin (test/d5x/test_install_sim_reste.py): real install on a PC that was installed with --sim before
if [ $SIM = 0 ]; then
    stamp="$(date +%Y%m%d-%H%M%S)"
    # the sim printer.cfg would keep talking to the virtual boards; its variables (station "taught", calibration day)
    # were measured on the virtual machine. Both are kept as a backup.
    if grep -qE "^serial:[[:space:]]*/tmp/klipper_sim_|^\[d5x_sim\]" "$DATA/config/printer.cfg" 2>/dev/null; then
        for f in printer.cfg d5x_variables.cfg; do
            [ ! -e "$DATA/config/$f" ] || mv "$DATA/config/$f" "$DATA/config/$f.sim-$stamp"
        done
        echo "Simulations-Konfiguration gesichert als *.sim-$stamp, printer.cfg bitte neu ausfuellen"
    fi
    # --sim run from ~/klipper itself changed the clock code of the host in place
    CS="$HOME/klipper/klippy/clocksync.py"
    if grep -qE "$CLOCK_SIM" "$CS"; then
        if [ -e "$CS.real" ]; then
            mv "$CS.real" "$CS"
        else
            git -C "$HOME/klipper" checkout -q -- klippy/clocksync.py || true
        fi
        if grep -qE "$CLOCK_SIM" "$CS"; then
            echo "FEHLER: $CS ist noch fuer die Simulation geaendert. Ordner ~/klipper neu kopieren." >&2
            exit 1
        fi
    fi
    UNITDIR="${UNITDIR:-/etc/systemd/system}"
    for board in kraken octopus; do
        if [ -e "$UNITDIR/sim-mcu-$board.service" ]; then
            sudo systemctl disable --now "sim-mcu-$board" >/dev/null 2>&1 || true
            sudo rm -f "$UNITDIR/sim-mcu-$board.service"
        fi
    done
fi
# sim-reste-end

# --- config: never overwrite a printer.cfg that was already filled in -------
cp "$HOME"/klipper/config/d5x/{d5x_macros,d5x_pen,d5x_filament,d5x_lights,d5x_station,d5x_calibrate,d5x_bremse,d5x_input_shaper,d5x_mesh,d5x_indx_probe,printer_v15}.cfg "$DATA/config/"
cp "$HOME"/klipper/config/d5x/head_hull_v15.json "$DATA/config/"
if [ $SIM = 1 ]; then
    cp "$HOME/klipper/deploy/d5x/config/printer_sim.cfg" "$DATA/config/printer.cfg"
elif [ ! -e "$DATA/config/printer.cfg" ]; then
    cp "$HOME/klipper/deploy/d5x/config/printer_drucker.cfg" "$DATA/config/printer.cfg"
fi

# --- Moonraker + Mainsail ---------------------------------------------------
[ -d "$HOME/moonraker" ] || git clone -q --depth 1 https://github.com/Arksine/moonraker.git "$HOME/moonraker"
[ -d "$HOME/moonraker-env" ] || python3 -m venv "$HOME/moonraker-env"
"$HOME/moonraker-env/bin/pip" install -q -r "$HOME/moonraker/scripts/moonraker-requirements.txt"
[ -e "$DATA/config/moonraker.conf" ] || cp "$HOME/klipper/deploy/d5x/config/moonraker.conf" "$DATA/config/"
# job-queue-begin (test/d5x/test_job_queue.py): an existing moonraker.conf is kept, so set the print queue in it
C="$DATA/config/moonraker.conf"
grep -q "^\[file_manager\]" "$C" || printf '\n[file_manager]\n' >> "$C"
grep -q "^\[job_queue\]" "$C" ||
    printf '\n# never start the next job by itself: the finished part is still on the plate\n[job_queue]\n' >> "$C"
set_option() {  # section, key, value: these three are forced, an old True would start onto the finished part
    local now
    now="$(awk -v s="[$1]" -v k="$2" '/^\[/ { in_s = index($0, s) == 1 }
        in_s && $0 ~ "^" k "[ \t]*[:=]" { sub(/^[^:=]*[:=][ \t]*/, ""); sub(/[ \t\r]*(#.*)?$/, ""); v = $0 }
        END { print v }' "$C")"
    [ "$now" = "$3" ] && return 0
    sed -i "/^\[$1\]/,/^\[/ { /^$2[[:space:]]*[:=]/d }" "$C"
    sed -i "/^\[$1\]/a $2: $3" "$C"
}
set_option file_manager queue_gcode_uploads True
set_option job_queue automatic_transition False
set_option job_queue load_on_startup False
# job-queue-end
# restzeit-begin (test/d5x/test_restzeit.py): remaining time from the measured speed and tool changes
cp "$HOME/klipper/moonraker/components/d5x_restzeit.py" "$HOME/moonraker/moonraker/components/"
grep -q "^\[d5x_restzeit\]" "$C" || printf '\n[d5x_restzeit]\n' >> "$C"
# restzeit-end
if [ ! -e "$HOME/mainsail/index.html" ]; then
    mkdir -p "$HOME/mainsail"
    curl -sSL -o /tmp/mainsail.zip https://github.com/mainsail-crew/mainsail/releases/latest/download/mainsail.zip
    unzip -oq /tmp/mainsail.zip -d "$HOME/mainsail"
fi
chmod o+x "$HOME"
# DTC (5X) interface on port 80, Mainsail stays on port 81
mkdir -p "$HOME/dtc-ui" && cp "$HOME"/klipper/deploy/d5x/ui/* "$HOME/dtc-ui/"
chmod o+x "$HOME"
sed "s|@HOME@|$HOME|g" "$HOME/klipper/deploy/d5x/nginx.conf" | sudo tee /etc/nginx/sites-available/mainsail >/dev/null
sudo ln -sf /etc/nginx/sites-available/mainsail /etc/nginx/sites-enabled/mainsail
sudo rm -f /etc/nginx/sites-enabled/default

service() {  # name, description, ExecStart, extra [Service] lines
    printf '[Unit]\nDescription=%s\nAfter=network.target\n\n[Service]\n%b\nExecStart=%s\nRestart=always\nRestartSec=5\n\n[Install]\nWantedBy=multi-user.target\n' \
        "$2" "$4" "$3" | sudo tee "/etc/systemd/system/$1.service" >/dev/null
}

# --- virtual board (simulation only) ---------------------------------------
UNITS="klipper moonraker"
if [ $SIM = 1 ]; then
    grep -q "^\[webcam K1" "$DATA/config/moonraker.conf" ||
        { echo; cat "$HOME/klipper/deploy/d5x/sim/webcam_zwilling.conf"; } >> "$DATA/config/moonraker.conf"
    B="$HOME/klipper-sim-mcu"
    # simulation only: station points "taught" with the CAD v21 Bau 7 values (nominal values of d5x_station.cfg)
    V="$DATA/config/d5x_variables.cfg"
    [ -e "$V" ] || echo '[Variables]' > "$V"
    # older installs carry the V15 values of this script: replace exactly those, keep taught ones
    if grep -q '^d5x_prime_x = -125.0$' "$V" && grep -q '^d5x_prime_y = -285.0$' "$V"; then
        sed -i -E '/^d5x_(prime|wipe_start|wipe_end)_[xyz] = /d' "$V"
    fi
    for kv in station_limit=100000 prime_x=-198.5 prime_y=-148.6 prime_z=23.0 wipe_start_x=-175.6 wipe_start_y=-172.3 \
              wipe_start_z=23.0 wipe_end_x=-158.9 wipe_end_y=-189.6 wipe_end_z=23.0; do
        grep -q "^d5x_${kv%=*} " "$V" || sed -i "/^\[Variables\]/a d5x_${kv%=*} = ${kv#*=}" "$V"
    done
    rsync -a --delete --exclude out "$HOME/klipper/" "$B/"
    cp "$B"/deploy/d5x/sim/{gpio,analog}.c "$B/src/linux/"
    echo "CONFIG_MACH_LINUX=y" > "$B/.config"
    echo 'CFLAGS_klipper.elf += -lm' >> "$B/src/linux/Makefile"
    # simulation only: a VM delivers timers late, do not shut down for that
    sed -i -E 's/(try_)?shutdown\("(Stepper too far in past|Timer too close|Rescheduled timer in the past)"\);/;/' \
        "$B/src/stepper.c" "$B/src/sched.c" "$B/src/linux/timer.c"
    # a late digital out event must stop its timer (just removing the check crashed the board on an empty queue)
    # (see patch_heizen.py; it also makes klippy's clock of the simulation survive a stall at 100x)
    CS="$HOME/klipper/klippy/clocksync.py"
    grep -qE "$CLOCK_SIM" "$CS" || cp -p "$CS" "$CS.real"    # a later real install puts it back
    sed -i 's/shutdown("Scheduled digital out event will exceed max_duration");/;/' "$B/src/gpiocmds.c"
    python3 "$(dirname "$0")/sim/patch_heizen.py" "$B/src/gpiocmds.c" "$HOME/klipper/klippy/clocksync.py" "$B/src/sched.c"
    # simulation only: the stalled VM runs moves late. Hold 58x more (move_count is 16 bit) than the host is told about,
    # otherwise the board stops with "Move queue overflow"
    sed -i 's/dynmem_pool\[20 \* 1024\]/dynmem_pool[4 * 1024 * 1024]/' "$B/src/generic/alloc.c"
    sed -i 's/alloc_chunks(move_item_size, 1024, &move_count)/alloc_chunks(move_item_size, 60000, \&move_count)/
            s/sched_is_shutdown(), move_count);/sched_is_shutdown(), move_count \/ 58);/' "$B/src/basecmd.c"
    # simulation only: a stalled VM answers late, tolerate 400 missed clock queries (about 400 s, 4 s of the PC at 100x) instead of 4
    sed -i 's/queries_pending <= 4$/queries_pending <= 400/' "$HOME/klipper/klippy/clocksync.py"
    # simulation only: host and virtual board share one clock, so the board frequency is exactly the nominal one
    # (the estimate jumps in a stalled VM and breaks the step generation: "Internal error in stepcompress")
    sed -i 's|new_freq = self.clock_covariance / self.time_variance|new_freq = self.mcu_freq|' "$HOME/klipper/klippy/clocksync.py"
    # simulation only: upstream linux timer.c multiplies in 32 bits; a timer more than 2.1 s away (after a VM stall)
    # armed the alarm wrongly and the virtual board stopped for good (temperatures frozen). 64-bit math fixes it.
    python3 "$(dirname "$0")/sim/patch_timer.py" "$B/src/linux/timer.c"
    make -C "$B" olddefconfig >/dev/null
    make -C "$B" -j2 >"$B/make.log" 2>&1 || { tail -30 "$B/make.log"; exit 1; }
    # simulation only: Zeitraffer, one clock for virtual boards and Klipper (Tom 21.12., Issue 43: 5x = only the time
    # 5x faster). The twin sets the factor through dtc_watch /instant/zeit; without the library everything is 1x.
    gcc -O2 -shared -fPIC -o "$B/out/zeitraffer.so" "$B/deploy/d5x/sim/zeitraffer.c" -ldl
    gcc -O2 -DZR_MAIN -o "$B/out/zeitraffer_set" "$B/deploy/d5x/sim/zeitraffer.c" -ldl
    ZR="\nEnvironment=LD_PRELOAD=$B/out/zeitraffer.so"
    for board in kraken octopus; do
        service "sim-mcu-$board" "DTC virtual board $board" \
            "$B/out/klipper.elf -I /tmp/klipper_sim_$board" \
            "User=$ME\nCPUSchedulingPolicy=rr\nCPUSchedulingPriority=5\nEnvironment=D5X_SIM_RIG=$B/deploy/d5x/sim/rig_$board.txt$ZR"
        UNITS="sim-mcu-$board $UNITS"
    done
fi

service klipper "Klipper (D5X)" \
    "$HOME/klippy-env/bin/python -m klippy $DATA/config/printer.cfg -l $DATA/logs/klippy.log -a $DATA/comms/klippy.sock" \
    "User=$ME\nWorkingDirectory=$HOME/klipper${ZR:-}"
service moonraker "Moonraker" \
    "$HOME/moonraker-env/bin/python $HOME/moonraker/moonraker/moonraker.py -d $DATA" \
    "User=$ME"

# --- watcher: camera fault detection, phone messages, time-lapse --------------
[ -d "$HOME/dtc-watch-env" ] || python3 -m venv "$HOME/dtc-watch-env"
"$HOME/dtc-watch-env/bin/pip" install -q onnxruntime numpy pillow cryptography segno
mkdir -p "$HOME/dtc-watch" "$DATA/zeitraffer"
cp "$HOME"/klipper/deploy/d5x/watch/*.py "$HOME/dtc-watch/"
# Obico failure detection model (obico-server, AGPL-3.0), 202 MB
if [ ! -e "$HOME/dtc-watch/model.onnx" ]; then
    curl -sSfL --retry 3 -o "$HOME/dtc-watch/model.part"         https://github.com/TheSpaghettiDetective/obico-server/releases/download/ml-models-2026-11-23/model-weights-5a6b1be1fa.onnx
    case "$(md5sum "$HOME/dtc-watch/model.part")" in 5a6b1be1fa*) ;; *) echo "Modell beschaedigt"; exit 1 ;; esac
    mv "$HOME/dtc-watch/model.part" "$HOME/dtc-watch/model.onnx"
fi
VIA=""
[ $SIM = 1 ] && VIA="\nEnvironment=DTC_CAM_VIA=10.0.2.2"      # cameras come from the PC around the VM
service dtc-watch "DTC watcher" "$HOME/dtc-watch-env/bin/python $HOME/dtc-watch/dtc_watch.py" "User=$ME\nNice=15\nCPUSchedulingPolicy=idle$VIA"      # Klipper always first
UNITS="$UNITS dtc-watch"
# simulation: the virtual boards live on the same PC, so the detection gets a CPU of its own (VM with 4 CPUs)
if [ $SIM = 1 ] && [ "$(nproc)" -ge 4 ]; then
    sudo mkdir -p /etc/systemd/system/dtc-watch.service.d
    echo -e '[Service]
CPUAffinity=3' | sudo tee /etc/systemd/system/dtc-watch.service.d/cpu.conf >/dev/null
fi

# Moonraker may restart services and the computer (otherwise it shows PolicyKit warnings)
"$HOME/moonraker/scripts/set-policykit-rules.sh" >/dev/null
sudo mkdir -p /etc/systemd/system/moonraker.service.d
printf '[Service]\nSupplementaryGroups=moonraker-admin\n' | sudo tee /etc/systemd/system/moonraker.service.d/dtc.conf >/dev/null
# DTC look for Mainsail (files in the .theme folder of the config)
mkdir -p "$DATA/config/.theme"
cp -n "$HOME"/klipper/deploy/d5x/theme/* "$DATA/config/.theme/"

sudo systemctl daemon-reload
sudo systemctl enable $UNITS nginx >/dev/null 2>&1
sudo systemctl restart $UNITS nginx
echo "fertig: Mainsail auf http://$(hostname -I | awk '{print $1}')/"
