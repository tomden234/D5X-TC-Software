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

import asyncio
import html
import json
import os
import re
import threading
import time
from datetime import datetime
from email.parser import BytesParser
from email.policy import default as email_policy
from pathlib import Path

from fastapi import Body, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse

from d5x_twin.moonraker_mock import GcodeError, MockPrinter

from . import camrender, hub as hubmod, hubcams, laden, pause as pausemod, skip as skipmod, timeline
from .checks import TEXT, Checker
from .fault_catalog import CATEGORIES, SENSORS
from .faults import FaultError
from .training import TrainingError, run_csv
from .watch import Watch

VIEW = Path(__file__).with_name("phantom_view.html")
PAUSE_SPEED = 2.0            # playback speed of the parking and wiping motions
FAULT_VIEW = Path(__file__).with_name("faults.html")
SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]+")
CHECK_PENDING = "fertig, Prüfung läuft"   # the file has run out, the reachability/collision check is still going


def parse_multipart(body: bytes, content_type: str) -> dict:
    """Small multipart/form-data reader (stdlib only): {field: str} and {"file": (filename, bytes)}.
    The file is a view into the body, not a copy; a body in an unusual form goes through the mail parser of Python."""
    head = BytesParser(policy=email_policy).parsebytes(b"Content-Type: " + content_type.encode() + b"\r\n\r\n")
    boundary = head.get_param("boundary")
    parts = _split_multipart(body, str(boundary).encode()) if boundary else None
    if parts is not None:
        return parts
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


def _split_multipart(body: bytes, boundary: bytes) -> dict | None:
    """The parts between the boundaries, found by searching instead of line by line. None: not in the plain form."""
    out: dict = {}
    if not body.startswith(b"--" + boundary + b"\r\n"):
        return None
    view, a = memoryview(body), len(boundary) + 4
    while True:
        h, b = body.find(b"\r\n\r\n", a), body.find(b"\r\n--" + boundary, a)
        if h < 0 or b < h + 4:
            return None
        part = BytesParser(policy=email_policy).parsebytes(body[a:h + 4], headersonly=True)
        name, fname = part.get_param("name", header="content-disposition"), part.get_filename()
        if name is None or str(part.get("content-transfer-encoding", "binary")).lower() not in ("binary", "7bit", "8bit"):
            return None
        payload = view[h + 4:b]
        out[name] = (fname, payload) if fname is not None else bytes(payload).decode("utf-8", errors="replace")
        a = b + len(boundary) + 4
        if body[a:a + 2] == b"--":
            return out
        if body[a:a + 2] != b"\r\n":
            return None
        a += 2


def _german_duration(s: float) -> str:
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h} h {m} min" if h else f"{m} min {int(s % 60)} s"


class PhantomPrinter(MockPrinter):
    """The mock printer of the twin; during and after a phantom print its position comes from the job's Player."""

    def __init__(self, kin, time_scale: float = 20.0):
        super().__init__(kin, time_scale, start=(0.0, 0.0, 250.0))
        self.player: timeline.Player | None = None
        self.player_key: str | None = None          # timeline the device page has to load for the player
        self.tool = 0
        self.carried = -1                           # tool on the head, -1 = empty
        self.pen_slot = timeline.PEN_START          # pen place S0..S7 the pen belongs to
        self.fault_factor = 1.0                     # fault simulation: "too fast" / "too slow" scales the playback
        self.hub = None                             # hub.Hub: G-code from outside and the printer objects
        self.server_extra = {"d5x_simulation": True, "moonraker_version": "d5x-phantom (Simulation)", "api_version_string": "1.5.0",
                             "klippy_connected": True, "failed_components": [], "warnings": [], "registered_directories": ["gcodes"],
                             "components": ["klippy_apis", "file_manager", "history", "webcam", "machine", "data_store"], "websocket_count": 0}

    @property
    def info_extra(self) -> dict:
        return {"hostname": "d5x-phantom", "software_version": "d5x-phantom (Simulation)",
                "state_message": self.hub.message_for() if self.hub else "Printer is ready (Simulation)"}

    def status(self) -> dict:
        st = super().status()
        return self.hub.objects(st) if self.hub else st

    def run_script(self, script: str) -> str:
        """G-code from outside (slicer, hub): read like Klipper, see hub.py."""
        return self.hub.run(script) if self.hub else self.apply(script)

    def apply(self, script: str) -> str:
        """Take over a command of the running file (temperatures, fan): not logged, nothing is moved."""
        for line in script.splitlines():
            w = line.split(";")[0].upper().split()
            if self.hub and w and w[0] in ("M106", "M107", "TURN_OFF_HEATERS", "PRINT_END", "END_PRINT"):
                if w[0] == "M106":
                    self.hub.command(" ".join(w))
                else:
                    self.hub.fan = 0.0
        return MockPrinter.run_script(self, script)

    def _current(self):
        pl = self.player
        if pl is None:
            return super()._current()
        s = pl.tl.at(pl.now())
        self.carried = s["tool"]
        if s["tool"] >= 0:
            self.tool = s["tool"]
        self.move_no, self.move_f = s["seg"], s["seg"] + s["frac"]
        return s["p"], (0.0, 0.0), s["v"]

    def pause(self):
        if self.hub and self.hub.ph.pause_job():            # a running print parks, its clock goes on
            return
        super().pause()
        if self.player:
            self.player.pause()

    def resume(self):
        if self.hub and self.hub.ph.resume_job():
            return
        super().resume()
        if self.player:
            self.player.resume()

    def set_time_scale(self, scale: float):
        super().set_time_scale(scale)
        if self.player:
            self.player.set_scale(scale * self.fault_factor)

    def settle_heaters(self):
        """After a jump in the playback the (simulated) heaters have had their time."""
        with self.lock:
            for h in self.heaters.values():
                h["temperature"] = max(h["target"], 25.0)
            self._true_t.clear()                       # the realistic heater model restarts from the settled value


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
        self.stopping = False                         # Stop asked: the print parks first, then it ends
        self.timelines: dict = {}                     # job key -> (Timeline, packed bytes), the last three
        self.skip_start = False                       # jump over homing, self test and calibration
        self.play: dict | None = None                 # timeline and clock of the running job (swapped by a pause)
        self.play_lock = threading.RLock()
        jf = self.work / "jobs.json"
        if jf.is_file():
            try:
                self.jobs = json.loads(jf.read_text(encoding="utf-8"))
            except ValueError:
                self.jobs = []
        for j in self.jobs:
            if j.get("state") in ("prüft", "druckt", "wartet"):
                j["state"] = "abgebrochen"
            elif j.get("state") == CHECK_PENDING:
                j["state"] = "fertig, Prüfung abgebrochen"

    # ------------------------------------------------------------------ files
    def store(self, filename: str, data: bytes | memoryview) -> str:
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
            if self.current is not None or (self.pr.hub and (self.pr.hub.cal_running or self.pr.klippy_state != "ready")):
                return False
            job = {"name": path.name, "plate": plate, "state": "prüft", "start": datetime.now().isoformat(timespec="seconds"),
                   "findings": [], "progress": 0.0, "key": f"{path.name}@{time.time():.3f}", "start_ts": round(time.time(), 1)}
            self.jobs.insert(0, job)
            self.current = job
            self.cancel.clear()
            self.stopping = False
            if self.pr.hub:
                self.pr.hub.clear_faults()                # a new print starts without old faults
            self._save()
        threading.Thread(target=self._run, args=(job, path), daemon=True).start()
        return True

    def stop(self, hard: bool = False):
        """Stop works like Pause (Tom, 06.12.2026): a running tool change is finished, the head lifts off and drives to the
        park position, then the job ends and the heaters go off. hard=True (emergency stop, restart) ends it at once."""
        if hard or self.stopping:
            self.cancel.set()
            return
        play = self._running()
        if play is None:                                 # still checking, or the file is at its end: nothing to park
            self.cancel.set()
            return
        if play["parked"] is None:
            self.pause_job()
        with self.play_lock:
            play = self._running()
            if play is None or play["parked"] is None:   # only the end sequence was left: it runs out by itself
                self.cancel.set()
                return
            self.stopping = True
        if self.pr.hub:
            self.pr.hub.info("Stopp: der Drucker parkt, dann endet der Druck und die Heizungen gehen aus (Simulation)")

    def _check_done(self, job: dict, error: list):
        """The check of a print that has already ended: put its result into the job."""
        with self.lock:
            if job.get("state") != CHECK_PENDING:
                return
            if error:
                job["state"], job["error"] = "Fehler", f"{type(error[0]).__name__}: {error[0]}"[:300]
            else:
                job["state"] = "fertig, Fehler gefunden" if job["findings"] else "fertig, keine Fehler"
            self._save()
        self._write_report(job)
        if self.pr.hub:
            self.pr.hub.info(f"Phantom: Prüfung fertig: {job['name']} ({job['state']}, Simulation)")

    def _check(self, job: dict, gcode: laden.Gcode):
        """Reachability, collision and dynamics check of the whole file; runs beside the playback."""
        with self.chk_lock:                               # a cancelled job's check may still be running
            t0 = time.time()
            prog = laden.parse_i3(gcode)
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
            gcode = laden.Gcode(laden.read_gcode(path, job["plate"]))
            # the check takes far longer than the timeline: playback starts at once, the findings follow
            done, error = threading.Event(), []
            job["checked"] = False
            self._write_report(job)

            def check():
                try:
                    self._check(job, gcode)
                except Exception as e:
                    error.append(e)
                finally:
                    done.set()
                    self._check_done(job, error)

            # Tom 21.12. (2709 tool changes, 199 MB: 162 s until the timeline was there): the check ran beside the
            # timeline and both shared one Python interpreter lock, so each took about twice as long. The check now
            # starts once the timeline is built; the playback does not wait for it either way.
            started = []

            def start_check():
                if not started:
                    started.append(1)
                    threading.Thread(target=check, daemon=True).start()
            if not self.cancel.is_set():
                self._play(job, gcode, start_check)
            start_check()                                 # a cancelled job is still checked, as before
            # 1.1 (12-09): the print ends when its file has run out. It no longer waits for the reachability/collision
            # check: on a slow PC (25 % clock) that check took minutes, the job stood at 100 % "printing" and the next
            # upload from the slicer was refused ("Es läuft schon ein Phantom-Druck"). The findings follow in the report.
            if self.cancel.is_set():
                job["state"] = "abgebrochen"
            elif error:
                raise error[0]
            else:
                job["progress"] = 1.0
                with self.lock:
                    if done.is_set():
                        job["state"] = "fertig, Fehler gefunden" if job["findings"] else "fertig, keine Fehler"
                    else:
                        job["state"] = CHECK_PENDING
        except Exception as e:                            # report, never crash the server
            job["state"] = "Fehler"
            job["error"] = f"{type(e).__name__}: {e}"[:300]
        finally:
            job["end"], job["end_ts"] = datetime.now().isoformat(timespec="seconds"), round(time.time(), 1)
            if pr.hub:
                pr.hub.fan = 0.0
                pr.hub.info(f"Phantom: Druck beendet: {job['name']} ({job['state']}, Simulation)")
            with pr.lock:
                pr.paused_at = None
                pr.print_state = "complete" if job["state"].startswith("fertig") else ("cancelled" if job["state"] == "abgebrochen" else "error")
                for h in pr.heaters.values():                 # the print end switches the (simulated) heaters off
                    h["target"] = 0.0
            with self.lock:
                self.current = None
                self._save()
            self._write_report(job)

    def _play(self, job: dict, gcode: laden.Gcode, built=None):
        """Compute the timeline of the whole job and run its clock to the end; switch the simulated heaters on the way."""
        pr = self.pr
        begin, carried = None, -1
        if pr.hub:                                   # the file starts where manual motions have left the head
            moved = pr.hub.session is not None
            pr.hub.finish_motion()
            pr.hub.take_head()
            if moved:
                begin, carried = (pr.pos["X"], pr.pos["Y"], pr.pos["Z"]), pr.carried
        job["calc"] = 0.0

        def calc(f):                                  # shown on the device page while the timeline is computed
            job["calc"] = round(f, 3)
        try:
            tl = laden.build(gcode, pr.kin, begin, carried, stop=self.cancel.is_set, progress=calc)
        except timeline.Cancelled:
            return                                   # cancelled while computing: _run marks the job "abgebrochen"
        finally:
            job.pop("calc", None)
        if built:
            built()
        colors, types = timeline.filament_info(gcode.rest)
        job.update(duration_s=round(tl.duration, 1), start_end_s=round(tl.start_end, 1), colors=colors, filament_types=types)
        from .hub import file_metadata                # lazy: hub imports this module
        md = file_metadata(gcode.rest)                # the slicer's own numbers, so twin and slicer show the same
        job.update(slicer_s=md.get("estimated_time"), slicer_filament_mm=md.get("filament_total"), slicer_layers=md.get("layer_count"))
        data = tl.pack({"colors": colors, "types": types, "key": job["key"], "notes": list(timeline.SEQUENCE_NOTES)})
        self.timelines[job["key"]] = (tl, data)
        while len(self.timelines) > 3:
            self.timelines.pop(next(iter(self.timelines)))
        player = timeline.Player(tl, pr.time_scale * pr.fault_factor)
        extra = {"colors": colors, "types": types, "notes": list(timeline.SEQUENCE_NOTES)}
        if self.skip_start and tl.start_end > 0:
            player.seek(tl.start_end)
        with self.play_lock, pr.lock:
            pr.motions.clear()
            pr.tags.clear()
            pr.player, pr.player_key, pr.paused_at, pr._heat_t = player, job["key"], None, time.time()
            pr.print_state, pr.filename, pr.homed_axes = "printing", job["name"], "xyz"
            job["state"] = "druckt"
            self.play = {"job": job, "tl": tl, "player": player, "extra": extra, "key": job["key"], "rev": 0,
                         "parked": None, "pauses": [], "duration": tl.duration}
        if pr.hub:
            pr.hub.part_top = float(tl.path[:, 5].max()) if len(tl.path) else 0.0
            pr.hub.info(f"Phantom: Druck gestartet: {job['name']} (Simulation)")
        done, epoch = 0, player.epoch
        wait_t, waiting = -1.0, None                     # M190/M109: the clock holds until the heater has got there
        while not self.cancel.is_set():
            with self.play_lock:                       # a pause or resume swaps timeline and clock
                tl, player, holding = self.play["tl"], self.play["player"], self.play["parked"] is not None
                self._pace(self.play, player, player.now())
            t = player.now()
            jumped = epoch != player.epoch             # jumped: replay the temperature commands up to there
            if jumped:
                done, epoch = 0, player.epoch
                wait_t, waiting = t, None
            while done < len(tl.heat) and tl.heat[done][0] <= t:
                pr.apply(tl.heat[done][1])
                done += 1
            if jumped:
                pr.settle_heaters()
            with self.play_lock:
                self._cool(self.play, self.play["player"].now())     # after the heat commands up to now
            if waiting is not None and (self.stopping or self._heated(waiting)):
                waiting, job["state"] = None, "druckt"
                job.pop("wait", None)
                player.resume()
            elif waiting is None and not holding:
                for wt, kind in getattr(tl, "waits", []):
                    if wait_t < wt <= t:
                        wait_t = wt
                        if not self._heated(kind):
                            player.hold(wt)
                            waiting, job["state"] = kind, "wartet"
                            t = wt
                            break
                else:
                    wait_t = max(wait_t, t)
            if waiting is not None:
                job["wait"] = self._wait_text(waiting)
            jt, jd = self.job_clock(player, t)
            job["progress"] = jt / jd if jd else 1.0
            job["sim_s"], job["print_s"] = round(jt, 1), round(max(jt - tl.start_end, 0.0), 1)
            if self.stopping and holding and t >= tl.duration - 1e-6:    # Stop: parked, now it ends
                self.cancel.set()
                break
            if t >= tl.duration and not holding:       # a parked print waits at the end of its parking motion
                break
            time.sleep(0.05)
        with self.play_lock:
            tl, player = self.play["tl"], self.play["player"]
            self.play = None
        if self.cancel.is_set():
            player.pause()
        else:
            for _, line in tl.heat[done:]:
                pr.apply(line)

    # ------------------------------------------------------------------ waiting for the heaters (M190 / M109)
    BED_TOL, TOOL_TOL = 1.0, 3.0

    def _heated(self, kind: str) -> bool:
        """True when the bed (inner and outer zone) or the tool on the head has reached its target. Target 0: nothing to wait for."""
        st = self.pr.status()
        if kind == "bed":
            names, tol = ("heater_bed", "heater_generic bed_outer"), self.BED_TOL
        else:
            names, tol = (MockPrinter._tool_heater(self.pr.tool),), self.TOOL_TOL
        return all(st[n]["target"] <= 0 or st[n]["temperature"] >= st[n]["target"] - tol for n in names if n in st)

    def _wait_text(self, kind: str) -> str:
        st = self.pr.status()
        n = "heater_bed" if kind == "bed" else MockPrinter._tool_heater(self.pr.tool)
        h = st.get(n, {})
        what = "Bett" if kind == "bed" else "Düse"
        return f"Wartet auf {what}: {h.get('temperature', 0):.0f} von {h.get('target', 0):.0f} °C"

    # ------------------------------------------------------------------ pause: park, and wipe before going on
    def _running(self) -> dict | None:
        pl = self.play
        return pl if pl is not None and self.pr.player is pl["player"] else None

    def pause_job(self) -> bool:
        """Park the running print. False: there is none, the caller freezes the playback as before."""
        with self.play_lock:
            play = self._running()
            if play is None:
                return False
            if play["parked"] is not None:
                return True
            hub = self.pr.hub
            now = play["player"].now()
            try:
                ride = pausemod.Parked(play["tl"], self.pr.kin, now)
            except ValueError:                           # only the end sequence is left: nothing to pause
                if hub:
                    hub.info("Pause: der Druck ist schon beim Druckende und läuft aus (Simulation)")
                return True
            play["before"] = (play["tl"], list(play["pauses"]))
            play["parked"] = ride
            play["pauses"] = play["pauses"] + [[ride.tl.t1[ride.i - 1] if ride.i else 0.0, ride.tl.duration]]
            play["pauses"][-1][0] = ride.cut_t
            self._swap(play, ride.tl, now)
            play["cool_at"] = ride.cut_t                 # nozzles go to standby once the head leaves the print:
            self._cool(play, now)                        # a tool change that is still running stays hot
            if hub:
                hub.info("Pause: der Drucker fährt zur Parkposition (Simulation)" if ride.cut_t <= now + 0.5 else
                         "Pause: erst wird der laufende Ablauf beendet, dann geparkt (Simulation)")
            return True

    def _cool(self, play: dict, t: float):
        at = play.get("cool_at")
        if at is None or t < at - 0.05:
            return
        play["cool_at"] = None
        with self.pr.lock:
            play["warm"] = {k: h["target"] for k, h in self.pr.heaters.items() if k.startswith("extruder") and h["target"] > pausemod.STANDBY_C}
            for k in play["warm"]:
                self.pr.heaters[k]["target"] = pausemod.STANDBY_C

    def skip_parts(self, names) -> bool:
        """EXCLUDE_OBJECT (18.12.2026): the rest of these parts is cut out of the running job, the head goes straight
        on to the next part, as Klipper does. While parked, or after a pause (the spliced timeline has no object
        blocks), only the display hides the part, as before."""
        with self.play_lock:
            play = self._running()
            if play is None or play["parked"] is not None or not getattr(play["tl"], "obj_segs", None):
                return False
            now = play["player"].now()
            new = skipmod.without(play["tl"], self.pr.kin, names, now)
            if new is None:
                return False
            self._swap(play, new, now)
            return True

    def resume_job(self) -> bool:
        with self.play_lock:
            play = self._running()
            if play is None:
                return False
            ride = play["parked"]
            if ride is None:                             # frozen the old way, or not paused at all
                return False
            now = play["player"].now()
            hub = self.pr.hub
            if now <= ride.cut_t:                        # the head has not left the print yet: forget the pause
                tl, play["pauses"] = play["before"]
            else:
                tl, goes_on = ride.resumed()
                play["pauses"][-1][1] = goes_on
                if hub:
                    hub.info("Fortsetzen: Düse wischen, dann weiter drucken (Simulation)")
            play["parked"] = play["cool_at"] = None
            with self.pr.lock:
                for k, target in play.pop("warm", {}).items():
                    self.pr.heaters[k]["target"] = target
            self._swap(play, tl, now)
            return True

    def _swap(self, play: dict, tl, t: float):
        """Give the running job another timeline, keeping the clock at t."""
        pr = self.pr
        play["rev"] += 1
        old_key, key = play["key"], f"{play['job']['key']}#{play['rev']}"
        data = tl.pack({**play["extra"], "key": key})
        player = timeline.Player(tl, pr.time_scale * pr.fault_factor)
        player.seek(t)
        player.epoch = play["player"].epoch + 1
        self._pace(play, player, t)
        self.timelines.pop(old_key, None)
        self.timelines[key] = (tl, data)
        play.update(tl=tl, player=player, key=key)
        with pr.lock:
            pr.player, pr.player_key, pr.paused_at = player, key, None

    def _pace(self, play: dict, player, t: float):
        """Parking and wiping are played slowly enough to be watched, whatever the playback speed is."""
        slow = any(a <= t < b for a, b in play["pauses"])
        base = self.pr.time_scale * self.pr.fault_factor          # a speed fault plays slower or faster
        want = min(base, PAUSE_SPEED) if slow else base
        if abs(player.scale - want) > 1e-9:
            player.set_scale(want)

    def parked(self) -> bool:
        play = self._running()
        return play is not None and play["parked"] is not None

    def job_clock(self, player, t: float) -> tuple[float, float]:
        """(time, duration) of the job itself, without the pause motions: what progress is counted in."""
        play = self.play
        if play is None or play["player"] is not player:
            return t, player.tl.duration
        return pausemod.job_time(t, play["pauses"]), play["duration"]

    def _write_report(self, job: dict):
        f = job.get("findings", [])
        L = [f"# Phantom-Druck: {job['name']}", "", "Nur Simulation im Digital Twin. Kein echter Drucker, nichts wurde geheizt oder extrudiert.", "",
             "| Größe | Wert |", "| --- | --- |",
             f"| Zustand | {job['state']} |", f"| Beginn | {job['start']} |", f"| Ende | {job.get('end', '-')} |",
             f"| Bewegungen | {job.get('moves', '-')} |", f"| Filament | {job.get('filament_mm', '-')} mm |",
             f"| Werkzeugwechsel / Prime-Aufrufe | {job.get('changes', '-')} / {job.get('stations', '-')} |",
             f"| Druckzeit laut Slicer (ohne Aufheizen) | {_german_duration(job['slicer_s']) if job.get('slicer_s') else '-'} |",
             f"| Druckzeit grob vom Twin (ohne Beschleunigen) | {_german_duration(job.get('estimate_s', 0))} |",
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


HEATER_LABELS = [("extruder", "T0"), *[(f"extruder{i}", f"T{i}") for i in range(1, MockPrinter.N_TOOLS)], ("heater_bed", "Bett innen"),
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
    "K1": {"role": "Übersicht Bett und Docks", "pos": [0.0, 120.0, 1100.0], "target": [0.0, -120.0, 300.0], "hfov": 100.0, "k": 0.20},
    "K2": {"role": "Bett schräg von vorn rechts", "pos": [350.0, -153.0, 880.0], "target": [0.0, 0.0, 60.0], "hfov": 75.0, "k": 0.04},
    "K3": {"role": "erste Schicht", "pos": [0.0, 304.0, 12.0], "target": [0.0, -200.0, 12.0], "hfov": 100.0, "k": 0.20},
    # DTC (5X) 09.12.2026: K4 at the left end of the dock row (Hendrik, Bild 2)
    "K4": {"role": "Werkzeugbahnhof", "pos": [-265.0, -200.0, 600.0], "target": [-60.0, -285.0, 500.0], "hfov": 100.0, "k": 0.20},
}


def camera_list(raw: dict) -> list[dict]:
    """Camera poses for the page and the feeds: machine file first, otherwise the documented defaults."""
    have = {c.get("name"): c for c in raw.get("cameras", [])}
    out = []
    for cid, d in CAMERA_DEFAULTS.items():
        c = have.get(cid) or {}
        out.append({"id": cid, "role": d["role"], "lens": c.get("lens", "Arducam B0201"), "pos": list(c.get("position", d["pos"])),
                    "target": list(c.get("target", d["target"])), "hfov": float(c.get("hfov_deg", d["hfov"])), "k": d["k"],
                    "size": [1920, 1080]})
    return out


class CameraFeeds:
    """Latest JPEG per camera, pushed by the device page or by the windowless renderer (camrender.py)."""

    FRESH = 10.0                                     # s: older pictures are not handed out as current

    def __init__(self):
        self.frames: dict[str, tuple[bytes, float, int]] = {}
        self.asked = 0.0
        self.asked_cam: dict[str, float] = {}         # cameras asked for one by one (want_cam)
        self.tcp: dict[str, str] = {}                # head position each picture was drawn with
        self.full_until = 0.0                        # a snapshot was asked for (calibration, Obico): full size for a while
        self.cond = threading.Condition()

    def put(self, cid: str, data: bytes):
        with self.cond:
            self.frames[cid] = (data, time.time(), self.frames.get(cid, (b"", 0, 0))[2] + 1)
            self.cond.notify_all()

    def last_asked(self) -> float:
        return max([self.asked] + list(self.asked_cam.values()))

    def wanted(self) -> bool:
        return time.time() - self.last_asked() < 6.0

    def want(self):
        self.asked = time.time()

    def want_cam(self, cid: str):
        """Only this camera is needed (Soll-Bild monitor): when nobody else asks, the renderer draws it every slot
        instead of one camera in four (the 30 test prints had 5 to 18 pictures from K2 in some runs)."""
        self.asked_cam[cid] = time.time()

    def wanted_ids(self) -> list[str] | None:
        """Cameras to render: None = all (somebody asked for every feed), else the list of the cameras asked for."""
        now = time.time()
        if now - self.asked < 6.0:
            return None
        return sorted(c for c, t in self.asked_cam.items() if now - t < 6.0)

    def want_full(self):
        self.full_until = time.time() + 20.0

    def full(self) -> bool:
        return time.time() < self.full_until

    def fresh(self, cid: str):
        f = self.frames.get(cid)
        return f if f and time.time() - f[1] <= self.FRESH else None


def default_data_dir() -> Path:
    """Results of the hub (calibrations): D5X_TWIN_DATA, else the folder d5x-twin-data beside the repository.
    Not below %LOCALAPPDATA%, which a packaged app redirects into a private folder."""
    env = os.environ.get("D5X_TWIN_DATA")
    return Path(env) if env else Path(__file__).resolve().parents[2] / "d5x-twin-data"


def create_app(cfg: dict, workdir: Path, time_scale: float = 20.0, data_dir: Path | None = None, headless: bool = False):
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
    data = Path(data_dir) if data_dir else Path(workdir) / "d5x-data"
    pr.hub = hub = hubmod.Hub(ph, pr, data)
    app.state.hub = hub

    model: dict = {}
    model_lock = threading.Lock()
    names = viewmesh.moving_names(kin)

    def model_bytes(detail: str = "") -> bytes:
        key = "light" if detail == "leicht" else "d"
        with model_lock:
            if key not in model:
                model[key] = viewmesh.load_light(kin) if key == "light" else viewmesh.load(kin)
            return model[key]

    app.state.model_bytes = model_bytes

    cams = camera_list(kin.m.raw)
    feeds = CameraFeeds()
    app.state.camera_feeds = feeds
    renderer = None
    if headless:
        renderer = camrender.Renderer(feeds, data / "kamera-renderer")
    app.state.renderer = renderer
    # 1.1 (12-09) Twin-Ruckeln: the camera pictures are drawn only by the windowless camera renderer, never by the open
    # device page (four 1280x720 pictures read back about 13 times a second each cost the page its frame rate on a
    # slow laptop). D5X_CAMS_IN_PAGE=1 brings back the old behaviour; without Edge/Chrome the page still draws them.
    cams_in_service = bool(renderer and renderer.exe) and os.environ.get("D5X_CAMS_IN_PAGE", "") != "1"

    def shutdown():
        if renderer:
            renderer.close()
        hub.close()

    app.router.on_shutdown.append(shutdown)
    app.state.shutdown = shutdown

    @app.middleware("http")
    async def own_address(request: Request, call_next):
        if renderer and not renderer.url:          # the port this service really listens on; always loopback
            server = request.scope.get("server")
            if server and server[1]:
                renderer.url = f"http://127.0.0.1:{server[1]}/"
        return await call_next(request)
    view_html = VIEW.read_text(encoding="utf-8")   # read once: page and routes of a running service always match

    @app.get("/", response_class=HTMLResponse)
    def index():
        """The device page: 3D twin of the printer, the whole job as motion, status and temperatures."""
        return view_html

    @app.get("/auftraege", response_class=HTMLResponse)
    def jobs_page():
        return PAGE

    @app.get("/ansicht/modell")
    def ansicht_modell(detail: str = ""):
        """Display meshes of the CAD and the data for the inverse kinematics of the page (viewmesh.pack).
        detail=leicht: the model with fewer triangles for pages that draw without a graphics card (viewmesh.light)."""
        return Response(model_bytes(detail), media_type="application/octet-stream", headers={"Cache-Control": "no-store"})

    @app.get("/ansicht/bodies")
    def ansicht_bodies():
        return {"moving": names, "kin": viewmesh.geometry_info(kin)}

    # ------------------------------------------------------------------ fault simulation (training of the error handling)
    fault_html = FAULT_VIEW.read_text(encoding="utf-8") if FAULT_VIEW.is_file() else "<p>faults.html fehlt</p>"

    @app.get("/fehler", response_class=HTMLResponse)
    def fault_page():
        """Window with all simulated faults: inject, watch detection and reaction, see the grade."""
        return fault_html

    @app.get("/phantom/faults")
    def fault_state(catalog: bool = False):
        out = {"state": hub.faults.state(), "printing": hub._printing(), "klippy": pr.klippy_state, "message": hub.fault_msg}
        if catalog:
            out["catalog"] = hub.faults.catalog()
        return out

    @app.post("/phantom/faults/inject")
    def fault_inject(body: dict = Body(...)):
        r = hub.fault_inject(str(body.get("id", "")), body.get("trigger") or None, body.get("params") or None, bool(body.get("force")), body.get("delay"))
        hub.fault_info(r)
        return r

    @app.post("/phantom/faults/clear")
    def fault_clear(body: dict = Body(default={})):
        iid = body.get("iid")
        return {"cleared": hub.faults.clear(int(iid) if iid else None)}

    @app.post("/phantom/faults/config")
    def fault_config(body: dict = Body(...)):
        hub.faults.configure(body.get("speed"), body.get("monitors"), body.get("sensitivity"))
        return hub.faults.state()

    def training_call(fn):
        try:
            return fn()
        except (TrainingError, FaultError) as e:
            raise HTTPException(400, str(e))

    def csv_file(text: str, name: str):
        return Response(text.encode("utf-8-sig"), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})

    @app.get("/phantom/training")
    def training_state():
        return {**hub.training.state(), "files": [f["path"] for f in ph.files()], "categories": CATEGORIES, "sensors": SENSORS}

    @app.post("/phantom/training/start")
    def training_start(body: dict = Body(default={})):
        return training_call(lambda: hub.training.start(body))

    @app.post("/phantom/training/stop")
    def training_stop():
        return hub.training.stop()

    @app.get("/phantom/training/checklist.csv")
    def training_checklist():
        return csv_file(hub.training.store.checklist_csv(), "d5x_fehler_pruefliste.csv")

    @app.get("/phantom/training/run/{rid}")
    def training_run(rid: str):
        return training_call(lambda: hub.training.store.load(rid))

    @app.get("/phantom/training/run/{rid}/csv")
    def training_run_csv(rid: str):
        return training_call(lambda: csv_file(run_csv(hub.training.store.load(rid)), f"d5x_testlauf_{Path(rid).name}.csv"))

    @app.get("/phantom/cameras")
    def cameras():
        """Pose, lens and size of the simulated cameras (K1 overview, K2 bed from the front right, K3 first layer, K4 tool station)."""
        return cams

    @app.post("/phantom/camera/{cid}/frame")
    async def camera_put(cid: str, request: Request):
        """The device page pushes the rendered camera picture (JPEG) here, only while someone asks for the feeds."""
        if cid not in {c["id"] for c in cams}:
            raise HTTPException(404, "unbekannte Kamera")
        data = await request.body()
        if not data.startswith(b"\xff\xd8"):
            raise HTTPException(400, "kein JPEG")
        feeds.tcp[cid] = request.query_params.get("tcp", "")
        feeds.put(cid, data)
        return {"ok": True}

    ids = {c["id"] for c in cams}

    def no_picture() -> str:
        if renderer is None:
            return "noch kein Bild: die Geräte-Seite des Twin muss offen sein"
        return "noch kein Bild: " + (renderer.error or "der Kamera-Renderer startet, in einigen Sekunden erneut versuchen")

    @app.get("/phantom/camera/{cid}.jpg")
    @app.get("/webcam/{cid}/snapshot")
    async def camera_snapshot(cid: str, wait: float = 3.0):
        """Current picture of a camera (like a webcam snapshot URL)."""
        if cid not in ids:
            raise HTTPException(404, "unbekannte Kamera")
        feeds.want()
        feeds.want_full()
        end = time.time() + min(max(wait, 0.0), 20.0)
        while not feeds.fresh(cid) and time.time() < end:
            await asyncio.sleep(0.05)
            feeds.want()
        f = feeds.fresh(cid)
        if not f:
            raise HTTPException(503, no_picture())
        return Response(f[0], media_type="image/jpeg", headers={"Cache-Control": "no-store", "X-Frame-Age": f"{time.time() - f[1]:.2f}",
                                                              "X-D5X-Simulation": "1", "X-D5X-Tcp": feeds.tcp.get(cid, "")})

    @app.get("/phantom/camera/{cid}.mjpg")
    @app.get("/webcam/{cid}/stream")
    async def camera_stream(cid: str, request: Request):
        """MJPEG stream of a camera (multipart/x-mixed-replace), usable as <img src> and by Obico/Mainsail-style clients."""
        if cid not in ids:
            raise HTTPException(404, "unbekannte Kamera")
        feeds.want()

        async def gen():
            n, last = -1, time.time()
            while time.time() - last < 90.0 and not await request.is_disconnected():
                feeds.want()
                f = feeds.fresh(cid)
                if f is None or f[2] == n:
                    await asyncio.sleep(0.05)
                    continue
                n, last = f[2], time.time()
                yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(f[0])).encode() + b"\r\n\r\n" + f[0] + b"\r\n"
        return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame", headers={"Cache-Control": "no-store"})

    @app.get("/phantom/renderer")
    def renderer_state():
        return {"headless": renderer.info() if renderer else None, "wanted": feeds.wanted(),
                "age_s": {c: (round(time.time() - f[1], 2) if (f := feeds.frames.get(c)) else None) for c in sorted(ids)}}

    watch = hub.watch = Watch(hub, feeds, data)

    sollbild = None
    if os.environ.get("D5X_SOLLBILD") == "1":          # expected-picture check: pauses the print on a finding
        from .sollbild_live import Monitor

        want = os.environ.get("D5X_SOLLBILD_CAM", "K2")
        sollbild = hub.sollbild = Monitor(hub, feeds, next(c for c in cams if c["id"] == want), kin, ph.gdir)
        sollbild.start()

    @app.get("/phantom/sollbild")
    def sollbild_state():
        return dict(sollbild.info, active=True) if sollbild else {"active": False}

    @app.get("/phantom/watch")
    def watch_state():
        return watch.state()

    @app.post("/phantom/watch")
    def watch_config(body: dict = Body(...)):
        return watch.configure(body)

    def watch_picture(get):
        try:
            return Response(get(), media_type="image/jpeg", headers={"Cache-Control": "no-store", "X-D5X-Simulation": "1"})
        except (KeyError, OSError):
            raise HTTPException(404, "kein Bild")

    @app.get("/phantom/watch/first.jpg")
    def watch_first():
        return watch_picture(lambda: (watch.dir / "erste_schicht.jpg").read_bytes())

    @app.get("/phantom/watch/rec/{rid}")
    def watch_frames(rid: str):
        try:
            return {"frames": watch.frames(rid)}
        except KeyError:
            raise HTTPException(404, "keine Aufnahme")

    @app.get("/phantom/watch/rec/{rid}/{name}")
    def watch_frame(rid: str, name: str):
        return watch_picture(lambda: watch.picture(rid, name))

    calibration = hubcams.CameraCalibration(cams, data, feeds, hub)
    app.state.calibration = calibration

    def base_of(request: Request) -> str:
        return str(request.base_url).rstrip("/")

    def known(cid: str) -> str:
        if cid not in ids:
            raise HTTPException(404, "unbekannte Kamera")
        return cid

    @app.get("/d5x/cameras")
    def calibration_list(request: Request):
        return {"result": {"cameras": calibration.overview(base_of(request))}}

    @app.get("/d5x/cameras/{cid}")
    def calibration_state(cid: str, request: Request):
        return {"result": calibration.state(known(cid), base_of(request))}

    @app.post("/d5x/cameras/{cid}/calibrate")
    async def calibration_action(cid: str, request: Request):
        known(cid)
        action = request.query_params.get("action")
        if action is None:
            try:
                action = (await request.json()).get("action")
            except Exception:
                action = None
        error = calibration.action(cid, str(action))
        if error:
            raise HTTPException(400 if error.startswith("action") else 409, error)
        return {"result": calibration.state(cid, base_of(request))}

    @app.get("/d5x/cameras/{cid}/image")
    def calibration_image(cid: str):
        """The picture of the last pose measurement with the found corners (simulation)."""
        f = data / f"kamera_{known(cid)}.jpg"
        if not f.is_file():
            raise HTTPException(404, "noch keine Aufnahme")
        return Response(f.read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/server/webcams/list")
    def webcams(request: Request):
        base = str(request.base_url).rstrip("/")
        return {"result": {"webcams": [{"name": c["id"], "location": "printer", "service": "mjpegstreamer", "enabled": True, "icon": "mdiWebcam",
                                        "target_fps": 2, "target_fps_idle": 2, "stream_url": f"{base}/webcam/{c['id']}/stream",
                                        "snapshot_url": f"{base}/webcam/{c['id']}/snapshot", "flip_horizontal": False, "flip_vertical": False,
                                        "rotation": 0, "aspect_ratio": "16:9", "source": "config", "uid": f"d5x-sim-{c['id']}",
                                        "extra_data": {"d5x_simulation": True, "d5x_role": c["role"]}} for c in cams]}}

    @app.get("/phantom/live")
    def live():
        with pr.lock:
            pr._heat()
            p, b, v = pr._current()
            pl = pr.player
            sample = pl.tl.at(pl.now()) if pl else None
            t = pl.now() if pl else 0.0
            paused = pl.paused if pl else pr.paused_at is not None
            parked = ph.parked()
            halted = paused or (parked and t >= pl.tl.duration)
            heaters = {k: dict(x) for k, x in pr.heaters.items()}
            state, scale, tool = pr.print_state, pr.time_scale, pr.tool
            manual = pl is not None and bool(pr.player_key) and pr.player_key.startswith("hand@")
            player_key, held = pr.player_key, pr.carried
        if sample:
            p, v, t = sample["p"], sample["v"], t
        carried = sample["tool"] if sample else held
        st = kin.state(p, pr.axis, (0.0, 0.0), tool)
        job = ph.current or (ph.jobs[0] if ph.jobs else None)
        dur = pl.tl.duration if pl else 0.0
        jt, jd = ph.job_clock(pl, t) if pl else (t, dur)
        prog = 1.0 if state == "complete" and (not pl or manual or t >= dur) else (jt / jd if jd else (job or {}).get("progress", 0.0))
        paused = paused or parked
        faults = hub.faults
        temps = [{"name": k, "label": lab, "tool": i if i < MockPrinter.N_TOOLS else None, "active": i == carried,
                  "temperature": faults.heater_overlay(k, heaters[k]["temperature"], heaters[k]["target"]), "target": heaters[k]["target"]}
                 for i, (k, lab) in enumerate(HEATER_LABELS) if k in heaters]
        key = player_key if pl and player_key in ph.timelines else None
        return {"manual": manual, "state": state, "paused": paused and state in ("printing", "complete") and not manual,
                "halted": halted and state in ("printing", "complete") and not manual, "time_scale": scale,
                "play_rate": pl.scale if pl else scale * pr.fault_factor,
                "faults": {"visuals": faults.visuals(), "cam": faults.cam_modes(), "n": len(faults.items)}, "tool": carried, "pen_slot": pr.pen_slot,
                "t": round(t, 3), "duration": round(dur, 3), "epoch": pl.epoch if pl else 0, "key": key,
                "seg": sample["seg"] if sample else -1, "step": sample["step"] if sample else None,
                "progress": round(prog, 4), "remaining_s": round(max(jd - jt, 0.0), 1),
                "tcp": np.round(st.tcp_world, 3).tolist(), "speed": round(float(np.linalg.norm(v)), 1),
                "cams_wanted": feeds.wanted(), "cams_ids": feeds.wanted_ids(), "cams_full": feeds.full(), "headless_cams": cams_in_service,
                "transforms": live_transforms(kin, ref, names, st), "temps": temps, "skip_start": ph.skip_start,
                "light": hub.lights.get("light_chamber"),
                "excluded": [{**e, "polygon": next((o.get("polygon") for o in hub.parts() if o["name"] == e["name"]), None),
                              **(pl.tl.skip_entry(e["name"], e.get("seg", -1)) if pl and key else {"ranges": [], "from": 0, "height": None})}
                             for e in hub.excluded],
                "job": None if job is None else {k: job.get(k) for k in ("name", "key", "state", "findings", "estimate_s", "duration_s",
                                                                        "slicer_s", "start_end_s", "colors", "filament_types", "checked", "calc")},
                "jobs": [{k: j.get(k) for k in ("name", "state", "findings", "checked")} for j in ph.jobs[:12]]}

    def timeline_of(key: str):
        if key not in ph.timelines:
            raise HTTPException(404, "kein Ablauf zu diesem Auftrag")
        return ph.timelines[key]

    @app.get("/phantom/app")
    def app_link():
        """The device page asks whether it may show the link to the phone app. Only the Klipper twin serves the app;
        the phantom said 404 here, which showed up as an error in the browser console (Tom 21.12.)."""
        return {"ok": False, "why": "Handy-App nur mit dem Klipper-Twin"}

    @app.get("/phantom/timeline")
    def timeline_bin(key: str):
        """The whole job as segments (timeline.Timeline.pack): the page moves the machine along them itself."""
        return Response(timeline_of(key)[1], media_type="application/octet-stream")

    @app.get("/phantom/toolpath")
    def toolpath_bin(key: str):
        """Extruded segments: float32 rows x0 y0 z0 x1 y1 z1 timeline-segment tool."""
        return Response(timeline_of(key)[0].path.tobytes(), media_type="application/octet-stream")

    @app.exception_handler(HTTPException)
    async def moonraker_error(request: Request, exc: HTTPException):
        """Errors in Moonraker's shape (detail kept for the older pages of the twin)."""
        return JSONResponse({"error": {"code": exc.status_code, "message": str(exc.detail)}, "detail": exc.detail},
                            status_code=exc.status_code)

    @app.exception_handler(GcodeError)
    async def gcode_error(request: Request, exc: GcodeError):
        return JSONResponse({"error": {"code": 400, "message": str(exc)}}, status_code=400)

    def hub_gcode(command: str):
        """A print button of the hub: the same as the G-code command, with its console lines."""
        hub.run(command)
        return {"result": "ok"}

    @app.post("/phantom/pause")
    def pause():
        pr.pause()                                   # the device page also pauses a replay
        return {"result": "ok"}

    @app.post("/phantom/resume")
    def resume():
        if pr.print_state in ("printing", "complete"):
            hub.clear_faults()                       # "Weiter" by hand: the cause has been dealt with
            pr.resume()
        return {"result": "ok"}

    @app.post("/printer/print/pause")
    def print_pause():
        return hub_gcode("PAUSE")

    @app.post("/printer/print/resume")
    def print_resume():
        return hub_gcode("RESUME")

    @app.post("/printer/emergency_stop")
    def emergency_stop():
        hub.log("M112", "command")
        hub.emergency_stop()
        return {"result": "ok"}

    @app.post("/printer/firmware_restart")
    @app.post("/printer/restart")
    def firmware_restart():
        hub.log("FIRMWARE_RESTART", "command")
        hub.restart()
        return {"result": "ok"}

    @app.get("/printer/gcode/help")
    def gcode_help():
        return {"result": dict(hubmod.HELP)}

    @app.get("/server/gcode_store")
    def gcode_store(count: int = 1000):
        return {"result": {"gcode_store": hub.gcode_store(count)}}

    @app.get("/server/temperature_store")
    def temperature_store():
        return {"result": hub.temperature_store()}

    @app.get("/server/history/list")
    def history_list(limit: int = 50, start: int = 0, order: str = "desc", since: float | None = None, before: float | None = None):
        every = hub.history(order=order, since=since, before=before)
        return {"result": {"count": len(every), "jobs": every[max(start, 0):][:max(limit, 0)]}}

    @app.get("/server/history/totals")
    def history_totals():
        return {"result": {"job_totals": hub.totals(), "auxiliary_totals": []}}

    @app.get("/server/files/metadata")
    def metadata(filename: str):
        try:
            return {"result": hub.metadata(filename)}
        except FileNotFoundError:
            raise HTTPException(404, f"Metadata not available for <{filename}>")

    @app.get("/server/files/gcodes/{path:path}")
    def gcodes_file(path: str):
        """A stored file, or the preview picture inside it (.thumbs/<file>-<w>x<h>.png)."""
        m = re.fullmatch(r"\.thumbs/([^/]+)-(\d+)x(\d+)\.png", path)
        name = Path((m.group(1) if m else path).replace("\\", "/")).name
        f = ph.gdir / name
        if not f.is_file():
            raise HTTPException(404, "Datei nicht gefunden")
        if m:
            for w, h, data in hubmod.thumbnails(f):
                if (w, h) == (int(m.group(2)), int(m.group(3))):
                    return Response(data, media_type="image/png")
            raise HTTPException(404, "keine Vorschau in der Datei")
        return Response(f.read_bytes(), media_type="application/octet-stream")

    @app.get("/machine/system_info")
    def system_info():
        return {"result": {"system_info": {"cpu_info": {"cpu_count": os.cpu_count(), "model": "D5X Phantom-Drucker (Simulation auf dem PC)"},
                                           "distribution": {"name": "Simulation (kein Druckerrechner)", "id": "d5x-phantom", "version": ""},
                                           "available_services": ["klipper", "moonraker"], "network": {}, "sd_info": {},
                                           "service_state": {"klipper": {"active_state": "active", "sub_state": "simulated"},
                                                             "moonraker": {"active_state": "active", "sub_state": "simulated"}},
                                           "d5x_simulation": True}}}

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
        if ph.parked():
            raise HTTPException(409, "Der Druck ist pausiert: erst fortsetzen")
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
        return {"result": ph.files() if root == "gcodes" else []}

    @app.post("/server/files/upload")
    async def upload(request: Request):
        # in a thread: a file of 200 MB must not stop the answers to the page and the slicer
        form = await asyncio.to_thread(parse_multipart, await request.body(), request.headers.get("content-type", ""))
        if "file" not in form or not isinstance(form["file"], tuple):
            raise HTTPException(400, "file fehlt")
        fname, data = form["file"]
        name = await asyncio.to_thread(ph.store, fname, data)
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
        if pr.klippy_state != "ready":
            raise HTTPException(400, "Printer is shutdown")
        if hub.cal_running:
            raise HTTPException(409, "Die Werkzeug-Kalibrierung läuft noch")
        try:
            if not ph.start(name):
                raise HTTPException(409, "Es läuft schon ein Phantom-Druck")
        except FileNotFoundError:
            raise HTTPException(404, f"{name} nicht gefunden")
        return {"result": "ok"}

    @app.post("/printer/print/cancel")
    @app.post("/phantom/stop")
    def cancel():
        if ph.current is not None:
            hub.info("Druck wird abgebrochen (Simulation)")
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

    # Phone app "DTC Control" (PWA, DTC (5X) 3.1) from the same address as the printer, like nginx on the mini PC:
    # D5X_APP_DIR = folder of the app (index.html). Then http://127.0.0.1:7125/dtc/ on the laptop, or the laptop's
    # address in the WLAN when the phantom is started with --host 0.0.0.0 (only with Tom's yes).
    app_dir = os.environ.get("D5X_APP_DIR", "")
    if app_dir and (Path(app_dir) / "index.html").is_file():
        from starlette.staticfiles import StaticFiles
        app.mount("/dtc", StaticFiles(directory=app_dir, html=True), name="dtc_app")

    return app


def main(cfg: dict, port: int = 7125, time_scale: float = 1.0, workdir: str | None = None):
    import uvicorn

    from d5x_twin.moonraker_mock import _ws_impl

    import sys

    wd = Path(workdir or (Path(cfg["workdir"]).parent / "phantom"))
    if sys.stdout is None or sys.stderr is None:   # pythonw (start-menu app) has no console: uvicorn's logging needs a stream
        wd.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(wd / "phantom.log", "a", encoding="utf-8", buffering=1)
    print(f"D5X Phantom-Drucker: http://127.0.0.1:{port}/  (im Slicer: Moonraker, 127.0.0.1:{port}), Ordner {wd}", flush=True)
    data = default_data_dir()
    print(f"Kalibrierdaten: {data}", flush=True)
    app = create_app(cfg, wd, time_scale, data, headless=os.environ.get("D5X_PHANTOM_HEADLESS", "1") != "0")
    threading.Thread(target=app.state.model_bytes, daemon=True).start()      # ready before the page asks
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", ws=_ws_impl(), timeout_graceful_shutdown=3)
    finally:
        app.state.shutdown()
