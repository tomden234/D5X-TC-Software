#!/bin/bash
# Ersatz fuer systemd "Restart=always, RestartSec=5" des Dienstes klipper
export HOME=/home/user/sim
cd $HOME/klipper
while true; do
  ../klippy-env/bin/python -m klippy $HOME/printer_data/config/printer.cfg -l $HOME/printer_data/logs/klippy.log -a $HOME/printer_data/comms/klippy.sock >> /home/user/logs/klippy_out.log 2>&1
  echo "$(date +%T) klippy beendet mit Code $?" >> /home/user/logs/klippy_loop.log
  sleep 5
done
