#!/bin/bash
# Baut die DTC-Simulation in einer frischen Ubuntu-24.04-VM (Benutzer vagrant) nach. Am 19.12. in einem Ubuntu-24.04-Container (ohne systemd, siehe ohne_systemd/) nachgebaut; in einer frischen VM NICHT getestet.
# Aufruf in der VM:  bash setup.sh   (erwartet daneben: diesen Ordner und kalico.tgz)
set -euo pipefail
H=/home/vagrant; Q=$(cd "$(dirname "$0")" && pwd); cd $H
sudo apt-get update
sudo apt-get install -y python3-venv python3-dev build-essential libffi-dev libncurses-dev libsodium-dev libjpeg-dev zlib1g-dev liblmdb-dev nginx git unzip curl

mkdir -p klipper printer_data/{config,logs,comms,gcodes,zeitraffer}
tar xzf "$Q/kalico.tgz" -C klipper
tar xzf "$Q/vm-code.tgz" -C $H            # Stand aus Toms VM darueber
find klipper dtc-ui dtc-watch -name '*.py' -exec sed -i 's/\r$//' {} +

for e in klippy moonraker dtc-watch; do
  python3 -m venv $e-env; $e-env/bin/pip install -r "$Q/pip-$e-env.txt"
done
# cffi 1.15.1 stuerzt unter Python 3.12 bei jedem FIRMWARE_RESTART ab (Fatal Python error: PyGILState_Release)
klippy-env/bin/pip install cffi==1.17.1
python3 "$Q/sim/heat_endpoint.py" dtc-watch/dtc_watch.py   # /instant/heat fuer "Aufheizen ueberspringen" ohne SSH
git clone https://github.com/Arksine/moonraker.git && git -C moonraker checkout 73e8d79
mkdir -p mainsail && curl -fL -o /tmp/mainsail.zip https://github.com/mainsail-crew/mainsail/releases/download/v2.19.0/mainsail.zip && unzip -oq /tmp/mainsail.zip -d mainsail

# zwei virtuelle Platinen
cp -r klipper klipper-sim-mcu
mkdir -p klipper-sim-mcu/deploy/d5x/sim
cp "$Q"/sim/{make_rig.py,rig_kraken.txt,rig_octopus.txt} klipper-sim-mcu/deploy/d5x/sim/
cp "$Q"/sim/{analog.c,gpio.c} klipper-sim-mcu/src/linux/
cp "$Q"/sim/sim-mcu.config klipper-sim-mcu/.config
# Nur Simulation: dieselben Aenderungen wie deploy/d5x/install.sh --sim (fehlten hier: -lm, kein Abschalten bei
# spaeten Timern, 64-Bit-Timer, groessere Warteschlange, Uhr). Ohne sie: Bau bricht ab bzw. "Stepper too far in past".
bash "$Q/sim/sim_patches.sh" "$H/klipper-sim-mcu" "$H/klipper"
make -C klipper-sim-mcu olddefconfig && make -C klipper-sim-mcu -j"$(nproc)"

cp "$Q"/config/* printer_data/config/
cp klipper/config/d5x/head_hull_v15.json printer_data/config/   # fehlte: Klipper startet sonst mit Fehler
sudo cp -r "$Q"/systemd/* /etc/systemd/system/
sudo cp "$Q"/nginx-mainsail /etc/nginx/sites-available/mainsail
sudo rm -f /etc/nginx/sites-enabled/default
sudo ln -sf /etc/nginx/sites-available/mainsail /etc/nginx/sites-enabled/mainsail
sudo chmod 755 $H
sudo groupadd -f moonraker-admin
sudo systemctl daemon-reload
sudo systemctl enable --now sim-mcu-octopus sim-mcu-kraken klipper moonraker nginx dtc-watch
sleep 20; curl -s localhost:7125/printer/info
