#!/bin/bash
# Repariert eine BESTEHENDE Simulations-VM (Stand 19.12.): in der VM als Benutzer vagrant ausfuehren.
#   scp -F ssh_config uebergabe/vm/reparatur_1912.sh uebergabe/vm/sim/heat_endpoint.py uebergabe/vm/sim/sim_patches.sh uebergabe/vm/sim/patch_timer.py default:
#   vagrant ssh -c "sed -i 's/\r$//' reparatur_1912.sh heat_endpoint.py sim_patches.sh patch_timer.py && bash reparatur_1912.sh"
# Nur Simulation. Am 19.12. im Cloud-Nachbau (Ubuntu 24.04, ohne systemd) Schritt fuer Schritt geprueft,
# in Toms VM NICHT gelaufen.
set -euo pipefail
H=$HOME; Q=$(cd "$(dirname "$0")" && pwd); cd "$H"
echo "1/4 cffi 1.17.1 (Klipper stuerzt mit 1.15.1 unter Python 3.12 bei jedem FIRMWARE_RESTART ab)"
klippy-env/bin/pip install -q cffi==1.17.1
echo "2/4 virtuelle Platine: Simulations-Aenderungen pruefen/nachziehen und neu bauen (u. a. 64-Bit-Timer: sonst bleibt sie nach einem Haenger stehen, Temperaturen eingefroren)"
bash "$Q/sim_patches.sh" "$H/klipper-sim-mcu" "$H/klipper"
make -C klipper-sim-mcu -j"$(nproc)" >/dev/null
echo "3/4 /instant/heat fuer 'Aufheizen ueberspringen' (ohne SSH)"
python3 "$Q/heat_endpoint.py" dtc-watch/dtc_watch.py
echo "4/4 Dienste neu starten"
sudo systemctl stop klipper
sudo systemctl restart sim-mcu-kraken sim-mcu-octopus dtc-watch
sleep 3
sudo systemctl start klipper
for i in $(seq 1 40); do
  sleep 3
  s=$(curl -s -m 4 localhost:7125/printer/info | grep -o '"state": *"[a-z]*"' || true)
  case "$s" in *ready*) echo "Klipper bereit."; exit 0;; esac
done
echo "Klipper nicht bereit: $s"; curl -s -m 4 localhost:7125/printer/info | head -c 600; exit 1
