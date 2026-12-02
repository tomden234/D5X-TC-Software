# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - builds the machine description (interface I1) for CAD revision v12.
"""Single place where the CAD values of revision v12 (Stand 01.12.2026) enter the twin.

Every value carries its source. Sources (CAD generator code, delivered as
D5X-TC_v12_Code_Stand_0112.zip, and the CAD/BOM files in the Nextcloud project folder):
- machine7.py   v7/machine7.py (01.12. 14:16) incl. patch_v5() for D5X_VAR=v12
- machine5.py   v5/machine5.py (Hexa geometry, joint cones, theta max)
- frame12.py    v12/frame12.py (01.12. 16:48) carriage stroke
- kin12.py      v12/kin12.py   (target head tilts over the round bed)
- UMBAU         UMBAU_v12_0112.md (01.12. 16:49): bed up to 30 deg, CFK head, cross joints, AT3 belt
- BETT30        BETT_30GRAD_v12.md (01.12.): 3-PRS bed geometry for 30 deg
- KONZEPT       KONZEPT_v12.md: error amplification limit, rail radius
- BOM           D5X-TC_v12_Bauteilliste.xlsx (01.12. 16:56)

Run `d5x-twin export-machine` to regenerate d5x_machine.json from this module.
"""
from __future__ import annotations

import math

TOWER_ANGLES = {"A": 210.0, "B": 330.0, "C": 90.0}   # machine7.TOW (world frame, door at -y)
ARM_NAMES = ["A1", "A2", "B1", "B2", "C1", "C2"]


def effector_joints_v12():
    """Effector joints relative to the nozzle axis in the head frame (world orientation at rest).

    machine5.eff_joints() in the v5 frame with R_EFF = P_EFF = 65, shifted by E_OFF = 60 (machine7 V9),
    rotated into the world frame: (x, y)_world = (-y5, x5).
    """
    out = []
    for phi5 in (120.0, 240.0, 0.0):                 # v5 tower order A, B, C
        u = (math.cos(math.radians(phi5)), math.sin(math.radians(phi5)))
        t = (-u[1], u[0])
        for s in (-1, 1):
            x5 = 65.0 * u[0] + s * 65.0 * t[0] + 60.0
            y5 = 65.0 * u[1] + s * 65.0 * t[1]
            out.append([round(-y5, 6), round(x5, 6)])
    return out


def build_machine_dict() -> dict:
    joints = effector_joints_v12()
    tools = []
    for k in range(8):
        tools.append({
            "index": k,
            "name": f"T{k}",
            "offset": [0.0, 0.0, 0.0],
            "assumed": True,
            "source": "INDX tools share one nozzle position by design; real offsets come from calibration (anteach, AP2)",
            "dock": {"x": (k - 3.5) * 50.0, "y": -311.5, "z_tip": 520.0,
                     "source": "machine7: xk(slot), Y_ROW = -246.5 - D_ROW(65), Z_TIP = 520"},
        })
    return {
        "$schema": "./schema.json",
        "schema_version": "1.0.0",
        "machine": "D5X-TC",
        "cad_revision": "v12, Stand 01.12.2026 (Detail-CAD_komplett_Stand_0112)",
        "units": {"length": "mm", "angle": "deg", "mass": "kg", "time": "s"},
        "frame": {
            "description": "World frame: origin = centre of the print surface with the bed flat, x right, y back (door at -y), z up. "
                           "Bed frame: origin = bed centre on the print surface, z normal to the bed, fixed to the bed. "
                           "Head frame: origin = nozzle tip of the reference tool, z along the tool axis pointing up, x/y like world at rest.",
            "bed_angles": "a = rotation about world X, then b about world Y; bed normal n = Ry(b) Rx(a) ez. Provisional until I3 is fixed.",
        },
        "build_volume": {"shape": "cylinder", "diameter": 420.0, "height": 500.0,
                         "source": "KONTEXT.md; KONZEPT_v12 (round bed, D 420 over full height)"},
        "towers": [
            {"name": n, "angle": a, "axis_radius": 400.0, "rail_radius": 365.0}
            for n, a in TOWER_ANGLES.items()
        ],
        "towers_source": "machine7 TOW, TOW_R=400 (V9); rail R 365 from KONZEPT_v12 (Rundbett)",
        "hexapod": {
            "type": "linear hexapod delta: 6 independent carriages (2 per tower), one arm each; the effector itself tilts",
            "arm_names": ARM_NAMES,
            "carriage_joint_radius": 290.0,
            "carriage_joint_tangential_offset": 40.0,
            "arm_length": 570.0,
            "arm_tube_diameter": 10.0,
            "arm_angle_max": 68.0,
            "carriage_z_min": 425.0,
            "carriage_z_max": 1299.0,
            "joint_plane_height": 185.0,
            "effector_joints": [{"name": n, "x": j[0], "y": j[1]} for n, j in zip(ARM_NAMES, joints)],
            "effector_cone_limit": 55.0,
            "carriage_cone_limit": 40.0,
            "cross_joint_stops": {"axis1": 74.0, "axis2": 60.0, "note": "UMBAU 01.12.: stops of the arm cross joints (option C); cone limits above are stricter"},
            "error_amplification_max": 8.0,
            "head_tilt_reference": 15.0,
            "head_tilt_reference_assumed": True,
            "target_head_tilt": [{"r_max": 1.0, "tilt": 35.0}, {"r_max": 90.0, "tilt": 30.0}, {"r_max": 175.0, "tilt": 20.0}, {"r_max": 1.0e9, "tilt": 0.0}],
            "source": "machine5 (P_CAR, THETA_MAX, CONE_EFF/CAR, eff_joints), machine7 (TOW_R-C_OFF = 290, ARM_L 570, H_FRAME 185, E_OFF 60), "
                      "frame12 (ZC_MIN 425, ZC_MAX 1299), KONZEPT_v12 (error amplification <= 8), kin12.spec (target tilts), BOM BG2 pos. 3 (arm 570)",
        },
        "bed": {
            "kinematics": "3-PRS",
            "description": "3 vertical ball-screw sliders in front of the towers, struts with revolute joint at the slider (tangential axis) "
                           "and cross joint at the bed star; bed tilts in any direction and moves vertically",
            "plate_diameter": 440.0,
            "print_diameter": 420.0,
            "star_joint_radius": 270.0,
            "star_joint_z": -20.0,
            "slider_pivot_radius": 262.0,
            "strut_length": 90.0,
            "tilt_max": 30.0,
            "slider_stroke": [-120.0, 150.2],
            "slider_stroke_reference": "pivot height relative to the flat bed (z -109.6); BETT30: pivot z -229.5 / +40.5 = -119.9 / +150.1 at 30 deg, +0.1 rounding; real end stops not yet defined",
            "strut_lean_limits": [-31.5, 17.5],
            "strut_lean_note": "range used at 30 deg in BETT_30GRAD (-31 ... +17, rounded) plus 0.5 deg rounding allowance",
            "rotation_about_centre": {"present": False, "note": "no own drive; the 3-PRS mechanism causes a small parasitic rotation and a centre shift (computed)"},
            "spindle": {"type": "SFU1204", "lead": 4.0, "thread_length": 316.0, "radius": 322.0},
            "source": "machine7.patch_v5 (v12: BED_RR 262, BED_LS 90, BED_TILT 30, Q_MAX 150), machine5 (BED_RS 270, BED_ZS -20), BETT30, UMBAU, BOM BG4a",
        },
        "drives": {
            "delta": {
                "count": 6, "motor": "NEMA 17, 60 mm, 2 A, 83 Ncm", "holding_torque": 0.83, "rated_current": 2.0,
                "transmission": "belt AT3, pulley 22 teeth", "travel_per_rev": 66.0, "supply_voltage": 48.0,
                "driver": "BTT Kraken (TMC2160)", "full_steps_per_rev": 200, "microsteps": 16, "microsteps_assumed": True,
                "source": "BOM BG1 pos. 30/44/45, Elektrik A1, UMBAU (AT3 z22 = 66 mm/rev)",
            },
            "bed": {
                "count": 3, "motor": "NEMA 17, 48 mm, with 24 V spring brake", "holding_torque": 0.45, "holding_torque_assumed": True,
                "rated_current": 1.5, "rated_current_assumed": True, "transmission": "direct, clamp coupling 5/8, ball screw SFU1204",
                "travel_per_rev": 4.0, "supply_voltage": 24.0, "driver": "BTT Octopus Pro (driver type open)", "driver_assumed": True,
                "full_steps_per_rev": 200, "microsteps": 16, "microsteps_assumed": True,
                "source": "BOM BG4a pos. 16/17/18/27, Elektrik A2, G2 (24 V for bed drives with brakes); torque/current: typical 48 mm NEMA 17 (datasheet missing)",
            },
        },
        "tools": tools,
        "docks": {"count": 8, "pitch": 50.0, "y_row": -311.5, "z_tip": 520.0, "safe_dx": 125.0,
                  "source": "machine7 (N_SLOTS 8, PITCH 50, Y_ROW, Z_TIP), machine5 SAFE_X"},
        "chamber": {"temperature_max": 55.0, "note": "limit planned because INDX allows 60 deg C ambient (UMBAU, offen 2)"},
        "geometry": {
            "step_dir": "D5X-TC_v12_Detail-CAD_komplett_Stand_0112/STEP",
            "reference_pose": {"tcp": [0.0, 0.0, 150.0], "head_tilt": [0.0, 0.0], "bed": [0.0, 0.0], "tool": 3,
                               "source": "cad7.POSES['ref'] (STEP files are exported in this pose; checked by tools/convert_cad.py)"},
            "linear_deflection": 0.3,
            "clearance_min": 2.0,
            "note": "Meshes are generated by `d5x-twin convert-cad` into a cache folder outside Nextcloud (see README).",
        },
        "placeholders": [
            {"path": "/tools/*/offset", "reason": "real tool offsets unknown until calibration"},
            {"path": "/drives/*/microsteps", "reason": "microstepping not fixed yet (assumed 16)"},
            {"path": "/drives/bed/holding_torque", "reason": "bed motor datasheet missing (assumed 0.45 Nm, typical 48 mm NEMA 17)"},
            {"path": "/drives/bed/rated_current", "reason": "bed motor datasheet missing (assumed 1.5 A)"},
            {"path": "/drives/bed/driver", "reason": "driver type on Octopus Pro not fixed"},
            {"path": "/hexapod/head_tilt_reference", "reason": "15 deg is only Tom's comparison value"},
        ],
    }
