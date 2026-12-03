# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - bill of materials: motor data -> tilt axis speed, accuracy, payload; ideas.
"""Reads the BOM (D5X-TC_v12_Bauteilliste.xlsx, sheet 'Stueckliste CAD') and derives drive figures.

Models (all estimates, documented in ERGEBNIS.md):
- Stepper torque: usable dynamic torque = 0.7 x holding torque up to the corner speed
  n_c = U / (2 L I steps_per_rev) [rev/s], above it proportional to 1/n (same model as DYNAMIK_v12).
- Ball screw: F = 2 pi eta T / lead, eta = 0.9.
- 3-PRS statics: each leg transmits a force at the star joint S_i = f_i * d_i (strut axis, carried by the
  slider/screw) + c_i * t_i (normal to the leg plane, carried by the revolute joint/guide). The screw sees
  f_i * d_i,z. Solved exactly for every pose (6 equations, 6 unknowns).
- Bed mass/inertia from the CAD meshes (parts.json of convert-cad) with densities from the BOM materials.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import re
import time
from pathlib import Path

import numpy as np

from .kinematics import Kinematics
from .transforms import normal_to_ab, rot_tilt, EZ

G = 9.81
ETA_SCREW = 0.9
DYN_FACTOR = 0.7
SAFETY = 2.0

# density g/cm^3 by CAD part name (first match wins); materials from the BOM sheet BG4a
DENSITY_RULES = [
    (r"Federstahlblech", 7.85, "Federstahl 1.1274"),
    (r"Bettplatte$", 2.66, "EN AW-5083"),
    (r"Bettstern", 2.66, "EN AW-5083"),
    (r"Bettmagnet", 8.4, "SmCo"),
    (r"Heizmatte", 1.6, "Silikon/Glasgewebe (Dichte angenommen)"),
    (r"Bettdaemmung", 0.35, "Silikonschaum (Dichte angenommen)"),
    (r"Gabelbock|Strebe_|Bettschlitten", 2.81, "EN AW-7075"),
    (r"Ringkabelschuh", 8.9, "Cu"),
    (r".*", 7.85, "Stahl (Normteile)"),
]

MOTOR_DEFAULTS = {   # used when the BOM text has no value; all assumed
    "inductance_mH": {"delta": 3.6, "bed": 2.8},
    "rotor_inertia_kgm2": {"delta": 8.2e-6, "bed": 6.8e-6},   # typical 60 mm / 48 mm NEMA 17 (+ brake disc not included)
    "backlash_mm": 0.03,          # SFU1204 without preload, typical
    "lead_error_mm_per_300": 0.05,  # C7 ball screw class
    "microstep_error_fullstep": 0.05,
}


def file_hash(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


def read_bom(path: str | Path) -> list[dict]:
    import openpyxl

    wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
    ws = wb["Stueckliste CAD"]
    rows = list(ws.iter_rows(values_only=True))
    head = [str(h) for h in rows[0]]
    out = []
    for r in rows[1:]:
        if not r or r[0] is None:
            continue
        out.append({head[i]: r[i] for i in range(min(len(head), len(r)))})
    return out


def parse_drives(rows: list[dict]) -> dict:
    """Extract motor/transmission data from BOM texts. Returns {'delta': {...}, 'bed': {...}, 'found': [...]}"""
    res = {"delta": {}, "bed": {}, "found": []}
    for r in rows:
        bg, name = str(r.get("Baugruppe", "")), str(r.get("Benennung", ""))
        typ = str(r.get("Typ / Norm / Bestell-Nr.", "") or "")
        txt = f"{name} {typ}"
        tgt = "delta" if bg.startswith("BG1") else "bed" if bg.startswith("BG4a") else None
        if tgt is None:
            continue
        ref = f"{bg} Pos. {r.get('Pos.')}"
        if re.search(r"Schrittmotor", name):
            d = res[tgt]
            d["count"] = int(r.get("Stueck") or 0)
            d["motor"] = name
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*Ncm", txt)
            if m:
                d["holding_torque"] = float(m.group(1).replace(",", ".")) / 100.0
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*A\b", txt)
            if m:
                d["rated_current"] = float(m.group(1).replace(",", "."))
            d["brake"] = bool(re.search(r"Bremse", txt))
            res["found"].append({"drive": tgt, "what": "motor", "source": ref, "text": name})
        m = re.search(r"SFU(\d{2})(\d{2})", txt)
        if m and tgt == "bed" and "spindel" in name.lower():
            res["bed"]["travel_per_rev"] = float(int(m.group(2)))
            res["bed"]["spindle"] = f"SFU{m.group(1)}{m.group(2)}"
            res["found"].append({"drive": "bed", "what": "spindle lead", "source": ref, "text": name})
        m = re.search(r"Zahnriemenscheibe AT(\d+),\s*(\d+)\s*Z", name)
        if m and tgt == "delta":
            res["delta"]["travel_per_rev"] = float(int(m.group(1)) * int(m.group(2)))
            res["found"].append({"drive": "delta", "what": "pulley", "source": ref, "text": name})
    return res


def density_for(name: str):
    for pat, rho, mat in DENSITY_RULES:
        if re.search(pat, name):
            return rho, mat
    return 7.85, "Stahl"


def bed_mass_properties(parts_json: str | Path) -> dict:
    """Mass, centre of mass (bed frame = world at flat bed) and inertia (kg mm^2, about the COM) of body 'bed'."""
    parts = json.loads(Path(parts_json).read_text(encoding="utf-8"))
    m_tot, mc, items = 0.0, np.zeros(3), []
    for p in parts:
        if p["body"] != "bed" or "com" not in p:
            continue
        rho, mat = density_for(p["name"])
        m = p["volume"] * rho * 1e-6
        m_tot += m
        mc += m * np.array(p["com"])
        items.append((p, rho, m))
    com = mc / m_tot
    I = np.zeros((3, 3))
    for p, rho, m in items:
        Ic = np.array(p["inertia_unit_density"]) * rho * 1e-6
        d = np.array(p["com"]) - com
        I += Ic + m * (d @ d * np.eye(3) - np.outer(d, d))
    return {"mass": m_tot, "com": com, "inertia": I, "parts": len(items)}


def leg_forces(kin: Kinematics, bp, F, Mo) -> tuple[np.ndarray, np.ndarray]:
    """Axial strut forces f (N, + = compression pushing the bed up) and screw forces for an external
    force F (N, world) and moment Mo (N mm, world, about the world origin) acting on the bed."""
    S, Pv = bp.star, bp.pivot
    d = (S - Pv) / np.linalg.norm(S - Pv, axis=1)[:, None]
    t = kin.bed.t
    A = np.zeros((6, 6))
    for i in range(3):
        A[:3, i] = d[i]
        A[3:, i] = np.cross(S[i], d[i])
        A[:3, 3 + i] = t[i]
        A[3:, 3 + i] = np.cross(S[i], t[i])
    x = np.linalg.solve(A, -np.r_[F, Mo])
    f = x[:3]
    return f, f * d[:, 2]


def motor_model(drive: dict, kind: str) -> dict:
    T0 = float(drive["holding_torque"])
    I = float(drive.get("rated_current", 1.5))
    U = float(drive.get("supply_voltage", 24.0))
    L = MOTOR_DEFAULTS["inductance_mH"][kind] * 1e-3
    spr = int(drive.get("full_steps_per_rev", 200))
    n_c = U / (2 * L * I * spr)              # rev/s
    return {"T_dyn": DYN_FACTOR * T0, "n_corner": n_c, "inductance_assumed_mH": L * 1e3}


def analyse(kin: Kinematics, parts_json: str | Path | None = None, payload_heights=(0.0, 100.0, 250.0)) -> dict:
    m = kin.m
    drv = m.drives
    out: dict = {"assumptions": [], "results": {}}
    if m.bed_fixed or "bed" not in drv:
        out["results"]["bed"] = "fest (I1 bed.kinematics = fixed): keine Bettantriebe, nichts zu rechnen"
        return out
    # ---------------------------------------------------------------- bed mass
    if parts_json and Path(parts_json).exists():
        mp = bed_mass_properties(parts_json)
        out["results"]["bed_mass_kg"] = round(mp["mass"], 3)
        out["results"]["bed_com_mm"] = np.round(mp["com"], 1).tolist()
        bed_m, bed_com, bed_I = mp["mass"], mp["com"], mp["inertia"]
    else:
        bed_m, bed_com, bed_I = 6.0, np.array([0.0, 0.0, -15.0]), np.diag([1.5e5, 1.5e5, 2.9e5])
        out["assumptions"].append("bed mass 6 kg (no CAD mass properties available)")
    # ---------------------------------------------------------------- bed drive
    bd = drv["bed"]
    mm = motor_model(bd, "bed")
    lead = float(bd["travel_per_rev"])
    F_avail = 2 * math.pi * ETA_SCREW * mm["T_dyn"] / (lead * 1e-3)        # N per screw at low speed
    poses = []
    for tilt in (0.0, 10.0, 20.0, 30.0):
        for az in (range(0, 360, 15) if tilt > 0 else (0,)):
            a, b = normal_to_ab(rot_tilt(az, tilt) @ EZ)
            poses.append(kin.bed.pose(a, b))

    def worst_screw(payload, c_bed):
        worst = 0.0
        for bp in poses:
            cw_b = bp.p + bp.R @ bed_com
            F = np.array([0, 0, -bed_m * G])
            Mo = np.cross(cw_b, F)
            if payload > 0:
                cw = bp.p + bp.R @ np.asarray(c_bed, float)
                Fp = np.array([0, 0, -payload * G])
                F = F + Fp
                Mo = Mo + np.cross(cw, Fp)
            _, fs = leg_forces(kin, bp, F, Mo)
            worst = max(worst, float(np.abs(fs).max()))
        return worst

    F0 = worst_screw(0.0, (0, 0, 0))
    out["results"]["screw_force_bed_only_N"] = round(F0, 1)
    out["results"]["screw_force_available_N"] = round(F_avail, 1)
    payload_rows = []
    for h in payload_heights:
        for r in (0.0, 150.0):
            lo, hi = 0.0, 200.0
            if worst_screw(hi, (r, 0, h)) * SAFETY <= F_avail:
                payload_rows.append({"com_height": h, "com_radius": r, "max_payload_kg": ">200"})
                continue
            for _ in range(30):
                mid = (lo + hi) / 2
                if worst_screw(mid, (r, 0, h)) * SAFETY <= F_avail:
                    lo = mid
                else:
                    hi = mid
            payload_rows.append({"com_height": h, "com_radius": r, "max_payload_kg": round(lo, 1)})
    out["results"]["payload_limit_motor"] = payload_rows
    # speed and acceleration of the tilt
    J30 = max((np.abs(kin.bed.jacobian(bp.a, bp.b, 0.0)[:, 1:]).max() for bp in poses), default=1.0)   # mm per deg
    v_corner = mm["n_corner"] * lead                     # mm/s at the slider
    out["results"]["slider_speed_corner_mm_s"] = round(v_corner, 1)
    out["results"]["tilt_rate_at_corner_deg_s"] = round(v_corner / J30, 2)
    # acceleration: inertia torque about a horizontal axis through the bed centre, worst pose
    I_tilt = float(max(bed_I[0, 0], bed_I[1, 1]))                                          # kg mm^2
    # motor rotor inertia reflected to the slider: m_eq = J (2 pi / lead)^2
    J_rotor = MOTOR_DEFAULTS["rotor_inertia_kgm2"]["bed"]
    m_eq = J_rotor * (2 * math.pi / (lead * 1e-3)) ** 2
    out["results"]["slider_equivalent_mass_rotor_kg"] = round(m_eq, 2)
    F_spare = F_avail / SAFETY - F0
    alpha = 0.0
    if F_spare > 0:
        lo, hi = 0.0, 1.0e5                                                                 # deg/s^2
        for _ in range(40):
            mid = (lo + hi) / 2
            Mi = I_tilt * math.radians(mid) * 1e-3                                          # N mm (kg mm^2 rad/s^2 -> N mm: *1e-3)
            F_rot = m_eq * J30 * mid * 1e-3                                                 # N (slider accel J30*alpha mm/s^2)
            w = 0.0
            for bp in poses[::7]:
                for ax in (np.array([1.0, 0, 0]), np.array([0, 1.0, 0])):
                    F = np.array([0, 0, -bed_m * G])
                    Mo = np.cross(bp.p + bp.R @ bed_com, F) + ax * Mi
                    w = max(w, float(np.abs(leg_forces(kin, bp, F, Mo)[1]).max()) + F_rot)
            if w * SAFETY <= F_avail:
                lo = mid
            else:
                hi = mid
        alpha = lo
    out["results"]["tilt_acceleration_max_deg_s2"] = round(alpha, 0)
    # accuracy
    steps = int(bd.get("full_steps_per_rev", 200)) * int(bd.get("microsteps", 16))
    dq_step = lead / steps
    acc = []
    for label, bp in (("flach", kin.bed.pose(0, 0)), ("30 Grad", poses[-1])):
        Ji = np.linalg.inv(kin.bed.jacobian(bp.a, bp.b, 0.0))                              # (heave, a, b) per mm slider
        res_deg = float(np.abs(Ji[1:] * dq_step).max())
        err_mm = MOTOR_DEFAULTS["backlash_mm"] / 2 + MOTOR_DEFAULTS["lead_error_mm_per_300"] * (270 / 300) \
            + MOTOR_DEFAULTS["microstep_error_fullstep"] * lead / int(bd.get("full_steps_per_rev", 200))
        worst = max(float(np.abs(Ji[1:] @ (np.array(s) * err_mm)).max()) for s in itertools.product((-1, 1), repeat=3))
        acc.append({"pose": label, "resolution_deg": res_deg, "resolution_um_at_r210": math.tan(math.radians(res_deg)) * 210e3,
                    "error_deg": worst, "error_mm_at_r210": math.tan(math.radians(worst)) * 210, "slider_error_mm": err_mm})
    out["results"]["tilt_accuracy"] = acc
    out["results"]["slider_step_um"] = round(dq_step * 1e3, 3)
    # ---------------------------------------------------------------- delta drive
    dd = drv["delta"]
    mdl = motor_model(dd, "delta")
    v_car = mdl["n_corner"] * float(dd["travel_per_rev"])
    gains = []
    for tcp, R in kin.hexa.design_poses()[::5]:
        J = kin.hexa.jacobian(tcp, R)
        gains.append(float(np.abs(J[:, :3]).max()))
    out["results"]["carriage_speed_corner_mm_s"] = round(v_car, 0)
    out["results"]["carriage_per_tcp_gain_max"] = round(max(gains), 3)
    out["results"]["tcp_speed_at_corner_mm_s"] = round(v_car / max(gains), 0)
    out["assumptions"] += [
        f"Motormodell: {DYN_FACTOR} x Haltemoment bis zur Eckdrehzahl; Induktivitaet Bett {MOTOR_DEFAULTS['inductance_mH']['bed']} mH, Delta {MOTOR_DEFAULTS['inductance_mH']['delta']} mH (angenommen)",
        f"Kugelgewinde Wirkungsgrad {ETA_SCREW}; Sicherheit {SAFETY}; Rotortraegheit Bettmotor {MOTOR_DEFAULTS['rotor_inertia_kgm2']['bed']} kg m2 (angenommen, ohne Bremsscheibe)",
        f"Spindelfehler: Umkehrspiel {MOTOR_DEFAULTS['backlash_mm']} mm (ohne Vorspannung), Steigungsfehler C7 {MOTOR_DEFAULTS['lead_error_mm_per_300']} mm/300 mm, Mikroschrittfehler {MOTOR_DEFAULTS['microstep_error_fullstep']} Vollschritt",
        "Bettmotor-Haltemoment und -Strom: Platzhalter (Datenblatt fehlt)" if bd.get("holding_torque_assumed") else "Bettmotor aus Stueckliste",
        "Mikroschritte 16 (Platzhalter)",
    ]
    out["ideas"] = ideas(out["results"], bd)
    return out


def ideas(r: dict, bd: dict) -> list[str]:
    L = []
    pl = [x for x in r.get("payload_limit_motor", []) if isinstance(x["max_payload_kg"], (int, float))]
    minpl = min((x["max_payload_kg"] for x in pl), default=None)
    if minpl is not None and minpl < 5:
        L.append(f"Zuladung durch Bettmotoren nur {minpl} kg (Sicherheit 2): staerkeren Motor (NEMA 17 60 mm / NEMA 23) oder Getriebe 1:3 vorsehen.")
    elif minpl is not None:
        L.append(f"Bettantrieb direkt ist ausreichend (min. {minpl} kg Zuladung bei Sicherheit 2); Getriebe nicht noetig, solange Bremse und Lager passen.")
    acc = r.get("tilt_accuracy", [])
    if acc and max(a["error_mm_at_r210"] for a in acc) > 0.05:
        L.append("Genauigkeit der Kippachsen wird vom Spindelspiel bestimmt, nicht vom Schritt: vorgespannte Mutter (SFU1204 mit Vorspannung) oder Federvorspannung des Betts; Nivellierung bei 0 Grad bleibt wichtig.")
    if r.get("tilt_rate_at_corner_deg_s", 99) < 10:
        L.append("Kippgeschwindigkeit an der Eckdrehzahl klein: Bettmotoren an 48 V statt 24 V oder Motor mit kleinerer Induktivitaet.")
    L.append("Spindelsteigung 4 mm ist ein guter Kompromiss; 5 mm (SFU1205) gaebe 25 % mehr Tempo bei 20 % weniger Kraft.")
    L.append("Federkraftbremse: Haltemoment muss >= Rueckdrehmoment bei voller Zuladung sein (Kugelgewinde ist nicht selbsthemmend) - Datenblatt pruefen.")
    L.append("Lager 686/688 und Kreuzstueck-Zapfen: Tragzahlen gegen die berechneten Strebenkraefte pruefen (Stueckliste: noch offen).")
    return L


def update_bom(bom_path: str | Path, machine_path: str | Path, parts_json: str | Path | None, out_path: str | Path, kin_factory) -> dict:
    """Read the BOM, update the drives in the machine JSON (keeping placeholders where the BOM has no value),
    recompute everything and write the report to out_path."""
    bom_path, machine_path = Path(bom_path), Path(machine_path)
    rows = read_bom(bom_path)
    parsed = parse_drives(rows)
    d = json.loads(machine_path.read_text(encoding="utf-8"))
    changes = []
    for kind in ("delta", "bed"):
        if kind not in d["drives"]:              # fixed bed (I1 >= 1.2) has no bed drive
            continue
        for k, v in parsed[kind].items():
            if k in ("motor", "count", "holding_torque", "rated_current", "travel_per_rev") and d["drives"][kind].get(k) != v:
                changes.append({"drive": kind, "key": k, "old": d["drives"][kind].get(k), "new": v})
                d["drives"][kind][k] = v
                d["drives"][kind].pop(f"{k}_assumed", None)
    st = bom_path.stat()
    d.setdefault("inputs", {})["bom"] = {"file": bom_path.name, "sha256_16": file_hash(bom_path),
                                         "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))}
    machine_path.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    kin = kin_factory(d)
    rep = analyse(kin, parts_json)
    rep["bom"] = d["inputs"]["bom"]
    rep["parsed"] = parsed["found"]
    rep["changes"] = changes
    Path(out_path).write_text(json.dumps(rep, indent=2, ensure_ascii=False, default=float) + "\n", encoding="utf-8")
    return rep
