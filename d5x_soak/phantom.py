# SPDX-License-Identifier: AGPL-3.0-or-later
"""Phantom printer: the digital twin as a Moonraker printer for the slicer (simulation only).

The slicer sends a file to it like to a real Klipper printer ("Moonraker" host, address 127.0.0.1:7125).
The phantom printer stores the file, checks it in the twin (reach, collision, firmware kinematics, dynamics,
prime station) and plays the moves back on the twin's mock printer, faster than real time. Nothing is
heated, nothing is extruded, no real printer is contacted: the server binds to 127.0.0.1 only.

Moonraker parts the slicer uses: GET /server/info, GET /server/files/roots, POST /server/files/upload
(multipart: root, print, file), POST /printer/print/start, plus everything of the DT2 mock (objects query,
gcode script, websocket). Own pages: GET / (overview), GET /phantom/jobs, GET /phantom/report/<name>.
"""
from __future__ import annotations

import html
import io
import json
import os
import re
import threading
import time
import zipfile
from datetime import datetime
from email.parser import BytesParser
from email.policy import default as email_policy
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse

from .checks import TEXT, Checker, parse_i3

XYZ = re.compile(r"(?<![A-Z_])[XYZ][-+]?[0-9.]")
PASS = re.compile(r"^(G0|G1|G90|G91|G28|T\d+|SET_VELOCITY_LIMIT|M204|M104|M109|M140|M190|M141|M191|SET_HEATER_TEMPERATURE|"
                  r"PRINT_START|START_PRINT|PRINT_END|END_PRINT|TURN_OFF_HEATERS)\b")
WORD = re.compile(r"([XYZEF])([-+]?[0-9]*\.?[0-9]+)")
VIEW = Path(__file__).with_name("phantom_view.html")
SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]+")


def _gcode_from(data: bytes, name: str, plate: int = 1) -> str:
    """Plain G-code, also out of a .gcode.3mf (Metadata/plate_<n>.gcode)."""
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".gcode")]
            want = f"Metadata/plate_{plate}.gcode"
            pick = want if want in names else (names[0] if names else None)
            if not pick:
                raise ValueError(f"{name}: keine G-Code-Datei im Archiv")
            data = z.read(pick)
    return data.decode("utf-8", errors="replace")


def parse_multipart(body: bytes, content_type: str) -> dict:
    """Small multipart/form-data reader (stdlib only): {field: str} and {"file": (filename, bytes)}."""
    msg = BytesParser(policy=email_policy).parsebytes(b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + body)
    out: dict = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        fname = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if fname is not None:
            out[name] = (fname, payload)
        else:
            out[name] = payload.decode("utf-8", errors="replace")
    return out


def toolpath(lines: list[str]):
    """Extruded segments of the played lines: float32 rows x0 y0 z0 x1 y1 z1 move tool, move = number of the G0/G1
    line in playback order (the mock printer reports the same number while it executes it)."""
    import numpy as np

    pos, e_abs, rel, erel, tool, m = [0.0, 0.0, 10.0], 0.0, False, True, 0, -1
    out, ends = [], [[0.0, 0.0, 10.0]]
    for s in lines:
        u = s.upper()
        if u.startswith(("G0", "G1")) and not u[2:3].isdigit():
            w = {k: float(v) for k, v in WORD.findall(u[2:])}
            m += 1
            new = [pos[i] + w[k] if rel and k in w else w.get(k, pos[i]) for i, k in enumerate("XYZ")]
            de = 0.0
            if "E" in w:
                de = w["E"] if erel else w["E"] - e_abs
                e_abs = e_abs + w["E"] if erel else w["E"]
            if de > 0 and (new[0] != pos[0] or new[1] != pos[1]):
                out.append(pos + new + [m, tool])
            pos = new
            ends.append(new)
        elif u.startswith("G90"):
            rel = False
        elif u.startswith("G91"):
            rel = True
        elif u.startswith("M82"):
            erel = False
        elif u.startswith("M83"):
            erel = True
        elif re.fullmatch(r"T\d+", u):
            tool = int(u[1:])
    toolpath.ends = np.asarray(ends, np.float32)        # start point + end point of every move (smooth playback)
    return np.asarray(out, np.float32).reshape(-1, 8), m + 1


def _german_duration(s: float) -> str:
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h} h {m} min" if h else f"{m} min {int(s % 60)} s"


class Phantom:
    def __init__(self, cfg: dict, workdir: Path, printer, time_scale: float = 20.0):
        self.cfg, self.pr, self.scale = cfg, printer, time_scale
        self.work = Path(workdir)
        self.gdir = self.work / "gcodes"
        self.rdir = self.work / "berichte"
        for d in (self.gdir, self.rdir):
            d.mkdir(parents=True, exist_ok=True)
        self.chk = Checker(cfg, self.work / "lib")
        self.lock = threading.Lock()
        self.jobs: list[dict] = []
        self.current: dict | None = None
        self.cancel = threading.Event()
        self.paths: dict = {}                         # job key -> (segments float32 n x 8, number of moves)
        self.t_sim = 0.0
        jf = self.work / "jobs.json"
        if jf.is_file():
            try:
                self.jobs = json.loads(jf.read_text(encoding="utf-8"))
            except ValueError:
                self.jobs = []
        for j in self.jobs:
            if j.get("state") in ("prüft", "druckt", "wartet"):
                j["state"] = "abgebrochen"

    # ------------------------------------------------------------------ files
    def store(self, filename: str, data: bytes) -> str:
        name = SAFE_NAME.sub("_", Path(filename.replace("\\", "/")).name).strip(" .") or "datei.gcode"
        (self.gdir / name).write_bytes(data)
        return name

    def files(self) -> list[dict]:
        return [{"path": p.name, "modified": p.stat().st_mtime, "size": p.stat().st_size, "permissions": "rw"}
                for p in sorted(self.gdir.iterdir()) if p.is_file()]

    def _save(self):
        (self.work / "jobs.json").write_text(json.dumps(self.jobs, ensure_ascii=False, indent=1), encoding="utf-8")

    # ------------------------------------------------------------------ jobs
    def start(self, name: str, plate: int = 1) -> bool:
        path = self.gdir / Path(name).name
        if not path.is_file():
            raise FileNotFoundError(name)
        with self.lock:
            if self.current is not None:
                return False
            job = {"name": path.name, "plate": plate, "state": "prüft", "start": datetime.now().isoformat(timespec="seconds"),
                   "findings": [], "progress": 0.0, "key": f"{path.name}@{time.time():.3f}"}
            self.jobs.insert(0, job)
            self.current = job
            self.cancel.clear()
            self._save()
        threading.Thread(target=self._run, args=(job, path), daemon=True).start()
        return True

    def stop(self):
        self.cancel.set()

    def _run(self, job: dict, path: Path):
        pr = self.pr
        try:
            text = _gcode_from(path.read_bytes(), path.name, job["plate"])
            t0 = time.time()
            prog = parse_i3(text)
            found, met = self.chk.run(prog, seed=0)
            met.pop("frames", None)
            n = len(prog.pose)
            est = 0.0
            if n > 1:
                import numpy as np

                d = np.linalg.norm(np.diff(prog.pose[:, :3], axis=0), axis=1)
                est = float((d / np.maximum(prog.f[1:], 1.0)).sum())
            job.update(moves=n, filament_mm=round(prog.e_total, 1), changes=prog.changes, stations=prog.stations,
                       estimate_s=round(est), check_s=round(time.time() - t0, 1), metrics=met,
                       findings=[{"kind": f.kind, "code": f.code, "text": TEXT.get(f.kind, f.kind), "detail": f.detail, "line": f.line}
                                 for f in found])
            job["state"] = "druckt"
            self._save()
            self._write_report(job)
            # play back: moves, temperatures and the commands that change speed or tool (also M82/M83 for the path)
            lines = [s for s in (raw.split(";")[0].strip() for raw in text.splitlines())
                     if s and (PASS.match(s.upper()) or s.upper().startswith(("M82", "M83")))
                     and (not s.upper().startswith(("G0 ", "G1 ")) or XYZ.search(s.upper()))]
            lines = [s for s in lines if not (s.upper() in ("G0", "G1"))]
            seg, nmoves = toolpath(lines)
            self.paths = {job["key"]: (seg, nmoves, toolpath.ends)}
            job["moves_play"] = nmoves
            with pr.lock:
                pr.print_state, pr.filename, pr.move_no, pr.move_f = "printing", job["name"], -1, 0.0
                pr.paused_at = None
            move = 0
            for i in range(0, len(lines), 200):
                while pr.busy() and len(pr.motions) > 3 and not self.cancel.is_set():
                    time.sleep(0.05)
                if self.cancel.is_set():
                    break
                chunk = lines[i:i + 200]
                pr.run_tagged("\n".join(chunk), move)
                move += sum(1 for s in chunk if s.upper().startswith(("G0", "G1")))
            while pr.busy() and not self.cancel.is_set():
                time.sleep(0.05)
            if self.cancel.is_set():
                with pr.lock:
                    pr.motions.clear()
                    pr.tags.clear()
                    pr.paused_at = None
                job["state"] = "abgebrochen"
            else:
                job["progress"] = 1.0
                job["state"] = "fertig, Fehler gefunden" if job["findings"] else "fertig, keine Fehler"
        except Exception as e:                            # report, never crash the server
            job["state"] = "Fehler"
            job["error"] = f"{type(e).__name__}: {e}"[:300]
        finally:
            job["end"] = datetime.now().isoformat(timespec="seconds")
            with pr.lock:
                pr.print_state = "complete" if job["state"].startswith("fertig") else ("cancelled" if job["state"] == "abgebrochen" else "error")
                for h in pr.heaters.values():                 # the print end switches the (simulated) heaters off
                    h["target"] = 0.0
            with self.lock:
                self.current = None
                self._save()
            self._write_report(job)

    def _write_report(self, job: dict):
        f = job.get("findings", [])
        L = [f"# Phantom-Druck: {job['name']}", "", "Nur Simulation im Digital Twin. Kein echter Drucker, nichts wurde geheizt oder extrudiert.", "",
             "| Größe | Wert |", "| --- | --- |",
             f"| Zustand | {job['state']} |", f"| Beginn | {job['start']} |", f"| Ende | {job.get('end', '-')} |",
             f"| Bewegungen | {job.get('moves', '-')} |", f"| Filament | {job.get('filament_mm', '-')} mm |",
             f"| Werkzeugwechsel / Prime-Aufrufe | {job.get('changes', '-')} / {job.get('stations', '-')} |",
             f"| Druckzeit grob (ohne Beschleunigen) | {_german_duration(job.get('estimate_s', 0))} |",
             f"| Ergebnis | {'**' + str(len(f)) + ' Fehler**' if f else 'keine Fehler gefunden'} |", ""]
        if f:
            L += ["| Fehler | Code | Zeile | Detail |", "| --- | --- | --- | --- |"]
            L += [f"| {x['text']} | {x['code']} | {x['line'] or '-'} | {x['detail']} |" for x in f]
        if job.get("error"):
            L += ["", f"Programmfehler: {job['error']}"]
        L += ["", "Geprüft wie im Dauerlauf: Erreichbarkeit und Gelenkgrenzen an Stichproben, Kollision, Firmware-Kinematik an fast allen Posen, "
              "Dynamik an einem Ausschnitt, Prime-Station. Kein Fehler heißt nicht, dass der echte Druck gelingt."]
        (self.rdir / (job["name"] + ".md")).write_text("\n".join(L) + "\n", encoding="utf-8")


PAGE = """<!doctype html><html lang="de"><head><meta charset="utf-8"><title>D5X Phantom-Drucker</title>
<style>body{font:15px/1.45 'Segoe UI',sans-serif;margin:24px;max-width:1100px;color:#1d2330}h1{font-size:21px;margin:0 0 4px}
.sub{color:#5a6273;margin-bottom:18px}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #dde1e8;padding:6px 8px;text-align:left;vertical-align:top}
th{font-weight:600;color:#3a4150}.bar{height:8px;background:#e4e7ed;border-radius:4px;overflow:hidden;width:140px}.bar i{display:block;height:100%;background:#2f6fd6}
.ok{color:#1d7a3a}.bad{color:#b3261e}#pos{font-family:Consolas,monospace}button{font:inherit;padding:4px 12px}</style></head><body>
<h1>D5X Phantom-Drucker</h1><div class="sub">Digital Twin als Drucker, nur Simulation. Im Slicer als Drucker „Moonraker“ mit der Adresse <b>127.0.0.1:7125</b> anlegen, dann „Drucken“.</div>
<p>Zustand: <b id="st">-</b> · Kopf (Bettkoordinaten): <span id="pos">-</span> <button onclick="fetch('/phantom/stop',{method:'POST'})">Abbrechen</button></p>
<table><thead><tr><th>Datei</th><th>Zustand</th><th>Fortschritt</th><th>Ergebnis</th><th>Bericht</th></tr></thead><tbody id="jobs"></tbody></table>
<script>
const e=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
async function tick(){try{const r=await (await fetch('/phantom/jobs')).json();
document.getElementById('st').textContent=r.state;document.getElementById('pos').textContent=r.pos.map(v=>v.toFixed(1)).join(' / ');
document.getElementById('jobs').innerHTML=r.jobs.map(j=>`<tr><td>${e(j.name)}</td><td>${e(j.state)}</td><td><div class="bar"><i style="width:${(j.progress||0)*100}%"></i></div></td>
<td class="${j.findings.length?'bad':'ok'}">${j.state==='prüft'?'-':(j.findings.length?e(j.findings.length+' Fehler: '+[...new Set(j.findings.map(f=>f.text))].join(', ')):'keine Fehler')}</td>
<td><a href="/phantom/report/${encodeURIComponent(j.name)}">ansehen</a></td></tr>`).join('')||'<tr><td colspan=5>Noch keine Datei bekommen.</td></tr>';}catch(x){}}
tick();setInterval(tick,1000);
</script></body></html>"""


HEATER_LABELS = [("extruder", "T0"), *[(f"extruder{i}", f"T{i}") for i in range(1, 8)], ("heater_bed", "Bett innen"),
                 ("heater_generic bed_outer", "Bett außen"), ("heater_generic chamber", "Kammer")]


def _report_html(title: str, body: str, refresh: int | None = None) -> str:
    meta = f'<meta http-equiv="refresh" content="{refresh}">' if refresh else ""
    return (f'<!doctype html><html lang="de"><head><meta charset="utf-8">{meta}<title>{html.escape(title)}</title><style>'
            "body{font:15px/1.5 'Segoe UI',sans-serif;margin:24px;max-width:900px;color:#25211d;background:#fffdf9}"
            "table{border-collapse:collapse}td,th{border-bottom:1px solid #e2dbd1;padding:4px 10px;text-align:left}"
            f"h1{{font-size:20px}}</style></head><body>{body}</body></html>")


def _md_to_html(md: str) -> str:
    out, rows = [], []
    for line in md.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not all(set(c) <= set("-: ") for c in cells):
                rows.append(cells)
            continue
        if rows:
            out.append("<table>" + "".join("<tr>" + "".join(f"<td>{html.escape(c).replace('**', '')}</td>" for c in r) + "</tr>" for r in rows) + "</table>")
            rows = []
        if line.startswith("# "):
            out.append(f"<h1>{html.escape(line[2:])}</h1>")
        elif line.strip():
            out.append(f"<p>{html.escape(line)}</p>")
    if rows:
        out.append("<table>" + "".join("<tr>" + "".join(f"<td>{html.escape(c).replace('**', '')}</td>" for c in r) + "</tr>" for r in rows) + "</table>")
    return "\n".join(out)


def create_app(cfg: dict, workdir: Path, time_scale: float = 20.0):
    from d5x_twin import Kinematics, load_machine
    from d5x_twin.moonraker_mock import MockPrinter
    from d5x_twin.moonraker_mock import create_app as mock_app
    from d5x_twin.planner import planner_limits

    import numpy as np

    from d5x_twin.geometry import reference_state
    from d5x_twin.preview import build_data, live_transforms

    kin = Kinematics(load_machine())
    ref = reference_state(kin)
    pr = MockPrinter(kin, time_scale)
    if not os.environ.get("D5X_PLAN_INLINE"):
        pr.use_plan_process()
    lim = planner_limits(kin.m)
    pr.limits.update(max_velocity=lim["max_velocity"], max_accel=lim["max_accel"], square_corner_velocity=lim["square_corner_velocity"])
    pr.filename = ""
    ph = Phantom(cfg, workdir, pr, time_scale)
    app = mock_app(kin, pr)
    app.title = "D5X Phantom-Drucker (Digital Twin)"
    app.state.phantom = ph

    view: dict = {}

    def bodies() -> dict:
        if "d" not in view:
            s = {"t": 0.0, "point_bed": [0.0, 0.0, 50.0], "bed": [0.0, 0.0], "ok": True, "reasons": [], "tool": 3}
            d = build_data(kin, {"samples": [s], "duration_s": 0.0}, None, None, 1, "D5X Phantom", indx=False)
            view["d"] = {"moving": d["moving"], "bodies": d["bodies"], "cad": d["cad"], "print_r": d["print_r"]}
        return view["d"]

    @app.get("/", response_class=HTMLResponse)
    def index():
        """The device page: 3D twin of the printer, the part growing out of the G-code, status and temperatures."""
        return VIEW.read_text(encoding="utf-8")

    @app.get("/auftraege", response_class=HTMLResponse)
    def jobs_page():
        return PAGE

    @app.get("/ansicht/bodies")
    def ansicht_bodies():
        return bodies()

    @app.get("/ansicht/indx")
    def ansicht_indx():
        """Bondtech INDX toolhead (GPL-3.0) in colour groups, nozzle tip at the origin: see d5x_twin/indx.py."""
        import base64

        from d5x_twin import indx

        if "indx" in view:
            return view["indx"]
        m = indx.load()
        if m is None:
            view["indx"] = {"available": False}
            return view["indx"]
        enc = lambda a, t: base64.b64encode(np.ascontiguousarray(a, t).tobytes()).decode("ascii")  # noqa: E731
        view["indx"] = {"available": True, "anchor": [0.0, 0.0, 0.0], "lift": 0.0, "v": enc(m["V"], np.float32),
                        "back": m["back"], "source": m["source"], "file": m["file"],
                        "parts": [{"color": c, "f": enc(f, np.int32)} for c, f in indx.color_groups(m["F"], m["C"])]}
        return view["indx"]
        cands = [os.environ.get("D5X_INDX_MESH", ""), r"C:\dev\cad\bondtech_indx_printables\indx_mesh.npz",
                 r"C:\dev\cad\bondtech_indx\indx_mesh.npz"]
        fn = next((Path(c) for c in cands if c and Path(c).is_file()), None)
        if fn is None:
            view["indx"] = {"available": False}
            return view["indx"]
        z = np.load(fn)
        V, F, part = z["v"], z["f"], z["part"]
        enc = lambda a, t: base64.b64encode(np.ascontiguousarray(a, t).tobytes()).decode("ascii")  # noqa: E731
        if "col" in z.files:
            # upright already; colour from the STEP, otherwise by part: covers orange (as in Tom's CAD), logo light,
            # the rest dark; the lowest 4 mm of the hot end brass (nozzle)
            # leave out the tool holder in front of the tool (Tom 2026-12-04: "die Halterung fuer die Tools"):
            # every part that reaches more than 15 mm in front of the nozzle (-y), the body ends at -14
            keep = np.ones(len(F), bool)
            for k in np.unique(part):
                sel = part == k
                if V[np.unique(F[sel])][:, 1].min() < -15.0:
                    keep &= ~sel
            F, part = F[keep], part[keep]
            W = V.astype(np.float32)
            C = z["col"][keep].copy()
            for k in np.unique(part):
                sel = part == k
                if (C[sel, 0] >= 0).all():
                    continue
                vv = V[np.unique(F[sel])]
                lo, hi = vv.min(0), vv.max(0)
                if hi[1] - lo[1] < 0.5:
                    c = (0.92, 0.92, 0.92)
                elif hi[2] - lo[2] > 90 and hi[0] - lo[0] < 25:
                    c = (0.91, 0.57, 0.23)
                elif np.linalg.norm(hi - lo) < 15:
                    c = (0.72, 0.74, 0.76)
                else:
                    c = (0.16, 0.17, 0.19)
                C[sel & (C[:, 0] < 0)] = c
            low = W[F].max(1)[:, 2] < 4.0
            C[low & (np.abs(W[F][:, :, :2]).max((1, 2)) < 4.5)] = (0.79, 0.64, 0.29)
            C = np.maximum(C, 0.06)
            key = np.round(C * 20).astype(int)
            groups = {}
            for i, kk in enumerate(map(tuple, key)):
                groups.setdefault(kk, []).append(i)
            parts = [{"color": "#%02x%02x%02x" % tuple(int(min(255, round(v / 20 * 255))) for v in kk), "f": enc(F[idx], np.int32)}
                     for kk, idx in groups.items()]
            src = "Bondtech INDX integration reference (INDX_simplified_1.11, Printables 1637698), GPL-3.0"
        else:
            ax = V[(np.abs(V[:, 0]) < 2) & (np.abs(V[:, 2]) < 2)]
            tip = float(ax[:, 1].min())
            W = np.column_stack([V[:, 0], -V[:, 2], V[:, 1] - tip]).astype(np.float32)
            parts = [{"color": "#2a2c30", "f": enc(F, np.int32)}]
            src = "Bondtech INDX reference geometry (INDX_simplified_1.19.step), GPL-3.0"
        view["indx"] = {"available": True, "anchor": [0.0, 0.0, 0.0], "lift": 0.0, "v": enc(W, np.float32),
                        "back": float(W[:, 1].max()), "parts": parts, "source": src, "file": fn.name}
        return view["indx"]

    @app.get("/phantom/live")
    def live():
        names = bodies()["moving"]
        with pr.lock:
            pr._heat()
            p, b, v = pr._current()
            tool, axis, move, paused = pr.tool, pr.axis, pr.move_no, pr.paused_at is not None
            move_f = pr.move_f
            heaters = {k: dict(x) for k, x in pr.heaters.items()}
            state, scale = pr.print_state, pr.time_scale
        st = kin.state(p, axis, b, tool)
        job = ph.current or (ph.jobs[0] if ph.jobs else None)
        n = (job or {}).get("moves_play") or 0
        prog = 1.0 if state == "complete" else (max(0.0, (move + 1) / n) if n and job is ph.current else (job or {}).get("progress", 0.0))
        temps = [{"name": k, "label": lab, "tool": i if i < 8 else None, "active": i == tool,
                  "temperature": heaters[k]["temperature"], "target": heaters[k]["target"]}
                 for i, (k, lab) in enumerate(HEATER_LABELS) if k in heaters and (i >= 8 or i == tool or heaters[k]["target"] > 0
                                                                                   or heaters[k]["temperature"] > 30)]
        return {"state": state, "paused": paused, "time_scale": scale, "tool": tool, "move": move, "move_f": round(move_f, 4),
                "progress": round(prog, 4),
                "tcp": np.round(st.tcp_world, 3).tolist(), "speed": round(float(np.linalg.norm(v)), 1),
                "transforms": live_transforms(kin, ref, names, st), "temps": temps,
                "job": None if job is None else {k: job.get(k) for k in ("name", "key", "state", "findings", "estimate_s", "moves_play")},
                "jobs": [{k: j.get(k) for k in ("name", "state", "findings")} for j in ph.jobs[:12]]}

    @app.get("/phantom/toolpath")
    def toolpath_bin(key: str):
        from fastapi.responses import Response

        if key not in ph.paths:
            raise HTTPException(404, "kein Werkzeugweg")
        return Response(ph.paths[key][0].tobytes(), media_type="application/octet-stream")

    @app.get("/phantom/moves")
    def moves_bin(key: str):
        """Start point and end point of every played move, float32 x y z (the viewer moves the nozzle along them)."""
        from fastapi.responses import Response

        if key not in ph.paths:
            raise HTTPException(404, "kein Werkzeugweg")
        return Response(ph.paths[key][2].tobytes(), media_type="application/octet-stream")

    @app.post("/phantom/pause")
    def pause():
        pr.pause()
        return {"result": "ok"}

    @app.post("/phantom/resume")
    def resume():
        pr.resume()
        return {"result": "ok"}

    @app.post("/phantom/speed")
    def speed(x: float):
        pr.set_time_scale(max(0.1, min(x, 500.0)))
        ph.scale = pr.time_scale
        return {"result": "ok", "time_scale": pr.time_scale}

    @app.get("/server/files/roots")
    def roots():
        return {"result": [{"name": "gcodes", "path": str(ph.gdir), "permissions": "rw"}]}

    @app.get("/server/files/list")
    def files(root: str = "gcodes"):
        return {"result": ph.files()}

    @app.post("/server/files/upload")
    async def upload(request: Request):
        form = parse_multipart(await request.body(), request.headers.get("content-type", ""))
        if "file" not in form or not isinstance(form["file"], tuple):
            raise HTTPException(400, "file fehlt")
        fname, data = form["file"]
        name = ph.store(fname, data)
        started = False
        if str(form.get("print", "false")).lower() == "true":
            started = ph.start(name, int(form.get("plateindex") or 1))
        return {"item": {"path": name, "root": "gcodes"}, "print_started": started, "print_queued": False, "action": "create_file"}

    @app.post("/printer/print/start")
    async def print_start(request: Request):
        name = request.query_params.get("filename")
        if name is None:
            try:
                name = (await request.json()).get("filename")
            except Exception:
                name = None
        if not name:
            raise HTTPException(400, "filename fehlt")
        try:
            if not ph.start(name):
                raise HTTPException(409, "Es läuft schon ein Phantom-Druck")
        except FileNotFoundError:
            raise HTTPException(404, f"{name} nicht gefunden")
        return {"result": "ok"}

    @app.post("/printer/print/cancel")
    @app.post("/phantom/stop")
    def cancel():
        ph.stop()
        return {"result": "ok"}

    @app.get("/phantom/jobs")
    def jobs():
        st = pr.status()
        return {"state": st["print_stats"]["state"], "pos": st["toolhead"]["position"][:3], "jobs": ph.jobs[:50]}

    @app.get("/phantom/report/{name}", response_class=HTMLResponse)
    def report(name: str):
        """Report as a page. While the file is still being checked or printed, a page that reloads itself."""
        name = Path(name).name
        p = ph.rdir / (name + ".md")
        job = ph.current if ph.current and ph.current["name"] == name else None
        if job is not None:
            n = job.get("moves_play") or 0
            prog = (pr.move_no + 1) / n if n else 0.0
            body = (f"<h1>Phantom-Druck: {html.escape(name)}</h1><p><b>Bericht entsteht.</b> Zustand: {html.escape(job['state'])}, "
                    f"Fortschritt {100 * max(0.0, prog):.0f} %. Die Seite lädt sich alle 3 Sekunden neu.</p>"
                    + (_md_to_html(p.read_text(encoding="utf-8")) if p.is_file() else ""))
            return _report_html(name, body, 3)
        if not p.is_file():
            return _report_html(name, f"<h1>{html.escape(name)}</h1><p>Für diese Datei gibt es noch keinen Bericht. "
                                      "Er entsteht, sobald der Phantom-Drucker die Datei druckt.</p>", 5)
        return _report_html(name, _md_to_html(p.read_text(encoding="utf-8")))

    return app


def main(cfg: dict, port: int = 7125, time_scale: float = 20.0, workdir: str | None = None):
    import uvicorn

    from d5x_twin.moonraker_mock import _ws_impl

    import sys

    wd = Path(workdir or (Path(cfg["workdir"]).parent / "phantom"))
    if sys.stdout is None or sys.stderr is None:   # pythonw (start-menu app) has no console: uvicorn's logging needs a stream
        wd.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(wd / "phantom.log", "a", encoding="utf-8", buffering=1)
    print(f"D5X Phantom-Drucker: http://127.0.0.1:{port}/  (im Slicer: Moonraker, 127.0.0.1:{port}), Ordner {wd}", flush=True)
    uvicorn.run(create_app(cfg, wd, time_scale), host="127.0.0.1", port=port, log_level="warning", ws=_ws_impl())
