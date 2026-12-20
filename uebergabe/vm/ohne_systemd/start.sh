#!/bin/bash
# Startet die DTC-Simulation ohne systemd (Cloud-Container): 2 virtuelle Platinen, Klipper, Moonraker, Watcher, nginx.
export HOME=/home/user/sim
H=$HOME; L=/home/user/logs; mkdir -p $L
cd $H
python3 klipper-sim-mcu/deploy/d5x/sim/make_rig.py klipper-sim-mcu/deploy/d5x/sim/rig_kraken.txt printer_data/d5x_lastpos.json /tmp/rig_kraken_live.txt
D5X_SIM_RIG=$H/klipper-sim-mcu/deploy/d5x/sim/rig_octopus.txt setsid nohup klipper-sim-mcu/out/klipper.elf -I /tmp/klipper_sim_octopus > $L/mcu_octopus.log 2>&1 &
echo $! > /home/user/simrun/octopus.pid
D5X_SIM_RIG=/tmp/rig_kraken_live.txt setsid nohup klipper-sim-mcu/out/klipper.elf -I /tmp/klipper_sim_kraken > $L/mcu_kraken.log 2>&1 &
echo $! > /home/user/simrun/kraken.pid
sleep 1
(cd klipper && setsid nohup ../klippy-env/bin/python -m klippy $H/printer_data/config/printer.cfg -l $H/printer_data/logs/klippy.log -a $H/printer_data/comms/klippy.sock > $L/klippy_out.log 2>&1 & echo $! > /home/user/simrun/klippy.pid)
setsid nohup moonraker-env/bin/python moonraker/moonraker/moonraker.py -d $H/printer_data > $L/moonraker_out.log 2>&1 &
echo $! > /home/user/simrun/moonraker.pid
setsid nohup dtc-watch-env/bin/python dtc-watch/dtc_watch.py > $L/dtc_watch.log 2>&1 &
echo $! > /home/user/simrun/watch.pid
nginx -c /home/user/simrun/nginx.conf
