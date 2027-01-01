"""Profil der DTC (5X) mit allen Eltern zu einer flachen JSON-Datei zusammenfassen."""
import json, sys, glob, os
repo, process, out = sys.argv[1:4]
extra = dict(a.split('=', 1) for a in sys.argv[4:])
idx = {}
for v in ('D5X', 'OrcaFilamentLibrary'):
    for f in glob.glob(f'{repo}/resources/profiles/{v}/**/*.json', recursive=True):
        try: d = json.load(open(f, encoding='utf-8'))
        except Exception: continue
        if isinstance(d, dict) and 'name' in d: idx.setdefault((d.get('type'), d['name']), d)
def flat(t, n):
    d = idx[(t, n)]; r = flat(t, d['inherits']) if d.get('inherits') else {}
    r.update({k: v for k, v in d.items() if k not in ('type','name','inherits','from','setting_id','instantiation','renamed_from','description','compatible_printers','compatible_prints','filament_id','notes','include')})
    return r
m = flat('machine', 'DTC (5X) Mixed nozzles'); p = flat('process', process); f = flat('filament', 'Generic PLA @DTC (5X)')
q = lambda s: '"' + s.replace('\\','\\\\').replace('"','\\"').replace('\n','\\n') + '"'
STR = {'extruder_colour','default_filament_profile','filament_start_gcode','filament_end_gcode','filament_type','filament_vendor','filament_notes','small_area_infill_flow_compensation_model','volumetric_speed_coefficients','adaptive_pressure_advance_model'}
res = {}
def put(k, v, sep):
    if isinstance(v, list):
        res[k] = (';' if k in STR else ',').join(q(x) if k in STR else x for x in v)
    else: res[k] = v
for d in (m, p):
    for k, v in d.items(): put(k, v, None)
for k, v in f.items():
    v = v if isinstance(v, list) else [v]
    put(k, [v[0]]*8, None)
cols = ['#3A3A3A','#FFFF00','#FFFFFF','#6A00D5','#FF0000','#00FF06','#FF8000','#0000FF']
res['filament_colour'] = ';'.join(cols)
res['flush_volumes_matrix'] = ','.join(['0' if i == j else '280' for _ in range(8) for i in range(8) for j in range(8)])
res['flush_multiplier'] = ','.join(['1']*8)
res.update(extra)
json.dump(res, open(out, 'w'), indent=1); print(len(res), 'Schluessel')
