# SPDX-License-Identifier: AGPL-3.0-or-later
"""Phantom printer: the digital twin as a Moonraker printer for the slicer (simulation only).

The slicer sends a file to it like to a real Klipper printer ("Moonraker" host, address 127.0.0.1:7125).
The phantom printer stores the file, checks it in the twin (reach, collision, firmware kinematics, dynamics,
prime station) and plays the whole job back on the twin's mock printer, faster than real time: the moves of
the file and the sequences of the printer macros (homing, self test, calibration, tool changes, purge and wipe,
see timeline.py). Nothing is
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
from fastapi.responses import HTMLResponse, Response, StreamingResponse

from d5x_twin.moonraker_mock import MockPrinter

from . import timeline
from .checks import TEXT, Checker, parse_i3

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


def _german_duration(s: float) -> str:
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h} h {m} min" if h else f"{m} min {int(s % 60)} s"


class PhantomPrinter(MockPrinter):
    """The mock printer of the twin; during and after a phantom print its position comes from the job's Player."""

    def __init__(self, kin, time_scale: float = 20.0):
        super().__init__(kin, time_scale, start=(0.0, 0.0, 250.0))
        self.player: timeline.Player | None = None
        self.tool = 0

    def _current(self):
        pl = self.player
        if pl is None:
            return super()._current()
        s = pl.tl.at(pl.now())
        if s["tool"] >= 0:
            self.tool = s["tool"]
        self.move_no, self.move_f = s["seg"], s["seg"] + s["frac"]
        return s["p"], (0.0, 0.0), s["v"]

    def pause(self):
        super().pause()
        if self.player:
            self.player.pause()

    def resume(self):
        super().resume()
        if self.player:
            self.player.resume()

    def set_time_scale(self, scale: float):
        super().set_time_scale(scale)
        if self.player:
            self.player.set_scale(scale)

    def settle_heaters(self):
        """After a jump in the playback the (simulated) heaters have had their time."""
        with self.lock:
            for h in self.heaters.values():
                h["temperature"] = max(h["target"], 25.0)

    def _parse_script(self, script: str):
        """A movement command from outside after a print takes the head back from the player."""
        if self.player is not None and self.print_state != "printing" and re.search(r"^\s*(G0|G1|G28)\b", script, re.M | re.I):
            with self.lock:
                p = self.player.tl.at(self.player.now())["p"]
                self.pos.update(X=float(p[0]), Y=float(p[1]), Z=float(p[2]))
                self.player = None
        return super()._parse_script(script)


class Phantom:
    def __init__(self, cfg: dict, workdir: Path, printer, time_scale: float = 20.0):
        self.cfg, self.pr, self.scale = cfg, printer, time_scale
        self.work = Path(workdir)
        self.gdir = self.work / "gcodes"
        self.rdir = self.work / "berichte"
        for d in (self.gdir, self.rdir):
            d.mkdir(parents=True, exist_ok=True)
        self.chk = Checker(cfg, self.work / "lib")
        self.chk_lock = threading.Lock()
        self.lock = threading.Lock()
        self.jobs: list[dict] = []
        self.current: dict | None = None
        self.cancel = threading.Event()
        self.timelines: dict = {}                     # job key -> (Timeline, packed bytes), the last three
        self.skip_start = False                       # jump over homing, self test and calibration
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

    def _check(self, job: dict, text: str):
        """Reachability, collision and dynamics check of the whole file; runs beside the playback."""
        with self.chk_lock:                               # a cancelled job's check may still be running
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
        with self.lock:                                   # _save() must not meet a changing job
            job.update(moves=n, filament_mm=round(prog.e_total, 1), changes=prog.changes, stations=prog.stations,
                       estimate_s=round(est), check_s=round(time.time() - t0, 1), metrics=met,
                       findings=[{"kind": f.kind, "code": f.code, "text": TEXT.get(f.kind, f.kind), "detail": f.detail, "line": f.line}
                                 for f in found], checked=True)
            self._save()
        self._write_report(job)

    def _run(self, job: dict, path: Path):
        pr = self.pr
        try:
            text = _gcode_from(path.read_bytes(), path.name, job["plate"])
            # the check takes far longer than the timeline: playback starts at once, the findings follow
            done, error = threading.Event(), []
            job["checked"] = False
            self._write_report(job)

            def check():
                try:
                    self._check(job, text)
                except Exception as e:
                    error.append(e)
                finally:
                    done.set()

            threading.Thread(target=check, daemon=True).start()
            if not self.cancel.is_set():
                self._play(job, text)
            while not self.cancel.is_set() and not done.wait(0.1):
                pass
            if self.cancel.is_set():
                job["state"] = "abgebrochen"
            elif error:
                raise error[0]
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

    def _play(self, job: dict, text: str):
        """Compute the timeline of the whole job and run its clock to the end; switch the simulated heaters on the way."""
        pr = self.pr
        tl = timeline.build(text, pr.kin)
        colors, types = timeline.filament_info(text)
        job.update(duration_s=round(tl.duration, 1), start_end_s=round(tl.start_end, 1), colors=colors, filament_types=types)
        data = tl.pack({"colors": colors, "types": types, "key": job["key"], "notes": list(timeline.SEQUENCE_NOTES)})
        self.timelines[job["key"]] = (tl, data)
        while len(self.timelines) > 3:
            self.timelines.pop(next(iter(self.timelines)))
        player = timeline.Player(tl, pr.time_scale)
        if self.skip_start and tl.start_end > 0:
            player.seek(tl.start_end)
        with pr.lock:
            pr.motions.clear()
            pr.tags.clear()
            pr.player, pr.paused_at, pr._heat_t = player, None, time.time()
            pr.print_state, pr.filename = "printing", job["name"]
            job["state"] = "druckt"
        done, epoch = 0, player.epoch
        while not self.cancel.is_set():
            t = player.now()
            jumped = epoch != player.epoch             # jumped: replay the temperature commands up to there
            if jumped:
                done, epoch = 0, player.epoch
            while done < len(tl.heat) and tl.heat[done][0] <= t:
                pr.run_script(tl.heat[done][1])
                done += 1
            if jumped:
                pr.settle_heaters()
            job["progress"] = t / tl.duration if tl.duration else 1.0
            if t >= tl.duration:
                break
            time.sleep(0.05)
        if self.cancel.is_set():
            player.pause()
        else:
            for _, line in tl.heat[done:]:
                pr.run_script(line)

    def _write_report(self, job: dict):
        f = job.get("findings", [])
        L = [f"# Phantom-Druck: {job['name']}", "", "Nur Simulation im Digital Twin. Kein echter Drucker, nichts wurde geheizt oder extrudiert.", "",
             "| Größe | Wert |", "| --- | --- |",
             f"| Zustand | {job['state']} |", f"| Beginn | {job['start']} |", f"| Ende | {job.get('end', '-')} |",
             f"| Bewegungen | {job.get('moves', '-')} |", f"| Filament | {job.get('filament_mm', '-')} mm |",
             f"| Werkzeugwechsel / Prime-Aufrufe | {job.get('changes', '-')} / {job.get('stations', '-')} |",
             f"| Druckzeit grob (ohne Beschleunigen) | {_german_duration(job.get('estimate_s', 0))} |",
             f"| Ablauf in der Wiedergabe (mit Start, Wechseln, Reinigen) | {_german_duration(job.get('duration_s', 0))} |",
             f"| Ergebnis | {'Prüfung nicht abgeschlossen' if job.get('checked') is False else '**' + str(len(f)) + ' Fehler**' if f else 'keine Fehler gefunden'} |", ""]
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
<td class="${j.findings.length?'bad':'ok'}">${j.state==='prüft'||j.checked===false?'wird geprüft':(j.findings.length?e(j.findings.length+' Fehler: '+[...new Set(j.findings.map(f=>f.text))].join(', ')):'keine Fehler')}</td>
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


# The three cameras of the real printer (CAD v15, 04.12.2026, anbau15 KAM). Poses come from the machine file; these are
# the fallbacks for a file without them. K2 position is read off the CAD camera body (+-3 mm), its field of view is
# computed from the 6 mm lens; K3: Arducam B0201, 120 deg diagonal is about 100 deg horizontal; K1 is cropped to 80 deg
# so that the bed is not lost in the wide angle (Tom, 05.12.2026).
CAMERA_DEFAULTS = {
    "K1": {"role": "Übersicht Bett und Docks", "pos": [150.0, 308.0, 1012.0], "target": [0.0, -60.0, 150.0], "hfov": 80.0, "k": 0.20},
    "K2": {"role": "Docks und Reinigung", "pos": [220.0, 261.0, 638.0], "target": [-40.0, -285.0, 20.0], "hfov": 50.0, "k": 0.04},
    "K3": {"role": "erste Schicht", "pos": [0.0, 304.0, 12.0], "target": [0.0, -200.0, 12.0], "hfov": 100.0, "k": 0.20},
}


def camera_list(raw: dict) -> list[dict]:
    """Camera poses for the page and the feeds: machine file first, otherwise the documented defaults."""
    have = {c.get("name"): c for c in raw.get("cameras", [])}
    out = []
    for cid, d in CAMERA_DEFAULTS.items():
        c = have.get(cid) or {}
        out.append({"id": cid, "role": d["role"], "lens": c.get("lens", "Arducam B0201"), "pos": list(c.get("position", d["pos"])),
                    "target": list(c.get("target", d["target"])), "hfov": float(c.get("hfov_deg", d["hfov"])), "k": d["k"],
                    "size": [640, 360]})
    return out


class CameraFeeds:
    """Latest JPEG per camera, pushed by the device page (the only place that renders the 3D scene)."""

    def __init__(self):
        self.frames: dict[str, tuple[bytes, float, int]] = {}
        self.asked = 0.0
        self.cond = threading.Condition()

    def put(self, cid: str, data: bytes):
        with self.cond:
            self.frames[cid] = (data, time.time(), self.frames.get(cid, (b"", 0, 0))[2] + 1)
            self.cond.notify_all()

    def wanted(self) -> bool:
        return time.time() - self.asked < 6.0

    def want(self):
        self.asked = time.time()

    def wait(self, cid: str, after: int, timeout=2.0):
        with self.cond:
            self.cond.wait_for(lambda: self.frames.get(cid, (b"", 0, 0))[2] != after, timeout)
            return self.frames.get(cid)


def create_app(cfg: dict, workdir: Path, time_scale: float = 20.0):
    from d5x_twin import Kinematics, load_machine, viewmesh
    from d5x_twin.moonraker_mock import create_app as mock_app
    from d5x_twin.planner import planner_limits

    import numpy as np

    from d5x_twin.geometry import reference_state
    from d5x_twin.preview import live_transforms

    kin = Kinematics(load_machine())
    ref = reference_state(kin)
    pr = PhantomPrinter(kin, time_scale)
    lim = planner_limits(kin.m)
    pr.limits.update(max_velocity=lim["max_velocity"], max_accel=lim["max_accel"], square_corner_velocity=lim["square_corner_velocity"])
    pr.filename = ""
    ph = Phantom(cfg, workdir, pr, time_scale)
    app = mock_app(kin, pr)
    app.title = "D5X Phantom-Drucker (Digital Twin)"
    app.state.phantom = ph

    model: dict = {}
    model_lock = threading.Lock()
    names = viewmesh.moving_names(kin)

    def model_bytes() -> bytes:
        with model_lock:
            if "d" not in model:
                model["d"] = viewmesh.load(kin)
            return model["d"]

    app.state.model_bytes = model_bytes

    cams = camera_list(kin.m.raw)
    feeds = CameraFeeds()
    app.state.camera_feeds = feeds
    view_html = VIEW.read_text(encoding="utf-8")   # read once: page and routes of a running service always match

    @app.get("/", response_class=HTMLResponse)
    def index():
        """The device page: 3D twin of the printer, the whole job as motion, status and temperatures."""
        return view_html

    @app.get("/auftraege", response_class=HTMLResponse)
    def jobs_page():
        return PAGE

    @app.get("/ansicht/modell")
    def ansicht_modell():
        """Display meshes of the CAD and the data for the inverse kinematics of the page (viewmesh.pack)."""
        return Response(model_bytes(), media_type="application/octet-stream", headers={"Cache-Control": "no-store"})

    @app.get("/ansicht/bodies")
    def ansicht_bodies():
        return {"moving": names, "kin": viewmesh.geometry_info(kin)}

    @app.get("/phantom/cameras")
    def cameras():
        """Pose, lens and size of the three simulated cameras (K1 overview, K2 bed from the right, K3 first layer)."""
        return cams

    @app.post("/phantom/camera/{cid}/frame")
    async def camera_put(cid: str, request: Request):
        """The device page pushes the rendered camera picture (JPEG) here, only while someone asks for the feeds."""
        if cid not in {c["id"] for c in cams}:
            raise HTTPException(404, "unbekannte Kamera")
        data = await request.body()
        if not data.startswith(b"\xff\xd8"):
            raise HTTPException(400, "kein JPEG")
        feeds.put(cid, data)
        return {"ok": True}

    @app.get("/phantom/camera/{cid}.jpg")
    @app.get("/webcam/{cid}/snapshot")
    def camera_snapshot(cid: str):
        """Latest picture of a camera (like a webcam snapshot URL)."""
        feeds.want()
        f = feeds.frames.get(cid)
        if not f:
            raise HTTPException(503, "noch kein Bild: die Geräte-Seite des Twin muss offen sein (http://127.0.0.1:7125/)")
        return Response(f[0], media_type="image/jpeg", headers={"Cache-Control": "no-store", "X-Frame-Age": f"{time.time() - f[1]:.2f}"})

    @app.get("/phantom/camera/{cid}.mjpg")
    @app.get("/webcam/{cid}/stream")
    def camera_stream(cid: str):
        """MJPEG stream of a camera (multipart/x-mixed-replace), usable as <img src> and by Obico/Mainsail-style clients."""
        feeds.want()

        def gen():
            n, idle = -1, 0
            while idle < 15:
                feeds.want()
                f = feeds.wait(cid, n)
                if f is None or f[2] == n:
                    idle += 1
                    continue
                idle, n = 0, f[2]
                yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(f[0])).encode() + b"\r\n\r\n" + f[0] + b"\r\n"
        return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame", headers={"Cache-Control": "no-store"})

    @app.get("/phantom/live")
    def live():
        with pr.lock:
            pr._heat()
            p, b, v = pr._current()
            pl = pr.player
            sample = pl.tl.at(pl.now()) if pl else None
            t = pl.now() if pl else 0.0
            paused = pl.paused if pl else pr.paused_at is not None
            heaters = {k: dict(x) for k, x in pr.heaters.items()}
            state, scale, tool = pr.print_state, pr.time_scale, pr.tool
        if sample:
            p, v, t = sample["p"], sample["v"], t
        carried = sample["tool"] if sample else -1
        st = kin.state(p, pr.axis, (0.0, 0.0), tool)
        job = ph.current or (ph.jobs[0] if ph.jobs else None)
        dur = pl.tl.duration if pl else 0.0
        prog = 1.0 if state == "complete" and (not pl or t >= dur) else (t / dur if dur else (job or {}).get("progress", 0.0))
        temps = [{"name": k, "label": lab, "tool": i if i < 8 else None, "active": i == carried,
                  "temperature": heaters[k]["temperature"], "target": heaters[k]["target"]}
                 for i, (k, lab) in enumerate(HEATER_LABELS) if k in heaters]
        key = job["key"] if job and job.get("key") in ph.timelines else None
        return {"state": state, "paused": paused and state in ("printing", "complete"), "time_scale": scale, "tool": carried,
                "t": round(t, 3), "duration": round(dur, 3), "epoch": pl.epoch if pl else 0, "key": key,
                "seg": sample["seg"] if sample else -1, "step": sample["step"] if sample else None,
                "progress": round(prog, 4), "remaining_s": round(max(dur - t, 0.0), 1),
                "tcp": np.round(st.tcp_world, 3).tolist(), "speed": round(float(np.linalg.norm(v)), 1),
                "cams_wanted": feeds.wanted(), "transforms": live_transforms(kin, ref, names, st), "temps": temps, "skip_start": ph.skip_start,
                "job": None if job is None else {k: job.get(k) for k in ("name", "key", "state", "findings", "estimate_s", "duration_s",
                                                                        "start_end_s", "colors", "filament_types", "checked")},
                "jobs": [{k: j.get(k) for k in ("name", "state", "findings", "checked")} for j in ph.jobs[:12]]}

    def timeline_of(key: str):
        if key not in ph.timelines:
            raise HTTPException(404, "kein Ablauf zu diesem Auftrag")
        return ph.timelines[key]

    @app.get("/phantom/timeline")
    def timeline_bin(key: str):
        """The whole job as segments (timeline.Timeline.pack): the page moves the machine along them itself."""
        return Response(timeline_of(key)[1], media_type="application/octet-stream")

    @app.get("/phantom/toolpath")
    def toolpath_bin(key: str):
        """Extruded segments: float32 rows x0 y0 z0 x1 y1 z1 timeline-segment tool."""
        return Response(timeline_of(key)[0].path.tobytes(), media_type="application/octet-stream")

    @app.post("/phantom/pause")
    @app.post("/printer/print/pause")
    def pause():
        pr.pause()
        return {"result": "ok"}

    @app.post("/phantom/resume")
    @app.post("/printer/print/resume")
    def resume():
        if pr.print_state in ("printing", "complete"):
            pr.resume()
        return {"result": "ok"}

    @app.post("/phantom/speed")
    def speed(x: float):
        pr.set_time_scale(max(0.1, min(x, 500.0)))
        ph.scale = pr.time_scale
        return {"result": "ok", "time_scale": pr.time_scale}

    @app.post("/phantom/seek")
    def seek(t: float | None = None, to: str | None = None):
        """Jump in the playback: to a time t (s), or to "print" (end of the start sequence), "change" (next tool
        change) or "end" (print end)."""
        pl = pr.player
        if pl is None or pr.print_state not in ("printing", "complete"):
            raise HTTPException(409, "Es läuft keine Wiedergabe")
        if to == "print":
            t = pl.tl.start_end if pl.now() < pl.tl.start_end else None
        elif to in ("change", "end"):
            t = pl.next_step(to)
            t = None if t is None else max(t - 0.5, 0.0)
        if t is not None:
            pl.seek(t)
        return {"result": "ok", "t": pl.now()}

    @app.post("/phantom/options")
    def options(skip_start: bool):
        ph.skip_start = skip_start
        return {"result": "ok", "skip_start": ph.skip_start}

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
            prog = job.get("progress") or 0.0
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
    app = create_app(cfg, wd, time_scale)
    threading.Thread(target=app.state.model_bytes, daemon=True).start()      # ready before the page asks
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", ws=_ws_impl())
