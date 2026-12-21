import sys, time, resource, tracemalloc
sys.path.insert(0, "/home/user/d5x-twin")
from d5x_soak import timeline
from d5x_twin import load_machine
from d5x_twin.kinematics import Kinematics
kin = Kinematics(load_machine())
text = open(sys.argv[1]).read()
t0 = time.time()
tl = timeline.build(text, kin)
t1 = time.time()
b = tl.pack()
t2 = time.time()
print(f"segmente {len(tl.t1)} pfadzeilen {len(tl.path)} dauer_druck {tl.duration/3600:.1f} h steps {len(tl.steps)}")
print(f"bauen {t1-t0:.1f} s pack {t2-t1:.1f} s timeline_bytes {len(b)/1e6:.1f} MB toolpath_bytes {tl.path.nbytes/1e6:.1f} MB")
import json, struct
hl = struct.unpack('<I', b[:4])[0]; print("header_bytes", hl)
print("maxrss_MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
