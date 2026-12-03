# SPDX-License-Identifier: AGPL-3.0-or-later
"""The endurance run: generate -> slice -> twin -> firmware kinematics -> classify -> propose -> learn."""
from __future__ import annotations

import os
import shutil
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from . import __version__, config, jobs, library, report, slicer, tune
from .checks import TEXT, Checker, Finding, parse_i3
from .store import Store, cpu_load, mem_free_gb, now, stop_reason

CAUSE = {"dynamics": "Geschwindigkeit oder Beschleunigung zu hoch für die Motorkurve aus I1", "reach": "Auftrag oder Bahnplanung verlangt eine Pose außerhalb der Grenzen",
         "collision": "Bahn bringt Kopf, Bett oder Arm zu nah zusammen", "slicer_crash": "Slicer-Fehler, siehe slicer.log der Runde",
         "slicer_timeout": "Modell oder Profil zu aufwendig, oder Slicer hängt", "angle_jump": "Bahnplanung stuft die Winkel zu grob ab",
         "deviation": "Twin und kin_d5x.c rechnen unterschiedlich", "firmware_limit": "vereinfachte Kopfhülle oder Grenze der Firmware ist strenger als der Twin",
         "volume": "Slicer-Ergebnis oder Modellvolumen prüfen", "gcode_invalid": "G-Code enthält ein unzulässiges Wort oder ist leer",
         "station_count": "Wechsel-G-Code des Profils prüfen", "bin_full": "Behälter muss geleert werden (Zähler zurückgesetzt)",
         "runtime": "Rechner ausgelastet oder Auftrag zu groß", "internal": "Programmfehler im Dauerlauf, siehe Protokoll"}


class Soak:
    def __init__(self, cfg: dict, demo_fault: bool = False, collision: bool = True, kinds=None, max_rounds: int | None = None):
        config.guard(cfg)
        self.cfg, self.demo, self.kinds, self.max_rounds = cfg, demo_fault, kinds, max_rounds
        self.work = Path(cfg["workdir"])
        self.st = Store(self.work)
        self.run_id = f"{datetime.now():%Y-%m-%d_%H%M%S}"
        self.lockfile = self.work / "run.lock"
        self._lock()
        self.reg = library.Regression(self.work / "regression")
        self.chk = Checker(cfg, self.work / "lib", collision=collision)
        src = Path(__file__).resolve().parents[1]
        self.br = tune.Branches(self.work, src, Path(cfg["bundle_dir"]) if cfg.get("bundle_dir") else None, self.run_id) if (src / ".git").exists() else None
        t = time.time()
        self.s = {"run": self.run_id, "version": __version__, "pid": os.getpid(), "start": now(), "start_t": t, "end_t": t + float(cfg["hours"]) * 3600,
                  "hours": cfg["hours"], "seed": cfg["seed"], "stage": cfg["stage"], "demo": demo_fault, "status": "läuft", "round": 0, "errors": 0, "new": 0,
                  "fixed": 0, "repeated": 0, "counts": {}, "after_fix": {}, "last_results": [], "injection": None, "regression": {"cases": 0, "lost": []},
                  "pellets": 0, "service_failures": 0, "history": [], "collision": self.chk.scene is not None, "stop_reason": None, "current": None}
        self.alive = True

    # ------------------------------------------------------------------ infrastructure
    def _lock(self):
        try:
            fd = os.open(self.lockfile, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            pid = int((self.lockfile.read_text() or "0").strip() or 0)
            if pid and pid_alive(pid):
                raise config.GuardError(f"Es läuft schon ein Dauerlauf (PID {pid})")
            self.lockfile.unlink()
            fd = os.open(self.lockfile, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)

    def save(self, step: str | None = None):
        if step:
            self.s["step"] = step
        self.s["updated"] = now()
        self.s["updated_t"] = time.time()
        self.st.write("state.json", self.s)

    def log(self, typ, **kw):
        return self.st.log(typ, run=self.run_id, **kw)

    def heartbeat(self):
        while self.alive:
            self.st.write("heartbeat.json", {"zeit": now(), "t": time.time(), "run": self.run_id, "round": self.s["round"], "errors": self.s["errors"],
                                             "status": self.s["status"], "step": self.s.get("step")})
            until = time.monotonic() + 300      # a counter of sleeps drifts on a busy PC
            while time.monotonic() < until:
                if not self.alive:
                    return
                time.sleep(1)

    def free(self):
        return shutil.disk_usage(self.work).free / 2 ** 30, mem_free_gb()

    def stop(self):
        return stop_reason(self.cfg, self.s, self.work, *self.free())

    def wait_pause(self):
        while (self.work / "PAUSE").exists() and not (self.work / "STOP").exists() and time.time() < self.s["end_t"]:
            if self.s["status"] != "Pause":
                self.s["status"] = "Pause"
                self.log("pause")
            self.save("Pause")
            time.sleep(1)
        if self.s["status"] == "Pause":
            self.s["status"] = "läuft"
            self.log("weiter")

    def prune(self):
        d = sorted((self.work / "runden").glob("s*-r*"), key=lambda p: p.stat().st_mtime)
        for p in d[:-int(self.cfg["stop"]["keep_rounds"])]:
            shutil.rmtree(config.inside(self.work, p), ignore_errors=True)
        size = sum(f.stat().st_size for f in (self.work / "runden").rglob("*") if f.is_file()) / 2 ** 30 if d else 0
        while size > self.cfg["stop"]["workdir_max_gb"] and len(d) > 3:
            p = d.pop(0)
            size -= sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / 2 ** 30
            shutil.rmtree(config.inside(self.work, p), ignore_errors=True)

    # ------------------------------------------------------------------ safety net
    def injection(self):
        self.save("Fehlerinjektion und Regression")
        inj = library.injection(self.chk)
        rep = self.reg.replay(self.chk)
        self.s["injection"], self.s["regression"] = {k: v for k, v in inj.items() if k != "found"}, rep
        self.log("injektion", rate=inj["rate"], missed=inj["missed"], rejected=inj["rejected"], regression=rep)
        for n in inj["missed"]:
            self.finding(None, Finding("injection_missed", n), None, None)
        for n in inj["rejected"]:
            self.finding(None, Finding("good_rejected", n), None, None)
        for n in rep["lost"]:
            self.finding(None, Finding("regression", n[:40]), None, None)
        return not (inj["missed"] or inj["rejected"] or rep["lost"])

    # ------------------------------------------------------------------ findings
    def finding(self, job, f: Finding, text, prog, opts=None, demo=False):
        sig = f.signature(job["kind"] if job else "system")
        s = self.s
        n = s["counts"][sig] = s["counts"].get(sig, 0) + 1
        s["errors"] += 1
        s["new" if n == 1 else "repeated"] += 1
        known = sig in self.known
        action = {"stufe": 0, "wie": "nur beobachtet", "branch": None, "commit": None, "test": None}
        if sig in self.fixed:
            s["after_fix"][sig] = s["after_fix"].get(sig, 0) + 1
            action = dict(self.fixed[sig], wie="Korrekturvorschlag schon auf Branch, nicht aktiv")
        gcode = library.snippet(text, prog, f) if text is not None and prog is not None and f.index is not None else text[:20000] if f.kind == "gcode_invalid" and text else None
        if gcode and not library.hit(self.chk.run(parse_i3(gcode), full=True, opts=opts, dynamics=f.kind == "dynamics")[0], {f"{f.kind}/{f.code}"}):
            gcode = None                                     # excerpt does not reproduce: keep the job (seed) only
        if not known and job:
            self.reg.add(sig, job, f, gcode, opts)
            self.known.add(sig)
        if n == 1 and sig not in self.fixed and job and self.br:
            try:
                action = self.correct(sig, f, gcode, opts or {}) or action
            except Exception as e:
                action["wie"] = f"Korrekturversuch fehlgeschlagen: {type(e).__name__}: {str(e)[:150]}"
        self.log("fehler", runde=s["round"], auftrag=job and job["id"], seed=job and job["seed"], art=f.kind, code=f.code, text=TEXT.get(f.kind, f.kind), signatur=sig,
                 detail=f.detail, zeile=f.line, ursache="absichtlich eingebauter Demo-Fehler" if demo else CAUSE.get(f.kind, "unbekannt"), aktion=action,
                 anzahl=n, wiederholt=n > 1 or known, regression=bool(job), demo=demo)
        self.save()
        if n == 1:
            report.interim(self.st, self.cfg)

    def correct(self, sig, f: Finding, gcode, opts) -> dict | None:
        if self.cfg["stage"] < 1 or not gcode:
            return None
        if f.kind == "dynamics":
            for cand in tune.propose(f.code, opts):
                tune.check_proposal(opts, cand)
                found, _ = self.chk.run(parse_i3(gcode), full=True, opts={**opts, **cand})
                if not any(x.kind == "dynamics" for x in found):
                    if not self.quick_net():
                        return None
                    txt = (f"# Vorschlag Stufe 1: {sig}\n\nFehler: {TEXT[f.kind]} ({f.code}), {f.detail}\n\nÄnderung nur nach unten: `{cand}` (vorher `{opts or 'I1-Werte'}`).\n"
                           "Der Wert gilt erst, wenn Tom ihn übernimmt.\n\nZurück: Branch verwerfen, es ist nichts aktiv.\n")
                    fs, t = tune.files_for(sig, f, gcode, opts, cand, txt)
                    r = self.br.commit(sig, 1, fs, f"Autotune-Vorschlag: {sig}", t)
                    a = {"stufe": 1, "wie": "Grenzwert gesenkt: " + ", ".join(f"{k} = {v:g}" for k, v in cand.items()), **{k: r[k] for k in ("branch", "commit", "test")}}
                    if r["test"] in ("bestanden", "schon vorhanden"):
                        self.fixed[sig] = a
                        self.s["fixed"] += 1
                    return a
            return None
        if self.cfg["stage"] >= 2:
            txt = (f"# Gerüst Stufe 2: {sig}\n\nFehler: {TEXT[f.kind]} ({f.code}), {f.detail}\n\nVermutete Ursache: {CAUSE.get(f.kind)}\n\n"
                   "Der Test reproduziert den Fehler und ist rot. Die Code-Änderung schreibt Claude auf diesem Branch, klein und mit Begründung; Tom entscheidet über den Merge.\n\n"
                   "Zurück: Branch verwerfen, es ist nichts aktiv.\n")
            fs, t = tune.files_for(sig, f, gcode, opts, None, txt)
            r = self.br.commit(sig, 2, fs, f"Fehlerfall: {sig}", t)
            return {"stufe": 2, "wie": "Testfall angelegt, Code-Korrektur offen", **{k: r[k] for k in ("branch", "commit", "test")}}
        return None

    def quick_net(self) -> bool:
        inj = library.injection(self.chk)
        return inj["rate"] == 1 and not inj["rejected"] and not self.reg.replay(self.chk)["lost"]

    # ------------------------------------------------------------------ one round
    def prepare(self, rnd):
        j = jobs.spec(self.cfg["seed"], rnd, self.kinds)
        out = self.work / "runden" / j["id"]
        shutil.rmtree(out, ignore_errors=True)
        return j, slicer.slice_job(self.cfg, j, out)

    def round(self, j, r):
        t0 = time.time()
        s = self.s
        s["current"] = j
        self.save("Twin prüft " + j["id"])
        found, met, text, prog, opts = [], {}, None, None, {}
        if r["timeout"]:
            found.append(Finding("slicer_timeout", "", "", f"nach {r['seconds']} s"))
        elif r["gcode"] is None:
            found.append(Finding("slicer_crash", f"rc{r['rc']}", "", r["log"][-400:]))
        s["service_failures"] = s["service_failures"] + 1 if found else 0
        demo = None
        if r["gcode"]:
            text = Path(r["gcode"]).read_text(encoding="utf-8", errors="replace")
            if self.demo and s["round"] == 2:
                demo, text = "pose", text + "\nG90\nG1 X255 Y0 Z40 E0.5 F3000\nG1 X250 Y10 Z40 E0.5\n"
            if self.demo and s["round"] == 3:
                demo, opts = "dynamik", {"max_accel": 90000.0, "max_velocity": 1000.0}
                text = "G90\nM83\n" + "".join(f"G1 X{80 * (-1) ** i} Y0 Z50 E1 F60000\n" for i in range(6))
            prog = parse_i3(text)
            found, met = self.chk.run(prog, seed=j["round"], volume=None if demo else r["volume"], opts=opts)
            self.st.write("live.json", {"job": j, "frames": met.pop("frames", []), "demo": demo})
            s["pellets"] += prog.stations
            if s["pellets"] > self.cfg["check"]["bin_limit"]:
                found.append(Finding("bin_full", "", "", f"{s['pellets']} Pellets"))
                s["pellets"] = 0
        sec = time.time() - t0 + r["seconds"]
        if sec > self.cfg["check"]["max_round_s"]:
            found.append(Finding("runtime", "", "", f"{sec:.0f} s"))
        for f in found:
            self.finding(j, f, text, prog, opts, bool(demo))
        s["last_results"] = (s["last_results"] + [bool(found)])[-200:]
        s["history"].append({"t": round(time.time() - s["start_t"], 1), "round": s["round"], "err": len(found), "dev": met.get("deviation_mm"), "sec": round(sec, 1)})
        s["history"] = s["history"][-3000:]
        self.log("runde", runde=s["round"], auftrag=j["id"], kind=j["kind"], ergebnis="Fehler" if found else "ok", fehler=len(found), slicen_s=r["seconds"], gesamt_s=round(sec, 1),
                 fallback=r.get("fallback"), werte=met)

    def main(self) -> dict:
        s = self.s
        # signatures found in earlier runs are known; a branch proposed earlier stays a proposal
        self.known = set(self.reg.names())
        self.fixed = {}
        (self.work / "STOP").unlink(missing_ok=True)
        (self.work / "PAUSE").unlink(missing_ok=True)
        self.log("start", seed=s["seed"], stunden=s["hours"], stufe=s["stage"], demo=self.demo, version=__version__, kollision=s["collision"])
        load = cpu_load(5.0)
        s["load_before"] = round(load, 2)
        self.log("auslastung", cpu=round(load, 2), warnung="Rechner ist stark ausgelastet, Runden dauern länger" if load > 0.7 else None)
        if self.demo:
            self.known = {k for k in self.known if "demo" in k}
        threading.Thread(target=self.heartbeat, daemon=True).start()
        pool = ThreadPoolExecutor(max(1, int(self.cfg["slicer"]["parallel"])))
        futs, nxt, last_report = [], 1, time.time()
        try:
            if self.injection():
                while True:
                    self.wait_pause()
                    s["stop_reason"] = self.stop()
                    if s["stop_reason"] or (self.max_rounds and s["round"] >= self.max_rounds):
                        s["stop_reason"] = s["stop_reason"] or f"{self.max_rounds} Runden erreicht"
                        break
                    while len(futs) < max(1, int(self.cfg["slicer"]["parallel"])):
                        futs.append(pool.submit(self.prepare, nxt))
                        nxt += 1
                    s["round"] += 1
                    self.save("Slicer arbeitet")
                    try:
                        self.round(*futs.pop(0).result())
                    except Exception as e:
                        s["service_failures"] += 1
                        self.finding(None, Finding("internal", type(e).__name__, "", traceback.format_exc()[-800:]), None, None)
                        s["last_results"].append(True)
                    self.prune()
                    if s["round"] % int(self.cfg["stop"]["injection_every"]) == 0:
                        self.injection()
                    if time.time() - last_report > 3600:
                        report.interim(self.st, self.cfg)
                        last_report = time.time()
            else:
                s["stop_reason"] = self.stop() or "Fehlerinjektion fehlgeschlagen"
        except KeyboardInterrupt:
            s["stop_reason"] = "von Hand abgebrochen"
        finally:
            for f in futs:
                f.cancel()
            pool.shutdown(wait=True)
            s["status"], s["current"], s["end"] = "beendet", None, now()
            self.log("ende", grund=s["stop_reason"], runden=s["round"], fehler=s["errors"], neu=s["new"], behoben=s["fixed"])
            self.save("Bericht")
            try:
                report.final(self.st, self.cfg)
            finally:
                self.alive = False
                self.save("fertig")
                self.lockfile.unlink(missing_ok=True)
        return s


def pid_alive(pid: int) -> bool:
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    import ctypes

    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    c = ctypes.c_ulong()
    k.GetExitCodeProcess(h, ctypes.byref(c))
    k.CloseHandle(h)
    return c.value == 259
