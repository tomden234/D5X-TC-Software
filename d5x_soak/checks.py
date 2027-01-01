# SPDX-License-Identifier: AGPL-3.0-or-later
"""I3 G-code -> poses, twin checks, firmware cross-check, error detection and signatures."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np

from d5x_twin import Kinematics, Reachability, load_machine
from d5x_twin.transforms import rot_from_z

WORD = re.compile(r"([A-Z])\s*([-+]?(?:\d+\.?\d*(?:E[-+]?\d+)?|\.\d+|NAN|INF))")
FIL_AREA = math.pi * 1.75 ** 2 / 4
KNOWN_G = {0, 1, 2, 3, 4, 10, 11, 17, 20, 21, 28, 90, 91, 92}

TEXT = {"slicer_crash": "Slicer beendet sich mit Fehler", "slicer_timeout": "Slicer überschreitet das Zeitlimit", "gcode_invalid": "G-Code ungültig",
        "reach": "Pose nicht erreichbar oder Grenze verletzt", "collision": "Kollision im Twin", "angle_jump": "Sprung in den Winkeln",
        "dynamics": "Motor-, Riemen- oder Armgrenze überschritten", "deviation": "Twin und Firmware-Kinematik weichen ab",
        "firmware_limit": "Firmware-Kinematik lehnt Pose ab, die der Twin erlaubt", "volume": "Filamentmenge unplausibel",
        "station_count": "Wechsel und Prime-Aufrufe passen nicht zusammen", "bin_full": "Pelletbehälter rechnerisch voll",
        "runtime": "Runde dauert zu lange", "internal": "Fehler im Dauerlauf-Programm selbst", "injection_missed": "Fehlerinjektion nicht erkannt",
        "good_rejected": "Guter Referenzauftrag abgelehnt", "regression": "Regressionsfall wird nicht mehr erkannt"}


@dataclass
class Finding:
    kind: str
    code: str = ""
    where: str = ""
    detail: str = ""
    line: int | None = None
    index: int | None = None
    t: float = 0.0

    def signature(self, jobkind: str) -> str:
        s = "-".join(x for x in (self.kind, self.code, self.where, jobkind) if x)
        return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


@dataclass
class Program:
    pose: np.ndarray                                   # n x 7: X Y Z A B P Q (world, I3)
    f: np.ndarray                                      # mm/s
    tool: np.ndarray
    ext: np.ndarray
    line: np.ndarray
    e_total: float = 0.0
    changes: int = 0
    stations: int = 0
    tilt: bool = False
    bad: list = field(default_factory=list)            # (line, text)
    accel: float | None = None                         # highest M204 / SET_VELOCITY_LIMIT ACCEL in the file
    acc: np.ndarray | None = None                      # acceleration in force at each move (nan: none set)


def parse_i3(text: str) -> Program:
    cur = dict(X=0.0, Y=0.0, Z=10.0, A=0.0, B=0.0, P=0.0, Q=0.0)
    f, tool, rel, erel, e, tilt, any_tilt = 100.0, 0, False, False, 0.0, False, False
    rows, fs, ts, ex, ln, bad = [], [], [], [], [], []
    total, changes, stations, seen_t = 0.0, 0, 0, False
    accel = None
    acc_now, acs = float("nan"), []
    for no, raw in enumerate(text.splitlines(), 1):
        s = raw.split(";")[0].strip().upper()
        if not s:
            continue
        if s.startswith("D5X_TILT"):
            tilt = "ON" in s
            any_tilt |= tilt
            if not tilt:
                cur.update(A=0.0, B=0.0, P=0.0, Q=0.0)
            continue
        if s.startswith("D5X_PRIME_STATION"):
            stations += 1
            continue
        if s.startswith("PRINT_START"):
            m = re.search(r"\bTOOL=(\d+)", s)
            tool = int(m.group(1)) if m else tool
            continue
        if re.fullmatch(r"T\d+", s):
            n = int(s[1:])
            if n > 7:
                bad.append((no, s))
                continue
            changes += n != tool or not seen_t
            seen_t, tool = True, n
            continue
        m = re.match(r"G(\d+)(?:\.\d+)?(?![A-Z0-9_])", s)
        if not m:
            a = re.match(r"M204\b.*?\b[SPT]([\d.]+)", s) or re.match(r"SET_VELOCITY_LIMIT\b.*?\bACCEL=([\d.]+)", s)
            if a:                                      # Klipper caps this at printer.cfg max_accel
                accel = max(accel or 0.0, float(a.group(1)))
                acc_now = float(a.group(1))
            if re.match(r"M82\b", s):
                erel = False
            elif re.match(r"M83\b", s):
                erel = True
            elif not re.match(r"[A-Z_][A-Z0-9_]*", s):
                bad.append((no, s[:60]))
            continue
        g = int(m.group(1))
        if g not in KNOWN_G:
            bad.append((no, s[:60]))
            continue
        w = {}
        try:
            w = {k: float(v) for k, v in WORD.findall(s[m.end():])}
        except ValueError:
            bad.append((no, s[:60]))
        if any(not math.isfinite(v) for v in w.values()) or (g in (0, 1) and len(s.split()) - 1 != len(w)):
            bad.append((no, s[:60]))
            continue
        if g == 90:
            rel = False
        elif g == 91:
            rel = True
        elif g == 92:
            e = w.get("E", e)
        elif g in (0, 1, 2, 3):
            if "F" in w:
                f = w["F"] / 60.0
            de = 0.0
            if "E" in w:
                de = w["E"] if erel else w["E"] - e
                e = e + de if erel else w["E"]
                total += de
            moved = False
            for k in "XYZABPQ":
                if k in w and (tilt or k in "XYZ"):
                    cur[k] = cur[k] + w[k] if rel else w[k]
                    moved = True
            if moved:
                rows.append([cur[k] for k in "XYZABPQ"])
                fs.append(f)
                ts.append(tool)
                ex.append(de > 0)
                ln.append(no)
                acs.append(acc_now)
    return Program(np.array(rows, float).reshape(-1, 7), np.array(fs), np.array(ts, int), np.array(ex, bool), np.array(ln, int),
                   total, changes, stations, any_tilt, bad, accel, np.array(acs, float))


def axis(p, q):
    p, q = np.radians(p), np.radians(q)
    return np.array([np.sin(p) * np.cos(q), np.sin(p) * np.sin(q), np.cos(p)])


def fw_params(kin) -> dict:
    """Delta geometry of the machine file for the firmware kinematics, so that both follow the same CAD."""
    m = kin.m
    cones = kin.hexa.cone_axes()
    return {"arm_length": m.L, "joint_plane_height": m.h, "carriage_xy": m.P[:, :2].ravel().tolist(),
            "carriage_z_min": m.zc_min, "carriage_z_max": m.zc_max,
            "effector_cone_axes": cones["axE"].ravel().tolist(), "carriage_cone_axes": cones["axC"].ravel().tolist(),
            # v24: other head joints and wider arm / carriage joint limits than the firmware defaults
            "effector_joints": m.B[:, :2].ravel().tolist(), "arm_angle_max": m.theta_max,
            "effector_cone_limit": m.cone_eff, "carriage_cone_limit": m.cone_car}


class Checker:
    def __init__(self, cfg: dict, work, collision: bool = True):
        from .firmware import Firmware

        self.cfg = cfg["check"]
        self.m = load_machine()
        self.kin = Kinematics(self.m)
        self.fw = Firmware(work, self.m.tool_offsets, fw_params(self.kin))
        self.scene = None
        self.scene_error = None
        if collision:
            try:
                from d5x_twin.geometry import Scene

                self.scene = Scene(self.kin)
            except Exception as e:
                self.scene_error = str(e)
        self.reach = Reachability(self.kin, self.scene)
        self._dyn = None

    def state(self, pose, tool):
        x, y, z, a, b, p, q = pose
        bp = self.kin.bed.pose(a, b, 0.0)
        pb = bp.R.T @ (np.array([x, y, z]) - bp.p)
        nb = bp.R.T @ axis(p, q)
        return self.kin.state(pb, nb, (a, b), int(tool)), pb, nb

    @staticmethod
    def where(pb, pose) -> str:
        tilt = math.hypot(pose[3], pose[4])
        return f"r{int(math.hypot(pb[0], pb[1]) // 50 * 50)}-z{int(max(pb[2], 0) // 100 * 100)}-t{int(tilt // 10 * 10)}"

    def run(self, prog: Program, seed: int = 0, volume: float | None = None, opts: dict | None = None, dynamics: bool = True,
            full: bool = False) -> tuple[list[Finding], dict]:
        """All checks of one program. full: every pose in the twin (short snippets)."""
        c, out, met = self.cfg, [], {}
        for no, txt in prog.bad[:20]:
            out.append(Finding("gcode_invalid", "wort", "", f"Zeile {no}: {txt}", no))
        n = len(prog.pose)
        if n < 2 or (not full and not prog.ext.any()):
            out.append(Finding("gcode_invalid", "leer", "", "keine Bewegung oder keine Extrusion"))
            return out, met
        if prog.changes > prog.stations and prog.stations:
            out.append(Finding("station_count", "", "", f"{prog.changes} Wechsel, {prog.stations} Prime-Aufrufe"))
        if volume:
            v = prog.e_total * FIL_AREA
            met["filament_mm3"], met["solid_mm3"] = round(v, 1), round(volume, 1)
            if not 0.1 * volume < v < volume * (1 + c["mass_tolerance"]) + 2500:
                out.append(Finding("volume", "", "", f"{v:.0f} mm3 Filament, Koerper {volume:.0f} mm3"))
        # angle jumps (position of the tool axis and of the bed between neighbouring moves)
        P = prog.pose
        dbed = np.abs(np.diff(P[:, 3:5], axis=0)).max(axis=1)
        ax = np.stack([np.sin(np.radians(P[:, 5])) * np.cos(np.radians(P[:, 6])),
                       np.sin(np.radians(P[:, 5])) * np.sin(np.radians(P[:, 6])), np.cos(np.radians(P[:, 5]))], axis=1)
        dh = np.degrees(np.arccos(np.clip((ax[1:] * ax[:-1]).sum(axis=1), -1, 1)))
        j = np.nonzero((np.maximum(dbed, dh) > c["angle_jump_deg"]) & prog.ext[1:])[0]      # only while extruding
        met["angle_step_max"] = round(float(np.maximum(dbed, dh).max()), 3)
        if len(j):
            i = int(j[0]) + 1
            out.append(Finding("angle_jump", "bed" if dbed[i - 1] > c["angle_jump_deg"] else "head", "", f"{max(dbed[i - 1], dh[i - 1]):.1f} Grad in einem G1, {len(j)} Stellen",
                               int(prog.line[i]), i))
        # firmware kinematics at (nearly) all poses
        step = max(1, n // 40000)
        fwbad: dict[str, int] = {}
        for i in range(0, n, step):
            codes, _, _ = self.fw.check(P[i], int(prog.tool[i]))
            for k in codes:
                fwbad.setdefault(k, i)
        # twin at selected poses: seeded random sample plus the extreme ones plus everything the firmware dislikes
        if full:
            sel = list(range(n))
        else:
            rs = np.random.default_rng(seed)
            r = np.hypot(P[:, 0], P[:, 1])
            t = np.hypot(P[:, 3], P[:, 4]) + P[:, 5]
            ext = [int(np.argmax(r)), int(np.argmax(P[:, 2])), int(np.argmin(P[:, 2])), int(np.argmax(t))]
            sel = sorted(set(ext) | set(fwbad.values()) | set(rs.integers(0, n, c["twin_poses"]).tolist()))
        col = set(sel) if full else set(list(fwbad.values()) + sel[:: max(1, len(sel) // max(1, c["collision_poses"]))])
        dev, seen, frames = 0.0, {}, []
        for i in sel:
            st, pb, nb = self.state(P[i], prog.tool[i])
            res = self.reach.check_state(st, pb, collision=i in col and self.scene is not None)
            codes = [x["code"] for x in res.reasons]
            fwc, jn, _ = self.fw.check(P[i], int(prog.tool[i]))
            if st.head.ok:
                d = float(max(np.abs(np.array(jn[:6]) - st.head.zc).max(), np.abs(np.array(jn[6:]) - st.bed.slider).max()))
                dev = max(dev, d)
                if not d <= c["deviation_max_mm"]:
                    seen.setdefault(("deviation", ""), Finding("deviation", "", self.where(pb, P[i]), f"{d:.5f} mm", int(prog.line[i]), i))
            for x in res.reasons:
                kind = "collision" if x["code"] == "collision" else "reach"
                seen.setdefault((kind, x["code"]), Finding(kind, "" if kind == "collision" else x["code"], self.where(pb, P[i]), x["detail"], int(prog.line[i]), i))
            for k in fwc:
                if k not in codes and not (k == "collision" and (i not in col or self.scene is None)):
                    seen.setdefault(("firmware_limit", k), Finding("firmware_limit", k, self.where(pb, P[i]), "Twin erlaubt, Firmware nicht", int(prog.line[i]), i))
            frames.append(self.frame(i, st, not codes))
        for k, i in fwbad.items():                        # the firmware saw it, the twin was not asked with collision
            if not any(code == k or kind == k for kind, code in seen):
                st, pb, _ = self.state(P[i], prog.tool[i])
                seen.setdefault(("firmware_limit", k), Finding("firmware_limit", k, self.where(pb, P[i]), "nur Firmware", int(prog.line[i]), i))
        out += seen.values()
        met.update(moves=n, poses_twin=len(sel), poses_firmware=len(range(0, n, step)), poses_collision=len(col) if self.scene else 0,
                   deviation_mm=dev, changes=prog.changes, stations=prog.stations, tilt=prog.tilt, filament_mm=round(prog.e_total, 1))
        if dynamics and not any(x.kind == "reach" for x in out):
            out += self.dynamics(prog, seed, met, opts)
        met["frames"] = frames
        return out, met

    def dynamics(self, prog: Program, seed: int, met: dict, opts=None) -> list[Finding]:
        from d5x_twin.dynamics import Dynamics, run

        if self._dyn is None:
            self._dyn = Dynamics(self.kin)
        n, w = len(prog.pose), self.cfg["dynamics_moves"]
        k = 0 if n <= w else int(np.random.default_rng(seed + 1).integers(0, n - w))
        path = []
        for i in range(k, min(n, k + w)):
            _, pb, nb = self.state(prog.pose[i], prog.tool[i])
            path.append({"p": pb.tolist(), "n": nb.tolist(), "bed": [float(prog.pose[i][3]), float(prog.pose[i][4])], "f": float(prog.f[i]),
                         "tool": int(prog.tool[i]), "line": int(prog.line[i])})
            if prog.acc is not None and i < len(prog.acc) and prog.acc[i] == prog.acc[i]:
                path[-1]["a"] = float(prog.acc[i])                 # the acceleration really used for this move
        o = {"dt": self.cfg.get("dynamics_dt", 0.01), **(opts or {})}
        if "max_accel" not in o and prog.accel and prog.acc is None:   # only the file's maximum is known
            from d5x_twin.planner import planner_limits
            o["max_accel"] = min(prog.accel, planner_limits(self.kin.m)["max_accel"])
        try:
            r = run(self.kin, path, o, self._dyn, series=False)
        except ValueError as e:
            return [Finding("internal", "dynamics", "", str(e)[:200])]
        met["dynamics"] = {"duration_s": r["duration_s"], "violations": r["violations"], "from_index": k}
        return [Finding("dynamics", c, "", f"{v} Abtastpunkte, Ausschnitt ab Zeile {path[0]['line']}", path[0]["line"], k)
                for c, v in r["violations"].items() if v and c != "reach"]

    @staticmethod
    def frame(i, st, ok):
        r1 = lambda a: np.round(a, 1).tolist()  # noqa: E731
        return {"i": i, "ok": bool(ok), "tcp": r1(st.tcp_world), "top": r1(st.head.top), "eff": r1(st.head.Bw), "bp": r1(st.bed.p), "bn": np.round(st.bed.R, 4).tolist()}
