"""Bambu-Studio-Projekt (3MF) mit quadratischer Platte 256×256 mm für den Import-Test im Slicer (Tom 21.12., Issue 43).
Vier Teile: zwei Würfel in den Plattenecken (liegen auf der runden DTC-Platte außerhalb, wenn nichts angeordnet wird),
ein Zylinder in der Mitte, ein Stab 420×20×6 mm (passt gedreht nicht auf die runde Platte → Meldung erwartet).
Drucker „Bambu Lab X1 Carbon 0.4 nozzle“, zwei Filamente (Farben bleiben beim Import)."""
import json, math, sys, zipfile

def box(sx, sy, sz):
    v = [(x * sx, y * sy, z * sz) for z in (0, 1) for y in (0, 1) for x in (0, 1)]
    v = [(x - sx / 2, y - sy / 2, z) for x, y, z in v]
    f = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
    return v, f

def cyl(r, h, k=48):
    v = [(0, 0, 0), (0, 0, h)] + [(r * math.cos(2 * math.pi * i / k), r * math.sin(2 * math.pi * i / k), z) for z in (0, h) for i in range(k)]
    f = []
    for i in range(k):
        a, b = 2 + i, 2 + (i + 1) % k; c, d = a + k, b + k
        f += [(0, b, a), (1, c, d), (a, b, d), (a, d, c)]
    return v, f

def mesh_xml(v, f):
    vs = "".join(f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in v)
    ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
    return f"<mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh>"

PARTS = [("Wuerfel_Ecke_vorne_links", box(20, 20, 20), (18, 18), 1), ("Wuerfel_Ecke_hinten_rechts", box(20, 20, 20), (238, 238), 2),
         ("Zylinder_Mitte", cyl(15, 30), (128, 128), 1), ("Stab_420mm_zu_lang", box(420, 20, 6), (128, 60), 2)]
objs, items, sett = [], [], []
for i, (name, (v, f), (x, y), ext) in enumerate(PARTS, start=1):
    objs.append(f'<object id="{i}" type="model">{mesh_xml(v, f)}</object>')
    items.append(f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {x} {y} 0" printable="1"/>')
    sett.append(f'<object id="{i}"><metadata key="name" value="{name}"/><metadata key="extruder" value="{ext}"/>'
                f'<part id="1" subtype="normal_part"><metadata key="name" value="{name}"/></part></object>')
model = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
         'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">\n<metadata name="Application">BambuStudio-01.09.00.70</metadata>\n'
         '<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources>' + "".join(objs) + '</resources>\n<build>' + "".join(items) + '</build>\n</model>\n')
project = {"printer_model": "Bambu Lab X1 Carbon", "printer_settings_id": "Bambu Lab X1 Carbon 0.4 nozzle", "printer_variant": "0.4",
           "printable_area": ["0x0", "256x0", "256x256", "0x256"], "printable_height": "250", "nozzle_diameter": ["0.4"],
           "filament_colour": ["#FFFFFF", "#D93340"], "filament_type": ["PLA", "PLA"], "filament_settings_id": ["Bambu PLA Basic @BBL X1C", "Bambu PLA Basic @BBL X1C"],
           "print_settings_id": "0.20mm Standard @BBL X1C", "layer_height": "0.2", "version": "01.09.00.70", "from": "project", "name": "project_settings"}
plate = '<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value=""/>' + "".join(f'<model_instance><metadata key="object_id" value="{i}"/><metadata key="instance_id" value="0"/></model_instance>' for i in range(1, len(PARTS) + 1)) + '</plate>'
out = sys.argv[1] if len(sys.argv) > 1 else "bambu_quadratisch_256.3mf"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="png" ContentType="image/png"/></Types>')
    z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    z.writestr("3D/3dmodel.model", model)
    z.writestr("Metadata/project_settings.config", json.dumps(project, indent=4))
    z.writestr("Metadata/model_settings.config", '<?xml version="1.0" encoding="UTF-8"?>\n<config>' + "".join(sett) + plate + '</config>\n')
print(out)
