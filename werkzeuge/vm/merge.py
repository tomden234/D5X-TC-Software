import re, sys
v15 = open(sys.argv[1], encoding="utf-8").read().replace("\r\n", "\n")
p = "config/d5x/d5x_macros.cfg"
raw = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

def section(text, name):
    a = text.index("[gcode_macro %s]\n" % name)
    m = re.compile(r"^\[gcode_macro |^# -{20}", re.M).search(text, a + 5)
    return a, m.start() if m else len(text)

def rep(a, b, count=1):
    global s
    assert s.count(a) == count, (a, s.count(a))
    s = s.replace(a, b)

# tool change: carried tool back into its dock, then the new one (V15); remember a docked tool
tc = v15[slice(*section(v15, "_TOOLCHANGE"))]
def t(a, b):
    global tc
    assert tc.count(a) == 1, a
    tc = tc.replace(a, b)
t("  {% if put_only == 1 %}\n    {% set visits = [cur] %}",
  "  # a tool put away at the print end is not on the head any more: pick it up again\n"
  "  {% set docked = sv.dx_tool_docked|default(0)|int == 1 %}\n"
  "  {% if put_only == 1 %}\n    {% set visits = [] if docked else [cur] %}\n  {% elif docked %}\n    {% set visits = [t] %}")
t("{% if put_only == 1 or t != cur or", "{% if (put_only == 1 and not docked) or (put_only != 1 and (t != cur or docked)) or")
t("      D5X_SET_TOOL T={t}\n", "      D5X_SET_TOOL T={t}\n      SAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=0\n")
t("    RESTORE_GCODE_STATE NAME=d5x_tc\n", "    RESTORE_GCODE_STATE NAME=d5x_tc\n    {% if put_only == 1 %}\n      SAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1\n    {% endif %}\n")
a, b = section(s, "_TOOLCHANGE"); s = s[:a] + tc + s[b:]

# prime station at the CAD V15 position
ps = v15[slice(*section(v15, "_PRIME_STATION"))]
assert ps.count("  G1 E{prime_e} F300\n") == 1
ps = ps.replace("  G1 E{prime_e} F300\n", "  {% if printer.extruder.can_extrude %}\n    G1 E{prime_e} F300\n  {% endif %}\n")
a, b = section(s, "_PRIME_STATION"); s = s[:a] + ps + s[b:]

# self test and tool offset calibration
extra = "".join(v15[slice(*section(v15, n))] for n in ("DX_SELFTEST", "DX_CAL_TOOLS", "DX_CAL_ONE"))
a = s.index("[gcode_macro T0]\n"); s = s[:a] + extra + s[a:]

# print start: the slicer passes TOOL_TEMP; optional self test and tool calibration
rep("{% set ext = params.EXTRUDER_TEMP|default(0)|float %}",
    "{% set ext = params.EXTRUDER_TEMP|default(params.TOOL_TEMP|default(0))|float %}   # the slicer passes TOOL_TEMP")
rep("  {% if tool >= 0 %}\n    T{tool}\n  {% else %}\n    T0\n  {% endif %}\n",
    "  {% if params.SELFTEST|default(0)|int == 1 %}\n    DX_SELFTEST\n  {% endif %}\n"
    "  {% if params.CALIBRATE|default(0)|int == 1 %}\n    M190 S{bed}\n    DX_CAL_TOOLS TOOLS={params.TOOLS|default([tool, 0]|max)}\n  {% endif %}\n"
    "  {% if tool >= 0 %}\n    T{tool}\n  {% else %}\n    T0\n  {% endif %}\n")
# print end: tool back into its dock
rep("  M107\n  D5X_PARK_BED\n", "  M107\n  D5X_PARK_BED\n  {% if params.DOCK|default(1)|int == 1 %}\n    _TOOLCHANGE T={printer.d5x_kinematics.tool|int} PUT_ONLY=1\n  {% endif %}\n")
# resume wipes also when the station macros replace _PRIME_STATION
rep("    _PRIME_STATION\n    RESTORE_GCODE_STATE NAME=PAUSE_STATE", "    _PRIME_STATION FORCE=1\n    RESTORE_GCODE_STATE NAME=PAUSE_STATE")
open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", nl))

p = "config/d5x/d5x_filament.cfg"
raw = open(p, encoding="utf-8", newline="").read(); nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
a = s.index("[gcode_macro _PRIME_STATION_MOVE]")
s = s[:a] + """[gcode_macro _PRIME_STATION_MOVE]
description: Move over the prime station along the approach line (never through the dock row)
gcode:
  {% set p = printer['gcode_macro _PRIME_STATION'] %}
  {% set sv = printer.save_variables.variables %}
  {% set x = sv.d5x_prime_x|default(p.prime_x)|float %}
  {% set y = sv.d5x_prime_y|default(p.prime_y)|float %}
  {% set z = sv.d5x_prime_z|default(p.prime_z)|float %}
  {% set zt = [[printer.toolhead.position.z + 10.0, p.travel_z_min]|max, 520.0]|min %}
  G90
  G1 Z{zt} F3000
  G1 X{x} Y{p.approach_y} F9000
  G1 X{x} Y{y} Z{z} F7200
"""
open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", nl))

p = "config/d5x/printer_v15.cfg"
raw = open(p, encoding="utf-8", newline="").read(); nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
a = s.index("[include d5x_filament.cfg]"); a = s.index("\n", a) + 1
s = s[:a] + "[include d5x_lights.cfg]     # LED outputs (pins in printer.cfg)\n[include d5x_station.cfg]    # purge and wipe station, D5X_PRIME_STATION of the slicer\n" + s[a:]
open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", nl))
