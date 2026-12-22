#!/bin/bash
# Test of install.sh on a fresh Ubuntu in a container (needs Docker, installs nothing on this PC):
#   deploy/d5x/test/container_test.sh real|sim [branch on GitHub]     default branch: klipper
# One command as in ANSCHLUSS.md -> check -> values changed by hand -> same command again -> check -> restart -> check.
# DTC_TEST_BASE=<image> other Ubuntu/Debian. DTC_TEST_PROXY / DTC_TEST_CA: only behind a company proxy.
set -euo pipefail
MODE="${1:?real oder sim}"
BRANCH="${2:-klipper}"
HERE="$(cd "$(dirname "$0")" && pwd)"
BASE="${DTC_TEST_BASE:-ubuntu:24.04}"
IMG="dtc-frisch:$(tr -c 'a-zA-Z0-9\n' - <<< "$BASE")"
C="dtc-test-$MODE${DTC_TEST_BASE:+-$(tr -dc 0-9 <<< "$BASE")}"
FLAG=""
[ "$MODE" = sim ] && FLAG="-s -- --sim"
CMD="curl -fsSL https://raw.githubusercontent.com/tomden234/D5X-TC-Software/$BRANCH/deploy/d5x/install.sh | bash $FLAG"

docker build -q --build-arg BASE="$BASE" -t "$IMG" "$HERE" >/dev/null
docker rm -f "$C" >/dev/null 2>&1 || true
docker run -d --name "$C" --privileged --cgroupns=host -v /sys/fs/cgroup:/sys/fs/cgroup:rw \
    --tmpfs /run --tmpfs /run/lock --tmpfs /tmp:exec "$IMG" >/dev/null
sleep 4
if [ -n "${DTC_TEST_CA:-}" ]; then
    docker cp -q "$DTC_TEST_CA" "$C:/usr/local/share/ca-certificates/test.crt"
    docker exec "$C" update-ca-certificates >/dev/null 2>&1
    docker exec "$C" sh -c "echo PIP_CERT=/etc/ssl/certs/ca-certificates.crt >> /etc/environment"
fi
[ -z "${DTC_TEST_PROXY:-}" ] || docker exec "$C" sh -c "echo https_proxy=$DTC_TEST_PROXY >> /etc/environment"
docker exec "$C" sh -c "echo DTC_ZWEIG=$BRANCH >> /etc/environment"
user() { docker exec "$C" su - drucker -c "$1"; }

echo "##### $MODE: erster Lauf"; date +%T
user "$CMD"
echo "##### $MODE: von Hand geändert, dann zweiter Lauf"; date +%T
user 'cd ~/printer_data/config; echo "# eigener Wert" >> printer_v15.cfg; echo "# eigener Wert" >> printer.cfg
      echo "[octoprint_compat]" >> moonraker.conf; echo G28 > ../gcodes/teil.gcode'
user "$CMD"
user 'cd ~/printer_data/config; ls; grep -c "^\[octoprint_compat\]" moonraker.conf; grep "^\[" moonraker.conf | sort | uniq -d
      ls ../gcodes/teil.gcode'
if [ "$MODE" = real ]; then
    user 'cd ~/printer_data/config; tail -qn1 printer_v15.cfg printer.cfg | sort | uniq -c' | grep -q "2 # eigener Wert"
    echo "eigene Werte in printer.cfg und printer_v15.cfg noch da"
fi
echo "##### $MODE: Neustart des PCs"; date +%T
docker restart -t 20 "$C" >/dev/null
sleep 3
user 'bash ~/klipper/deploy/d5x/pruefen.sh'
date +%T
echo "##### $MODE: BESTANDEN"
