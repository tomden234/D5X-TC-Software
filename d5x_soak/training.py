# SPDX-License-Identifier: AGPL-3.0-or-later
"""Testlauf der Fehlerbehandlung: eine Dauer lang Druck um Druck, dabei Fehler über Fehler, am Ende die Auswertung.

Zwei Arten:
  simulate()  Zeitraffer: Drucker und Drucke nur als Modell, eine Stunde läuft in Bruchteilen einer Sekunde.
  LiveRun     Zum Zuschauen: spielt die Fehler in den laufenden Phantom-Drucker ein, startet Drucke selbst neu.

Die Erkennung bleibt das Sensormodell aus faults.py. Die Quote sagt nichts über eine echte Firmware, die Fallliste
(Prüfliste) schon. Nur Simulation, keine Hardware.
"""
from __future__ import annotations

import json
import random
import threading
import time
from datetime import datetime
from pathlib import Path

from .fault_catalog import CATALOG, CATEGORIES, SENSORS
from .faults import HANDLED, LEVEL, FaultEngine, FaultError

REACT = {"warn": "Warnung", "pause": "Pause", "pause_retry": "Pause + Behebung", "cancel": "Abbruch", "estop": "Not-Halt"}
OPEN = ("pending", "armed", "developing", "detected", "retrying")
OPERATOR_PAUSE = 60.0                     # time lapse: somebody deals with a pause after this many printer seconds
OPERATOR_STUCK = 180.0
AFTER_CANCEL, AFTER_ESTOP = 90.0, 240.0   # until the next print runs
LIVE_HOLD = 8.0                           # live: real seconds a result stays on the printer before it is cleared
LIVE_ARMED = 60.0                         # live: no tool change within this time: take the case away again
LIVE_DRAIN = 180.0


class TrainingError(Exception):
    pass


def _clamp(v, lo: float, hi: float, default: float) -> float:
    try:
        v = float(default if v is None or v == "" else v)
    except (TypeError, ValueError):
        raise TrainingError(f"keine Zahl: {v}")
    return max(lo, min(v, hi)) if v == v else default


def pool_of(cats) -> list[str]:
    pool = [f for f, s in CATALOG.items() if not cats or s["cat"] in cats]
    if not pool:
        raise TrainingError("Keine Fehlerfälle ausgewählt")
    return pool


def finished(inst: dict) -> bool:
    """Nothing about this case can change any more."""
    st = inst["state"]
    if st in ("resolved", "stuck", "damage", "finished"):
        return True
    return st == "reacted" and (inst["reaction"] in HANDLED or CATALOG[inst["id"]]["esc"] is None)


def record(inst: dict, at: float, overlap: int, print_no: int) -> dict:
    spec = CATALOG[inst["id"]]
    t_on, t_det = inst["t_onset"], inst["t_detect"]
    detect_s = None if t_det is None or t_on is None else round(t_det - t_on, 1)
    got = inst["reaction"]
    return {"t": round(at, 1), "id": inst["id"], "name": inst["name"], "cat": inst["cat"], "sev": inst["sev"], "print": print_no,
            "overlap": overlap, "detected": detect_s is not None, "sensor": inst["detected_by"], "detect_s": detect_s,
            "ok_s": spec["ok_s"], "reaction": got, "expect": spec["expect"],
            "reaction_ok": got is not None and LEVEL[got] == LEVEL[spec["expect"]],
            "damage": inst["state"] == "damage", "grade": inst["grade"], "grade_text": inst["grade_text"], "hit": inst["grade"] == "ok"}


def summarize(records: list[dict]) -> dict:
    n = len(records)
    times = sorted(r["detect_s"] for r in records if r["detected"])
    per: dict[str, dict] = {}
    for r in records:
        p = per.setdefault(r["id"], {"id": r["id"], "name": r["name"], "cat": r["cat"], "n": 0, "detected": 0, "hits": 0,
                                     "damage": 0, "times": [], "ok_s": r["ok_s"], "problems": {}})
        p["n"] += 1
        p["detected"] += r["detected"]
        p["hits"] += r["hit"]
        p["damage"] += r["damage"]
        if r["detected"]:
            p["times"].append(r["detect_s"])
        if not r["hit"]:
            why = problem(r)
            p["problems"][why] = p["problems"].get(why, 0) + 1
    for p in per.values():
        t = p.pop("times")
        p["avg_s"] = round(sum(t) / len(t), 1) if t else None
    cases = sorted(per.values(), key=lambda p: (p["hits"] / p["n"], p["detected"] / p["n"], p["name"]))
    pct = lambda k: round(100.0 * k / n, 1) if n else 0.0
    detected, hits = sum(r["detected"] for r in records), sum(r["hit"] for r in records)
    return {"n": n, "detected": detected, "detected_pct": pct(detected), "hits": hits, "hit_pct": pct(hits),
            "undetected": n - detected, "damage": sum(r["damage"] for r in records),
            "late": sum(r["grade"] == "late" for r in records), "weak": sum(r["grade"] == "weak" for r in records),
            "harsh": sum(r["grade"] == "harsh" for r in records),
            "avg_s": round(sum(times) / len(times), 1) if times else None,
            "median_s": times[len(times) // 2] if times else None, "max_s": times[-1] if times else None,
            "cases": cases, "missed": [c for c in cases if c["hits"] < c["n"]]}


def problem(r: dict) -> str:
    if not r["detected"]:
        return "nicht erkannt"
    if r["damage"]:
        return "erkannt, Reaktion zu schwach, Schaden"
    return {"late": "zu spät erkannt", "weak": "Reaktion zu schwach", "harsh": "Reaktion zu hart"}.get(r["grade"], "nicht richtig")


# ---------------------------------------------------------------------- time lapse
def simulate(minutes=60, interval=180, overlap=True, cats=None, monitors=None, sensitivity=1.0, seed=None, realism="realistic") -> dict:
    """``minutes`` of printing as a model: prints of 10 to 40 minutes, faults at random times (mean ``interval`` s)."""
    minutes = _clamp(minutes, 1, 24 * 60, 60)
    interval = _clamp(interval, 10, 3600, 180)
    pool = pool_of(cats)
    seed = int(seed) if seed not in (None, "") else random.randrange(1, 10 ** 6)
    rng = random.Random(seed)
    w = {"state": "printing", "until": 0.0, "left": 0.0, "height": 0.2, "tool": 0, "change": 0.0, "t": 0.0}
    prints = {"started": 0, "done": 0, "cancelled": 0, "estops": 0, "pauses": 0, "interrupted": 0}

    def new_print():
        prints["started"] += 1
        w.update(state="printing", left=rng.uniform(600, 2400), height=0.2, tool=rng.randrange(8), change=w["t"] + rng.uniform(30, 150))

    def act(kind, _inst, _text):
        t = w["t"]
        if kind == "pause" and w["state"] == "printing":
            prints["pauses"] += 1
            w.update(state="paused", until=t + OPERATOR_PAUSE)
        elif kind == "resume" and w["state"] == "paused":
            w["state"] = "printing"
        elif kind == "message" and w["state"] == "paused":
            w["until"] = max(w["until"], t + OPERATOR_STUCK)
        elif kind in ("cancel", "estop") and w["state"] != "down":
            prints["cancelled"] += 1
            prints["estops"] += kind == "estop"
            w.update(state="down", until=t + (AFTER_ESTOP if kind == "estop" else AFTER_CANCEL))

    engine = FaultEngine(act, seed=seed, realism=realism)
    engine.configure(speed=1.0, monitors=monitors, sensitivity=sensitivity)
    engine.speed = 1.0
    records, meta, done = [], {}, set()
    end, next_fault = minutes * 60.0, rng.uniform(5, min(interval, 120))
    new_print()
    t = 0.0
    while t < end or (engine.items and t < end + 900):
        t = w["t"] = t + 1.0
        if w["state"] != "printing" and t >= w["until"]:
            if w["state"] == "paused":
                w["state"] = "printing"
            else:                                             # a new print: what was still open ends with the old one
                prints["interrupted"] += len(engine.items)
                engine.items.clear()
                new_print()
        change = False
        if w["state"] == "printing":
            w["left"] -= 1.0
            w["height"] = min(250.0, w["height"] + 0.05)
            if t >= w["change"]:
                change, w["tool"], w["change"] = True, rng.randrange(8), t + rng.uniform(45, 150)
            if w["left"] <= 0:
                prints["done"] += 1
                prints["interrupted"] += len(engine.items)
                engine.items.clear()
                new_print()
        running = w["state"] != "down"
        ctx = {"printing": running, "paused": w["state"] == "paused", "phase": "change" if change else "print", "toolchange": change,
               "tool": w["tool"], "tcp": [0.0, 0.0, w["height"]], "part_top": w["height"], "part_pos": None, "time_scale": 1.0, "seg": None}
        if t >= next_fault and t < end and w["state"] == "printing" and (overlap or not engine.items) and len(engine.items) < 3:
            busy = {i["id"] for i in engine.items}
            choice = [f for f in pool if f not in busy]
            if choice:
                view = engine.inject(rng.choice(choice), ctx, delay=0, seed=rng.randrange(10 ** 9))
                meta[view["iid"]] = (t, len(engine.items) - 1, prints["started"])
            # with overlap a second fault may follow within seconds
            next_fault = t + (rng.uniform(2, 20) if overlap and rng.random() < 0.2 else max(10.0, rng.expovariate(1.0 / interval)))
        engine.advance(1.0, ctx)
        for inst in list(engine.items):
            if finished(inst) and inst["iid"] not in done:
                done.add(inst["iid"])
                records.append(record(inst, *meta[inst["iid"]]))
                engine.items.remove(inst)
    records.sort(key=lambda r: r["t"])
    fa = {"n": engine.false_n, "down_s": round(engine.false_down), "per_h": round(engine.false_n / max(minutes / 60.0, 1e-9), 2)}
    return {"mode": "zeitraffer", "realism": realism, "false_alarms": fa, "minutes": minutes, "interval": interval, "overlap": bool(overlap), "seed": seed,
            "sensitivity": engine.sensitivity, "sensors_off": [k for k, v in engine.monitors.items() if not v],
            "cats": list(cats or []), "prints": prints, "records": records, "summary": summarize(records)}


# ---------------------------------------------------------------------- live in the phantom printer
class LiveRun:
    """Driven by the hub's clock. ``hub`` gives faults, fault_ctx(), paused(), resume(), run(); ``ph`` the print jobs."""

    def __init__(self, hub, minutes=15, interval=30, delay=5, overlap=True, cats=None, filename=None, seed=None, now=time.time, rate=1.0):
        self.rate = _clamp(rate, 1, 200, 1)
        self.hub, self.ph = hub, hub.ph
        real = self._real = now
        self.now = (lambda: real() * self.rate)           # everything below runs in printer seconds (minutes, interval, holds)
        now = self.now
        self.hold, self.armed_max, self.drain = LIVE_HOLD * self.rate, LIVE_ARMED * self.rate, LIVE_DRAIN * self.rate
        self.minutes = _clamp(minutes, 1, 12 * 60, 15)
        self.interval = _clamp(interval, 5, 600, 30)
        self.delay = _clamp(delay, 0, 60, 5)                  # real seconds (the page shows the cameras meanwhile)
        self.overlap, self.cats = bool(overlap), list(cats or [])
        self.pool = pool_of(self.cats)
        self.seed = int(seed) if seed not in (None, "") else random.randrange(1, 10 ** 6)
        self.rng = random.Random(self.seed)
        self.filename = filename or self.ph.current and self.ph.current["name"] or next((j["name"] for j in self.ph.jobs), None) \
            or next((f["path"] for f in self.ph.files()), None)
        if not self.filename or not (self.ph.gdir / Path(self.filename).name).is_file():
            raise TrainingError("Keine Druckdatei: erst im Slicer eine Datei an den Phantom-Drucker senden")
        self.t0 = now()
        self.next_fault = self.t0 + 5.0 * self.rate
        self.next_start = self.t0
        self.mine: dict[int, dict] = {}           # iid -> what is known about the injected case
        self.records: list[dict] = []
        self.prints = {"started": int(self.ph.current is not None), "done": 0, "cancelled": 0, "estops": 0, "pauses": 0, "interrupted": 0}
        self.status = "Testlauf startet"
        self.active = True
        hub.training_rate(self.rate)
        self._job = self.ph.current
        self._was_paused = self._was_down = False
        self.no_changes = False
        self._resume_due = False                  # only a pause that one of our faults caused is ended by the run

    def tick(self):
        if not self.active:
            return
        now, hub, engine = self.now(), self.hub, self.hub.faults
        elapsed = now - self.t0
        over = elapsed >= self.minutes * 60
        items = {i["iid"]: i for i in list(engine.items)}
        for iid, m in list(self.mine.items()):
            inst = items.get(iid)
            if inst is None:                                  # taken away by hand, a restart or a new print
                if not m["done"]:
                    self.prints["interrupted"] += 1
                del self.mine[iid]
                continue
            if inst["state"] == "armed":
                m.setdefault("armed", now)
                if now - m["armed"] > self.armed_max:
                    engine.clear(iid)
                    del self.mine[iid]
                    hub.info(f"Testlauf: {inst['name']} verworfen (kein Werkzeugwechsel)")
                    continue
            if inst["state"] != "pending" and m["at"] is None:
                m["at"] = elapsed
            if not m["done"] and finished(inst):
                m["done"] = now
                self._resume_due |= str(inst["reaction"]).startswith("pause") and inst["state"] != "resolved"
                self.records.append(record(inst, m["at"] if m["at"] is not None else elapsed, m["overlap"], m["print"]))
        paused, down = hub.paused(), hub.pr.klippy_state != "ready"
        self.prints["pauses"] += paused and not self._was_paused
        self.prints["estops"] += down and not self._was_down
        self._was_paused, self._was_down = paused, down
        job = self.ph.current
        if self._job is not None and job is not self._job:    # the previous print has ended
            self.prints["done" if str(self._job.get("state", "")).startswith("fertig") else "cancelled"] += 1
            self._job = None
        if job is not None:
            self._job = job
        held = [i for i, m in self.mine.items() if m["done"] and now - m["done"] >= self.hold]
        if over:
            open_ = [m for m in self.mine.values() if not m["done"]]
            if not open_ or elapsed >= self.minutes * 60 + self.drain:
                return self.finish("Testlauf beendet")
        if down:
            self.status = "Not-Halt: Drucker wird gleich neu gestartet"
            if all(m["done"] and now - m["done"] >= self.hold for m in self.mine.values()) and not over:
                for iid in list(self.mine):
                    engine.clear(iid)
                    del self.mine[iid]
                hub.run("FIRMWARE_RESTART")
                self._resume_due = False
                self.next_start = now + 2.0 * self.rate
            return
        if job is None:
            self.status = "Nächster Druck wird gestartet"
            if now >= self.next_start and not over and all(m["done"] for m in self.mine.values()):
                for iid in list(self.mine):
                    engine.clear(iid)
                    del self.mine[iid]
                self.next_start = now + 5.0 * self.rate
                try:
                    if self.ph.start(self.filename):
                        self.prints["started"] += 1
                        self.next_fault = now + 8.0 * self.rate
                except OSError as e:
                    self.finish(f"Druckdatei nicht lesbar: {e}")
            return
        for iid in held:                                      # seen long enough: remove the case, go on printing
            engine.clear(iid)
            del self.mine[iid]
        if paused:
            self.status = "Druck pausiert, geht nach der Auswertung weiter" if self._resume_due else "Druck von Hand pausiert"
            if self._resume_due and not self.mine:
                self._resume_due = False
                hub.message = hub.fault_msg = None
                hub.resume()
                self.next_fault = max(self.next_fault, now + 6.0 * self.rate)
            return
        self.status = "Letzte Fälle laufen aus" if over else "Druck läuft"
        open_ = sum(not m["done"] for m in self.mine.values())
        if over or now < self.next_fault or open_ >= (3 if self.overlap else 1) or (not self.overlap and self.mine):
            return
        busy = {i["id"] for i in list(engine.items)}
        choice = [f for f in self.pool if f not in busy]
        if job.get("changes") == 0:                           # single colour: faults of a tool change can never start
            self.no_changes = True
            choice = [f for f in choice if CATALOG[f]["trig"] != "toolchange"]
        if not choice:
            return
        try:
            view = engine.inject(self.rng.choice(choice), hub.fault_ctx(), delay=self.delay, seed=self.rng.randrange(10 ** 9))
        except FaultError:                                    # e.g. the print is not really running yet
            self.next_fault = now + 3.0 * self.rate
            return
        self.mine[view["iid"]] = {"at": None, "done": 0, "overlap": open_, "print": self.prints["started"]}
        hub.info(f"Testlauf: Fehler {len(self.records) + len(self.mine)} kommt")
        soon = self.overlap and self.rng.random() < 0.2
        self.next_fault = now + ((self.delay + self.rng.uniform(1, 5)) * self.rate if soon else self.interval * self.rng.uniform(0.6, 1.4))

    def finish(self, why: str = "abgebrochen"):
        if not self.active:
            return
        self.active, self.status = False, why
        self.hub.training_rate(None)
        for iid, m in list(self.mine.items()):
            if not m["done"]:
                self.prints["interrupted"] += 1
                self.hub.faults.clear(iid)
        self.mine.clear()
        self.hub.info(f"Testlauf: {why}, {len(self.records)} Fälle ausgewertet")

    def report(self) -> dict:
        e = self.hub.faults
        fa = {"n": e.false_n, "down_s": round(e.false_down), "per_h": round(e.false_n / max(self.minutes / 60.0, 1e-9), 2)}
        return {"mode": "live", "realism": e.realism, "false_alarms": fa, "rate": self.rate, "minutes": self.minutes, "interval": self.interval, "delay": self.delay, "overlap": self.overlap,
                "seed": self.seed, "file": self.filename, "no_changes": self.no_changes, "sensitivity": e.sensitivity,
                "sensors_off": [k for k, v in e.monitors.items() if not v], "cats": self.cats, "prints": dict(self.prints),
                "records": list(self.records), "summary": summarize(self.records)}

    def progress(self) -> dict:
        return {"active": self.active, "status": self.status, "elapsed_s": round(min(self.now() - self.t0, self.minutes * 60), 1),
                "total_s": self.minutes * 60, "rate": self.rate, "false_alarms": self.hub.faults.false_n, "open": len([m for m in self.mine.values() if not m["done"]])}


# ---------------------------------------------------------------------- results on disk
def _cell(v) -> str:
    s = "" if v is None else str(v)
    return '"' + s.replace('"', '""') + '"' if any(c in s for c in ';"\n') else s


def _csv(rows) -> str:
    return "".join(";".join(_cell(c) for c in r) + "\r\n" for r in rows)


def _num(v) -> str:
    return "" if v is None else str(v).replace(".", ",")


def run_csv(rep: dict) -> str:
    rows = [["Zeit im Lauf (s)", "Fehler", "Gruppe", "erkannt", "Sensor", "Erkennungszeit (s)", "Soll höchstens (s)", "Reaktion",
             "Soll-Reaktion", "Reaktion richtig", "alles richtig", "Bewertung"]]
    for r in rep["records"]:
        rows.append([_num(r["t"]), r["name"], CATEGORIES.get(r["cat"], r["cat"]), "ja" if r["detected"] else "nein",
                     SENSORS.get(r["sensor"], "").split(" (")[0], _num(r["detect_s"]), _num(r["ok_s"]), REACT.get(r["reaction"], "keine"),
                     REACT.get(r["expect"], r["expect"]), "ja" if r["reaction_ok"] else "nein", "ja" if r["hit"] else "nein", r["grade_text"]])
    return _csv(rows)


class Store:
    """Finished runs as JSON (and CSV for Excel) in <data>/d5x_training."""

    def __init__(self, data: Path):
        self.dir = Path(data) / "d5x_training"
        self.lock = threading.Lock()

    def save(self, rep: dict) -> dict:
        with self.lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now()
            rid, k = stamp.strftime("%Y%m%d_%H%M%S"), 1
            while (self.dir / f"{rid}.json").exists():
                k += 1
                rid = f"{stamp:%Y%m%d_%H%M%S}_{k}"
            rep = dict(rep, id=rid, when=stamp.isoformat(timespec="seconds"), csv=str(self.dir / f"{rid}.csv"))
            (self.dir / f"{rid}.json").write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
            (self.dir / f"{rid}.csv").write_text(run_csv(rep), encoding="utf-8-sig", newline="")
            return rep

    def load(self, rid: str) -> dict:
        p = self.dir / f"{Path(rid).name}.json"
        if not p.is_file():
            raise TrainingError(f"Lauf nicht gefunden: {rid}")
        return json.loads(p.read_text(encoding="utf-8"))

    def all(self) -> list[dict]:
        out = []
        for p in sorted(self.dir.glob("*.json"), reverse=True) if self.dir.is_dir() else []:
            try:
                out.append(json.loads(p.read_text(encoding="utf-8")))
            except (ValueError, OSError):
                continue
        return out

    def listing(self) -> list[dict]:
        return [{"id": r["id"], "when": r["when"], "mode": r["mode"], "minutes": r["minutes"], "n": r["summary"]["n"],
                 "hit_pct": r["summary"]["hit_pct"], "detected_pct": r["summary"]["detected_pct"]} for r in self.all()[:50]]

    def checklist_csv(self) -> str:
        """Every case of the catalogue with what the simulation showed, and empty columns for the real firmware."""
        s = {c["id"]: c for c in summarize([r for rep in self.all() for r in rep["records"]])["cases"]}
        rows = [["Fehler", "Gruppe", "Beschreibung", "Soll-Reaktion", "Soll höchstens (s)", "Sensoren", "Simulation: Fälle",
                 "Simulation: erkannt", "Simulation: alles richtig", "Simulation: Ø Erkennungszeit (s)",
                 "Echte Firmware bestanden (ja/nein)", "Echte Erkennungszeit (s)", "Bemerkung"]]
        for fid, f in CATALOG.items():
            c = s.get(fid, {})
            rows.append([f["name"], CATEGORIES[f["cat"]], f["desc"], REACT.get(f["expect"], f["expect"]), _num(f["ok_s"]),
                         ", ".join(SENSORS[d["sensor"]].split(" (")[0] for d in f["det"]), c.get("n", 0), c.get("detected", 0),
                         c.get("hits", 0), _num(c.get("avg_s")), "", "", ""])
        return _csv(rows)


class Training:
    """What the hub offers to the page: one live run at a time, time-lapse runs, the stored results."""

    def __init__(self, hub, data: Path):
        self.hub = hub
        self.store = Store(data)
        self.lock = threading.RLock()
        self.live: LiveRun | None = None
        self.last: dict | None = None

    def start(self, body: dict) -> dict:
        mode = body.get("mode") or "zeitraffer"
        cats = body.get("cats") or None
        e = self.hub.faults
        sens = _clamp(body.get("sensitivity"), 0.1, 3.0, e.sensitivity)
        monitors = {**e.monitors, **{k: bool(v) for k, v in (body.get("monitors") or {}).items() if k in e.monitors}}
        with self.lock:
            if mode == "zeitraffer":                          # the settings of the single faults stay as they are
                rep = simulate(body.get("minutes"), body.get("interval"), body.get("overlap", True), cats, monitors, sens,
                               body.get("seed"), "ideal" if body.get("realism") == "ideal" else "realistic")
                self.last = self.store.save(rep)
                return {"report": self.last}
            if mode != "live":
                raise TrainingError(f"unbekannte Art: {mode}")
            if self.live and self.live.active:
                raise TrainingError("Es läuft schon ein Testlauf")
            if self.hub.cal_running:
                raise TrainingError("Der Drucker kalibriert gerade")
            run = LiveRun(self.hub, body.get("minutes"), body.get("interval"), body.get("delay"), body.get("overlap", True), cats,
                          body.get("file") or None, body.get("seed"), rate=body.get("rate") or 1)
            e.clear()
            e.configure(monitors=monitors, sensitivity=sens, realism="ideal" if body.get("realism") == "ideal" else "realistic")
            self.live, self.last = run, None
            return self.state()

    def stop(self) -> dict:
        with self.lock:
            if self.live and self.live.active:
                self.live.finish("von Hand beendet")
                self._keep()
            return self.state()

    def tick(self):
        with self.lock:
            if self.live and self.live.active:
                self.live.tick()
                if not self.live.active:
                    self._keep()

    def _keep(self):
        self.last = self.store.save(self.live.report())

    def state(self) -> dict:
        with self.lock:
            live = self.live
            running = bool(live and live.active)
            return {"live": live.progress() if live else None, "report": live.report() if running else self.last,
                    "runs": self.store.listing(), "folder": str(self.store.dir)}
