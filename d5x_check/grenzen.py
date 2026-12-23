# SPDX-License-Identifier: AGPL-3.0-or-later
"""Limits of the check. Geometry comes from the twin (d5x_machine.json) and the head hull of the firmware check."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import d5x_soak
from d5x_twin import Kinematics, Reachability, load_machine
from d5x_twin.machine import default_machine_path

# Docks (Tom 2026-12-15, final). None = no nozzle.
DUESEN = {0: 0.25, 1: 0.5, 2: 0.5, 3: 0.5, 4: None, 5: None, 6: 0.5, 7: 0.5, 8: 0.5, 9: 1.0}
LEER, STIFT = 4, 5
SLOTS = [t for t, d in DUESEN.items() if d]          # slicer extruder 1..8 -> dock

DUESE_MAX = 300.0        # printer_v15.cfg [extruder] max_temp
BETT_MAX = 120.0         # profile and KONTEXT (heater_bed max_temp 125 is the shutdown limit)
KALT = 170.0             # Klipper default min_extrude_temp
E_NUR_MAX = 50.0         # Klipper default max_extrude_only_distance
MM3_MAX = 60.0           # d5x_station.cfg variable_mm3_max: more is refused at the station

# line width / nozzle. Orca writes 0.67 ... 1.5 on good files (Arachne walls), the profiles use 0.94 ... 1.2.
BREITE_MITTEL = (0.6, 1.6)      # length-weighted median per tool and line type
BREITE_EINZEL = 2.1             # any single line
HOEHE = 0.85                    # layer height / nozzle; the profiles allow 0.75, first layer of T0 is 0.8
SCHICHT_SPRUNG = 0.8            # mm: a smaller step down is a scarf seam or a layer of another height


@dataclass
class Klipper:
    """What a real printer.cfg allows (option --klipper)."""
    extruder: set = field(default_factory=set)
    querschnitt: float | None = None
    duese_max: float | None = None
    bett_max: float | None = None
    boegen: bool = False


def lies_klipper(pfad) -> Klipper:
    k, werte, gelesen = Klipper(), {}, set()

    def lies(p: Path):
        if p in gelesen or not p.is_file():
            return
        gelesen.add(p)
        teil = ""
        for z in p.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"\[([^\]]+)\]", z)
            if m:
                teil = m.group(1).strip()
                werte.setdefault(teil, {})
                if teil.startswith("include "):
                    for q in sorted(p.parent.glob(teil[8:].strip())):
                        lies(q.resolve())
                continue
            m = re.match(r"(\w+)\s*[:=]\s*([^#;]*)", z)
            if m and teil:
                werte[teil][m.group(1)] = m.group(2).strip()

    pfad = Path(pfad).resolve()
    if not pfad.is_file():
        raise FileNotFoundError(f"{pfad} gibt es nicht")
    lies(pfad)
    for name in werte:
        m = re.fullmatch(r"extruder(\d*)", name)
        if m:
            k.extruder.add(int(m.group(1) or 0))
    e = werte.get("extruder", {})
    if "nozzle_diameter" in e:
        k.querschnitt = float(e.get("max_extrude_cross_section", 4 * float(e["nozzle_diameter"]) ** 2))
    k.duese_max = float(e["max_temp"]) if "max_temp" in e else None
    b = werte.get("heater_bed", {})
    k.bett_max = float(b["max_temp"]) if "max_temp" in b else None
    k.boegen = "gcode_arcs" in werte
    return k


class Maschine:
    def __init__(self):
        # printer and Klipper still use the v21 docks and station, the v23 geometry is so far only in the twin
        self.m = load_machine(default_machine_path().with_name("d5x_machine_v21.json"))
        self.kin = Kinematics(self.m)
        self.reach = Reachability(self.kin)
        self.r, self.h = self.m.vol_r, self.m.vol_h
        d = self.m.raw["docks"]
        x = [t["dock"]["x"] for t in self.m.raw["tools"]]
        self.dock_x = (min(x), max(x))
        self.dock_y, self.dock_z = float(d["y_row"]), float(d["z_tip"])
        st = self.m.raw["cleaning_station"]
        self.station, self.station_z = np.array(st["path"], float)[:, :2], float(st["wipe_z"])
        self.kammer_max = float(self.m.raw["chamber"]["temperature_max"])
        self.fluss_max = float(self.m.raw["printing"]["max_volumetric_speed"])
        self.v_max = float(self.m.dynamics["planner"]["max_velocity"])
        p = Path(d5x_soak.__file__).parent / "firmware" / "head_hull_v15.json"
        self.huelle = np.array(json.loads(p.read_text(encoding="utf-8"))["points"], float)

    def grund_ausserhalb(self, x, y, z) -> tuple[str, str]:
        """(kind, reason) of a pose outside the build volume; details from the twin."""
        ort = f"X{x:g} Y{y:g} Z{z:g}"
        lo, hi = self.huelle.min(0), self.huelle.max(0)
        if (y + lo[1] < self.dock_y + 26 and self.dock_x[0] - hi[0] < x < self.dock_x[1] - lo[0]
                and z + hi[2] > self.dock_z):                       # 26 mm: engage distance of _TOOLCHANGE
            return "docks", f"{ort}: der Kopf fährt in die geparkten Werkzeuge (Dockreihe Y{self.dock_y:g}, Z{self.dock_z:g})"
        if z < 40 and np.hypot(*(self.station - (x, y)).T).min() < 32:
            return "kollision", f"{ort}: der Kopf fährt in die Reinigungsstation"
        text = [f"{ort}: außerhalb des Bauraums (Radius {np.hypot(x, y):.1f} von {self.r:g} mm, Höhe {z:g} von {self.h:g} mm)"]
        text += [g["text"] for g in self.reach.reachable((x, y, z)).reasons if g["code"] != "build_volume"]
        return "grenzen", "; ".join(text)
