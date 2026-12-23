#!/usr/bin/env python3
# Copyright (C) 2026 Hendrik Schuster, Tom Denner
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prüft die Rechnung gegen bekannte Werte.   python3 -m unittest test_toleranz"""
import copy
import math
import os
import unittest

import numpy as np

import toleranz_v24 as T

HIER = os.path.dirname(os.path.abspath(__file__))
MASSE = T.lade(os.path.join(HIER, "masse_v24.json"))
ANNAHMEN = T.lade(os.path.join(HIER, "annahmen.json"))


class Kinematik(unittest.TestCase):
    def test_ohne_abweichung_kein_fehler(self):
        for form in "AB":
            M = T.Maschine(MASSE, form)
            e, w = M.fehler(T.raum(MASSE)[0], {})
            self.assertLess(np.abs(e).max(), 1e-9)
            self.assertLess(np.abs(w).max(), 1e-12)

    def test_gelenklage_und_armwinkel_wie_im_cad(self):
        M = T.Maschine(MASSE, "B")
        soll = [[-181.55, -138.94], [181.55, -138.94], [0, 216]]
        np.testing.assert_allclose((M.turm - M.c * M.u)[:, :2], soll, atol=0.02)
        docks = np.array([(x, MASSE["dock_y"], MASSE["dock_z"]) for x in (21, 63, 105, 147)])
        np.testing.assert_allclose(M.armwinkel(docks), [64.4, 65.7, 68.3, 72.7], atol=0.06)

    def test_beispiel_aus_issue_147(self):
        """Einfaches Delta, Radius 200, Alu-Arme 465, 35 K wärmer: 0,41 mm in der Höhe, 0,23 mm am Rand"""
        m = copy.deepcopy(MASSE)
        m["formen"]["T"] = dict(turmwinkel=[210, 330, 90], achswinkel=[210, 330, 90], turmradius_ab=200, turmmitte_y=0, turm_c_y=200)
        m.update(gelenk_vor_turm=0, gelenkkreis_kopf_ab=1e-6, gelenkkreis_kopf_c=1e-6, gelenkmitte_hinter_duese=0, gelenkebene_ueber_duese=0)
        M = T.Maschine(m, "T")
        a = np.linspace(0, 2 * np.pi, 73)
        Q = np.vstack([[0, 0, 0], np.column_stack([210 * np.cos(a), 210 * np.sin(a), 0 * a])])
        e, _ = M.fehler(Q, dict(arm=465 * 23e-6 * 35))
        self.assertAlmostEqual(-e[0, 2], 0.41, delta=0.01)
        self.assertAlmostEqual(np.hypot(e[1:, 0], e[1:, 1]).max(), 0.23, delta=0.01)

    def test_gleichmaessig_warm_ist_nur_groesser(self):
        """Alles aus demselben Werkstoff und gleich warm: Die Maschine wird im Maßstab größer, sonst nichts"""
        M = T.Maschine(MASSE, "B")
        k = 1e-3
        d = dict(arm=M.L * k, re=[r * k for r in M.re], p_kopf=M.p * k, p_wagen=M.p * k, c=M.c * k, h=M.h * k, cx=M.cx * k,
                 r_turm=[float(M.turm[n] @ M.u[n]) * k for n in range(3)], t_turm=[float(M.turm[n] @ M.t[n]) * k for n in range(3)],
                 teilung=1e3 * k, z_schalter=M.z_ref * k)
        Q = T.raum(MASSE)[0]
        e, w = M.fehler(Q, d)
        np.testing.assert_allclose(e, Q * k, atol=2e-6)
        self.assertLess(np.abs(w).max(), 1e-8)

    def test_vorwaerts_erfuellt_armlaengen(self):
        M = T.Maschine(MASSE, "B")
        d = dict(arm=[0.3, -0.2, 0.1], arm_paar=[0.2, 0, 0], dreh=[0, 0.4, 0], schief_r=[0.5, 0, 0], achse=[0, 0, 0.3], p_wagen=[0, 0.1, 0])
        Q = T.raum(MASSE)[0]
        e, w = M.fehler(Q, d)
        P, B, L = M.wagen(M.soll_hoehen(Q), d), M.kopf(d), M.arme(d)
        r = np.einsum("nij,kj->nki", T.drehung(w), B)
        l = np.linalg.norm(Q[:, None] + e[:, None] + r - P, axis=2)
        np.testing.assert_allclose(l, np.tile(L, (len(Q), 1)), atol=1e-9)


class Kalibrieren(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.K = T.Kalibrierung(T.Maschine(MASSE, "B"))

    def test_kalibrierbares_verschwindet(self):
        for d in (dict(arm=[0.3, 0, 0]), dict(r_turm=[0, 0.5, 0]), dict(t_turm=[0, 0, 0.5]), dict(teilung=0.5)):
            self.assertLess(self.K.kenn(d, "voll")["xy"], 0.01, d)

    def test_schiefer_turm_bleibt(self):
        self.assertGreater(self.K.kenn(dict(schief_r=[0.8, 0, 0]), "voll")["xy"], 0.2)


class Waerme(unittest.TestCase):
    W = ANNAHMEN["werkstoffe"]

    def test_zweistoffstab_gegen_handrechnung(self):
        """Kraft in der Schiene: Dehnungsunterschied durch Summe der Nachgiebigkeiten"""
        a, s = self.W["turmprofil"], self.W["schiene"]
        EIr = a["E"] * a["I_radial"] + s["E"] * s["I"]
        EIq = a["E"] * a["I_quer"] + s["E"] * s["I"]
        n = 1 / (a["E"] * a["A"]) + 1 / (s["E"] * s["A"]) + s["y"] ** 2 / EIr + s["x"] ** 2 / EIq
        F = (a["alpha"] - s["alpha"]) * 1e-6 * 35 / n
        self.assertAlmostEqual(T.verbund(self.W, dT=35)[4] / F, 1.0, places=6)

    def test_rutschende_schiene_gegen_handrechnung(self):
        """Hält die Reibung nur H, biegt sich das Profil unter H mal Hebelarm; mit gleichem Stab gegenüber bleibt es gerade"""
        a, s = self.W["turmprofil"], self.W["schiene"]
        kr = T.verbund(self.W, dT=35, halt=1200.0)[0]
        self.assertAlmostEqual(-kr / (1200.0 * s["y"] / (a["E"] * a["I_radial"] + s["E"] * s["I"])), 1.0, places=6)
        kr, kq = T.verbund(self.W, dT=35, gegen=[(s["A"], -s["y"], -s["x"])])[:2]
        self.assertLess(abs(kr) + abs(kq), 1e-12)

    def test_gleitende_schiene_gegen_handrechnung(self):
        """In der Mitte zieht die Schiene nur mit der Reibung von 7 losen Schrauben, Biegung aus dem Momentenverlauf"""
        s, a = self.W["schiene"], self.W["turmprofil"]
        f = 60.0
        lin, _ = T.biegelinie(MASSE, self.W, 35.0, 0.0, schrauben=T.gleitend(self.W, f))
        z = np.linspace(*MASSE["turm_z"], 20001)
        zs = MASSE["schiene_z"][0] + 10 + 60.0 * np.arange(15)
        n = np.minimum(np.searchsorted(zs, z), 15 - np.searchsorted(zs, z))
        kap = n * f * s["y"] / (a["E"] * a["I_radial"] + s["E"] * s["I"])
        h = z[1] - z[0]
        steig = np.cumsum(kap) * h
        w = np.cumsum(steig) * h
        w = w - (z - z[0]) / (z[-1] - z[0]) * w[-1]
        self.assertAlmostEqual(np.abs(lin[0][1]).max() / np.abs(w).max(), 1.0, delta=0.03)

    def test_biegelinie_gegen_handrechnung(self):
        """Schiene über die ganze Länge, kein Schlupf, frei: Stich = Krümmung * L^2 / 8"""
        m = dict(MASSE, schiene_z=MASSE["turm_z"])
        lin, _ = T.biegelinie(m, self.W, 35.0, 0.0, schlupf=False)
        L = m["turm_z"][1] - m["turm_z"][0]
        self.assertAlmostEqual(np.abs(lin[0][1]).max() / (abs(T.verbund(self.W, dT=35)[0]) * L ** 2 / 8), 1.0, delta=0.005)

    def test_turm_biegt_nach_aussen(self):
        """Alu dehnt sich stärker als die Stahlschiene auf der Bettseite: Der Bauch zeigt vom Bett weg"""
        lin, _ = T.biegelinie(MASSE, self.W, 35.0, 0.0)
        self.assertGreater(lin[0][1][60], 0.1)


if __name__ == "__main__":
    unittest.main()
