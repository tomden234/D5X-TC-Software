import json, urllib.request, urllib.parse
B="http://127.0.0.1:7125"
def g(c):
    try:
        urllib.request.urlopen(urllib.request.Request(B+"/printer/gcode/script?script="+urllib.parse.quote(c), method="POST"), timeout=400).read(); r="ok"
    except Exception as e:
        r = e.read().decode()[:200] if hasattr(e,"read") else str(e)
    s=json.load(urllib.request.urlopen(B+"/printer/objects/query?toolhead=position&pause_resume&extruder=target", timeout=30))["result"]["status"]
    print(c.replace("\n"," | "), "->", r[:140], [round(v) for v in s["toolhead"]["position"][:3]], "paused" if s["pause_resume"]["is_paused"] else "", s["extruder"]["target"])
for c in ["G28","T1","M109 S215","G90\nG1 X20 Y20 Z5 F6000\nM400","PAUSE","RESUME","CANCEL_PRINT","DX_SELFTEST\nM400","PRINT_END"]:
    g(c)
