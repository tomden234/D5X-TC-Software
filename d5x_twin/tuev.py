# SPDX-License-Identifier: AGPL-3.0-or-later
# DTC digital twin - "CAD-TUEV": does the head reach every dock, and if not, what has to change?
#
# For every dock the head drives in from the front like the tool change does. The smallest distance to a limit of the
# arms and joints is the reserve of the dock. Red: a limit is exceeded. Yellow: less than GRUEN degrees left.
# For red and yellow docks: how far the dock has to come forward. Geometry only: collisions, hoses and cables are
# NOT checked, and the numbers are those of the machine file (taken from the CAD by hand), not of a built printer.
from __future__ import annotations

import html

import numpy as np

from .kinematics import Kinematics

ANFAHRT = 125.0     # mm in front of the dock, where the head starts to drive in (Klipper tool change)
GRUEN = 3.0         # degrees of reserve for green
SCHRITTE = 26
WEIT = 120.0        # mm: further forward is not searched
GRENZEN = {"arm": "Armwinkel", "kopf": "Gelenk am Kopf", "wagen": "Gelenk am Wagen"}


def reserven(hexa, m, x, y, z) -> dict:
    """Smallest reserve on the way into the dock: degrees per limit, mm of carriage travel."""
    out = {"arm": 1e9, "kopf": 1e9, "wagen": 1e9, "hub": 1e9, "erreicht": True}
    for yy in np.linspace(y + ANFAHRT, y, SCHRITTE):
        k = hexa.ik((x, yy, z))
        e, c = hexa.joint_angles(k)
        out["erreicht"] &= bool(k.ok)
        out["arm"] = min(out["arm"], m.theta_max - float(k.theta.max()))
        out["kopf"] = min(out["kopf"], m.cone_eff - float(e.max()))
        out["wagen"] = min(out["wagen"], m.cone_car - float(c.max()))
        out["hub"] = min(out["hub"], m.zc_max - float(k.zc.max()), float(k.zc.min()) - m.zc_min)
    return out


def winkel(r: dict, grenzen=tuple(GRENZEN)) -> float:
    return min(r[k] for k in grenzen) if r["erreicht"] else -90.0


def ampel(r: dict) -> str:
    w = winkel(r)
    if w < 0.0 or r["hub"] < -0.05:
        return "rot"
    return "gelb" if w < GRUEN else "gruen"


def vorschub(hexa, m, x, y, z, ziel: float, grenzen=tuple(GRENZEN)) -> float | None:
    """How many mm the dock has to come forward (+y) so that `ziel` degrees are left. None: not within WEIT."""
    def passt(d):
        r = reserven(hexa, m, x, y + d, z)
        return winkel(r, grenzen) >= ziel and r["hub"] >= -0.05

    if passt(0.0):
        return 0.0
    lo = 0.0
    for hi in np.arange(5.0, WEIT + 1.0, 5.0):
        if passt(hi):
            for _ in range(12):
                mid = (lo + hi) / 2.0
                lo, hi = (lo, mid) if passt(mid) else (mid, hi)
            return float(np.ceil(hi * 2.0) / 2.0)   # up to the next half millimetre
        lo = hi
    return None


def pruefen(m) -> list[dict]:
    """One row per dock, from left to right as seen from above in front of the machine."""
    hexa = Kinematics(m).hexa
    rows = []
    for tool in m.raw["tools"]:
        if "dock" not in tool:
            continue
        d = tool["dock"]
        x, y, z = float(d["x"]), float(d["y"]), float(d["z_tip"])
        r = reserven(hexa, m, x, y, z)
        w = winkel(r)
        row = {"name": tool["name"], "x": x, "y": y, "z": z, "reserve": round(w, 2),
               "grenze": GRENZEN[min(GRENZEN, key=lambda k: r[k])], "hub": round(r["hub"], 1), "ampel": ampel(r)}
        if row["ampel"] != "gruen":
            row["vor_geht"] = vorschub(hexa, m, x, y, z, 0.0) if row["ampel"] == "rot" else 0.0
            row["vor_gruen"] = vorschub(hexa, m, x, y, z, GRUEN)
        if row["ampel"] == "rot":
            # the arm angle alone, to see what the joints add
            row["arm_geht"] = vorschub(hexa, m, x, y, z, 0.0, ("arm",))
            row["arm_gruen"] = vorschub(hexa, m, x, y, z, GRUEN, ("arm",))
        rows.append(row)
    return sorted(rows, key=lambda q: -q["x"])


def druckraum(m) -> dict:
    """The same limits over the whole print volume (level head, bed flat): smallest reserve per limit, and up to
    which radius every point is inside. Joint limits hold for the joint seat angles the twin assumes (cone_axes)."""
    kin = Kinematics(m)
    hexa, bett = kin.hexa, kin.bed.pose(0.0, 0.0, 0.0)
    achsen = hexa.cone_axes()
    rs = np.linspace(0.0, m.vol_r, 85)
    rr, aa, zz = np.meshgrid(rs, np.radians(np.arange(0.0, 360.0, 2.0)), np.linspace(0.0, m.vol_h, 11),
                             indexing="ij")
    tcp = np.stack([rr * np.cos(aa), rr * np.sin(aa), zz], -1).reshape(-1, 3) @ bett.R.T + bett.p
    # Hexapod.ik for all points at once
    gelenk = tcp[:, None, :] + np.array([0.0, 0.0, hexa.h]) + hexa.B[None, :, :]
    d = np.linalg.norm(hexa.P[None, :, :2] - gelenk[:, :, :2], axis=2)
    zc = gelenk[:, :, 2] + np.sqrt(np.maximum(hexa.L ** 2 - d ** 2, 0.0))
    oben = np.broadcast_to(hexa.P, gelenk.shape).copy()
    oben[:, :, 2] = zc
    arm = (oben - gelenk) / hexa.L

    def kegel(achse):
        c = np.sum(arm * achse, -1) / np.linalg.norm(achse, axis=-1)
        return np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))

    werte = {"arm": m.theta_max - np.degrees(np.arcsin(np.minimum(d / hexa.L, 1.0))),
             "kopf": m.cone_eff - kegel(achsen["axE"]), "wagen": m.cone_car - kegel(achsen["axC"]),
             "hub": np.minimum(m.zc_max - zc, zc - m.zc_min)}
    out, alles = {}, np.ones(rr.shape, bool)
    for name, v in werte.items():
        v = v.min(1).reshape(rr.shape)
        i = np.unravel_index(int(v.argmin()), v.shape)
        out[name] = {"reserve": round(float(v[i]), 2), "r": float(rr[i]),
                     "x": round(float(rr[i] * np.cos(aa[i]))), "y": round(float(rr[i] * np.sin(aa[i])))}
        alles &= v >= (-0.5 if name == "hub" else 0.0)     # half a millimetre of travel is within the model
    ganz = np.logical_and.accumulate(alles.all(axis=(1, 2)))
    out["bis_radius"] = float(rs[ganz].max()) if ganz.any() else 0.0
    out["radius"] = float(m.vol_r)
    return out


def zahl(v: float) -> str:
    return f"{v:.1f}".replace(".", ",").replace("-", "−")


def vorschlag(row: dict) -> str:
    if row["ampel"] == "gruen":
        return ""
    if row.get("vor_gruen") is None:
        return f"mehr als {WEIT:.0f} mm nach vorn nötig: anderer Platz"
    gruen = f"{zahl(row['vor_gruen'])} mm nach vorn für {zahl(GRUEN)}° Reserve"
    if row["ampel"] != "rot":
        return gruen
    out = f"mindestens {zahl(row['vor_geht'])} mm nach vorn, {gruen}"
    arm = (row.get("arm_geht"), row.get("arm_gruen"))
    if None not in arm and arm != (row["vor_geht"], row["vor_gruen"]):
        out += f" (nur für den Armwinkel wären es {zahl(arm[0])} und {zahl(arm[1])} mm)"
    return out


def raum_saetze(raum: dict) -> list[str]:
    namen = dict(GRENZEN, hub="Wagenweg")
    out = []
    for k, name in namen.items():
        q, einheit = raum[k], " mm" if k == "hub" else "°"
        out.append(f"{name}: engste Stelle {zahl(q['reserve'])}{einheit} bei x {q['x']}, y {q['y']}")
    if raum["bis_radius"] >= raum["radius"] - 0.01:
        out.append(f"Ganzer Druckraum (Radius {raum['radius']:.0f} mm) innerhalb aller Grenzen.")
    else:
        out.append(f"Innerhalb aller Grenzen nur bis Radius {zahl(raum['bis_radius'])} mm "
                   f"statt {raum['radius']:.0f} mm.")
    return out


def text(rows: list[dict], raum: dict | None = None) -> str:
    out = []
    for q in rows:
        out.append(f"{q['name']:3} {q['ampel']:5} {zahl(q['reserve']):>6}°  {q['grenze']:16} {vorschlag(q)}".rstrip())
    if raum:
        out += ["", "Druckraum:"] + raum_saetze(raum) + [""]
    out.append("Nur Geometrie: Zusammenstöße, Schläuche und Kabel sind nicht geprüft.")
    return "\n".join(out)


FARBE = {"rot": "#ff4d3a", "gelb": "#ffc23c", "gruen": "#3ed16b"}
CSS = """body{margin:0;background:#0c3238;color:#fff;font:16px/1.4 system-ui,sans-serif;padding:24px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:18px;margin:26px 0 8px}p{margin:4px 0;color:#bcd}
.reihe{display:flex;gap:8px;align-items:flex-start;border-top:6px solid #4aa0a6;padding-top:8px;max-width:760px}
.oben{border:0;border-bottom:6px solid #4aa0a6;padding:0 0 8px;align-items:flex-end}
.dock{flex:1;text-align:center}.kachel{border-radius:10px;color:#10272b;font-weight:700;padding:12px 0}
.wert{font-size:15px;font-weight:700;margin-bottom:6px}.balken{margin:0 6px;border-radius:6px 6px 0 0}
.leer{visibility:hidden}b.or{color:#ffab5c}table{border-collapse:collapse;margin-top:8px}
td,th{border-bottom:1px solid #2b555b;padding:6px 14px 6px 0;text-align:left}"""


def bericht(m, rows: list[dict], raum: dict | None = None) -> str:
    """The report as one HTML page."""
    def kachel(q, farbe, leer=False):
        return (f'<div class="dock{" leer" if leer else ""}"><div class="kachel" style="background:{FARBE[farbe]}">'
                f"{html.escape(q['name'])}</div></div>")

    balken = "".join(
        f'<div class="dock"><div class="wert">{zahl(q["reserve"])}°</div><div class="balken" style="height:'
        f'{max(4, min(12.0, q["reserve"]) * 12):.0f}px;background:{FARBE[q["ampel"]]}"></div>'
        f'<div class="kachel" style="background:{FARBE[q["ampel"]]}">{q["name"]}</div></div>' for q in rows)
    heute = "".join(kachel(q, q["ampel"]) for q in rows)
    neu_oben, neu_unten, saetze = [], [], {}
    for q in rows:
        vor = q.get("vor_gruen") if q["ampel"] == "rot" else None
        neu_oben.append(kachel(q, q["ampel"], leer=vor is not None))
        neu_unten.append(kachel(q, "gelb", leer=vor is None))
        if q["ampel"] == "rot":
            saetze.setdefault(vorschlag(q), []).append(q["name"])
    fazit = "".join(f'<p><b class="or">{" und ".join(sorted(n))}:</b> {html.escape(s)}.</p>' for s, n in saetze.items())
    if not saetze:
        fazit = "<p><b class=or>Alle Docks sind erreichbar.</b></p>"
    zeilen = "".join(
        f"<tr><td>{q['name']}</td><td>{zahl(q['reserve'])}°</td><td>{q['grenze']}</td><td>{q['hub']:.0f} mm</td>"
        f"<td>{html.escape(vorschlag(q))}</td></tr>" for q in rows)
    stand = html.escape(str(m.raw.get("cad_revision", "")))
    druck = ""
    if raum:
        druck = ("<h2>Druckraum</h2>" + "".join(f"<p>{html.escape(t)}</p>" for t in raum_saetze(raum))
                 + "<p>Die Gelenkgrenzen gelten für die Gelenksitze, die der Twin annimmt.</p>")
    return f"""<!doctype html><html lang="de"><meta charset="utf-8"><title>DTC (5X) CAD-TÜV</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><style>{CSS}</style>
<h1>CAD-TÜV: Kommt der Kopf an jedes Dock?</h1><p>{stand}</p>
<h2>Heute, von oben gesehen</h2><div class="reihe">{heute}</div>
<h2><b class="or">Vorschlag vom TÜV</b></h2><div class="reihe">{''.join(neu_oben)}</div>
<div style="display:flex;gap:8px;max-width:760px;margin-top:8px">{''.join(neu_unten)}</div>{fazit}
{druck}
<h2>Reserve bis zum Anschlag</h2><div class="reihe oben">{balken}</div>
<table><tr><th>Dock</th><th>Reserve</th><th>Grenze</th><th>Wagenweg übrig</th><th>Änderung</th></tr>{zeilen}</table>
<p>Grün ab {zahl(GRUEN)}°, Gelb darunter, Rot über dem Anschlag. Geprüft ist nur die Geometrie aus der Maschinendatei
des Twins: Zusammenstöße, Schläuche und Kabel sind nicht dabei.</p>
</html>"""
