# SPDX-License-Identifier: AGPL-3.0-or-later
"""The rules: limits, docks, collision, temperatures, T4 never, T5 never hot, nozzle fits the line width."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

import numpy as np

from . import grenzen as g
from .karte import Karte
from .lesen import bloecke

FIL = math.pi * 1.75 ** 2 / 4
WORT = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)(?=[\sA-Za-z]|$)")
PARAM = re.compile(r"(\w+)=(\"[^\"]*\"|\S*)")
BEFEHL = re.compile(r"([A-Za-z_][\w.]*)(?:\s+(.*))?$", re.S)
G_BEKANNT = {0, 1, 2, 3, 4, 10, 11, 17, 20, 21, 28, 90, 91, 92}
TEMP_TYP = re.compile(r"T(\d+)_TEMP$")
BRUECKE = ("Bridge", "Internal Bridge", "Internal bridge", "Overhang wall")
SCHMAL_OK = ("Gap infill", "Ironing")
KLASSE = 0.02                                      # bin width of the line width statistics
ARTEN = {"grenzen": "Grenzen", "docks": "Docks", "kollision": "Kollision", "temperatur": "Temperatur", "werkzeug": "Werkzeug",
         "duese": "Düse", "ablauf": "Ablauf", "unlesbar": "Unlesbar", "klipper": "Klipper"}


@dataclass
class Meldung:
    art: str
    zeile: int
    text: str
    anzahl: int = 1

    def __str__(self):
        mehr = f" (und {self.anzahl - 1} weitere Stellen)" if self.anzahl > 1 else ""
        return f"Zeile {self.zeile}: {ARTEN[self.art]}: {self.text}{mehr}"


def pruefe(pfad, klipper: g.Klipper | None = None, maschine: g.Maschine | None = None, block: int | None = None) -> list[Meldung]:
    p = _Pruefer(maschine or g.Maschine(), klipper)
    for b in bloecke(pfad, *([block] if block else [])):
        p.block(b)
    return p.fertig()


def _stufe(aend, zeilen, start):
    """Value in force at every line; aend = [(line, value)] in file order, start = value before the block."""
    w = np.array([start] + [v for _, v in aend], float)
    return w[np.searchsorted(np.array([n for n, _ in aend], np.int64), zeilen, side="right")] if aend else np.full(len(zeilen), start, float)


def _weiter(w, start):
    """Forward fill, nan = unchanged."""
    k = np.where(np.isnan(w), -1, np.arange(len(w)))
    k = np.maximum.accumulate(k) if len(k) else k
    return np.where(k < 0, start, w[np.maximum(k, 0)])


class _Pruefer:
    def __init__(self, maschine, klipper):
        self.m, self.k = maschine, klipper
        self.funde: dict = {}
        self.karte = Karte(maschine)
        self.pos = np.array([0.0, 0.0, 10.0])
        self.e, self.f = 0.0, 0.0
        self.zuletzt = 0
        # state that changes with text lines; every change is logged per block in self.aend
        self.st = {"werkzeug": math.nan, "breite": math.nan, "hoehe": math.nan, "typ": -1.0, "rel": 0.0, "erel": 0.0,
                   "soll": math.nan, "offen": 0.0}
        self.aend = {k: [] for k in self.st}
        self.typen: list[str] = []
        self.schicht_z = None
        self.hat_hoehe = False
        self.start = self.ende = self.erste = self.erste_e = None
        self.tools: set | None = None
        self.benutzt: dict = {}                    # tool -> first line
        self.temps: dict = {}                      # tool -> {temperature: line}
        self.konfig: dict = {}
        self.stat: dict = {}                       # (tool, type) -> [histogram, first line outside, width there]

    # ------------------------------------------------------------------ findings
    def melde(self, art, schluessel, zeile, text, anzahl=1):
        k = (art, schluessel)
        if k in self.funde:
            self.funde[k].anzahl += anzahl
        else:
            self.funde[k] = Meldung(art, int(zeile), text, int(anzahl))

    def setze(self, name, zeile, wert):
        self.st[name] = wert
        self.aend[name].append((zeile, wert))

    # ------------------------------------------------------------------ text lines
    def temperatur(self, zeile, t, grad, was):
        """Nozzle temperature for tool t (None: the one on the head)."""
        kopf = self.st["werkzeug"]
        t = (int(kopf) if kopf == kopf else None) if t is None else t
        if t == g.STIFT and grad > 0:
            self.melde("temperatur", "stift", zeile, f"{was} heizt T5 auf {grad:g} °C. T5 ist der Stift und darf nie heizen")
            return
        if t is not None and g.DUESEN.get(t) is None and t != g.STIFT:
            self.falsches_werkzeug(zeile, t, was)
            return
        grenze = min(g.DUESE_MAX, (self.k and self.k.duese_max) or g.DUESE_MAX)
        if grad > grenze or grad < 0:
            self.melde("temperatur", "duese", zeile, f"{was}: Düse {grad:g} °C, erlaubt sind 0 bis {grenze:g} °C")
        if t is not None and grad > 0:
            self.temps.setdefault(t, {}).setdefault(grad, zeile)
        if t is None or t == kopf:
            self.setze("soll", zeile, grad)

    def bett(self, zeile, grad, was):
        grenze = min(g.BETT_MAX, (self.k and self.k.bett_max) or g.BETT_MAX)
        if grad > grenze or grad < 0:
            self.melde("temperatur", "bett", zeile, f"{was}: Bett {grad:g} °C, erlaubt sind 0 bis {grenze:g} °C")

    def kammer(self, zeile, grad, was):
        if grad > self.m.kammer_max or grad < 0:
            self.melde("temperatur", "kammer", zeile, f"{was}: Kammer {grad:g} °C, erlaubt sind 0 bis {self.m.kammer_max:g} °C")

    def falsches_werkzeug(self, zeile, t, was):
        if t == g.LEER:
            self.melde("werkzeug", "t4", zeile, f"{was} wählt T4. Dock T4 ist leer, dort gibt es kein Werkzeug")
        else:
            self.melde("werkzeug", f"t{t}", zeile, f"{was}: Werkzeug T{t} gibt es nicht (T0 bis T3, T5 bis T9)")

    def waehle(self, zeile, t, was):
        alt = self.st["werkzeug"]
        if g.DUESEN.get(t) is None and t != g.STIFT:
            self.falsches_werkzeug(zeile, t, was)
        elif self.tools is not None and t != g.STIFT and t not in self.tools and self.start:
            self.melde("werkzeug", f"tools{t}", zeile, f"{was}: T{t} fehlt in der Liste TOOLS von PRINT_START (Zeile {self.start})")
        self.setze("werkzeug", zeile, float(t))
        if t != alt and self.start:
            self.setze("offen", zeile, float(g.DUESEN.get(t) is not None))
        if t in self.temps and t != alt:
            self.setze("soll", zeile, list(self.temps[t])[-1])

    def text(self, zeile, s):
        if s[0] == ";":
            self.kommentar(zeile, s)
            return None
        s = s.split(";")[0].strip()
        if not s:
            return None
        m = re.match(r"([GMTgmt])\s*(-?\d+)(?:\.\d+)?(?![\w.])", s) or re.match(r"([GgMm])0*(\d+)(?=[A-Za-z])", s)
        if m:
            c, n, rest = m.group(1).upper(), int(m.group(2)), s[m.end():].strip()
            if c == "T":
                self.waehle(zeile, n, s)
                return None
            return self.g_zeile(zeile, n, rest, s) if c == "G" else self.m_zeile(zeile, n, rest, s)
        m = BEFEHL.match(s)
        if not m or any(ord(c) < 32 and c != "\t" for c in s) or "\ufffd" in s:
            self.melde("unlesbar", "zeile", zeile, f"„{s[:50]}“ ist kein G-Code")
            return None
        self.makro(zeile, m.group(1).upper(), {k.upper(): v.strip('"') for k, v in PARAM.findall(m.group(2) or "")}, s)
        return None

    def zahl(self, zeile, w, s):
        try:
            v = float(w)
        except ValueError:
            v = math.nan
        if not math.isfinite(v):
            self.melde("unlesbar", "zahl", zeile, f"„{s[:50]}“: „{w}“ ist keine Zahl")
            return None
        return v

    def woerter(self, zeile, rest, s):
        w = {k.upper(): float(v) for k, v in WORT.findall(rest)}
        if re.sub(r"\s", "", WORT.sub("", rest)):
            self.melde("unlesbar", "zahl", zeile, f"„{s[:50]}“ enthält ein unlesbares Wort")
            return None
        return w

    def g_zeile(self, zeile, n, rest, s):
        if n not in G_BEKANNT:
            self.melde("unlesbar", f"g{n}", zeile, f"„{s[:50]}“: Klipper kennt G{n} nicht")
            return None
        w = self.woerter(zeile, rest, s)
        if w is None:
            return None
        if n == 20:
            self.melde("grenzen", "zoll", zeile, "G20 schaltet auf Zoll, der Drucker rechnet in mm")
        elif n in (90, 91):
            self.setze("rel", zeile, float(n == 91))      # Klipper: M82/M83 stay as they are
        elif n == 28:
            self.start = self.start or zeile
        elif n == 92:
            if any(c in w for c in "XYZ") or not w:
                self.melde("grenzen", "g92", zeile, f"„{s[:50]}“ verschiebt den Nullpunkt, alle folgenden Bahnen lägen falsch")
            return (zeile, [math.nan] * 3 + [w.get("E", math.nan), math.nan], 1)
        elif n in (0, 1, 2, 3):
            if any(c in w for c in "ABPQ") and n < 2:
                self.melde("grenzen", "kippen", zeile, f"„{s[:50]}“ will kippen, Bett und Kopf stehen fest")
            if n > 1 and not (self.k and self.k.boegen):
                self.melde("klipper", "bogen", zeile, f"G{n} (Bogen): in printer.cfg fehlt [gcode_arcs], Klipper überspringt die Bahn")
            return (zeile, [w.get(c, math.nan) for c in "XYZEF"], 0)
        return None

    def m_zeile(self, zeile, n, rest, s):
        if n in (82, 83):
            self.setze("erel", zeile, float(n == 83))
        elif n in (104, 109, 140, 190, 141, 191):
            w = self.woerter(zeile, rest, s)
            if w is None:
                return None
            grad = w.get("S", w.get("R", 0.0))
            if n in (140, 190):
                self.bett(zeile, grad, s)
            elif n in (141, 191):
                self.kammer(zeile, grad, s)
            else:
                t = int(w["T"]) if "T" in w else None
                if self.k and t is not None and grad > 0 and t not in self.k.extruder:
                    self.melde("klipper", "heizer", zeile, f"„{s}“: in printer.cfg fehlt [extruder{t or ''}], Klipper bricht mit „Extruder not configured“ ab")
                self.temperatur(zeile, t, grad, s)
        return None

    def makro(self, zeile, name, p, s):
        kurz = s.split()[0]
        if name == "PRINT_START":
            self.start = self.start or zeile
            self.setze("rel", zeile, 0.0)                  # the macro ends with G90 and M83
            self.setze("erel", zeile, 1.0)
            t = self.zahl(zeile, p.get("TOOL", "0"), s)
            self.tools = None
            if "TOOLS" in p:
                liste = [self.zahl(zeile, x, s) for x in p["TOOLS"].split(",")]
                self.tools = {int(x) for x in liste if x is not None}
                for x in sorted(self.tools):
                    if g.DUESEN.get(x) is None:
                        self.melde("werkzeug", f"start{x}", zeile, f"{kurz} TOOLS enthält T{x}" + {4: " (leeres Dock)", 5: " (Stift, keine Düse)"}.get(x, ", das gibt es nicht"))
            if t is not None:
                if t == g.STIFT:
                    self.melde("werkzeug", "startstift", zeile, f"{kurz} TOOL=5: T5 ist der Stift, damit kann der Druck nicht starten")
                self.setze("werkzeug", zeile, math.nan)
                self.waehle(zeile, int(t), f"{kurz} TOOL={int(t)}")
                self.setze("offen", zeile, 0.0)            # PRINT_START cleans the first nozzle itself
            for k, v in p.items():
                m = TEMP_TYP.match(k)
                if k not in ("BED", "BED_TEMP", "CHAMBER", "CHAMBER_TEMP", "EXTRUDER", "EXTRUDER_TEMP", "TOOL_TEMP") and not m:
                    continue
                v = self.zahl(zeile, v, s)
                if v is None:
                    continue
                was = f"{kurz} {k}={v:g}"
                if k.startswith("BED"):
                    self.bett(zeile, v, was)
                elif k.startswith("CHAMBER"):
                    self.kammer(zeile, v, was)
                else:
                    self.temperatur(zeile, int(m.group(1)) if m else None, v, was)
        elif name == "D5X_PRIME_STATION":
            t = self.zahl(zeile, p["TOOL"], s) if "TOOL" in p else self.st["werkzeug"]
            if t is None or t != t:
                return
            if t == g.STIFT:
                self.melde("werkzeug", "primestift", zeile, f"{kurz} TOOL=5: der Stift hat keine Düse zum Reinigen")
            elif g.DUESEN.get(int(t)) is None:
                self.falsches_werkzeug(zeile, int(t), f"{kurz} TOOL={int(t)}")
            elif self.st["werkzeug"] == self.st["werkzeug"] and t != self.st["werkzeug"]:
                self.melde("werkzeug", "prime", zeile, f"{kurz} TOOL={int(t)}, im Kopf steckt aber T{int(self.st['werkzeug'])}. Das Makro bricht ab")
            else:
                self.setze("offen", zeile, 0.0)
            mm3 = self.zahl(zeile, p.get("MM3", "10.5"), s)
            if mm3 is not None and not 0 <= mm3 <= g.MM3_MAX:
                self.melde("grenzen", "mm3", zeile, f"{kurz} MM3={mm3:g}, erlaubt sind 0 bis {g.MM3_MAX:g}. Das Makro bricht ab")
            grad = self.zahl(zeile, p["TEMP"], s) if "TEMP" in p else None
            if grad is not None and (grad > 0 or t != g.STIFT):
                self.temperatur(zeile, int(t), grad, f"{kurz} TOOL={int(t)} TEMP={grad:g}")
        elif name in ("D5X_PLOT_START", "DX_PLOT_START"):
            self.start = self.start or zeile
            self.setze("werkzeug", zeile, float(g.STIFT))
            self.setze("soll", zeile, 0.0)
        elif name in ("PRINT_END", "END_PRINT", "D5X_PLOT_ENDE", "DX_PLOT_ENDE"):
            self.ende = zeile
        elif name in ("D5X_SET_TOOL", "_TOOLCHANGE") and "T" in p:
            t = self.zahl(zeile, p["T"], s)
            if t is not None:
                self.waehle(zeile, int(t), s)
        elif name == "SET_HEATER_TEMPERATURE":
            grad = self.zahl(zeile, p.get("TARGET", "0"), s)
            if grad is None:
                return
            h = p.get("HEATER", "").lower()
            m = re.fullmatch(r"extruder(\d*)", h)
            if m:
                self.temperatur(zeile, int(m.group(1)) if m.group(1) else None, grad, s)
            elif "bed" in h:
                self.bett(zeile, grad, s)
            elif "chamber" in h:
                self.kammer(zeile, grad, s)
        elif name == "D5X_TILT" and "ON" in s.upper().split():
            self.melde("grenzen", "kippen", zeile, f"„{s[:50]}“ will kippen, Bett und Kopf stehen fest")

    def kommentar(self, zeile, s):
        if s.startswith(";WIDTH:"):
            self.setze("breite", zeile, self.zahl(zeile, s[7:], s) or math.nan)
        elif s.startswith(";HEIGHT:"):
            self.hat_hoehe = True
            self.setze("hoehe", zeile, self.zahl(zeile, s[8:], s) or math.nan)
        elif s.startswith(";TYPE:"):
            t = s[6:].strip()
            if t not in self.typen:
                self.typen.append(t)
            self.setze("typ", zeile, float(self.typen.index(t)))
        elif s.startswith(";Z:") and not self.hat_hoehe:
            z = self.zahl(zeile, s[3:], s)
            if z is not None:
                h = z - (self.schicht_z or 0.0)
                self.schicht_z = z
                if h > 1e-6:
                    self.setze("hoehe", zeile, h)
        elif s.startswith("; nozzle_diameter =") or s.startswith("; nozzle_temperature_range_"):
            k, _, v = s[2:].partition("=")
            try:
                self.konfig[k.strip()] = (zeile, [float(x) for x in v.split(",")])
            except ValueError:
                pass

    # ------------------------------------------------------------------ one block
    def block(self, b):
        anfang = dict(self.st)
        self.aend = {k: [] for k in self.st}
        extra = [r for r in (self.text(n, s) for n, s in b.text) if r]
        zeile, w = b.zeile, b.wert
        null = np.zeros(len(zeile), bool)                  # G92: sets E, does not move
        if extra:
            zeile = np.concatenate((zeile, [r[0] for r in extra]))
            w = np.concatenate((w, np.array([r[1] for r in extra], float)))
            null = np.concatenate((null, [bool(r[2]) for r in extra]))
            o = np.argsort(zeile, kind="stable")
            zeile, w, null = zeile[o], w[o], null[o]
        self.zuletzt = b.ende
        if len(zeile):
            self.bahnen(zeile, w, null, {k: _stufe(self.aend[k], zeile, anfang[k]) for k in self.st})

    def orte(self, w, rel):
        """Absolute positions behind every row."""
        if not rel.any():
            return np.stack([_weiter(w[:, i], self.pos[i]) for i in range(3)], axis=1)
        out, p = np.empty((len(w), 3)), self.pos.copy()
        kante = np.concatenate(([0], np.flatnonzero(np.diff(rel)) + 1, [len(w)]))
        for i, j in zip(kante[:-1], kante[1:]):
            t = w[i:j, :3]
            out[i:j] = p + np.cumsum(np.nan_to_num(t), axis=0) if rel[i] else np.stack([_weiter(t[:, c], p[c]) for c in range(3)], axis=1)
            p = out[j - 1].copy()
        return out

    def material(self, e, erel, null):
        """Filament pushed by every row (mm)."""
        rel = erel > 0
        de = np.where(np.isnan(e) | null, 0.0, e)
        if not rel.all():
            stand = e.copy()
            stand[rel & ~null] = np.nan                    # Klipper: absolute E after relative E starts from the last position
            stand = _weiter(stand, self.e)
            d = np.diff(stand, prepend=self.e)
            if (rel & ~null).any():
                summe = np.cumsum(np.where(rel & ~null, de, 0.0))
                hat = ~np.isnan(e) & ~(rel & ~null)
                gut = np.maximum.accumulate(np.where(hat, np.arange(len(e)), -1))
                vorher = np.concatenate(([-1], gut[:-1]))
                d -= np.where(vorher >= 0, np.roll(summe, 1) - summe[np.maximum(vorher, 0)], np.concatenate(([0.0], summe[:-1])))
                self.e = stand[-1] + summe[-1] - (summe[gut[-1]] if gut[-1] >= 0 else 0.0)
            else:
                self.e = stand[-1]
            de = np.where(rel | null, de, np.where(np.isnan(e), 0.0, d))
        return de

    def erste_stelle(self, maske, art, schluessel, zeile, text):
        i = np.flatnonzero(maske)
        if len(i):
            self.melde(art, schluessel, zeile[i[0]], text(i[0]), len(i))

    def bahnen(self, zeile, w, null, st):
        werkzeug, typ = st["werkzeug"], st["typ"].astype(int)
        ort = self.orte(w, st["rel"] > 0)
        vor = np.concatenate((self.pos[None], ort[:-1]))
        de = self.material(w[:, 3], st["erel"], null)
        f = _weiter(w[:, 4], self.f)
        bewegt = ~np.isnan(w[:, :3]).all(axis=1) & ~null
        self.pos, self.f = ort[-1].copy(), float(f[-1])
        weg = np.sqrt(((ort - vor) ** 2).sum(axis=1))
        eben = np.hypot(ort[:, 0] - vor[:, 0], ort[:, 1] - vor[:, 1])
        druck = (de > 0) & (eben > 0)
        if self.erste is None and bewegt.any():
            self.erste = int(zeile[np.argmax(bewegt)])
        if self.erste_e is None and druck.any():
            self.erste_e = int(zeile[np.argmax(druck)])

        # limits, docks, bed
        x, y, z = ort.T
        aussen = np.flatnonzero(bewegt & ((np.hypot(x, y) > self.m.r + 0.01) | (z > self.m.h + 1e-6)))
        arten = {}
        for i in aussen[:50]:
            art, txt = self.m.grund_ausserhalb(*ort[i])
            arten.setdefault(art, [i, txt])
        for art, (i, txt) in arten.items():
            self.melde(art, "aussen", zeile[i], txt, len(aussen) if len(arten) == 1 else 1)
        self.erste_stelle(bewegt & ((z < -1e-6) | (druck & (z < 0.02))), "kollision", "bett", zeile,
                          lambda i: f"Z{z[i]:g}: die Düse fährt ins Bett")

        # tools and temperatures
        stift = druck & (werkzeug == g.STIFT)
        self.erste_stelle(stift, "werkzeug", "stiftdruck", zeile, lambda i: "T5 ist der Stift und kann kein Filament drucken")
        kalt = (de > 0) & ~stift & (st["soll"] < g.KALT)
        self.erste_stelle(kalt, "temperatur", "kalt", zeile,
                          lambda i: f"Druck mit kalter Düse, eingestellt sind {st['soll'][i]:g} °C, Klipper verlangt mindestens {g.KALT:g} °C")
        self.erste_stelle(druck & (st["offen"] > 0), "docks", "prime", zeile,
                          lambda i: f"T{int(werkzeug[i])} druckt direkt nach dem Wechsel, D5X_PRIME_STATION fehlt (Düse nicht gefüllt und nicht gewischt)")
        self.erste_stelle(~bewegt & (np.abs(de) > g.E_NUR_MAX), "grenzen", "enur", zeile,
                          lambda i: f"{de[i]:g} mm Filament ohne Bewegung, Klipper bricht ab {g.E_NUR_MAX:g} mm ab")
        d = np.full(11, np.nan)
        for t, v in g.DUESEN.items():
            d[t] = v or np.nan
        duese = d[np.where((werkzeug >= 0) & (werkzeug <= 9), werkzeug, 10).astype(int)]
        for t in np.unique(werkzeug[druck]):
            if t == t:
                self.benutzt.setdefault(int(t), int(zeile[np.argmax(druck & (werkzeug == t))]))
        i = np.flatnonzero(druck & ~np.isnan(duese))
        if len(i):
            self.linien(zeile[i], werkzeug[i].astype(int), typ[i], duese[i], st["breite"][i], st["hoehe"][i], eben[i], de[i],
                        de[i] * FIL / weg[i], np.minimum(f[i] / 60, self.m.v_max))
        for i, art, txt in self.karte.fahre(vor, ort, bewegt, druck):
            self.melde("kollision", art, zeile[i], txt)

    def linien(self, zeile, t, typ, duese, breite, hoehe, lang, de, flaeche, v):
        namen = self.typen + [""]
        ist = lambda gruppe: np.isin(typ, [k for k, n in enumerate(namen[:-1]) if n in gruppe])  # noqa: E731
        with np.errstate(invalid="ignore", divide="ignore"):
            aus_e = flaeche / hoehe + hoehe * (1 - math.pi / 4)     # width from the material when the file does not say it
        breite = np.where(np.isnan(breite), aus_e, breite)
        q = breite / duese
        gut = ~np.isnan(q) & ~ist(("Custom",))
        lo, hi = g.BREITE_MITTEL
        aussen = (q > hi) | ((q < lo) & ~ist(SCHMAL_OK))
        for s in np.unique(t[gut] * 1000 + typ[gut]):
            m = gut & (t * 1000 + typ == s)
            h = self.stat.setdefault((int(round(s / 1000)), int(s - 1000 * round(s / 1000))), [np.zeros(400), None, None])
            h[0] += np.bincount(np.clip((q[m] / KLASSE).astype(int), 0, 399), lang[m], 400)
            k = np.flatnonzero(m & aussen)
            if h[1] is None and len(k):
                h[1], h[2] = int(zeile[k[0]]), float(breite[k[0]])
        self.erste_stelle(gut & (q > g.BREITE_EINZEL) & (lang > 1), "duese", "einzel", zeile,
                          lambda i: f"Linie {breite[i]:.2f} mm breit mit T{t[i]} ({duese[i]:g} mm Düse), höchstens {g.BREITE_EINZEL * duese[i]:.2f} mm")
        self.erste_stelle((hoehe > g.HOEHE * duese) & ~ist(BRUECKE + ("Custom",)), "duese", "hoehe", zeile,
                          lambda i: f"Schicht {hoehe[i]:g} mm hoch mit T{t[i]} ({duese[i]:g} mm Düse), höchstens {g.HOEHE * duese[i]:.2f} mm")
        # Klipper aborts above max_extrude_cross_section unless the amount is tiny
        grenze = np.full(len(t), self.k.querschnitt) if self.k and self.k.querschnitt else 4 * duese ** 2
        zuviel = (flaeche > grenze) & (de > np.sqrt(grenze) / 2 * grenze / FIL)
        self.erste_stelle(zuviel, "klipper" if self.k else "grenzen", "menge", zeile,
                          lambda i: f"zu viel Material auf der Bahn: {flaeche[i]:.2f} mm² mit T{t[i]}, Klipper bricht ab {grenze[i]:.2f} mm² ab")
        self.erste_stelle((flaeche * v > 1.15 * self.m.fluss_max) & (lang > 5) & ~zuviel, "grenzen", "fluss", zeile,
                          lambda i: f"{flaeche[i] * v[i]:.0f} mm³/s mit T{t[i]}, die Düse schafft höchstens {self.m.fluss_max:g} mm³/s")

    # ------------------------------------------------------------------ end of file
    def fertig(self) -> list[Meldung]:
        ende = max(self.zuletzt, 1)
        for (t, typ), (h, zeile, breite) in self.stat.items():
            if zeile is None or not h.sum():
                continue
            mitte = (np.searchsorted(np.cumsum(h), h.sum() / 2) + 0.5) * KLASSE
            name = self.typen[typ] if 0 <= typ < len(self.typen) else ""
            if mitte > g.BREITE_MITTEL[1] or (mitte < g.BREITE_MITTEL[0] and name not in SCHMAL_OK):
                self.melde("duese", f"breite{t}", zeile, f"Linienbreite {breite:.2f} mm{f' ({name})' if name else ''} passt nicht zu T{t} ({g.DUESEN[t]:g} mm Düse), "
                           f"passend sind {g.BREITE_MITTEL[0] * g.DUESEN[t]:.2f} bis {g.BREITE_MITTEL[1] * g.DUESEN[t]:.2f} mm")
        soll = self.konfig.get("nozzle_diameter")
        if soll and len(soll[1]) in (1, len(g.SLOTS)):
            for t in sorted(self.benutzt):
                if t in g.SLOTS:
                    ist = soll[1][g.SLOTS.index(t) if len(soll[1]) > 1 else 0]
                    if abs(ist - g.DUESEN[t]) > 1e-6:
                        self.melde("duese", f"profil{t}", soll[0], f"das Druckprofil rechnet T{t} mit {ist:g} mm Düse, im Dock steckt {g.DUESEN[t]:g} mm")
        lo, hi = self.konfig.get("nozzle_temperature_range_low"), self.konfig.get("nozzle_temperature_range_high")
        if lo and hi and len(lo[1]) == len(hi[1]) == len(g.SLOTS):
            for t in self.benutzt:
                if t in g.SLOTS:
                    a, b = lo[1][g.SLOTS.index(t)], hi[1][g.SLOTS.index(t)]
                    for grad, zeile in self.temps.get(t, {}).items():
                        if grad >= g.KALT and 0 < a < b and not a <= grad <= b:
                            self.melde("temperatur", f"material{t}", zeile, f"{grad:g} °C für T{t}, das Filament verträgt {a:g} bis {b:g} °C")
        if self.erste is None:
            self.melde("ablauf", "leer", ende, "die Datei enthält keine Bewegung")
        elif self.start is None:
            self.melde("ablauf", "start", self.erste, "der Kopf fährt los, aber PRINT_START fehlt (keine Referenzfahrt, nichts geheizt)")
        elif self.erste < self.start:
            self.melde("ablauf", "start", self.erste, f"der Kopf fährt vor dem Start los (PRINT_START steht erst in Zeile {self.start})")
        if self.erste is not None and self.ende is None:
            self.melde("ablauf", "ende", ende, "PRINT_END fehlt, die Datei ist abgeschnitten oder unvollständig")
        return sorted(self.funde.values(), key=lambda m: m.zeile)
