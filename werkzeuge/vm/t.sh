g(){ echo "> $1"; curl -s -m 400 -G -X POST localhost:7125/printer/gcode/script --data-urlencode "script=$1" | cut -c1-200; echo; curl -s -m20 localhost:7125/printer/info | grep -a -o '"state":"[a-z]*"'; }
g G28
g "G90
G1 X100 Y50 Z100 F12000
G1 X-100 Y-50 Z120
M400"
g "PRINT_START BED_TEMP=60 EXTRUDER_TEMP=215 TOOL=0"
g "G1 X20 Y20 Z0.3 F6000
G1 X60 E2 F1800
M400"
g "PRINT_END"
curl -s -m20 "localhost:7125/printer/objects/query?toolhead=position&save_variables&heater_bed=temperature"; echo
curl -s -m20 "localhost:7125/server/gcode_store?count=40" | python3 -c 'import sys,json;[print(m["message"][:150]) for m in json.load(sys.stdin)["result"]["gcode_store"] if m["type"]=="response"]' | tail -15
