#!/bin/bash
# wie tools/sim_neustart.ps1: Klipper stoppen, beide Platinen neu, Klipper starten
export HOME=/home/user/sim; H=$HOME; L=/home/user/logs
pkill -f klippy_loop.sh; pkill -f "klippy $H/printer_data"; pkill -f klipper.elf; sleep 1
cd $H
python3 klipper-sim-mcu/deploy/d5x/sim/make_rig.py klipper-sim-mcu/deploy/d5x/sim/rig_kraken.txt printer_data/d5x_lastpos.json /tmp/rig_kraken_live.txt
D5X_SIM_RIG=$H/klipper-sim-mcu/deploy/d5x/sim/rig_octopus.txt setsid nohup chrt -r 5 klipper-sim-mcu/out/klipper.elf -I /tmp/klipper_sim_octopus > $L/mcu_octopus.log 2>&1 &
D5X_SIM_RIG=/tmp/rig_kraken_live.txt setsid nohup chrt -r 5 klipper-sim-mcu/out/klipper.elf -I /tmp/klipper_sim_kraken > $L/mcu_kraken.log 2>&1 &
sleep 3
setsid nohup /home/user/simrun/klippy_loop.sh > /dev/null 2>&1 &
for i in $(seq 1 40); do sleep 2; s=$(curl -s -m 3 localhost:7125/printer/info | grep -o '"state":"[a-z]*"'); [ "$s" = '"state":"ready"' ] && { echo "bereit nach $((i*2)) s"; exit 0; }; done
echo "nicht bereit: $s"; exit 1
