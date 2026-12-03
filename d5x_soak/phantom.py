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
PASS = re.compile(r"^(G0|G1|G90|G91|G28|T\d+|SET_VELOCITY_LIMIT|M204)\b")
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
                   "findings": [], "progress": 0.0}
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
            # play back: only moves and the commands that change speed or tool
            lines = [s for s in (raw.split(";")[0].strip() for raw in text.splitlines())
                     if s and PASS.match(s.upper()) and (not s.upper().startswith(("G0", "G1")) or XYZ.search(s.upper()))]
            with pr.lock:
                pr.time_scale = self.scale
                pr.print_state, pr.filename = "printing", job["name"]
            total = max(1, len(lines))
            for i in range(0, len(lines), 200):
                while pr.busy() and len(pr.motions) > 3 and not self.cancel.is_set():
                    time.sleep(0.1)
                if self.cancel.is_set():
                    break
                pr.run_script("\n".join(lines[i:i + 200]))
                job["progress"] = round(min(1.0, (i + 200) / total), 3)
            while pr.busy() and not self.cancel.is_set():
                time.sleep(0.1)
            if self.cancel.is_set():
                with pr.lock:
                    pr.motions.clear()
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


def create_app(cfg: dict, workdir: Path, time_scale: float = 20.0):
    from d5x_twin import Kinematics, load_machine
    from d5x_twin.moonraker_mock import MockPrinter
    from d5x_twin.moonraker_mock import create_app as mock_app
    from d5x_twin.planner import planner_limits

    kin = Kinematics(load_machine())
    pr = MockPrinter(kin, time_scale)
    lim = planner_limits(kin.m)
    pr.limits.update(max_velocity=lim["max_velocity"], max_accel=lim["max_accel"], square_corner_velocity=lim["square_corner_velocity"])
    pr.filename = ""
    ph = Phantom(cfg, workdir, pr, time_scale)
    app = mock_app(kin, pr)
    app.title = "D5X Phantom-Drucker (Digital Twin)"
    app.state.phantom = ph

    @app.get("/", response_class=HTMLResponse)
    def index():
        return PAGE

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

    @app.get("/phantom/report/{name}", response_class=PlainTextResponse)
    def report(name: str):
        p = ph.rdir / (Path(name).name + ".md")
        if not p.is_file():
            raise HTTPException(404, "kein Bericht")
        return p.read_text(encoding="utf-8")

    return app


def main(cfg: dict, port: int = 7125, time_scale: float = 20.0, workdir: str | None = None):
    import uvicorn

    from d5x_twin.moonraker_mock import _ws_impl

    wd = Path(workdir or (Path(cfg["workdir"]).parent / "phantom"))
    print(f"D5X Phantom-Drucker: http://127.0.0.1:{port}/  (im Slicer: Moonraker, 127.0.0.1:{port}), Ordner {wd}", flush=True)
    uvicorn.run(create_app(cfg, wd, time_scale), host="127.0.0.1", port=port, log_level="warning", ws=_ws_impl())
