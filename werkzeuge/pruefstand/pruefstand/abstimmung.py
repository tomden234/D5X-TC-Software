"""Abstimmung der Erkennungsparameter (CMA-ES mit Neustarts) über alle Prozessorkerne."""
from __future__ import annotations

import hashlib
import json
import math
import multiprocessing as mp
import os
import pickle
import random
import threading
import time
import traceback

import numpy as np

from . import bestand
from .erkennung import PARAMETER, KLASSEN, standard_parameter, erkenne
from .bewertung import (verwechslung, modell_wert_wahrheit, iou_aus_matrix, konsistenz,
                        zusammenfassung, wert_markierung)

NAMEN = list(PARAMETER.keys())
GEWICHTE = {"synth": 0.55, "mark": 0.30, "kons": 0.15}


# ------------------------------------------------------------ Parameterraum

def zu_wert(u):
    P = {}
    for i, k in enumerate(NAMEN):
        std, lo, hi, ganz, log, _ = PARAMETER[k]
        x = float(np.clip(u[i], 0, 1))
        if log and lo > 0:
            v = lo * (hi / lo) ** x
        else:
            v = lo + x * (hi - lo)
        P[k] = int(round(v)) if ganz else float(v)
    return P


def zu_einheit(P):
    u = np.zeros(len(NAMEN))
    for i, k in enumerate(NAMEN):
        std, lo, hi, ganz, log, _ = PARAMETER[k]
        v = float(P.get(k, std))
        if log and lo > 0:
            u[i] = math.log(max(v, lo) / lo) / math.log(hi / lo)
        else:
            u[i] = (v - lo) / (hi - lo)
    return np.clip(u, 0, 1)


class CMA:
    """Kompaktes CMA-ES (Hansen 2016, 'The CMA Evolution Strategy: A Tutorial'), maximiert."""

    def __init__(self, x0, sigma=0.15, lam=None, seed=0):
        n = len(x0)
        self.n = n
        self.rng = np.random.default_rng(seed)
        self.lam = lam or 4 + int(3 * math.log(n))
        self.mu = self.lam // 2
        w = np.log(self.mu + 0.5) - np.log(np.arange(1, self.mu + 1))
        self.w = w / w.sum()
        self.mueff = 1 / (self.w ** 2).sum()
        self.cc = (4 + self.mueff / n) / (n + 4 + 2 * self.mueff / n)
        self.cs = (self.mueff + 2) / (n + self.mueff + 5)
        self.c1 = 2 / ((n + 1.3) ** 2 + self.mueff)
        self.cmu = min(1 - self.c1, 2 * (self.mueff - 2 + 1 / self.mueff) / ((n + 2) ** 2 + self.mueff))
        self.damps = 1 + 2 * max(0, math.sqrt((self.mueff - 1) / (n + 1)) - 1) + self.cs
        self.chin = math.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n))
        self.m = np.array(x0, float)
        self.sigma = sigma
        self.pc = np.zeros(n)
        self.ps = np.zeros(n)
        self.B = np.eye(n)
        self.D = np.ones(n)
        self.C = np.eye(n)
        self.gen = 0

    def frage(self):
        z = self.rng.standard_normal((self.lam, self.n))
        y = (z * self.D) @ self.B.T
        x = np.clip(self.m + self.sigma * y, 0, 1)
        return x

    def antworte(self, X, f):
        o = np.argsort(-np.asarray(f))
        xb = X[o[: self.mu]]
        alt = self.m.copy()
        self.m = self.w @ xb
        yw = (self.m - alt) / self.sigma
        cinv = self.B @ np.diag(1 / self.D) @ self.B.T
        self.ps = (1 - self.cs) * self.ps + math.sqrt(self.cs * (2 - self.cs) * self.mueff) * (cinv @ yw)
        self.gen += 1
        hsig = np.linalg.norm(self.ps) / math.sqrt(1 - (1 - self.cs) ** (2 * self.gen)) / self.chin < 1.4 + 2 / (self.n + 1)
        self.pc = (1 - self.cc) * self.pc + hsig * math.sqrt(self.cc * (2 - self.cc) * self.mueff) * yw
        art = (xb - alt) / self.sigma
        self.C = ((1 - self.c1 - self.cmu) * self.C
                  + self.c1 * (np.outer(self.pc, self.pc) + (1 - hsig) * self.cc * (2 - self.cc) * self.C)
                  + self.cmu * (art.T * self.w) @ art)
        self.sigma *= math.exp((self.cs / self.damps) * (np.linalg.norm(self.ps) / self.chin - 1))
        self.sigma = float(min(self.sigma, 0.5))
        self.C = (self.C + self.C.T) / 2
        d2, self.B = np.linalg.eigh(self.C)
        self.D = np.sqrt(np.maximum(d2, 1e-20))

    def erschoepft(self):
        return self.sigma * self.D.max() < 2e-3


# ------------------------------------------------------- Arbeit je Modell (Prozess)

def werte_modell(auftrag):
    """Läuft in einem Arbeitsprozess. Bewertet ein Modell für mehrere Parametersätze."""
    wurzel, mid, markierung, param_liste, mit_kons = auftrag
    t0 = time.time()
    try:
        g = bestand.lade_vorbereitet(wurzel, mid)
        if g is None:
            return {"id": mid, "fehler": "nicht vorbereitet"}
        gu = bestand.lade_vorbereitet(wurzel, mid, True) if mit_kons else None
        erg = []
        for P in param_liste:
            r = {}
            if "wahrheit" in g:
                lab, mm = erkenne(g, P, details=True)
                M = verwechslung(g["wahrheit"], lab, g["a"])
                r["w"] = modell_wert_wahrheit(M)
                r["M"] = M
            elif mit_kons:
                r["k"], lab, mm = konsistenz(g, gu, P)
            else:
                lab, mm = erkenne(g, P, details=True)
            zus = zusammenfassung(lab, mm)
            r["zus"] = zus
            if markierung:
                r["mk"], r["mk_teile"] = wert_markierung(zus, markierung)
            erg.append(r)
        return {"id": mid, "erg": erg, "zeit": time.time() - t0, "dreiecke": int(len(g["F"]))}
    except Exception as e:  # ein defektes Modell darf den Lauf nicht stoppen
        return {"id": mid, "fehler": f"{type(e).__name__}: {e}", "trace": traceback.format_exc(limit=3)}


def bereite_modell(auftrag):
    wurzel, mid, pfad, quelle, wahrheit = auftrag
    m = bestand.Modell(mid, pfad, quelle, wahrheit)
    t0 = time.time()
    try:
        info = bestand.bereite_vor(wurzel, m)
        info["id"] = mid
        info["zeit"] = time.time() - t0
        return info
    except Exception as e:
        return {"id": mid, "fehler": f"{type(e).__name__}: {e}", "zeit": time.time() - t0}


# ------------------------------------------------------------ Zusammenführen

def ziel(ergebnisse, gewichte=GEWICHTE):
    """ergebnisse: Liste von Modellergebnissen (je Kandidat ein Eintrag 'erg')."""
    ws, Ms, ks, mks = [], [], [], []
    for r in ergebnisse:
        if "w" in r:
            ws.append(r["w"])
            Ms.append(r["M"])
        if r.get("k") is not None:
            ks.append(r["k"])
        if r.get("mk") is not None:
            mks.append(r["mk"])
    teile = {}
    if ws:
        Mg = np.sum(Ms, axis=0)
        iou = iou_aus_matrix(Mg)
        teile["synth"] = 0.5 * float(np.mean(ws)) + 0.5 * float(np.nanmean(iou[1:]))
        teile["synth_modell"] = float(np.mean(ws))
        teile["iou"] = [None if not np.isfinite(x) else float(x) for x in iou]
        teile["M"] = Mg.tolist()
    if mks:
        teile["mark"] = float(np.mean(mks))
    if ks:
        teile["kons"] = float(np.mean(ks))
    summe = sum(gewichte[k] for k in ("synth", "mark", "kons") if k in teile)
    teile["gesamt"] = (sum(gewichte[k] * teile[k] for k in ("synth", "mark", "kons") if k in teile) / summe
                       if summe else 0.0)
    return teile


# ------------------------------------------------------------------- Lauf

class Lauf:
    def __init__(self, wurzel, stunden=12.0, kerne=None, autostart=True):
        self.wurzel = wurzel
        self.stunden = float(stunden)
        self.max_kerne = os.cpu_count() or 2
        self.kerne = kerne or 2  # niedrige Last; im Fenster mit dem CPU-Regler änderbar
        self.kerne_wunsch = self.kerne
        self.lock = threading.Lock()
        self.phase = "bereit"
        self.pause = threading.Event()
        self.stopp = threading.Event()
        self.bewertet, self.schluss_gesamt, self.schluss_t0 = 0, 0, 0.0
        self.modelle = []
        self.ok_ids = []
        self.fertig_vorbereitet = 0
        self.aktuell = None
        self.gen = 0
        self.neustarts = 0
        self.verlauf = []          # [{t, gen, train, test, synth, mark, kons}]
        self.bester = None         # {"P":..., "train":..., "test":...}
        self.standard = None
        self.schlechteste = []
        self.meldungen = []
        self.start = None
        self.ende_geplant = None
        self.zeit_je_modell = 0.05
        self.letzte_teile = {}
        self.thread = None
        self.erg_ordner = os.path.join(wurzel, "ergebnisse")
        os.makedirs(self.erg_ordner, exist_ok=True)
        self.markierungen = self.lade_markierungen()
        self.autostart = autostart

    # ----- Markierungen (Toms Wahrheit)
    def mark_pfad(self):
        return os.path.join(self.wurzel, "markierungen.json")

    def lade_markierungen(self):
        try:
            with open(self.mark_pfad(), encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return {}

    def setze_markierung(self, mid, daten):
        with self.lock:
            alt = self.markierungen.get(mid, {})
            alt.update({k: v for k, v in daten.items() if k in ("schrift", "logo", "rundungen", "loecher", "notiz", "gesehen")})
            alt["zeit"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self.markierungen[mid] = alt
            tmp = self.mark_pfad() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.markierungen, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.mark_pfad())

    def melde(self, text):
        with self.lock:
            self.meldungen.append(time.strftime("%H:%M:%S ") + text)
            self.meldungen = self.meldungen[-60:]

    # ----- Steuerung
    def starte(self):
        if self.thread and self.thread.is_alive():
            return
        self.thread = threading.Thread(target=self._laufe, daemon=True)
        self.thread.start()

    def rest_sekunden(self):
        if self.ende_geplant is None:
            return None
        return max(0.0, self.ende_geplant - time.time())

    def _warte_pause(self):
        while self.pause.is_set() and not self.stopp.is_set():
            time.sleep(0.3)

    def _laufe(self):
        try:
            self.stopp.clear()
            self.pause.clear()
            self.gen = 0
            self.neustarts = 0
            self.verlauf = []
            self.schlechteste = []
            self.fertig_vorbereitet = 0
            self.markierungen = self.lade_markierungen()
            self.start = time.time()
            self.ende_geplant = self.start + self.stunden * 3600
            self.modelle = bestand.finde_modelle(self.wurzel)
            self.melde(f"{len(self.modelle)} Modelle gefunden, {self.kerne} Prozesse")
            ctx = mp.get_context("spawn")
            self.ctx = ctx
            self.pool_neu = None
            self.kerne = self.kerne_wunsch
            pool = ctx.Pool(self.kerne)
            try:
                self._vorbereiten(pool)
                if not self.stopp.is_set():
                    self._abstimmen(pool)
                pool = getattr(self, "pool_neu", None) or pool
                if self.stopp.is_set():
                    # abgebrochene Auftraege nicht abwarten: frischer Pool fuer die Schlusspruefung
                    pool.terminate()
                    pool = ctx.Pool(self.kerne)
                self._schluss(pool)
            finally:
                pool.terminate()
            self.phase = "fertig"
            self.melde("Fertig. Bericht: ergebnisse/bericht.html")
        except Exception as e:
            self.phase = "fehler"
            self.melde("FEHLER: " + repr(e))
            self.melde(traceback.format_exc()[-800:])

    def _vorbereiten(self, pool):
        self.phase = "vorbereiten"
        auftraege = [(self.wurzel, m.id, m.pfad, m.quelle, m.wahrheit) for m in self.modelle]
        nach_id = {m.id: m for m in self.modelle}
        t0 = time.time()
        for i, r in enumerate(pool.imap_unordered(bereite_modell, auftraege, chunksize=2)):
            m = nach_id[r["id"]]
            if "fehler" in r:
                m.fehler = r["fehler"]
            else:
                m.dreiecke = r["dreiecke"]
            self.fertig_vorbereitet = i + 1
            self.aktuell = r["id"]
            self._warte_pause()
            if self.stopp.is_set():
                break
        self.ok_ids = [m.id for m in self.modelle if m.fehler is None and m.dreiecke]
        fehl = len(self.modelle) - len(self.ok_ids)
        self.melde(f"Vorbereitet: {len(self.ok_ids)} ok, {fehl} übersprungen ({time.time() - t0:.0f} s)")

    def _auftraege(self, ids, param_liste):
        nach_id = {m.id: m for m in self.modelle}
        out = []
        for mid in ids:
            m = nach_id[mid]
            mark = self.markierungen.get(mid)
            mark = {k: v for k, v in mark.items() if k in ("schrift", "logo", "rundungen", "loecher")} if mark else None
            mit_kons = m.wahrheit is None
            out.append((self.wurzel, mid, mark, param_liste, mit_kons))
        # große Modelle zuerst, damit kein Prozess am Ende allein rechnet
        out.sort(key=lambda a: -(nach_id[a[1]].dreiecke or 0))
        return out

    def _bewerte(self, pool, ids, param_liste, live=True):
        """Gibt je Parametersatz die Liste der Modellergebnisse zurück."""
        je = [[] for _ in param_liste]
        pro_modell = {}
        t0 = time.time()
        n = 0
        for r in pool.imap_unordered(werte_modell, self._auftraege(ids, param_liste)):
            n += 1
            if live:
                self.aktuell = r["id"]
            if "fehler" in r:
                continue
            pro_modell[r["id"]] = r
            for j, e in enumerate(r["erg"]):
                e2 = dict(e)
                e2["id"] = r["id"]
                je[j].append(e2)
            self.bewertet += 1
            self._warte_pause()
            if self.stopp.is_set():
                break
        dt = time.time() - t0
        if n:
            self.zeit_je_modell = 0.8 * self.zeit_je_modell + 0.2 * dt * self.kerne / n / max(len(param_liste), 1)
        return je, pro_modell

    def _teile_ids(self):
        nach_id = {m.id: m for m in self.modelle}
        train = [i for i in self.ok_ids if not nach_id[i].test]
        test = [i for i in self.ok_ids if nach_id[i].test]
        return train, test, nach_id

    def _stichprobe(self, train, nach_id, rng):
        synth = [i for i in train if nach_id[i].wahrheit]
        mark = [i for i in train if i in self.markierungen and not nach_id[i].wahrheit]
        real = [i for i in train if not nach_id[i].wahrheit and i not in self.markierungen]
        wahl = rng.sample(synth, min(len(synth), 160)) + mark + rng.sample(real, min(len(real), 90))
        return wahl

    def _abstimmen(self, pool):
        self.phase = "abstimmen"
        train, test, nach_id = self._teile_ids()
        # jeder Lauf zieht andere Stichproben und Kandidaten, sonst wiederholt ein neuer Lauf
        # vom selben Bestwert aus genau dieselbe Suche
        saat = int(time.time())
        rng = random.Random(saat)
        P0 = standard_parameter()
        P_alt = P0
        try:
            with open(os.path.join(self.erg_ordner, "beste_parameter.json"), encoding="utf-8") as fh:
                alt = json.load(fh).get("parameter") or {}
            P_alt = {**P0, **{k: v for k, v in alt.items() if k in P0}}
        except (OSError, ValueError):
            pass
        # Startwerte (Standard und letzter Bestwert) nur neu rechnen, wenn sich Erkennung,
        # Bewertung, Modelle oder Markierungen geändert haben: kurze Läufe suchen dann sofort
        self._start_ids = (train, test)
        schluessel = self._start_schluessel(train, test, P0, P_alt)
        start = self._lade_startwerte(schluessel)
        if start:
            t, ta, tt = start["standard"], start["alt"], start["alt_test"]
            self.melde("Startwerte aus dem letzten Lauf übernommen (nichts geändert)")
        else:
            je, _ = self._bewerte(pool, train, [P0] if P_alt == P0 else [P0, P_alt])
            if self.stopp.is_set():
                return
            t = ziel(je[0])
            ta = ziel(je[-1])
            tt = None
            if ta["gesamt"] > t["gesamt"]:
                jt, _ = self._bewerte(pool, test, [P_alt])
                tt = ziel(jt[0])
            if not self.stopp.is_set():
                self._sichere_startwerte(schluessel, t, ta, tt)
        self.standard = {"P": P0, "train": t}
        self.bester = {"P": P0, "train": t, "test": None, "gen": 0}
        self.melde(f"Startwert (Standardparameter): {t['gesamt']:.4f}")
        if P_alt != P0:
            self.melde(f"Bestwert des letzten Laufs: {ta['gesamt']:.4f}, die Suche setzt dort fort")
            if ta["gesamt"] > t["gesamt"]:
                self.bester = {"P": P_alt, "train": ta, "test": tt, "gen": 0}
        self._sichere_beste()
        # Schlusszeit für Endprüfung freihalten
        reserve = 3 * len(self.ok_ids) * self.zeit_je_modell * 4 / self.kerne + 60
        lam = None
        cma = CMA(zu_einheit(self.bester["P"]), 0.18, lam, seed=saat)
        stillstand = 0
        while not self.stopp.is_set() and time.time() < self.ende_geplant - reserve:
            self._warte_pause()
            if self.kerne_wunsch != self.kerne:
                # CPU-Regler geändert: neuer Pool mit der gewünschten Zahl Prozesse
                pool.terminate()
                self.kerne = self.kerne_wunsch
                pool = self.ctx.Pool(self.kerne)
                self.pool_neu = pool
                self.melde(f"Jetzt {self.kerne} Rechenprozesse")
            X = cma.frage()
            Ps = [zu_wert(x) for x in X]
            ids = self._stichprobe(train, nach_id, rng)
            je, _ = self._bewerte(pool, ids, Ps)
            werte = [ziel(e)["gesamt"] for e in je]
            cma.antworte(X, werte)
            self.gen += 1
            self.letzte_teile = {"bester_der_generation": max(werte), "mittel": float(np.mean(werte)),
                                 "sigma": cma.sigma}
            # alle 6 Generationen: Mittelpunkt + bester Kandidat auf vollem Trainingssatz prüfen
            if self.gen % 6 == 0:
                kand = [zu_wert(cma.m), Ps[int(np.argmax(werte))]]
                je, _ = self._bewerte(pool, train, kand)
                tw = [ziel(e) for e in je]
                k = int(np.argmax([x["gesamt"] for x in tw]))
                if tw[k]["gesamt"] >= self.bester["train"]["gesamt"] - 1e-9:
                    self.schlechteste = schlechteste_liste(je[k], nach_id)
                verbessert = tw[k]["gesamt"] > self.bester["train"]["gesamt"] + 1e-5
                if verbessert:
                    jt, _ = self._bewerte(pool, test, [kand[k]])
                    self.bester = {"P": kand[k], "train": tw[k], "test": ziel(jt[0]), "gen": self.gen}
                    self._sichere_beste()
                    self.melde(f"Neuer Bestwert {tw[k]['gesamt']:.4f} (Test {self.bester['test']['gesamt']:.4f})")
                    stillstand = 0
                else:
                    stillstand += 1
                self._protokolliere(tw[k])
            if cma.erschoepft() or stillstand >= 8:
                # Neustart mit doppelter Population (IPOP), Start beim Besten
                self.neustarts += 1
                neu_lam = cma.lam * 2 if cma.lam < 64 else cma.lam
                cma = CMA(zu_einheit(self.bester["P"]), 0.2, neu_lam, seed=saat + self.neustarts)
                stillstand = 0
                self.melde(f"Neustart {self.neustarts} mit Population {neu_lam}")
            self._sichere_zustand(cma)

    def _protokolliere(self, train_teile):
        with self.lock:
            self.verlauf.append({
                "t": round(time.time() - self.start, 1), "gen": self.gen,
                "kandidat": train_teile["gesamt"],
                "bester_train": self.bester["train"]["gesamt"],
                "bester_test": (self.bester["test"] or {}).get("gesamt"),
                "synth": train_teile.get("synth"), "mark": train_teile.get("mark"),
                "kons": train_teile.get("kons")})
        with open(os.path.join(self.erg_ordner, "verlauf.json"), "w", encoding="utf-8") as fh:
            json.dump(self.verlauf, fh)

    def _sichere_beste(self):
        daten = {"parameter": self.bester["P"], "train": _kurz(self.bester["train"]),
                 "test": _kurz(self.bester["test"]), "generation": self.bester.get("gen"),
                 "zeit": time.strftime("%Y-%m-%d %H:%M:%S")}
        with open(os.path.join(self.erg_ordner, "beste_parameter.json"), "w", encoding="utf-8") as fh:
            json.dump(daten, fh, ensure_ascii=False, indent=1)
        # neuer Bestwert: der nächste Lauf startet ohne Neuberechnung von hier
        if getattr(self, "_start_ids", None) and self.standard and self.bester["gen"]:
            train, test = self._start_ids
            P0 = self.standard["P"]
            self._sichere_startwerte(self._start_schluessel(train, test, P0, self.bester["P"]),
                                     self.standard["train"], self.bester["train"], self.bester["test"])

    def _start_schluessel(self, train, test, P0, P_alt):
        h = hashlib.sha256()
        hier = os.path.dirname(os.path.abspath(__file__))
        for name in ("erkennung.py", "bewertung.py", "netz.py", "abstimmung.py"):
            with open(os.path.join(hier, name), "rb") as fh:
                h.update(fh.read())
        h.update(json.dumps([sorted(train), sorted(test), P0, P_alt, self.markierungen],
                            sort_keys=True, default=str).encode())
        return h.hexdigest()

    def _lade_startwerte(self, schluessel):
        try:
            with open(os.path.join(self.erg_ordner, "startwerte.pkl"), "rb") as fh:
                d = pickle.load(fh)
            return d if d.get("schluessel") == schluessel else None
        except Exception:
            return None

    def _sichere_startwerte(self, schluessel, t, ta, tt):
        try:
            with open(os.path.join(self.erg_ordner, "startwerte.pkl"), "wb") as fh:
                pickle.dump({"schluessel": schluessel, "standard": t, "alt": ta, "alt_test": tt}, fh)
        except Exception:
            pass

    def _sichere_zustand(self, cma):
        try:
            with open(os.path.join(self.erg_ordner, "zustand.pkl"), "wb") as fh:
                pickle.dump({"cma": cma, "bester": self.bester, "verlauf": self.verlauf}, fh)
        except Exception:
            pass

    def _schluss(self, pool):
        """Endprüfung: Standard vs. Bestwert auf Training und Test, je Modell, für den Bericht."""
        self.phase = "schlusspruefung"
        self.stopp.clear()
        train, test, nach_id = self._teile_ids()
        if self.bester is None:
            P0 = standard_parameter()
            self.bester = {"P": P0, "train": None, "test": None, "gen": 0}
        Ps = [standard_parameter(), self.bester["P"]]
        self.melde("Schlussprüfung: alle Modelle mit Start- und Bestparametern, danach Bericht")
        self.bewertet, self.schluss_gesamt, self.schluss_t0 = 0, len(train + test), time.time()
        je, pro_modell = self._bewerte(pool, train + test, Ps)
        from . import bericht
        daten = bericht.sammle(self, je, pro_modell, nach_id)
        with open(os.path.join(self.erg_ordner, "endpruefung.json"), "w", encoding="utf-8") as fh:
            json.dump(daten, fh, ensure_ascii=False)
        self.schlechteste = daten["schlechteste"]
        bericht.schreibe(self.wurzel, daten)
        self._sichere_beste()
        self.melde("Bericht geschrieben: ergebnisse/bericht.html")

    # ----- Zustand für das Fenster
    def status(self):
        with self.lock:
            rest = self.rest_sekunden()
            n = len(self.modelle)
            if self.phase == "vorbereiten":
                fort = self.fertig_vorbereitet / max(n, 1)
                rest_phase = (n - self.fertig_vorbereitet) * 0.3 / self.kerne
            elif self.phase == "abstimmen":
                fort = (time.time() - self.start) / max(self.stunden * 3600, 1)
                rest_phase = rest
            elif self.phase == "schlusspruefung":
                fort = self.bewertet / max(self.schluss_gesamt, 1)
                dt = time.time() - self.schluss_t0
                rest_phase = dt / self.bewertet * (self.schluss_gesamt - self.bewertet) if self.bewertet else None
                rest = rest_phase
            else:
                fort = 1.0 if self.phase == "fertig" else 0.0
                rest_phase = None
            return {
                "phase": self.phase, "pause": self.pause.is_set(), "fortschritt": min(fort, 1.0),
                "rest": rest, "rest_phase": rest_phase, "stunden": self.stunden,
                "laufzeit": (time.time() - self.start) if self.start else 0,
                "modelle": n, "ok": len(self.ok_ids), "vorbereitet": self.fertig_vorbereitet,
                "synth": sum(1 for m in self.modelle if m.wahrheit),
                "markiert": len(self.markierungen), "aktuell": self.aktuell, "gen": self.gen,
                "neustarts": self.neustarts, "kerne": self.kerne, "kerne_wunsch": self.kerne_wunsch,
                "max_kerne": self.max_kerne, "gpu": gpu_verfuegbar(),
                "bester": None if not self.bester else {
                    "train": _kurz(self.bester["train"]), "test": _kurz(self.bester["test"]),
                    "P": self.bester["P"], "gen": self.bester.get("gen")},
                "standard": None if not self.standard else {"train": _kurz(self.standard["train"])},
                "verlauf": self.verlauf[-400:], "schlechteste": self.schlechteste[:20],
                "meldungen": self.meldungen[-12:], "letzte": self.letzte_teile,
                "klassen": KLASSEN,
            }


def gpu_verfuegbar():
    """True, wenn cupy mit einer CUDA-Grafikkarte nutzbar ist (wird nur einmal geprüft)."""
    if not hasattr(gpu_verfuegbar, "w"):
        try:
            import importlib.util
            gpu_verfuegbar.w = importlib.util.find_spec("cupy") is not None
        except Exception:
            gpu_verfuegbar.w = False
    return gpu_verfuegbar.w


def schlechteste_liste(ergs, nach_id, anzahl=25):
    zeilen = []
    for e in ergs:
        m = nach_id.get(e["id"])
        if "w" in e:
            M = np.asarray(e["M"])
            iou = iou_aus_matrix(M)
            k = int(np.nanargmin(np.where(np.isnan(iou), 9, iou)))
            wert, grund = e["w"], f"{KLASSEN[k]} nur {iou[k] * 100:.0f} % IoU"
        elif e.get("mk") is not None:
            falsch = [k for k, v in (e.get("mk_teile") or {}).items() if v < 1]
            wert, grund = e["mk"], "Markierung: " + ", ".join(falsch)
        elif e.get("k") is not None:
            wert, grund = e["k"], "instabil bei Unterteilung/Skalierung"
        else:
            continue
        zeilen.append({"id": e["id"], "wert": round(float(wert), 4), "grund": grund,
                       "quelle": m.quelle if m else "", "test": bool(m.test) if m else False})
    zeilen.sort(key=lambda z: z["wert"])
    return zeilen[:anzahl]


def _kurz(t):
    if not t:
        return None
    return {k: v for k, v in t.items() if k != "M"}
