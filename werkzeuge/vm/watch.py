import json, time, urllib.request, sys
def get(u): return json.load(urllib.request.urlopen(u, timeout=30))
t0 = time.time(); seen = []; last = ""
while time.time() - t0 < int(sys.argv[1]):
    try:
        s = get("http://127.0.0.1:7125/printer/objects/query?print_stats&virtual_sdcard=progress&d5x_kinematics=tool&gcode_move=gcode_position")["result"]["status"]
        tw = get("http://127.0.0.1:8766/live/state")["twin"]["tcp_world"]
    except Exception as e:
        time.sleep(5); continue
    st = s["print_stats"]["state"]
    seen.append("%4ds %s L%s %d%% T%s twin=%s" % (time.time()-t0, st, s["print_stats"]["info"]["current_layer"], 100*s["virtual_sdcard"]["progress"], s["d5x_kinematics"]["tool"], [round(v) for v in tw]))
    if st in ("complete", "error", "cancelled") and time.time()-t0 > 15: break
    time.sleep(15)
print("\n".join(seen[:3] + ["..."] + seen[-8:]))
print(s["print_stats"]["message"][:300])
r = get("http://127.0.0.1:7125/server/gcode_store?count=300")["result"]["gcode_store"]
msgs = [m["message"][:150] for m in r if m["type"]=="response" and (m["message"].startswith("!!") or "D5X" in m["message"] or "Unknown" in m["message"])]
print("\n".join(dict.fromkeys(msgs[-30:])))
