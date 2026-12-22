#!/bin/bash
# DTC: does everything on the printer PC run? Called at the end of install.sh, can be run alone at any time:
#   bash ~/klipper/deploy/d5x/pruefen.sh [--sim]
# Changes nothing. Exit code 0 only when every point is fine. A real printer whose printer.cfg still has FILL_
# placeholders counts as fine: everything is installed, Klipper waits for the values on purpose.
DATA="$HOME/printer_data"
WEB="${DTC_PRUEF_WEB:-http://127.0.0.1}"
MOON="http://127.0.0.1:7125"
WAIT="${DTC_PRUEF_ZEIT:-120}"      # seconds the services get to come up
BAD=0
NOTE=""

export LC_ALL=C.UTF-8               # so that ${#1} counts letters, not bytes (Wächter)
line() { printf '  %-7s %s%*s %s\n' "$1" "$2" $((22 - ${#2})) "" "$3"; }
ok() { line ok "$@"; }
bad() { line FEHLER "$@"; BAD=$((BAD + 1)); }
get() { curl -s -m 8 "$@"; }
json() {  # json <python expression on d> : reads JSON from stdin, prints nothing when it does not fit
    python3 -c 'import json, sys
try:
    d = json.load(sys.stdin)
    v = eval(sys.argv[1])
    print("" if v is None else v)
except Exception:
    pass' "$1"
}
until_ok() {  # until_ok <command>: again every 2 s until it works or the time is over (one limit for the whole check)
    until "$@"; do
        [ $SECONDS -lt "$WAIT" ] || return 1
        sleep 2
    done
}

UNITS="klipper moonraker dtc-watch nginx"
if [ "${1:-}" = "--sim" ] || [ -e /etc/systemd/system/sim-mcu-kraken.service ]; then
    UNITS="sim-mcu-kraken sim-mcu-octopus $UNITS"
fi

# --- Klipper: ready, or waiting for the values that have to be filled in -------
OPEN=$(grep -v '^[[:space:]]*#' "$DATA/config/printer.cfg" 2>/dev/null | grep -o 'FILL_[A-Z0-9_]*' | sort -u | wc -l)
klipper_done() {
    STATE="$(get "$WEB/printer/info" | json 'd["result"]["state"]')"
    [ "$STATE" = ready ] || [ "$STATE" = error ] || [ "$STATE" = shutdown ]
}
until_ok klipper_done
MSG="$(get "$WEB/printer/info" | json '" ".join(d["result"]["state_message"].split())[:200]')"
if [ "$STATE" = ready ]; then
    ok "Klipper" "bereit"
elif [ "$OPEN" -gt 0 ] && [ "$STATE" = error ]; then
    ok "Klipper" "läuft und wartet auf printer.cfg"
    NOTE="Noch $OPEN Werte in $DATA/config/printer.cfg ausfüllen (FILL_...), siehe deploy/d5x/ANSCHLUSS.md.
  Klipper meldet gerade: $MSG"
else
    bad "Klipper" "${STATE:-keine Antwort}: $MSG (Protokoll: $DATA/logs/klippy.log)"
fi

# --- Moonraker ---------------------------------------------------------------
INFO="$(get "$MOON/server/info")"
FAILED="$(json '", ".join(d["result"]["failed_components"])' <<< "$INFO")"
WARN="$(json '" | ".join(d["result"]["warnings"])[:200]' <<< "$INFO")"
if [ "$(json 'd["result"]["klippy_connected"]' <<< "$INFO")" != True ]; then
    bad "Moonraker" "keine Verbindung zu Klipper (Protokoll: $DATA/logs/moonraker.log)"
elif [ -n "$FAILED$WARN" ]; then
    bad "Moonraker" "nicht geladen: ${FAILED:-nichts}; Warnungen: ${WARN:-keine}"
else
    ok "Moonraker" "verbunden mit Klipper"
fi
CODE="$(get -o /dev/null -w '%{http_code}' --max-time 3 -H 'Connection: Upgrade' -H 'Upgrade: websocket' \
    -H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: ZHRjLXBydWVmdW5nLTEyMw==' --http1.1 "$WEB/websocket")"
[ "$CODE" = 101 ] && ok "Live-Verbindung" "WebSocket über den Webserver" || bad "Live-Verbindung" "WebSocket antwortet mit $CODE"

# --- pages: the right page, and every file it needs ----------------------------
page() {  # page <name> <address> <text that must be in it>
    local html miss="" n=0 f
    html="$(get "$2")"
    if ! grep -qF "$3" <<< "$html"; then
        bad "$1" "$2 zeigt nicht die richtige Seite"; return
    fi
    for f in $({ grep -oE '(src|href)="[^":#]+"' <<< "$html" | sed -E 's/^[a-z]+="//; s/"$//'; printf '%s\n' ${4:-}; } | grep . | sort -u); do
        n=$((n + 1))
        case "$f" in /*) f="$(grep -oE '^https?://[^/]+' <<< "$2")$f" ;; *) f="$2$f" ;; esac
        file_ok "$f" || miss="$miss ${f##*/}"
    done
    [ -z "$miss" ] && ok "$1" "$2 ($n Dateien)" || bad "$1" "es fehlt:$miss"
}
file_ok() {  # a missing file is answered with the start page (code 200), so compare the type too
    local t
    t="$(get -o /dev/null -w '%{http_code} %{content_type}' "$1")"
    case "$t" in "200 text/html"*) [[ "$1" == */ || "$1" == *.html ]] ;; 200*) true ;; *) false ;; esac
}
page "Oberfläche DTC (5X)" "$WEB/" "<title>DTC (5X)</title>"
SHELL_FILES="$(get "$WEB/dtc/sw.js" | tr '\n' ' ' | grep -oE 'SHELL = \[[^]]*' | grep -oE "'[^']+'" | tr -d "'")"
page "Handy-App" "$WEB/dtc/" "<title>DTC Control</title>" "$SHELL_FILES"
[ -n "$SHELL_FILES" ] || bad "Handy-App" "sw.js fehlt, die App ist nicht installierbar"
page "Mainsail" "$WEB:81/" "<title>Mainsail</title>"

# --- watcher: heartbeat in Moonraker's database (every minute), model loaded, direct way to Klipper --------
watcher_done() {
    W="$(get "$MOON/server/database/item?namespace=dtc&key=watch_status")"
    [ "$(json 'd["result"]["value"]["model"] and __import__("time").time() - d["result"]["value"]["t"] < 180' <<< "$W")" = True ]
}
if until_ok watcher_done; then
    ok "Wächter" "Erkennungsmodell geladen"
else
    bad "Wächter" "meldet sich nicht: $(json 'd["result"]["value"].get("error")' <<< "$W") (journalctl -u dtc-watch)"
fi
if [ "$STATE" = ready ]; then
    pose_ok() { [ -n "$(get "$WEB/instant/pose" | json 'd["t"]')" ]; }
    until_ok pose_ok && ok "Sofort-Befehle" "Klipper antwortet direkt" || bad "Sofort-Befehle" "$WEB/instant/pose antwortet nicht"
fi

# --- services: running, started at boot, not restarting all the time ------------
restarts() { for u in $UNITS; do systemctl show -p NRestarts --value "$u"; done | tr '\n' ' '; }
BEFORE="$(restarts)"
sleep 7                            # RestartSec is 5 s: a service that crashes at once shows up here
MISS=""
for u in $UNITS; do
    systemctl is-active -q "$u" || MISS="$MISS $u läuft nicht;"
    systemctl is-enabled -q "$u" 2>/dev/null || MISS="$MISS $u startet nicht von selbst;"
done
[ "$BEFORE" = "$(restarts)" ] || MISS="$MISS ein Dienst startet immer wieder neu;"
[ -z "$MISS" ] && ok "Dienste" "$(wc -w <<< "$UNITS") laufen, starten beim Einschalten" || bad "Dienste" "$MISS"
FREE=$(df -BG --output=avail "$DATA" | tail -1 | tr -dc 0-9)
[ "$FREE" -ge 5 ] && ok "Speicherplatz" "$FREE GB frei" || bad "Speicherplatz" "nur $FREE GB frei (mindestens 5)"

echo
if [ $BAD -gt 0 ]; then
    echo "NICHT FERTIG: $BAD Punkt(e) mit FEHLER, siehe oben."
    exit 1
fi
IP="$(hostname -I | awk '{print $1}')"
echo "ALLES LÄUFT"
echo "  Oberfläche  http://$IP/"
echo "  Handy-App   http://$IP/dtc/"
echo "  Mainsail    http://$IP:81/"
[ -z "$NOTE" ] || echo "  $NOTE"
