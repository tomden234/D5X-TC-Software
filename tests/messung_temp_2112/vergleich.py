"""Temperaturen: Twin-Anzeige gegen Klipper (Moonraker) und Slicer-Soll, Druck DTC_Test_Benchy_3Lagen in der Cloud-Sim."""
import json, sys, time, urllib.request
MR, TW = "http://127.0.0.1:80", "http://127.0.0.1:8766"
DAUER = float(sys.argv[1]) if len(sys.argv) > 1 else 240
def get(u): return json.loads(urllib.request.urlopen(u, timeout=10).read())
def post(u): urllib.request.urlopen(urllib.request.Request(u, method="POST", data=b""), timeout=30).read()
Q = "extruder&heater_bed&heater_generic%20chamber&print_stats&toolhead"
post(MR + "/printer/print/start?filename=DTC_Test_Benchy_3Lagen.gcode")
t0 = time.time(); rows = []
while time.time() - t0 < DAUER:
    k = get(MR + "/printer/objects/query?" + Q)["result"]["status"]
    w = get(TW + "/phantom/live")
    rows.append({"t": round(time.time() - t0, 1), "klipper": {n: {"ist": round(k[n]["temperature"], 1), "soll": k[n]["target"]} for n in ("extruder", "heater_bed", "heater_generic chamber")},
                 "klipper_tool": k["toolhead"].get("extruder"), "zustand": k["print_stats"]["state"],
                 "twin": w.get("temps"), "twin_tool": w.get("tool"), "twin_phase": w.get("phase_label"), "twin_activity": w.get("activity")})
    time.sleep(1)
post(MR + "/printer/print/cancel")
json.dump(rows, open("/home/user/temp/vergleich.json", "w"), ensure_ascii=False, indent=0)
print(len(rows), "Proben")
