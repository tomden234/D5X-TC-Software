p = "deploy/d5x/install.sh"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
a = s.index("    grep -q d5x_prime_x")
b = s.index('    B="$HOME/klipper-sim-mcu"') if s.index('    B="$HOME/klipper-sim-mcu"') > a else None
if b is None:
    b = s.index('wipe_end_z = 23.0', a); b = s.index("\n", b) + 1
new = r'''    for kv in prime_x=-125.0 prime_y=-285.0 prime_z=23.0 wipe_start_x=-46.0 wipe_start_y=-285.0 \
              wipe_start_z=23.0 wipe_end_x=-14.0 wipe_end_y=-285.0 wipe_end_z=23.0; do
        grep -q "^d5x_${kv%=*} " "$V" || sed -i "/^\[Variables\]/a d5x_${kv%=*} = ${kv#*=}" "$V"
    done
'''
s = s[:a] + new + s[b:]
open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", nl))
p = "config/d5x/printer_v15.cfg"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
assert s.count("[display_status]") == 1
s = s.replace("[display_status]", "[display_status]\n\n# the slicer writes EXCLUDE_OBJECT_* (single objects can be skipped)\n[exclude_object]\n\n# part cooling (M106); Octopus FAN0, assumed\n[fan]\npin: octopus:PA8")
open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", nl))
open("deploy/d5x/config/printer_sim.cfg", "a", newline="\n").write("\n[fan]\npin: octopus:gpio10\n")
