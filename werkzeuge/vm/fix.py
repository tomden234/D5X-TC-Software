import sys
p = sys.argv[1]
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (a, s.count(a))
    s = s.replace(a, b)
rep("""  M400
  _DX_TOWER_STEP

# One approach step: query the switch, stop when it is pressed, else move on.
# The macro calls itself (each call is rendered after the previous move ran).
""", """  M400
  # Klipper refuses recursive macros, and a macro sees only the endstop query that
  # ran before it: so query and step are two macros, repeated often enough
  # (25 coarse + 40 fine steps at most with the values above).
  {% for i in range(90) %}
    _DX_TOWER_QUERY
    _DX_TOWER_STEP
  {% endfor %}
  _DX_TOWER_END

[gcode_macro _DX_TOWER_QUERY]
description: Query the end stops while a tower approach is running
gcode:
  {% if printer['gcode_macro _DX_CAL'].busy == 1 %}
    QUERY_ENDSTOPS
  {% endif %}

[gcode_macro _DX_TOWER_END]
description: Fail if the tower approach did not finish
gcode:
  {% if printer['gcode_macro _DX_CAL'].busy == 1 %}
    {action_raise_error("DX_CAL_TOWER: end stop not found within the step limit")}
  {% endif %}

# One approach step: stop when the switch is pressed, else move on.
""")
a = s.index("[gcode_macro _DX_TOWER_STEP]")
b = s.index("# ---------------------------------------------------------------------------\n# TOP: towers", a)
body = s[a:b]
body = body.replace("""  QUERY_ENDSTOPS
  {% set hit = printer.query_endstops.last_query[name]|default(0)|int %}
  {% if hit == 1 and""", """  {% set hit = printer.query_endstops.last_query[name]|default(0)|int %}
  {% if c.busy != 1 %}
    # finished: the remaining repetitions do nothing
  {% elif hit == 1 and""").replace("""    M400
    _DX_TOWER_STEP
""", """    M400
""")
s = s[:a] + body + s[b:]
open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", nl))
