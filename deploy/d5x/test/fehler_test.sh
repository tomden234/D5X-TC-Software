#!/bin/bash
# Does pruefen.sh notice what is broken? Breaks one thing after the other in a container left by container_test.sh:
#   deploy/d5x/test/fehler_test.sh real|sim
set -uo pipefail
C="dtc-test-${1:?real oder sim}"
RC=0
docker cp -q "$(dirname "$0")/../pruefen.sh" "$C:/home/drucker/klipper/deploy/d5x/pruefen.sh"
check() { docker exec "$C" su - drucker -c "DTC_PRUEF_ZEIT=${1:-1} bash klipper/deploy/d5x/pruefen.sh"; }
broken() {  # broken <what> <break it> <repair it> <text expected in a FEHLER line>
    docker exec "$C" sh -c "cd /home/drucker; $2"
    out="$(check)"; code=$?
    docker exec "$C" sh -c "cd /home/drucker; $3"
    if [ $code = 1 ] && grep FEHLER <<< "$out" | grep -q "$4" && grep -q "^NICHT FERTIG" <<< "$out"; then
        echo "erkannt: $1 ->$(grep FEHLER <<< "$out" | grep -m1 "$4" | sed 's/  */ /g')"
    else
        echo "NICHT ERKANNT: $1 (Code $code)"; echo "$out"; RC=1
    fi
}
broken "Wächter aus" "systemctl stop dtc-watch" "systemctl start dtc-watch" "dtc-watch läuft nicht"
broken "Moonraker startet nicht von selbst" "systemctl disable -q moonraker" "systemctl enable -q moonraker" "moonraker startet nicht von selbst"
broken "Datei der Handy-App fehlt" "mv dtc-control/js/api.js /root/" "mv /root/api.js dtc-control/js/" "Handy-App.*api.js"
broken "Handy-App fehlt ganz" "mv dtc-control weg" "mv weg dtc-control" "Handy-App"
broken "Datei der Oberfläche fehlt" "mv dtc-ui/dtc.js /root/" "mv /root/dtc.js dtc-ui/" "Oberfläche.*dtc.js"
broken "Mainsail fehlt" "mv mainsail weg" "mv weg mainsail" "Mainsail"
broken "Dienst stürzt immer wieder ab" \
    "mkdir -p /etc/systemd/system/dtc-watch.service.d; printf '[Service]\nExecStart=\nExecStart=/bin/false\n' > /etc/systemd/system/dtc-watch.service.d/kaputt.conf; systemctl daemon-reload; systemctl restart dtc-watch" \
    "rm /etc/systemd/system/dtc-watch.service.d/kaputt.conf; systemctl daemon-reload; systemctl restart dtc-watch" "dtc-watch läuft nicht\|startet immer wieder"
broken "Tippfehler in moonraker.conf" \
    "cp printer_data/config/moonraker.conf /root/; echo '[gibtsnicht]' >> printer_data/config/moonraker.conf; systemctl restart moonraker; sleep 5" \
    "cat /root/moonraker.conf > printer_data/config/moonraker.conf; systemctl restart moonraker; sleep 5" "Moonraker.*gibtsnicht"
if [ "$1" = real ]; then
    broken "Fehler in ausgefüllter printer.cfg" \
        "cp printer_data/config/printer.cfg /root/; sed -i 's/FILL_[A-Z0-9_]*/PA0/g' printer_data/config/printer.cfg; systemctl restart klipper; sleep 8" \
        "cat /root/printer.cfg > printer_data/config/printer.cfg; systemctl restart klipper; sleep 8" "Klipper"
else
    broken "virtuelle Platine aus" "systemctl stop sim-mcu-kraken; sleep 3" "systemctl start sim-mcu-kraken; sleep 2; systemctl restart klipper; sleep 12" "sim-mcu-kraken läuft nicht"
fi
echo "wieder heil:"; check 90 | tail -5; [ "${PIPESTATUS[0]}" = 0 ] || RC=1
[ $RC = 0 ] && echo "##### $1: BESTANDEN"
exit $RC
