curl -s -m60 -X POST localhost:7125/printer/restart >/dev/null; sleep 30
bash t.sh | grep -a -o '^> .*\|"result":"ok"\|"message":"[^"]\{0,150\}\|"save_variables".\{0,200\}'
curl -s -m20 "localhost:7125/server/gcode_store?count=60" | python3 -c 'import sys,json;[print(m["message"][:150]) for m in json.load(sys.stdin)["result"]["gcode_store"] if m["type"]=="response"]' | grep -a "D5X\|!!" | tail -10
