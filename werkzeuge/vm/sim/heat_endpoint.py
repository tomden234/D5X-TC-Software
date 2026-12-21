# Baut in dtc_watch.py die Adresse POST /heat?x=<Faktor> ein (nginx: /instant/heat). Nur Simulation.
#   python3 heat_endpoint.py <Pfad zu dtc_watch.py>
import sys
p=sys.argv[1]; s=open(p,encoding='utf-8').read()
old='''            if self.path.startswith("/d5x/cameras"):
                out = self.camera_stub()
                self.send_response(200 if out else 404)'''
new='''            if self.path.startswith("/heat"):
                # Simulation only ("skip heating" of the twin): factor for the virtual heaters, read by the virtual
                # board from /tmp/d5x_heat_x (sim/gpio.c). Refused on a machine without virtual boards.
                try:
                    q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                    x = float(q.get("x", ["0"])[0])
                    if not os.path.exists("/tmp/klipper_sim_octopus"):
                        raise RuntimeError("no virtual board on this machine")
                    if x > 1.0:
                        with open("/tmp/d5x_heat_x", "w") as f:
                            f.write("%g\\n" % min(x, 1000.0))
                    elif os.path.exists("/tmp/d5x_heat_x"):
                        os.remove("/tmp/d5x_heat_x")
                    code, body = 200, json.dumps({"ok": True, "x": x if x > 1.0 else 1.0})
                except Exception as e:
                    code, body = 500, json.dumps({"ok": False, "error": str(e)})
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body.encode())
                return
'''
if "/heat" in s:
    sys.exit(0)      # schon eingebaut
assert s.count(old)==2
open(p,'w',encoding='utf-8').write(s.replace(old,new+old,1))
