g(){ curl -s -m 300 -G -X POST localhost:7125/printer/gcode/script --data-urlencode "script=$1" | grep -a -o '"message":"[^"]\{0,160\}\|"result":"ok"'; }
g G28; g "QUERY_ENDSTOPS"; g "FORCE_MOVE STEPPER=stepper_a DISTANCE=-3 VELOCITY=10 ACCEL=200
M400"; g QUERY_ENDSTOPS
for i in 1 2 3 4; do g "FORCE_MOVE STEPPER=stepper_a DISTANCE=1 VELOCITY=2 ACCEL=100
M400"; g QUERY_ENDSTOPS; done
curl -s -m20 "localhost:7125/server/gcode_store?count=30" | python3 -c 'import sys,json;[print(m["message"][:80]) for m in json.load(sys.stdin)["result"]["gcode_store"]]' | grep -a "a:\|FORCE_MOVE" | tail -12
grep -a -E "invert_step|config_stepper" ~/printer_data/logs/klippy.log | tail -4 | cut -c1-200
