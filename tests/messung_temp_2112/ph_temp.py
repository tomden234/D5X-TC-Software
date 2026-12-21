import json, time, urllib.request
B="http://127.0.0.1:7200"
def get(p): return json.loads(urllib.request.urlopen(B+p,timeout=20).read())
def post(p): urllib.request.urlopen(urllib.request.Request(B+p,method="POST",data=b""),timeout=60).read()
data=open('/home/user/sim/printer_data/gcodes/DTC_Test_Benchy_3Lagen.gcode','rb').read(); bnd="QQQ"
body=(f"--{bnd}\r\nContent-Disposition: form-data; name=\"print\"\r\n\r\ntrue\r\n--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"benchy.gcode\"\r\n\r\n").encode()+data+f"\r\n--{bnd}--\r\n".encode()
urllib.request.urlopen(urllib.request.Request(B+"/server/files/upload",data=body,headers={"Content-Type":"multipart/form-data; boundary="+bnd}),timeout=120).read()
post("/phantom/speed?x=5")
rows=[]; t0=time.time()
while time.time()-t0<120:
    L=get("/phantom/live"); q=get("/printer/objects/query?extruder&heater_bed&heater_generic%20chamber&heater_generic%20bed_outer&toolhead")["result"]["status"]
    rows.append({"t":round(time.time()-t0,1),"sim_t":L["t"],"tool":L["tool"],"twin":L["temps"],"moon":{k:(round(v.get("temperature",0),1),v.get("target")) for k,v in q.items() if k!="toolhead"},"moon_tool":q["toolhead"].get("extruder"),"job":(L.get("job") or {}).get("state")})
    time.sleep(1)
post("/phantom/stop"); json.dump(rows,open("ph_temp.json","w"),ensure_ascii=False)
last=None
for r in rows:
    tw={h['name']:(round(h['temperature']),h['target']) for h in r['twin'] if h['target']>0 or h['active']}
    k=(r['tool'],tuple(sorted((a,b[1]) for a,b in tw.items())))
    if k!=last: print(r['t'],r['sim_t'],r['job'],'tool',r['tool'],'moontool',r['moon_tool'],tw,'moon',{a:b for a,b in r['moon'].items() if b[1]}); last=k
