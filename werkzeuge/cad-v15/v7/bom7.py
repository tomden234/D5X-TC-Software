"""D5X-TC v7 - Mengen aus der Geometrie (Zuschnittliste Profile, Paneele) fuer Zeichnung und Stueckliste."""
import math
import numpy as np
from . import machine7 as P
FN = ["hinten rechts", "hinten", "hinten links", "vorn links", "Front", "vorn rechts"]
def cutlist():
    """-> Liste (Benennung, Profil, Laenge, Stueck, Bemerkung)"""
    L = []
    L.append(("Pfosten", "40 × 40", P.Z_TOP - P.Z_FLOOR, 6, "senkrecht, Ecken des Sechsecks"))
    L.append(("Turm A / B / C", "40 × 80", P.Z_TOP - P.Z_FLOOR - 10, 3, "innen, R 400, je 2 Schienen MGN15"))
    for i in range(6):
        ln = round(P.face_frame(i, 22.0)[3] - 56.0)
        n40 = 1 + len(P.RING_Z) + (1 if i != 4 else 0)       # Kopfring + Ringe (+ z 1000 ausser Front)
        L.append((f"Ring {FN[i]}", "40 × 40", ln, n40, "Kopfring, z %s%s" % (" / ".join(f"{z:.0f}" for z in P.RING_Z), " / 1000" if i != 4 else " (500 = Türsturz)")))
        L.append((f"Grundrahmen {FN[i]}", "40 × 80", ln, 1, "hochkant, z %.0f … %.0f" % (P.Z_BASE, P.Z_FLOOR)))
    return L
def profile_totals():
    t = {}
    for n, prof, ln, q, b in cutlist(): t[prof] = t.get(prof, 0.0) + ln * q
    return t
def panels():
    """-> Liste (Benennung, Breite, Hoehe, Stueck)"""
    out = []
    for i in (0, 1, 2, 3, 5):
        out.append((f"Paneel {FN[i]}", round(P.face_frame(i, P.WALL - 2.0)[3] - 4), round(P.Z_TOP - P.Z_FLOOR), 1))
    w = round(P.HI[4][0] - P.HI[3][0])
    out.append(("Tür unten (Glas im Rahmen)", w, round(P.Z_DOOR[1] - P.Z_DOOR[0]), 1)); out.append(("Servicetür oben (Glas im Rahmen)", w, round(P.Z_DOOR[3] - P.Z_DOOR[2]), 1))
    return out
if __name__ == "__main__":
    for r in cutlist(): print(r)
    print(profile_totals()); print(panels())
