# SPDX-License-Identifier: AGPL-3.0-or-later
"""Timeline of one phantom print: every motion of the whole job, computed once before the playback.

The G-code of the slicer only says "PRINT_START", "T3", "D5X_PRIME_STATION"; what the machine does for these
lives in the printer's macros. Here they are written out as motion on the CAD v15 positions (docks and cleaning
station of the machine file): homing, self test, tool offset calibration of the tools the file uses, bed probing, every tool
change, purge and wipe, print end. The choreography is an assumption until the macros of the real printer are
taught (anteach): see SEQUENCE_NOTES.

The result is one array per segment (end point, end time, trapezoid, carried tool, kind, step). The server only
keeps the clock (Player); the device page gets the arrays once and moves the machine itself, so the playback is
as smooth at 100x as at 1x and does not depend on how fast the server answers.
"""
from __future__ import annotations

import json
import math
import re
import struct
import time

import numpy as np

from d5x_twin.planner import planner_limits

from . import duesen_xy

_XY_CFG: list = []


def xy_station():
    """The pin station of duesen_xy_station.json (None when the file is missing)."""
    if not _XY_CFG:
        try:
            _XY_CFG.append(duesen_xy.load())
        except OSError:
            _XY_CFG.append(None)
    return _XY_CFG[0]

TRAVEL, PRINT, SEQ, PURGE, PROBE = range(5)
WORD = re.compile(r"([XYZEFSPIJ])\s*([-+]?[0-9]*\.?[0-9]+)")
HEAT = re.compile(r"^(M104|M109|M106|M107|M140|M190|M141|M191|SET_HEATER_TEMPERATURE|PRINT_START|START_PRINT|TURN_OFF_HEATERS)\b")
DEFAULT_COLORS = ["#E5731A", "#338CE6", "#D93340", "#40B359", "#8C59CC", "#E6C726", "#1AA6B3", "#737373", "#1A237E"]   # T0-T7, last one: the pen
N_TOOLS = len(DEFAULT_COLORS)
NOZZLES = (0, 1, 2, 3, 4, 5, 6, 7)
PEN = 8          # the pen has no T number and no dock of its own, internally it is tool 8 (like Klipper)
PEN_START = 0    # CAD v25: pen S0 is the chosen one until another is named (like Klipper)
PEN_SLOT = 7     # pen place S0..S7 in the pen row under the docks (CAD v25 counts them S1..S8); S7 is drawn with a pen
PEN_VIA_Y = -161.0   # CAD v25: the head changes its height between the two rows here, in front of both
SEQUENCE_NOTES = (
    "Werkzeugversatz: nur die Werkzeuge, die die Datei benutzt; jedes davon tastet die Bettmitte an und fährt vor die Kamera K3 (Messverfahren am Drucker noch offen).",
    "Bettmessung: Düsentaster, nur im Druckbereich der ersten Schicht samt Brim, Stützen und Reinigungsturm (5 mm Rand), gerechnet wie Klipper BED_MESH_CALIBRATE ADAPTIVE=1; bei großen Teilen das ganze Bett (Radius 180 mm, 29 Punkte).",
    "Dock: gerade in y von der Anfahrlinie zum Dockplatz und zurück, 20 mm/s (Makro _TOOLCHANGE, dock_f 1200).",
    "Reinigung: Bahn der Teiledatei (cleaning_station.path), Spülmenge aus D5X_PRIME_STATION MM3.",
)
# speeds of the sequences, mm/s
V_TRAVEL, V_HOME, V_HOME_SLOW, V_DOCK, V_WIPE, V_PROBE, V_TEST = 300.0, 80.0, 10.0, 20.0, 100.0, 6.0, 250.0
V_TOOL, V_DOCK_NEAR, ENGAGE = 500.0, 150.0, 26.0   # to the docks; in and out of a dock; last mm into it at V_DOCK
XY_EVERY = 0               # automatic nozzle XY check after every n-th tool change; 0 = off (Tom 22.12.: calibrate only before a print)
PARK_Y = 150.0             # cloud macros.cfg end_park_y
STATION_CLEAR_Z = 40.0     # out of the cleaning station straight up to here (D5X_PRIME_STATION exit_z 40), Frage 8
PURGE_FLOW = 12.0          # mm^3/s (macro: E300 mm/min of 1.75 filament)
# bed mesh of the printer (d5x_mesh.cfg, [bed_mesh] of a round bed)
MESH_RADIUS, MESH_COUNT, MESH_MARGIN = 180.0, 7, 5.0
POLYGON = re.compile(r"\bPOLYGON=(\[\s*\[.*?\]\s*\])")


FIRST_LAYER = re.compile(r"\bPRINT_(?:MIN|MAX)=\s*([-+]?[0-9.]+),([-+]?[0-9.]+)")


def _filament_slots(values):
    # Orca stores eight filament slots. Ten-entry files already use physical IDs.
    items = values.split(";")[:N_TOOLS]
    slots = NOZZLES if len(items) <= len(NOZZLES) else range(N_TOOLS)
    return zip(slots, items)


def filament_info(text: str) -> tuple[list[str], list[str]]:
    """Filament colours and types per tool out of the configuration block of the slicer."""
    col, typ = list(DEFAULT_COLORS), ["PLA"] * N_TOOLS
    m = re.search(r"^;\s*filament_colou?r\s*=\s*(.+)$", text, re.M)
    if m:
        for i, c in _filament_slots(m.group(1)):
            c = c.strip().strip('"')
            if re.fullmatch(r"#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?", c):
                col[i] = c[:7]
    m = re.search(r"^;\s*filament_type\s*=\s*(.+)$", text, re.M)
    if m:
        for i, c in _filament_slots(m.group(1)):
            if c.strip():
                typ[i] = c.strip().strip('"')[:12]
    return col, typ


def print_area(lines: list[str]) -> tuple[float, float, float, float] | None:
    """Bounding box (xmin, ymin, xmax, ymax) of what the file prints (lines: upper case, no comments).
    PRINT_MIN/PRINT_MAX of PRINT_START is the first layer as the slicer sees it, with brim, skirt, supports and
    prime tower; the EXCLUDE_OBJECT_DEFINE polygons (objects only) are added to it. Without either: the
    extruding moves after PRINT_START."""
    pts = []
    for s in lines:
        if s.startswith(("PRINT_START", "START_PRINT")):
            found = FIRST_LAYER.findall(s)
            if len(found) == 2:
                pts += [(float(x), float(y)) for x, y in found]
    for s in lines:
        if s.startswith("EXCLUDE_OBJECT_DEFINE") and (m := POLYGON.search(s)):
            pts += [(float(p[0]), float(p[1])) for p in json.loads(m.group(1))]
    if not pts:
        gpos, rel, erel, e_abs = [0.0, 0.0], False, False, 0.0
        started = not any(s.startswith(("PRINT_START", "START_PRINT")) for s in lines)
        for s in lines:
            if s.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
                w = {k: float(v) for k, v in WORD.findall(s[2:])}
                new = [gpos[k] + w[c] if rel and c in w else w.get(c, gpos[k]) for k, c in enumerate("XY")]
                de = 0.0
                if "E" in w:
                    de = w["E"] if erel else w["E"] - e_abs
                    e_abs = e_abs + w["E"] if erel else w["E"]
                if started and de > 0 and new != gpos:
                    pts += [tuple(gpos), tuple(new)]
                gpos = new
            elif s.startswith(("PRINT_START", "START_PRINT")):
                started = True
            elif s in ("G90", "G91"):
                rel = s == "G91"
            elif s in ("M82", "M83"):
                erel = s == "M83"
            elif s.startswith("G92"):
                e_abs = {k: float(v) for k, v in WORD.findall(s[3:])}.get("E", e_abs)
    if not pts:
        return None
    x, y = zip(*pts)
    return min(x), min(y), max(x), max(y)


def mesh_points(area: tuple | None = None) -> tuple[list[tuple[float, float]], bool]:
    """Probe points of the round bed mesh as klippy/extras/bed_mesh.py makes them for ADAPTIVE=1
    (set_adaptive_mesh and _generate_points). Returns (points, True if only the print area is probed)."""
    radius, origin, count, adapted = MESH_RADIUS, (0.0, 0.0), MESH_COUNT, False
    if area is not None:
        lo = [max(area[k] - MESH_MARGIN, -MESH_RADIUS) for k in (0, 1)]
        hi = [min(area[k + 2] + MESH_MARGIN, MESH_RADIUS) for k in (0, 1)]
        size = [hi[k] - lo[k] for k in (0, 1)]
        n = [math.ceil(MESH_COUNT * (size[k] / (2 * MESH_RADIUS))) for k in (0, 1)]
        least = 4 if max(n) > 6 and min(n) < 4 else 3
        n = [max(least, c) for c in n]
        size = [max(size[k], n[k]) for k in (0, 1)]
        r = math.sqrt(size[0] ** 2 + size[1] ** 2) / 2
        o = (lo[0] + size[0] / 2, lo[1] + size[1] / 2)
        if r + math.hypot(*o) < MESH_RADIUS:
            radius, origin, adapted = r, o, True
            count = max(n) + 1 - max(n) % 2          # a round mesh needs an odd number
    dist = math.floor(2 * radius / (count - 1) * 100) / 100
    half = (count // 2) * dist
    pts = []
    for i in range(count):
        y = -half + i * dist
        for j in range(count):
            x = -half + j * dist if i % 2 == 0 else half - j * dist
            if math.sqrt(x * x + y * y) <= radius:           # corners outside the circle are dropped
                pts.append((origin[0] + x, origin[1] + y))
    return pts, adapted


TC_HOOK = None          # f(tool) -> {'extra_s': ..} set by the hub (realism); None = ideal tool change

class Builder:
    """Collects segments; knows the head position, the carried tool and the height of the printed part."""

    def __init__(self, kin, limits: dict | None = None):
        self.kin = kin
        m = kin.m
        self.lim = limits or planner_limits(m)
        dk = m.raw["docks"]
        self.docks = {int(t["index"]): (float(t["dock"]["x"]), float(t["dock"]["y"]), float(t["dock"]["z_tip"])) for t in m.raw["tools"] if "dock" in t}
        p = dk.get("pens")
        self.pens = [(float(x), float(p["y_row"]), float(p["z_tip"])) for x in p["x"]] if p else []
        self.set_pen(PEN_START)                      # not in "active": no nozzle
        self.active = sorted(int(t["index"]) for t in m.raw["tools"] if t.get("active", True))
        self.approach_y = float(dk["y_row"]) + float(dk["safe_dx"])
        cs = m.raw.get("cleaning_station") or {}
        self.station = [tuple(float(v) for v in p) for p in cs.get("path", [])]
        cams = {c["name"]: c for c in m.raw.get("cameras", [])}
        self.cam_point = (0.0, -40.0, float(cams.get("K3", {}).get("target", [0, 0, 12])[2]))
        zref = float(kin.hexa.ik((0.0, 0.0, 0.0)).zc.max())
        self.z_home = math.floor(m.zc_max - 5.0 - zref)
        self.start = (0.0, 0.0, 250.0)
        self.pos = self.start
        self.tool = -1                      # carried tool, -1 = empty head
        self.part_top = 0.0
        # segments
        self.P: list = []
        self.V: list = []                   # commanded speed
        self.A: list = []
        self.K: list = []
        self.T: list = []
        self.S: list = []
        self.D: list = []                   # dwell seconds (segments without motion)
        self.steps: list = []
        self.probes: list = []              # (segment index, x, y)
        self.heat: list = []                # (segment index, line)
        self.waits: list = []               # (segment index, "bed" | "tool"): the clock holds until the heater is there
        self.path: list = []                # extruded rows x0 y0 z0 x1 y1 z1 segment tool
        self.obj_ranges: dict = {}          # EXCLUDE_OBJECT name (upper case) -> [[first row, end row), ...] of self.path
        self.obj = None                     # object of the G-code between EXCLUDE_OBJECT_START and _END
        self.obj_segs: dict = {}            # EXCLUDE_OBJECT name -> [[first segment, end segment), ...] of its blocks
        self.start_end = 0                  # segment index at which the start sequence ends
        self.cal_tools: list = []           # tools whose offset the start sequence calibrates
        self.cal_marks: list = []           # (segment index, tool): the tool has been looked at by K3

    # ------------------------------------------------------------------ basics
    def step(self, label: str, phase: str):
        if self.steps and self.steps[-1]["seg"] == len(self.P):
            self.steps[-1] = {"label": label, "phase": phase, "seg": len(self.P)}
        elif not self.steps or self.steps[-1]["label"] != label:
            self.steps.append({"label": label, "phase": phase, "seg": len(self.P)})

    def move(self, p, v: float = V_TRAVEL, kind: int = SEQ, a: float | None = None):
        # called once per G-code move (1.3 million times for 3000 tool changes): plain comparisons, no generator
        p = (float(p[0]), float(p[1]), float(p[2]))
        q = self.pos
        if abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6 and abs(p[2] - q[2]) < 1e-6:
            return
        if not self.steps:
            self.step("Drucken", "print")
        lim = self.lim
        self.P.append(p)
        self.V.append(min(max(v, 0.1), lim["max_velocity"]))
        self.A.append(min(a or lim["max_accel"], lim["max_accel"]))
        self.K.append(kind)
        self.T.append(self.tool)
        self.S.append(len(self.steps) - 1)
        self.D.append(0.0)
        self.pos = p

    def dwell(self, seconds: float, kind: int = SEQ):
        if not self.steps:
            self.step("Drucken", "print")
        self.P.append(self.pos)
        self.V.append(1.0)
        self.A.append(self.lim["max_accel"])
        self.K.append(kind)
        self.T.append(self.tool)
        self.S.append(len(self.steps) - 1)
        self.D.append(max(float(seconds), 0.01))

    @property
    def z_safe(self) -> float:
        return min(max(self.part_top + 5.0, 40.0), 480.0)

    def lift_clear(self):
        """Straight up above the printed part, never down."""
        if self.pos[2] < self.z_safe and self.pos[1] > -240.0:
            self.move((self.pos[0], self.pos[1], self.z_safe), 150.0)

    # ------------------------------------------------------------------ sequences
    def homing(self, phase="start"):
        self.step("Referenzfahrt: alle Wagen zu den Endschaltern", phase)
        x, y, z = self.pos
        self.move((x, y, max(z, self.z_safe)), V_HOME)
        self.move((0.0, 0.0, self.z_home), V_HOME)
        self.dwell(0.4)
        self.step("Referenzfahrt: langsam nachtasten", phase)
        self.move((0.0, 0.0, self.z_home - 8.0), 30.0)
        self.move((0.0, 0.0, self.z_home), V_HOME_SLOW)
        self.dwell(0.4)

    def self_test(self):
        self.step("Selbsttest: Antriebe im Kreis", "start")
        r, z = 150.0, 260.0
        self.move((r, 0.0, z))
        for k in range(1, 73):
            a = 2 * math.pi * k / 72
            self.move((r * math.cos(a), r * math.sin(a), z), V_TEST)
        self.step("Selbsttest: Richtung Turm A, B, C und Hub", "start")
        for n in ("A", "B", "C"):
            a = math.radians(self.kin.m.tower_angle[n])
            self.move((170.0 * math.cos(a), 170.0 * math.sin(a), 150.0), V_TEST)
            self.move((0.0, 0.0, 150.0), V_TEST)
        self.move((0.0, 0.0, 40.0), 150.0)
        self.move((0.0, 0.0, 420.0), 150.0)
        self.step(f"Selbsttest: Dockreihe prüfen ({len(self.active)} Werkzeuge)", "start")
        xs = [self.docks[i][0] for i in self.active]
        z = self.docks[0][2]
        self.move((min(xs), self.approach_y, z))
        for i in self.active:
            self.move((self.docks[i][0], self.approach_y, z), 150.0)
            self.dwell(0.25)
        if self.pens:
            self.step(f"Selbsttest: Stiftreihe prüfen ({len(self.pens)} Plätze)", "start")
            zp = self.pens[0][2]
            self.to_dock(self.pens[0][0], zp)
            for x, _y, _z in self.pens:
                self.move((x, self.approach_y, zp), 150.0)
                self.dwell(0.25)
            self.move((self.pens[-1][0], PEN_VIA_Y, zp), 150.0)
        if self.station:
            self.step("Selbsttest: Reinigungsstation anfahren", "start")
            self.enter_station()
            for p in self.station[1:]:
                self.move(p, V_WIPE)
            self.leave_station((0.0, 0.0, 150.0))

    def set_pen(self, slot: int):
        """Which pen place S0..S7 the pen belongs to. Before v25 (no pen row) it sits in nozzle dock 7."""
        self.pen_slot = min(max(int(slot), 0), len(self.pens) - 1) if self.pens else PEN_SLOT
        self.docks[PEN] = self.pens[self.pen_slot] if self.pens else self.docks[7]

    def name(self, t: int) -> str:
        return f"Stift S{self.pen_slot}" if t == PEN and self.pens else f"T{t}"

    def to_dock(self, x: float, z: float):
        """To the approach point of a dock or pen place; between the two rows only in front of both (PEN_VIA_Y)."""
        self.lift_clear()
        if self.pens:
            px, py, pz = self.pos
            if py < PEN_VIA_Y and abs(pz - z) > 1.0:
                self.move((px, PEN_VIA_Y, pz), V_DOCK_NEAR)
            if z < self.docks[0][2] - 1.0:
                self.move((x, PEN_VIA_Y, z), V_TOOL)
        self.move((x, self.approach_y, z), V_TOOL)

    def dock_tool(self, phase="change", prefix=""):
        """Park the carried tool in its dock."""
        t = self.tool
        if t < 0:
            return
        x, y, z = self.docks[t]
        self.step(f"{prefix}{self.name(t)} ins Dock: Anfahrt", phase)
        self.to_dock(x, z)
        self.step(f"{prefix}{self.name(t)} im Dock ablegen", phase)
        self.move((x, y + ENGAGE, z), V_DOCK_NEAR)
        self.move((x, y, z), V_DOCK)
        self.dwell(0.5)
        self.tool = -1
        self.dwell(0.3)
        self.move((x, y + ENGAGE, z), V_DOCK)
        self.move((x, self.approach_y, z), V_DOCK_NEAR)

    def pick_tool(self, t: int, phase="change", prefix=""):
        x, y, z = self.docks[t]
        self.step(f"{prefix}{self.name(t)} holen: Anfahrt", phase)
        self.to_dock(x, z)
        self.step(f"{prefix}{self.name(t)} aus dem Dock aufnehmen", phase)
        self.move((x, y + ENGAGE, z), V_DOCK_NEAR)
        self.move((x, y, z), V_DOCK)
        self.dwell(0.5)
        self.tool = t
        self.dwell(0.3)
        self.move((x, y + ENGAGE, z), V_DOCK)
        self.move((x, self.approach_y, z), V_DOCK_NEAR)

    def change(self, t: int, phase="change"):
        if t == self.tool or t not in self.docks:
            return False
        prefix = f"Werkzeugwechsel {self.name(self.tool)} → {self.name(t)}: " if self.tool >= 0 else f"Werkzeug {self.name(t)}: "
        self.dock_tool(phase, prefix)
        self.pick_tool(t, phase, prefix)
        if TC_HOOK is not None:                       # tolerances (realism.py): re-clamp, settling; AFTER the change, never in the middle
            r = TC_HOOK(t)
            if r and r.get("extra_s", 0.0) > 0.0:
                self.dwell(r["extra_s"])
        return True

    def enter_station(self):
        p0 = self.station[0]
        if math.hypot(self.pos[0] - p0[0], self.pos[1] - p0[1]) < 1.0 and self.pos[2] <= 45.0:
            return
        self.lift_clear()
        z = max(self.z_safe, 80.0)
        self.move((p0[0], p0[1], z))
        self.move(p0, 120.0)

    def at_station(self, margin: float = 25.0) -> bool:
        """Head over the cleaning station (inside the box around its path, low). Frage 8 (18.12.): the old test
        `y < -240` belonged to the station of CAD v18; the station of CAD v21 Bau 7 lies at y -149..-190, so the head
        left it diagonally, the nozzle still at wiping height, through wiper and lip."""
        if not self.station:
            return False
        xs = [p[0] for p in self.station]
        ys = [p[1] for p in self.station]
        x, y, z = self.pos
        return (min(xs) - margin <= x <= max(xs) + margin and min(ys) - margin <= y <= max(ys) + margin
                and z < STATION_CLEAR_Z)

    def leave_station(self, to=None):
        """Away from the station towards the bed, high enough above the part; `to` = point to travel on to.
        Out of the station only straight up (to STATION_CLEAR_Z or above the part), then sideways."""
        x, y, z = self.pos
        zs = max(self.z_safe, to[2] if to else 0.0)
        if self.at_station():
            self.move((x, y, max(z, STATION_CLEAR_Z, self.z_safe)), 60.0)
        elif y < -240.0:
            self.move((x, y, max(z, 40.0)), 60.0)
            self.move((x, -232.0 if zs < 300.0 else self.approach_y, max(zs, 40.0)), 150.0)
        if to is not None:
            self.move((to[0], to[1], max(to[2], self.z_safe)))

    def wipe(self, mm3: float = 10.0, phase="wipe", prefix=""):
        if not self.station or self.tool < 0:
            return
        who = f"{prefix}T{self.tool}"
        self.step(f"{who}: zur Reinigungsstation", phase)
        self.enter_station()
        self.move(self.station[1], 40.0)
        if mm3 > 0:
            self.step(f"{who}: spülen ({mm3:.1f} mm³)", phase)
            self.dwell(max(1.0, mm3 / PURGE_FLOW), PURGE)
            self.dwell(0.6)
        self.step(f"{who}: Düse abstreifen", phase)
        for p in self.station[2:]:
            self.move(p, V_WIPE)

    # ------------------------------------------------------------------ nozzle XY check at the pin (cloud 2.2, F2/F5)
    def xy_check(self, tools, auto: bool = False, how: str = "pin"):
        """NOZZLE_XY_CHECK: fetch each tool in turn (the carried one first) and touch the pin four times
        (keyframes of duesen_xy.py). auto = the check after every XY_EVERY-th change (_NOZZLE_XY_MAYBE)."""
        cfg = xy_station()
        if cfg is None:
            return
        order = sorted({int(t) for t in tools if int(t) in self.docks}, key=lambda t: (t != self.tool, t))
        px, py, pz = cfg["station"]["pin"]["center_top"]
        hz = pz + float(cfg["probe"]["hover"])
        what = "Spule (Wirbelstrom)" if how == "eddy" else "Pin"
        for t in order:
            if t != self.tool:
                self.change(t)
            if self.tool != t:
                continue
            tag = f"Düsen-XY-Prüfung T{t}" + (f" (automatisch nach {XY_EVERY} Wechseln)" if auto else "")
            self.step(f"{tag}: Anfahrt", "change")
            self.lift_clear()
            z_travel = max(40.0, self.pos[2])
            self.move((self.pos[0], self.pos[1], z_travel), V_DOCK_NEAR)
            self.move((px, py, z_travel), V_TOOL)
            self.move((px, py, hz), V_DOCK_NEAR)
            self.step(f"{tag}: {what} antasten (Z, +X, −X, +Y, −Y)", "change")
            for _t, x, y, z, _ev in duesen_xy.keyframes(cfg, (0.0, 0.0)):
                self.move((x, y, z), float(cfg["probe"]["travel_speed"]) if not _ev.startswith("Kontakt") else
                          float(cfg["probe"]["probe_speed"]))
                if _ev.startswith("Kontakt"):
                    self.dwell(0.15)
            self.step(f"{tag}: Versatz bewerten und speichern", "change")
            self.dwell(0.4)
            self.move((px, py, z_travel), V_DOCK_NEAR)
            self.move((px, self.approach_y, z_travel), V_DOCK_NEAR)

    def pause_park(self, label: str, seconds: float = 5.0):
        """PAUSE / M600 / M601 in the file: lift, park in front (end_park_y of macros.cfg), wait. The real machine
        waits for RESUME; the twin waits `seconds`."""
        self.step(f"{label}: Kopf anheben und parken", "change")
        self.lift_clear()
        x, y, z = self.pos
        zp = min(max(z + 10.0, self.z_safe), 480.0)
        self.move((x, y, zp), 60.0)
        self.move((0.0, PARK_Y, zp))
        self.step(f"{label}: wartet auf Fortsetzen (Twin: {seconds:.0f} s)", "change")
        self.dwell(seconds)

    def offsets(self, tools, first: int = 1, total: int | None = None):
        """Offset calibration of the given tools only (those the print file uses). first/total: numbering when
        the caller goes through its own list one tool at a time."""
        self.cal_tools = sorted(t for t in set(tools) if t in self.docks)
        which = ", ".join(f"T{t}" for t in self.cal_tools)
        for k, t in enumerate(self.cal_tools, first):
            pre = f"Kalibrierung Werkzeugversatz {k}/{total or len(self.cal_tools)} ({which}): "
            self.change_cal(t, pre)
            self.step(f"{pre}T{t} Höhe antasten", "start")
            self.move((0.0, 0.0, 60.0))
            self.move((0.0, 0.0, 8.0), 80.0)
            self.move((0.0, 0.0, 0.05), V_PROBE, PROBE)
            self.dwell(0.4, PROBE)
            self.probes.append((len(self.P), 0.0, 0.0))
            self.move((0.0, 0.0, 8.0), 20.0)
            self.step(f"{pre}T{t} Lage vor Kamera K3 messen", "start")
            c = self.cam_point
            self.move(c, 80.0)
            self.dwell(1.2)
            self.cal_marks.append((len(self.P), t))
            self.move((c[0], c[1], 60.0), 80.0)

    def change_cal(self, t: int, prefix: str):
        self.dock_tool("start", prefix)
        self.pick_tool(t, "start", prefix)

    # ------------------------------------------------------------------ machine calibration (Tom, 06.12.2026)
    def cal_tower(self, k: int):
        """Top: one carriage alone to its end stop (k = 1, 2, 3 = tower A, B, C)."""
        name = "ABC"[k - 1]
        a = math.radians(self.kin.m.tower_angle[name])
        x, y = 40.0 * math.cos(a), 40.0 * math.sin(a)
        self.step(f"Kalibrierung oben: Turm {k} allein zum Endschalter", "start")
        px, py, pz = self.pos
        self.move((px, py, max(pz, self.z_safe)), V_HOME)
        self.move((x, y, self.z_home - 30.0), V_HOME)
        top = self.z_home - 8.0          # simulated touch height: off the middle the carriage limit is reached earlier
        self.move((x, y, top - 6.0), 30.0)
        self.move((x, y, top), V_HOME_SLOW)
        self.dwell(0.5)
        self.move((x, y, top - 4.0), 20.0)
        self.move((x, y, top), V_HOME_SLOW)
        self.dwell(0.4)

    def cal_top_all(self):
        """Top: all three carriages together (the reference of the head)."""
        self.step("Kalibrierung oben: alle drei Türme zusammen", "start")
        px, py, pz = self.pos
        self.move((px, py, max(pz, self.z_safe)), V_HOME)
        self.move((0.0, 0.0, self.z_home - 8.0), V_HOME)
        self.move((0.0, 0.0, self.z_home), V_HOME_SLOW)
        self.dwell(0.5)

    RIM_RADIUS = 190.0

    def rim(self):
        """One circle round the plate at its outer diameter (travel check before the print)."""
        self.step("Kalibrierung: einmal rund um die Platte", "start")
        px, py, pz = self.pos
        self.move((px, py, max(pz, self.z_safe)), V_HOME)
        R, z, n = self.RIM_RADIUS, 40.0, 36
        self.move((R, 0.0, z), V_HOME)
        for i in range(1, n + 1):
            a = 2.0 * math.pi * i / n
            self.move((R * math.cos(a), R * math.sin(a), z), 200.0)
        self.move((0.0, 0.0, z), V_HOME)

    def center_touch(self, label: str = "Düse in der Bettmitte aufsetzen", times: int = 1):
        """Nozzle set down once in the middle of the bed (load cell of the INDX head): height of the bed."""
        self.lift_clear()
        for k in range(times):
            self.step(label if times == 1 else f"{label} ({k + 1}/{times})", "start")
            self.move((0.0, 0.0, 8.0), 250.0)
            self.move((0.0, 0.0, 0.05), V_PROBE * 2, PROBE)
            self.dwell(0.3, PROBE)
            self.probes.append((len(self.P), 0.0, 0.0))
            self.move((0.0, 0.0, 8.0), 30.0)

    def bed_probe(self, area: tuple | None = None):
        """Bed mesh; area = bounding box of the print (print_area), None = the whole bed."""
        pts, adapted = mesh_points(area)
        what = "Bettmessung (nur Druckbereich)" if adapted else "Bettmessung"
        self.lift_clear()
        for k, (x, y) in enumerate(pts, 1):
            self.step(f"{what}: Punkt {k}/{len(pts)}", "start")
            self.move((x, y, 6.0), 250.0)
            self.move((x, y, 0.05), V_PROBE * 2, PROBE)
            self.dwell(0.15, PROBE)
            self.probes.append((len(self.P), x, y))
            self.move((x, y, 6.0), 30.0)

    def start_sequence(self, tool: int, wipe_mm3: float | None, used=(), area: tuple | None = None):
        """PRINT_START: wipe_mm3 = None when the file itself calls D5X_PRIME_STATION next; used = the further
        tools of the file (the start tool is always calibrated); area = print_area of the file."""
        # Tom's order (2026-12-06): top (all three, then each tower), circle round the plate, pick the tool, wait for the bed,
        # heat the tool, clean it, then level the bed.
        self.dock_tool("start")
        self.homing("start")
        self.self_test()
        self.step("Aufheizen: Bett und Kammer starten", "start")
        self.dwell(0.5)
        self.cal_top_all()
        for k in (1, 2, 3):
            self.cal_tower(k)
        self.rim()
        self.offsets({tool, *used})
        if self.tool != tool:                          # else the start tool was calibrated last and stays on the head
            self.dock_tool("start", "Kalibrierung abgeschlossen: ")
            self.pick_tool(tool, "start", "Druckwerkzeug: ")
        self.step("Warten auf Bett und Platte", "start")
        self.move((0.0, 0.0, 200.0))
        self.dwell(20.0)
        self.waits.append((len(self.P), "bed"))            # PRINT_START: M190 - nothing goes on before the bed is warm
        self.step("Düse aufheizen", "start")
        self.dwell(8.0)
        self.waits.append((len(self.P), "tool"))           # PRINT_START: M109 - the tool heats only now
        self.wipe(0.0 if wipe_mm3 is None else wipe_mm3, "start", "Werkzeug säubern: ")
        self.step("Bettmessung: Anfahrt", "start")
        self.leave_station((0.0, -120.0, 20.0))
        self.center_touch()                                # once in the middle first: the mesh is zeroed there
        self.bed_probe(area)

    def end_sequence(self):
        self.step("Druckende: abheben", "end")
        x, y, z = self.pos
        self.move((x, y, max(min(z + 10.0, 500.0), self.z_safe)), 30.0)
        self.dock_tool("end", "Druckende: ")
        self.step("Druckende: parken, Heizungen aus", "end")
        self.move((0.0, 0.0, self.z_home - 20.0))

    # ------------------------------------------------------------------ result
    def finish(self) -> "Timeline":
        n = len(self.P)
        P = np.array([self.start] + self.P, float).reshape(-1, 3)
        d = np.linalg.norm(np.diff(P, axis=0), axis=1)
        V = np.array(self.V, float)
        A = np.array(self.A, float)
        D = np.array(self.D, float)
        # look-ahead like the planner (square corner velocity), without the minimum cruise ratio
        J = np.zeros(n + 1)
        if n > 1:
            u = np.diff(P, axis=0) / np.maximum(d, 1e-12)[:, None]
            c = np.clip(-(u[1:] * u[:-1]).sum(1), -1.0, 1.0)
            s = np.sqrt(0.5 * (1.0 - c))
            jd = self.lim["square_corner_velocity"] ** 2 * (math.sqrt(2.0) - 1.0) / self.lim["max_accel"]
            with np.errstate(divide="ignore"):
                v2 = np.where(s < 1.0 - 1e-9, s / np.maximum(1.0 - s, 1e-9) * jd * np.minimum(A[1:], A[:-1]), np.inf)
            v2 = np.minimum(v2, np.minimum(V[1:], V[:-1]) ** 2)
            v2[(d[1:] < 1e-9) | (d[:-1] < 1e-9)] = 0.0
            J[1:n] = v2
        v = J.tolist()
        grow = (2.0 * A * d).tolist()
        for i in range(n):
            w = v[i] + grow[i]
            if w < v[i + 1]:
                v[i + 1] = w
        for i in range(n - 1, -1, -1):
            w = v[i + 1] + grow[i]
            if w < v[i]:
                v[i] = w
        v = np.array(v)
        v0, v1 = np.sqrt(v[:-1]), np.sqrt(v[1:])
        vc = np.sqrt(np.minimum(V ** 2, 0.5 * (v[:-1] + v[1:]) + A * d))
        vc = np.maximum(vc, np.maximum(v0, v1))
        da, dd = (vc ** 2 - v0 ** 2) / (2 * A), (vc ** 2 - v1 ** 2) / (2 * A)
        dur = (vc - v0) / A + (vc - v1) / A + np.maximum(d - da - dd, 0.0) / np.maximum(vc, 1e-9)
        still = d < 1e-9
        dur[still] = D[still]
        v0[still] = vc[still] = v1[still] = 0.0
        t1 = np.cumsum(dur)
        total = float(t1[-1]) if n else 0.0

        def t_of(seg: int) -> float:                 # time at which segment `seg` begins
            return 0.0 if seg <= 0 else float(t1[min(seg, n) - 1])

        steps = [{"label": s["label"], "phase": s["phase"], "t": round(t_of(s["seg"]), 3)} for s in self.steps]
        return Timeline(P=P, t1=t1, trap=np.column_stack([v0, vc, v1, A]).astype(np.float32) if n else np.zeros((0, 4), np.float32),
                        tool=np.array(self.T, np.int8), kind=np.array(self.K, np.uint8), step=np.array(self.S, np.uint16),
                        steps=steps, probes=[[round(t_of(s), 3), x, y] for s, x, y in self.probes],
                        heat=[(t_of(s), line) for s, line in self.heat],
                        waits=[(t_of(s), kind) for s, kind in self.waits],
                        path=np.array(self.path, np.float32).reshape(-1, 8), duration=total, start_end=t_of(self.start_end),
                        cal_tools=list(self.cal_tools), obj_ranges={k: [list(r) for r in v] for k, v in self.obj_ranges.items()},
                        obj_segs={k: [list(r) for r in v] for k, v in self.obj_segs.items()})

class Timeline:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def skip_entry(self, name: str, seg: int) -> dict:
        """An object skipped (EXCLUDE_OBJECT) at timeline segment `seg`, in the fields the page's applySkips reads
        (the same fields as the Klipper-following twin): the object's rows of `path`, the first row not printed yet,
        height None."""
        ranges = (getattr(self, "obj_ranges", None) or {}).get(str(name).upper(), [])
        path = getattr(self, "path", None)
        if seg is None or seg < 0 or path is None or not len(path):
            first = 0
        else:
            first = int(np.searchsorted(path[:, 6], float(seg), side="left"))
        return {"ranges": [list(r) for r in ranges], "from": first, "height": None}

    def at(self, t: float) -> dict:
        """Position, velocity vector, segment, carried tool and step at time t."""
        n = len(self.t1)
        if not n:
            return {"p": self.P[0].copy(), "v": np.zeros(3), "seg": -1, "frac": 0.0, "tool": -1, "step": None, "kind": SEQ}
        t = min(max(t, 0.0), self.duration)
        i = min(int(np.searchsorted(self.t1, t, side="right")), n - 1)
        t0 = float(self.t1[i - 1]) if i else 0.0
        T = float(self.t1[i]) - t0
        tau = min(max(t - t0, 0.0), T)
        a, b = self.P[i], self.P[i + 1]
        d = float(np.linalg.norm(b - a))
        v0, vc, v1, acc = (float(x) for x in self.trap[i])
        if d < 1e-9:
            s, sd, f = 0.0, 0.0, tau / T if T > 0 else 1.0
        else:
            ta, td = (vc - v0) / acc, (vc - v1) / acc
            if tau < ta:
                s, sd = v0 * tau + 0.5 * acc * tau * tau, v0 + acc * tau
            elif tau <= T - td:
                s, sd = (vc ** 2 - v0 ** 2) / (2 * acc) + vc * (tau - ta), vc
            else:
                r = T - tau
                s, sd = d - (v1 * r + 0.5 * acc * r * r), v1 + acc * r
            s = min(max(s, 0.0), d)
            f = s / d
        tool = int(self.tool[i])
        if t >= self.duration:
            f, sd = 1.0, 0.0
        return {"p": a + (b - a) * f, "v": (b - a) / d * sd if d > 1e-9 else np.zeros(3), "seg": i, "frac": f, "tool": tool,
                "step": self.steps[int(self.step[i])] if self.steps else None, "kind": int(self.kind[i])}

    def pack(self, extra: dict | None = None) -> bytes:
        """Binary for the device page: uint32 header length, JSON header (padded to 8 bytes), then
        t1 float64[n], P float32[3 (n+1)], trapezoid float32[4 n], tool int8[n], kind uint8[n], step uint16[n]."""
        n = len(self.t1)
        head = {"n": n, "duration": self.duration, "start_end": self.start_end, "steps": self.steps, "probes": self.probes,
                "cal_tools": self.cal_tools, **(extra or {})}
        h = json.dumps(head, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        h += b" " * (-(len(h) + 4) % 8)
        return b"".join([struct.pack("<I", len(h)), h, self.t1.astype("<f8").tobytes(), self.P.astype("<f4").tobytes(),
                         self.trap.astype("<f4").tobytes(), self.tool.tobytes(), self.kind.tobytes(), self.step.astype("<u2").tobytes()])


def used_tools(lines: list[str]) -> set[int]:
    """Tools the file asks for after PRINT_START: T<n> and D5X_PRIME_STATION TOOL=<n> (lines: upper case, no comments)."""
    used, started = set(), False
    for s in lines:
        if s.startswith(("PRINT_START", "START_PRINT")):
            started = True
        elif started:
            m = re.fullmatch(r"T(\d+)", s) or (re.search(r"\bTOOL=(\d+)", s) if s.startswith("D5X_PRIME_STATION") else None)
            if m and int(m.group(1)) in NOZZLES:
                used.add(int(m.group(1)))
    return used


class Cancelled(Exception):
    """build() was stopped from outside (the print was cancelled while its timeline was computed)."""


STOP_EVERY = 20000      # build(stop=...): lines between two looks at the stop function


def build(text: str, kin, start: tuple | None = None, tool: int = -1, stop=None, progress=None) -> Timeline:
    """Timeline of a whole G-code file (bed coordinates = world, the bed of v15 is fixed). start/tool: where the
    head is and what it carries when the file begins (default: parked above the bed, empty).
    stop: optional function; when it returns True, build raises Cancelled (Tom 21.12.: a cancel during the check of a
    big file blocked the next start for 7-13 s in the cloud, because the timeline was computed to the end first)."""
    raw = text.splitlines()
    lines = []
    for r in raw:
        s = r.split(";")[0].strip()
        if s:
            lines.append(s.upper())
    b = Builder(kin)
    if start is not None:
        b.start = b.pos = tuple(float(v) for v in start)
    b.tool = tool
    gpos = [0.0, 0.0, 10.0]               # G-code position (differs from the head position after a sequence)
    rel, erel, e_abs, feed, accel = False, False, 0.0, 100.0, None
    has_start = any(s.startswith(("PRINT_START", "START_PRINT")) for s in lines)
    started = not has_start
    wanted = None                         # tool asked for before PRINT_START
    away = False                          # the head left the print position for a sequence
    layers = re.search(r"TOTAL_LAYER=(\d+)", text)
    layers = int(layers.group(1)) if layers else 0
    layer = 0
    changes = 0                           # tool changes since the last XY check (cloud: changes_since_check)

    def print_label():
        t = f" mit T{b.tool}" if b.tool >= 0 else ""
        return (f"Drucken{t}: Schicht {layer}" + (f"/{layers}" if layers else "")) if layer else f"Drucken{t}"

    def prime_follows(i: int, through_t: bool = False) -> bool:
        for s in lines[i + 1:i + 40]:
            if s.startswith("D5X_PRIME_STATION"):
                return True
            if re.match(r"(G[0123]\s|PRINT_END|END_PRINT)", s) or (not through_t and re.fullmatch(r"T\d+", s)):
                return False
        return False

    for i, s in enumerate(lines):
        if i % STOP_EVERY == 0:
            if stop is not None and stop():
                raise Cancelled()
            if progress is not None:
                progress(i / len(lines))
        if s.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
            w = {k: float(v) for k, v in WORD.findall(s[2:])}
            if "F" in w:
                feed = w["F"] / 60.0
            new = [gpos[k] + w[c] if rel and c in w else w.get(c, gpos[k]) for k, c in enumerate("XYZ")]
            de = 0.0
            if "E" in w:
                de = w["E"] if erel else w["E"] - e_abs
                e_abs = e_abs + w["E"] if erel else w["E"]
            xy = "X" in w or "Y" in w
            if not (xy or "Z" in w):
                continue
            if not started:
                gpos = new
                continue
            extrude = de > 0 and (new[0] != gpos[0] or new[1] != gpos[1])
            if extrude and b.tool < 0:                       # a file without any T: it prints with tool 0
                b.change(wanted if wanted is not None else 0)
                away = True
            if away and (xy or extrude):                 # back from a sequence: above the target first, then down
                to = gpos if extrude else new
                b.step("Zurück zum Druckteil", "change")
                b.leave_station()
                b.move((to[0], to[1], max(to[2], b.z_safe)), V_TRAVEL, TRAVEL)
                b.move((to[0], to[1], to[2] if extrude else new[2]), 60.0, TRAVEL)
                away = False
                b.step(print_label(), "print")
                if not extrude:
                    gpos = new
                    continue
            elif away:                                   # only a height: wait for the first XY target
                gpos = new
                continue
            if extrude:
                if not b.steps or b.steps[-1]["phase"] != "print":
                    b.step(print_label(), "print")
                x0, y0, z0 = b.pos
                b.move(new, feed, PRINT, accel)
                if b.pos != (x0, y0, z0):
                    b.path.append((x0, y0, z0, *b.pos, len(b.P) - 1, max(b.tool, 0)))
                    b.part_top = max(b.part_top, b.pos[2])
                    if b.obj is not None:                    # rows of this object, for skipping it later
                        r = b.obj_ranges.setdefault(b.obj, [])
                        row = len(b.path) - 1
                        if r and r[-1][1] == row:
                            r[-1][1] = row + 1
                        else:
                            r.append([row, row + 1])
            else:
                b.move(new, feed, TRAVEL, accel)
            gpos = new
            continue
        if s.startswith("EXCLUDE_OBJECT_START"):
            m = re.search(r"\bNAME=(\S+)", s)
            b.obj = m.group(1) if m else None
            if b.obj is not None:                     # its block, to drop it when the object is skipped (18.12.)
                b.obj_segs.setdefault(b.obj.upper(), []).append([len(b.P), len(b.P)])
            continue
        if s.startswith("EXCLUDE_OBJECT_END"):
            if b.obj is not None and b.obj_segs.get(b.obj.upper()):
                b.obj_segs[b.obj.upper()][-1][1] = len(b.P)
            b.obj = None
            continue
        if re.fullmatch(r"T\d+", s):
            t = int(s[1:])
            if t not in b.active:
                raise ValueError(f"T{t} ist keine Druckduese")
            if not started:
                wanted = t
            elif b.change(t):
                changes += 1
                if XY_EVERY and changes >= XY_EVERY:         # _NOZZLE_XY_MAYBE: the tool just picked, before the wipe
                    b.xy_check([b.tool], auto=True)
                    changes = 0
                if not prime_follows(i):
                    b.wipe(10.0, "wipe")
                away = True
            continue
        if s.startswith(("NOZZLE_XY_CHECK", "D5X_EDDY_CHECK")):
            if not started or "CALIBRATE=1" in s or "MODE=CALIBRATE" in s:
                continue
            m = re.search(r"\bT=([0-9,]+|ALL|CUR)", s)
            sel = m.group(1) if m else "CUR"
            tools = list(b.active) if sel == "ALL" else ([max(b.tool, 0)] if sel == "CUR" else [int(v) for v in sel.split(",") if v])
            if any(t not in b.active for t in tools):
                raise ValueError("Keine Druckduese fuer XY-Pruefung")
            b.xy_check(tools, how="eddy" if s.startswith("D5X_EDDY_CHECK") else "pin")
            changes = 0
            away = True
            continue
        if re.fullmatch(r"(PAUSE|M600|M601|D5X_PAUSE_PARK)(\s.*)?", s):
            if started and b.P:
                b.pause_park("Filamentwechsel (M600)" if s.startswith("M600") else "Pause")
                away = True
            continue
        if s.startswith("D5X_PRIME_STATION"):
            if not started:
                continue
            m = re.search(r"\bTOOL=(\d+)", s)
            t = int(m.group(1)) if m else max(b.tool, 0)
            m = re.search(r"\bMM3=([0-9.]+)", s)
            if t not in b.active:
                raise ValueError(f"T{t} ist keine Druckduese")
            b.change(t)
            if b.tool < 0:
                b.change(0)
            temp = re.search(r"\bTEMP=([0-9.]+)", s)
            if temp:                                         # the macro heats the tool it primes
                b.heat.append((len(b.P), f"M104 T{b.tool} S{temp.group(1)}"))
            in_start = b.steps and b.steps[-1]["phase"] == "start" and not b.path
            b.wipe(float(m.group(1)) if m else 10.0, "start" if in_start else "wipe")
            if in_start:
                b.start_end = len(b.P)
            away = True
            continue
        if HEAT.match(s):
            b.heat.append((len(b.P), s))
            if s.startswith(("M190", "M109")) and not s.startswith(("M190 R", "M109 R")):   # a file that heats itself waits as well
                b.waits.append((len(b.P), "bed" if s.startswith("M190") else "tool"))
        if s.startswith(("PRINT_START", "START_PRINT")):
            m = re.search(r"\bTOOL=(\d+)", s)
            tool = int(m.group(1)) if m else (wanted if wanted is not None else 0)
            started = True
            if tool not in b.active:
                raise ValueError(f"T{tool} ist keine Druckduese")
            b.start_sequence(tool, None if prime_follows(i, through_t=True) else 10.0, used_tools(lines), print_area(lines))
            b.start_end = len(b.P)
            away = True
        elif s.startswith(("PRINT_END", "END_PRINT")):
            if started and b.P:
                b.end_sequence()
                b.heat.append((len(b.P), "TURN_OFF_HEATERS"))
        elif s == "G28" or s.startswith("G28 "):
            if started and not has_start:
                b.homing("start")
                away = True
        elif s.startswith("G4 "):
            w = {k: float(v) for k, v in WORD.findall(s[2:])}
            if started:
                b.dwell(w.get("P", 0.0) / 1000.0 + w.get("S", 0.0))
        elif s == "G90":
            rel = False
        elif s == "G91":
            rel = True
        elif s == "M82":
            erel = False
        elif s == "M83":
            erel = True
        elif s.startswith("G92"):
            w = {k: float(v) for k, v in WORD.findall(s[3:])}
            e_abs = w.get("E", e_abs)
        elif s.startswith(("M204", "SET_VELOCITY_LIMIT")):
            m = re.search(r"\bACCEL=([0-9.]+)", s) or (re.search(r"\b[SPT]([0-9.]+)", s[4:]) if s.startswith("M204") else None)
            if m:
                accel = float(m.group(1)) or None
        elif s.startswith("SET_PRINT_STATS_INFO"):
            m = re.search(r"CURRENT_LAYER=(\d+)", s)
            if m:
                layer = int(m.group(1))
                if b.steps and b.steps[-1]["phase"] == "print":
                    b.step(print_label(), "print")
            elif (m := re.search(r"TOTAL_LAYER=(\d+)", s)):
                layers = int(m.group(1))
    return b.finish()


class Player:
    """The clock of the playback: simulated seconds, speed factor, pause, jumps."""

    def __init__(self, tl: Timeline, scale: float = 20.0):
        self.tl, self.scale = tl, float(scale)
        self.t, self.wall, self.paused = 0.0, time.time(), False
        self.epoch = 0                    # counts jumps, so that the page snaps instead of gliding

    def now(self) -> float:
        if self.paused:
            return self.t
        return min(self.tl.duration, self.t + (time.time() - self.wall) * self.scale)

    def _rebase(self):
        self.t, self.wall = self.now(), time.time()

    def set_scale(self, s: float):
        self._rebase()
        self.scale = float(s)

    def pause(self):
        self._rebase()
        self.paused = True

    def resume(self):
        if self.paused:
            self.wall, self.paused = time.time(), False

    def hold(self, t: float):
        """Stop the clock at t without a jump (the print waits for a heater)."""
        self.t, self.wall, self.paused = float(t), time.time(), True

    def seek(self, t: float):
        self.t, self.wall = min(max(float(t), 0.0), self.tl.duration), time.time()
        self.epoch += 1

    def next_step(self, phase: str = "change") -> float | None:
        """Start time of the next block of steps of one phase after now."""
        now = self.now()
        prev = None
        for s in self.tl.steps:
            if s["phase"] == phase and prev != phase and s["t"] > now + 0.5:
                return s["t"]
            prev = s["phase"]
        return None
