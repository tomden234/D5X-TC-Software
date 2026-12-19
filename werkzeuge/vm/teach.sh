cd ~; tar xzf deploy.tgz -C klipper; cd klipper; find deploy config/d5x -type f | xargs sed -i "s/\r$//"; D=~/printer_data/config; cp config/d5x/printer_v15.cfg $D/; cp deploy/d5x/config/printer_sim.cfg $D/printer.cfg; DATA=$HOME/printer_data; mkdir -p $DATA/config
    # simulation only: station points "taught" with the CAD V15 values
    V="$DATA/config/d5x_variables.cfg"
    [ -e "$V" ] || echo '[Variables]' > "$V"
    for kv in prime_x=-125.0 prime_y=-285.0 prime_z=23.0 wipe_start_x=-46.0 wipe_start_y=-285.0 \
              wipe_start_z=23.0 wipe_end_x=-14.0 wipe_end_y=-285.0 wipe_end_z=23.0; do
        grep -q "^d5x_${kv%=*} " "$V" || sed -i "/^\[Variables\]/a d5x_${kv%=*} = ${kv#*=}" "$V"
    done
grep -c "^d5x_prime\|^d5x_wipe" $V; curl -s -m60 -X POST localhost:7125/printer/restart >/dev/null; sleep 25; curl -s -m20 localhost:7125/printer/info | grep -a -o "\"state_message\":\"[^\"]\{0,200\}"
