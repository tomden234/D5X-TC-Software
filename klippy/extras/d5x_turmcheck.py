# DTC (5X): touch the bed in the middle and in front of each tower before a print, name a slipped end stop
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A tower end stop that slipped by 0.2 mm tilts the plane of the nozzle: +0.12 mm
in front of its own tower, -0.05 to -0.06 mm in front of the others. PRINT_START
therefore touches the bed in the middle and in front of each tower:

  DX_TURM_CHECK          compare with the stored heights (none stored: store them)
  DX_TURM_CHECK NEU=1    store new heights, after the towers were adjusted

What an end stop does to the nozzle is calculated from the running kinematics,
so it fits every CAD version. The bed itself is never perfectly flat, only the
change against the stored heights counts. A single high spot (a crumb) must not
name a tower, and a switch does not trigger at exactly the same height every
time: a suspicious result is checked again after a new homing, 10 mm further
inside.

It cannot tell a slipped end stop from a bed plate that tilted towards the same
tower, and two end stops that slipped equally look like the third one with the
opposite sign. Settings: config/d5x/d5x_turmcheck.cfg, status:
printer.d5x_turmcheck.
"""

import math

NAMES = "ABC"


def komma(value, digits=2):
    return ("%.*f" % (digits, value)).replace(".", ",")


def side(angle):
    """Where a tower stands, seen from the front of the printer."""
    x, y = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    words = ["vorn" if y < -0.3 else "hinten" if y > 0.3 else ""]
    words.append("links" if x < -0.3 else "rechts" if x > 0.3 else "")
    return " ".join(w for w in words if w)


def points(angles, radius):
    """In front of tower A, B, C, then the middle."""
    return [
        (
            radius * math.cos(math.radians(a)),
            radius * math.sin(math.radians(a)),
        )
        for a in angles
    ] + [(0.0, 0.0)]


def nozzle_rise(geo, x, y, ends, z=0.0):
    """How far the nozzle rises at (x, y) when the end stops of the towers A, B, C sit `ends` mm too high."""
    arms = geo.head_ik(geo.pose7(x, y, z))
    arms = [h + ends[k // 2] for k, h in enumerate(arms)]
    pose, _ = geo.head_fk(arms, (x, y, z, 0.0, 0.0, 0.0))
    if pose is None:
        raise ValueError("no head pose at X%.1f Y%.1f" % (x, y))
    return pose[2] - z


def pattern(geo, places, step=0.2):
    """Per tower: rise of the nozzle at the places for 1 mm at its end stop."""
    return [
        [
            nozzle_rise(geo, x, y, [step * (k == n) for k in range(3)]) / step
            for x, y in places
        ]
        for n in range(3)
    ]


def tilt(values):
    """The part of the three heights in front of the towers that is a tilt."""
    mean = sum(values[:3]) / 3.0
    return [v - mean for v in values[:3]]


def judge(change, towers):
    """change: touched heights minus stored heights (A, B, C, middle). Returns (tower, mm at its end stop, middle
    against the rim). A nozzle that sits too high touches the bed at a lower Z, hence the minus."""
    seen = [-v for v in tilt(change)]
    best = None
    for n, tower in enumerate(towers):
        shape = tilt(tower)
        size = sum(a * a for a in shape)
        mm = sum(a * b for a, b in zip(shape, seen)) / size
        rest = sum((b - mm * a) ** 2 for a, b in zip(shape, seen))
        if best is None or rest < best[0]:
            best = (rest, n, mm)
    return best[1], best[2], change[3] - sum(change[:3]) / 3.0


class D5XTurmcheck:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        getfloat = config.getfloat
        self.radius = getfloat("radius", 150.0, above=20.0)
        self.limit = getfloat("grenze_mm", 0.12, above=0.0)
        self.abort = getfloat("abbruch_mm", 0.5, above=self.limit)
        self.bowl_limit = getfloat("woelbung_mm", 0.15, above=0.0)
        self.again = getfloat("versatz_mm", 10.0, above=0.0, below=20.0)
        self.result = self.tower = ""  # "neu", "gut", "turm", "unklar"
        self.mm = self.seconds = 0.0
        self.heights = self.change = None
        self.gcode.register_command(
            "DX_TURM_CHECK",
            self.cmd_CHECK,
            desc="Bett in der Mitte und vor jedem Turm antippen: DX_TURM_CHECK [NEU=1]",
        )

    def get_status(self, eventtime):
        return {
            "ergebnis": self.result,
            "turm": self.tower,  # "A", "B", "C" or ""
            "endschalter_mm": round(self.mm, 2),
            "hoehen": self.heights,  # A, B, C, middle
            "aenderung": self.change,
            "grenze": self.limit,
            "sekunden": round(self.seconds, 1),
        }

    # ------------------------------------------------------------------ helpers
    def _run(self, script):
        self.gcode.run_script_from_command(script)

    def _touch(self, places):
        """Middle first (the head is there already), then in front of A, B, C."""
        probe = self.printer.lookup_object("probe")
        heights = {}
        for k in (3, 0, 1, 2):
            self._run("_DX_TURM_ANTIPPEN X=%.3f Y=%.3f" % places[k])
            status = probe.get_status(self.reactor.monotonic())
            heights[k] = round(status["last_z_result"], 4)
        self._run("G1 Z20 F4800")
        return [heights[k] for k in range(4)]

    def _machine(self, kin):
        """Heights stored for another geometry or other end stop values are worthless."""
        p = kin.geo.params
        ends = [r.get_homing_info().position_endstop for r in kin.head_rails]
        values = [self.radius, p["arm_length"], p["carriage_joint_radius"]]
        values += list(p["tower_angles"]) + list(p["towers_center"]) + ends
        return [round(float(v), 3) for v in values]

    def _stored(self, machine):
        saved = self.printer.lookup_object("save_variables").allVariables
        heights = saved.get("d5x_turm_hoehen")
        if not isinstance(heights, (list, tuple)) or len(heights) != 4:
            return None, ""
        if list(saved.get("d5x_turm_maschine", ())) != machine:
            return None, " (Maße der Maschine geändert)"
        return [float(v) for v in heights], ""

    def _save(self, name, values):
        text = "[%s]" % ",".join("%.4f" % v for v in values)
        self._run("SAVE_VARIABLE VARIABLE=%s VALUE=%s" % (name, text))

    # ------------------------------------------------------------------ check
    def cmd_CHECK(self, gcmd):
        self._run("_DX_NUR_AM_START NAME=DX_TURM_CHECK")
        self.result = self.tower = ""
        self.mm, self.heights, self.change = 0.0, None, None
        module = self.printer.lookup_object("d5x_kinematics")
        if (
            module.dry_run
            or self.printer.lookup_object("probe", None) is None
            or self.printer.lookup_object("save_variables", None) is None
        ):
            gcmd.respond_info("D5X Turm-Check: entfällt (Trockenlauf oder kein Betttaster)")  # fmt: skip
            return
        toolhead = self.printer.lookup_object("toolhead")
        kin = toolhead.get_kinematics()
        angles = kin.geo.params["tower_angles"]
        # in PRINT_START the nozzle was wiped just before
        stats = self.printer.lookup_object("print_stats").get_status(0.0)
        idle = stats["state"] not in ("printing", "paused")
        self._run("_DX_PROBE_READY CLEAN=%d" % idle)
        begin = toolhead.get_last_move_time()
        places = points(angles, self.radius)
        self.heights = self._touch(places)
        self.seconds = toolhead.get_last_move_time() - begin
        machine = self._machine(kin)
        stored, why = self._stored(machine)
        if stored is None or gcmd.get_int("NEU", 0):
            self._save("d5x_turm_hoehen", self.heights)
            self._save("d5x_turm_maschine", machine)
            self.result = "neu"
            gcmd.respond_info(
                "D5X Turm-Check: Höhen gespeichert%s, ab jetzt wird damit"
                " verglichen" % why
            )
            return
        n, mm, bowl = self._compare(kin.geo, places, self.heights, stored)
        if abs(mm) < self.limit and abs(bowl) < self.bowl_limit:
            self._good(gcmd, mm)
            return
        # A crumb under the nozzle is gone 10 mm further inside, a slipped end stop is not.
        gcmd.respond_info(
            "D5X Turm-Check: auffällig, fährt neu nach oben und tippt %.0f mm"
            " daneben noch einmal an" % self.again
        )
        self._run("G28\n_DX_PROBE_READY CLEAN=0")
        near = points(angles, self.radius - self.again)
        near[3] = (self.again, 0.0)
        n2, mm2, bowl2 = self._compare(kin.geo, near, self._touch(near), stored)
        if abs(mm2) < self.limit and abs(bowl2) < self.bowl_limit:
            gcmd.respond_info("D5X Turm-Check: beim zweiten Mal unauffällig (Schmutz auf dem Bett?)")  # fmt: skip
            self._good(gcmd, mm2)
        elif (
            n == n2 and mm * mm2 > 0.0 and min(abs(mm), abs(mm2)) >= self.limit
        ):
            self._bad(gcmd, n, (mm + mm2) / 2.0, side(angles[n]))
        else:
            self.result = "unklar"
            gcmd.respond_raw(
                "!! D5X Turm-Check: Die Höhen haben sich geändert, passen aber"
                " zu keinem einzelnen Endschalter. Liegt die Druckplatte"
                " sauber und flach auf? Danach DX_TURM_CHECK. Der Druck geht"
                " weiter, das Bettnetz wird neu gemessen."
            )

    def _compare(self, geo, places, heights, stored):
        change = [a - b for a, b in zip(heights, stored)]
        self.change = [round(v, 3) for v in change]
        return judge(change, pattern(geo, places))

    def _good(self, gcmd, mm):
        self.result, self.mm = "gut", mm
        gcmd.respond_info(
            "D5X Turm-Check: gut (Türme höchstens %s mm anders als beim"
            " Vergleich, Grenze %s mm)" % (komma(abs(mm)), komma(self.limit))
        )

    def _bad(self, gcmd, n, mm, where):
        self.result, self.tower, self.mm = "turm", NAMES[n], mm
        text = (
            "Turm %s (%s): Endschalter ist etwa %s mm nach %s verrutscht."
            " Schraube am Endschalter %s prüfen. Sitzt sie fest, liegt die"
            " Druckplatte schief. Danach DX_TURM_CHECK NEU=1."
            % (
                NAMES[n],
                where,
                komma(abs(mm), 1),
                "oben" if mm > 0.0 else "unten",
                NAMES[n],
            )
        )
        if abs(mm) >= self.abort:
            self._run("TURN_OFF_HEATERS")
            raise gcmd.error("Druck abgebrochen: " + text)
        gcmd.respond_raw(
            "!! D5X Turm-Check: %s Der Druck geht weiter, das Bettnetz wird"
            " neu gemessen." % text
        )


def load_config(config):
    return D5XTurmcheck(config)
