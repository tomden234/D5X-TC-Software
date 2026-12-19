"""D5X-TC v7 - Zeichnungssatz Blatt 5 bis 8."""
import json, math, os
import numpy as np
from matplotlib.patches import Rectangle
from . import machine7 as P, cad7, bom7
from .sheets7 import Sheet, View4, B, NOPAN, adim, level, vline, de, OUT, VAR, ST, SM, CL, KIN, TB, DATA, xl, xr, yf, yr, FIXT, V8, V9, TILT_TXT, J, V10, T10, APEX
TF = J(f"tubefree_{VAR}.json").get("sum", {})
from v5 import rend5, study5 as S5
from v3.dwg3 import DS, PH
M = cad7.M
def lane_shapes():
    fn = os.path.join(OUT, f"shapes_{VAR}.json")
    if os.path.exists(fn): return json.load(open(fn))
    k = 3; s5 = P.N_SLOTS - 1 - cad7.slot_of(k); out = {}
    for y in (-P.PY / 2, 0.0, P.PY / 2):
        for z in (0.0, 250.0, 500.0):
            Pb, X, info = S5.active_tube(cad7.v5((0.0, y, z)), np.eye(3), s5)
            out[f"{y:.1f},{z:.0f}"] = dict(X=(np.asarray(X) @ cad7.RZ.T).tolist(), P=(np.asarray(Pb) @ cad7.RZ.T).tolist(), rmin=float(info["rmin"]))
    json.dump(out, open(fn, "w")); return out

def sheet5_top(pdf):
    """v10: Schlaeuche von den schraegen Waenden in Boegen von oben in die Tools."""
    s = Sheet("Docks und Filamentführung", "D5X-704", "1 : 6", 5, "Schläuche von den Trockenboxen an der Wand hoch, im Bogen über die Dockreihe, von oben ins Tool")
    parts, info = B("ref"); k = 1 / 6.0
    DK = lambda p: p["grp"] in ("dock", "bogen", "halter", "tube", "tube_fest", "box", "spule") or p["name"].startswith(("Tuersturz", "Pfosten_4", "Pfosten_5", "Ring_Front", "Kammerdecke"))
    TJ = J(f"tube10_{VAR}.json"); SH = TJ.get("shapes", {}); cols = {"0": "#1F5FBF", "250": "#2E7D32", "500": "#C0504D"}
    ox = 16 + 580 * k
    f = View4(s, (ox, 40 - 380 * k), k, "front", "Ansicht von vorn (Tür ausgeblendet)   1 : 6", (16, 212)); f.render(parts, (-580, 580, 380, 1370), DK)
    for key, X in SH.items():
        if not key.startswith("akt"): continue
        X = np.array(X); zv = key.split("_")[-1]
        vline(f, X[:, [0, 2]], color=cols.get(zv, "k"), lw=0.6, z=80)
    for kk in range(P.N_TOOLS): f.label((P.xk(cad7.slot_of(kk)), 0, P.Z_TIP - 34), f"T{kk+1}", 4.4, bold=True)
    h7 = P.holder7(P.N_SLOTS - 1); h4 = P.holder7(P.N_SLOTS // 2)
    f.leader((h4[0], 0, P.Z_H), 26, 10, f"Halter an der schrägen Wand, z {P.Z_H:.0f},\nzeigen nach oben", 4.2, color="#2F5FB3")
    f.leader((h7[0] + 6, 0, 700), 34, -10, "fest an der Wand hinunter bis\nauf Spulenhöhe, dort in die Box", 4.2, color="#2F5FB3")
    f.leader((P.xk(P.N_SLOTS - 3), 0, APEX - 6), 20, 14, f"geparkte Bögen, Scheitel bis z {APEX:.0f}", 4.2, color="#555555")
    f.leader((-190, 0, P.Z_BAR), -34, -16, "Dockleiste 15 × 15 auf 2 Konsolen\nam Türsturz", 4.2)
    level(f, (585, 0, P.Z_CEIL), 6, f"Decke z {P.Z_CEIL:.0f}"); level(f, (585, 0, P.Z_TIP), 6, f"Düsen geparkt z {P.Z_TIP:.0f}")
    f.dim((P.xk(0), 0, 380 + 20), (P.xk(P.N_SLOTS - 1), 0, 380 + 20), -4, "h"); f.dim((P.HI[3][0], 0, 1370), (P.HI[4][0], 0, 1370), 3, "h", text=f"Tür {P.HI[4][0]-P.HI[3][0]:.0f}")
    for i, (zv, t) in enumerate((("0", "aktiver Schlauch T5 / T8, Düse z 0"), ("250", "Düse z 250"), ("500", "Düse z 500"))):
        s.ax.plot([120, 128], [276 - i * 3.5] * 2, color=cols[zv], lw=1.2, zorder=60); s.text(130, 276 - i * 3.5, t + " (Bettmitte und 3 Ecken)", 4.2)
    a = View4(s, (222 + 440 * k, 40 - 380 * k), k, "right", "Schnitt von rechts (Ebene Tool 5)   1 : 6", (222, 280)); a.render(parts, (-440, -150, 380, 1370), DK, clip=0.0)
    a.dim((0, P.Y_F, 400), (0, P.Y_ROW, 400), -5, "h", text=f"{P.Y_ROW-P.Y_F:.0f}"); a.leader((0, P.Y_ROW - 50, P.Z_TIP + 196), 14, 30, "Führungsbogen\n53 vor, 200 hoch", 4.2, color="#B8651B")
    a.leader((0, P.Y_F - 22, 500), 4, -18, "Türsturz", 4.2)
    t = View4(s, (ox, 222 + 440 * k), k, "top", "Draufsicht Dockbereich   1 : 6", (16, 280)); t.render(parts, (-580, 580, -440, -200), lambda p: p["grp"] in ("dock", "bogen", "halter", "tube", "tube_fest", "ring", "rahmen", "box", "turm"), clip=1330.0)
    x0 = 296
    g = lambda key: T10.get(key, {})
    nall = T10.get("n", 0); R = TJ.get("rows", [])
    ne = sum(1 for r in R if r["tag"] == "eben"); ng = sum(1 for r in R if r["tag"].startswith("neig")); nd = sum(1 for r in R if r["tag"].startswith("dock"))
    cnt = lambda key, sel: sum(1 for r in R if sel(r["tag"]) and r[key] < 0)
    E = lambda tg: tg == "eben"; N = lambda tg: tg.startswith("neig"); D = lambda tg: tg.startswith("dock")
    s.text(x0, 280, "Nachweis Schlauch (Stabmodell)", 6.0, bold=True)
    y = s.table(x0, 276, (58, 54), [
        ("freie Länge / Halterhöhe", f"{P.TUBE_L:.0f} mm / z {P.Z_H:.0f}"), ("Schlauch", "PTFE 4 × 2 + Stützdraht 1,2 mm im Geflecht"),
        ("geparkt: Scheitel / Radius", f"z {min(T10.get('park',{}).get('apex',[0])):.0f} … {APEX:.0f} / R ≥ {min(T10.get('park',{}).get('rmin',[0])):.0f}"),
        ("gerechnete Lagen", f"{nall}: {ne} senkrecht, {ng} geneigt, {nd} Andocken"),
        ("Schlauch – Kammerwand / Decke", f"≥ {de(g('wand').get('min',0),0)} mm"),
        ("Berührungen im Modell", "Arm · Turm / Wagen · geparktes Tool · Schlauch"),
        (f"Kopf senkrecht ({ne} Lagen)", f"{cnt('arm', E)} · {cnt('turm', E)} · {cnt('tool', E)} · {cnt('tube', E)}"),
        (f"Kopf geneigt 20° / 35° ({ng} Lagen)", f"{cnt('arm', N)} · {cnt('turm', N)} · {cnt('tool', N)} · {cnt('tube', N)}"),
        (f"Andocken ({nd} Lagen)", f"{cnt('arm', D)} · {cnt('turm', D)} · {cnt('tool', D)} · {cnt('tube', D)}"),
        ("geparkte Schläuche untereinander", "berühren sich" if T10.get("park", {}).get("gegenseitig", 1) < 0 else f"≥ {de(T10.get('park',{}).get('gegenseitig',0),0)} mm"),
        ("kleinster Radius", f"{g('rmin').get('min',0):.0f} mm"),
    ], fs=4.1, rh=3.6, bold_first=True)
    s.note(x0, y - 5, [
        "Weg je Tool: Spule → PC4 durch die Kammerwand auf",
        "Spulenhöhe → innen an der schrägen Wand hoch → Halter",
        f"auf z {P.Z_H:.0f} → freier Bogen → Führungsbogen am Tool.",
        "Äußeres Tool = unterste Spule (wie in der Skizze).",
        f"Schlauch gesamt {de(min(t_['fest'] for t_ in info['tubes'])/1000 + P.TUBE_L/1000 + 0.11,1)} … {de(max(t_['fest'] for t_ in info['tubes'])/1000 + P.TUBE_L/1000 + 0.11,1)} m.",
        "",
        "Was das Modell zeigt:",
        "• Steht der Kopf senkrecht, berührt der Schlauch",
        "   weder Arme, Türme noch geparkte Tools – in keiner",
        "   Höhe. Das war das Problem von v7 bis v9.",
        "• Ganz senkrecht ins Tool geht nicht: die Schläuche",
        "   stünden den vorderen Armen beim Andocken im Weg.",
        "   Deshalb bleibt ein kurzer Bogen nach vorn (53 mm).",
        "• Ohne Stützdraht kippen so hohe Bögen zur Seite.",
        "• Geparkt sind Halter und Tool nur 150 … 300 mm",
        "   auseinander, der Schlauch ist 1075 lang: er legt",
        "   sich als weite Schlaufe bis über die Mitte, nicht",
        "   als schmaler Bogen wie in der Skizze. Die Schlaufen",
        "   beider Seiten berühren sich.",
        "• Bei geneigtem Kopf zeigt der Bogen schräg weg; dann",
        "   streift der Schlauch in einem Teil der Lagen Turm,",
        "   Wagen, Arm oder ein geparktes Tool (Zahlen oben,",
        "   Hüllkörper großzügig). Das ist noch nicht gelöst.",
    ], fs=4.1, lh=3.3)
    s.save(pdf, os.path.join(OUT, f"{VAR}_blatt5.png"))

def sheet5(pdf):
    if P.TOP: return sheet5_top(pdf)
    s = Sheet("Docks und freie Schläuche" if V9 else "Docks und Schlauchgassen", "D5X-704", "1 : 4 / 1 : 5", 5, "Dockreihe vorn oben, Halter im Türsturz, freie Schlaufen" + (" ohne Trennbleche" if V9 else ""))
    parts, info = B("ref"); k = 0.25
    DK = lambda p: p["grp"] in ("dock", "bogen", "halter", "gasse", "tube", "tube_fest") or p["name"].startswith(("Tuersturz", "Ring_Front", "Pfosten_4", "Pfosten_5"))
    a = View4(s, (18 + 660 * k, 44 - 400 * k), k, "right", ("Schnitt in der Ebene von Tool 4 (Tool am Kopf)   1 : 4" if V9 else "Schnitt durch die Gasse von Tool 4 (Tool am Kopf)   1 : 4"), (16, 280)); a.render(parts, (-660, -150, 400, 1210), DK, clip=0.0)
    SH = lane_shapes(); cols = {"0": "#1F5FBF", "250": "#2E7D32", "500": "#C0504D"}
    for key, d in SH.items():
        X = np.array(d["X"]); Pb = np.array(d["P"]); zv = key.split(",")[1]
        m = (X[:, 1] < -150) & (X[:, 2] > 402); mb = (Pb[:, 1] < -150) & (Pb[:, 2] > 402)
        if m.sum() > 1: vline(a, X[m][:, [1, 2]], color=cols[zv], lw=0.8, z=80)
        if mb.sum() > 1: vline(a, Pb[mb][:, [1, 2]], color="#B45F06", lw=1.1, z=81)
    a.dim((0, P.Y_F, 400), (0, P.Y_HOLD, 400), -5, "h", text=f"{P.HOLD_GAP:.0f}"); a.dim((0, P.Y_HOLD, 400), (0, P.Y_BOW, 400), -5, "h", text=f"{P.E_LOOP:.0f}"); a.dim((0, P.Y_BOW, 400), (0, P.Y_ROW, 400), -5, "h", text="89")
    a.dim((0, P.Y_ROW, 400), (0, -150, 400), -5, "h", text=f"Düsenreihe y {de(P.Y_ROW,1)}")
    a.leader((0, P.Y_HOLD, P.Z_HOLD - 10), 10, -14, "Halter (fest, zeigt nach oben)", 4.2, color="#2F5FB3"); a.leader((0, P.Y_BAR, P.Z_BAR), 16, -30, "Dockleiste 15 × 15", 4.2)
    a.leader((0, P.Y_ROW - 30, P.Z_TIP + 45), 40, 24, "Dock (Tool 3 dahinter geparkt)", 4.2); a.leader((0, P.Y_HOLD + 45, 990), 30, 12, f"geparkte Schlaufe: Scheitel z {TB.get('park',{}).get('apex',995):.0f}, R ≥ {TB.get('park',{}).get('rmin',57):.0f}", 4.2, color="#555555")
    if P.GASSEN: a.leader((0, P.Y_LANE, 1000), 26, 0, "Trennblech der Gasse (2 mm)", 4.2)
    a.leader((0, P.Y_F - 22, 500), 6, -22, "Türsturz 40 × 40", 4.2)
    for i, (zv, t) in enumerate((("0", "aktiver Schlauch, Düse z 0"), ("250", "Düse z 250"), ("500", "Düse z 500"))):
        s.ax.plot([152, 160], [272 - i * 3.5] * 2, color=cols[zv], lw=1.2, zorder=60); s.text(162, 272 - i * 3.5, t + " (Kopf vorn / Mitte / hinten)", 4.2)
    f = View4(s, (232, 42 - 440 * k), k, "front", "Ansicht der Reihe von vorn   1 : 4", (152, 236)); f.render(parts, (-320, 320, 440, 1180), DK)
    f.dim((P.xk(0), 0, 1180), (P.xk(1), 0, 1180), 3, "h", text=f"{P.PITCH:.0f}"); f.dim((P.xk(0), 0, 440 + 16), (P.xk(P.N_SLOTS - 1), 0, 440 + 16), -4, "h")
    for kk in range(P.N_TOOLS): f.label((P.xk(cad7.slot_of(kk)), 0, P.Z_TIP - 30), f"T{kk+1}", 4.4, bold=True)
    t = View4(s, (358, 262 + 660 * 0.2 - 72), 0.2, "top", "Draufsicht Dockbereich   1 : 5", (316, 280)); t.render(parts, (-250, 250, -660, -300), lambda p: p["grp"] in ("dock", "bogen", "halter", "gasse", "tube_fest", "ring", "rahmen"), clip=700.0)
    x0 = 316
    s.text(x0, 176, "Nachweis Schlauch (Stabmodell)", 6.0, bold=True)
    g = lambda k_, i=0: TB.get(k_, [0, ""])[i] if isinstance(TB.get(k_), list) else 0
    y = s.table(x0, 172, (52, 40), [
        ("freie Länge je Tool", "850 mm, alle gleich"), ("geparkt: Scheitel / Radius", f"z {TB.get('park',{}).get('apex',0):.0f} / R ≥ {TB.get('park',{}).get('rmin',0):.0f}"),
        ("Andocken: Luft Arm – Nachbarschlauch", f"≥ {de(g('dock'),1)}"), ("Drucken senkrecht: Kopf – Dockseite", f"≥ {de(g('print'),1)}"),
        ("aktiver Schlauch – Arm", f"≥ {de(g('act_arm'),1)}"), (("aktiver berührt geparkten Schlauch", f"in {TF.get('tube_contact',0)} von {TF.get('n',0)} Lagen") if V9 else ("aktiver – geparkte Schläuche", f"≥ {de(g('act_tube'),1)}")),
        *((("aktiver streift geparktes Tool", f"in {TF.get('tool_contact',0)} von {TF.get('n',0)} Lagen (offen)"),) if V9 else ()),
        ("kleinster Radius (geneigt)", f"{g('act_rmin'):.0f}"), ("gerechnete Formen", f"{TB.get('n',0)}"),
    ], fs=4.2, rh=3.6, bold_first=True)
    s.note(x0, y - 5, ([
        "Ablauf Toolwechsel: Kopf fährt auf z 518, dann nach",
        f"vorn in die Reihe (y {de(P.Y_ROW+26,1)} → {de(P.Y_ROW,1)}).".replace("-", "−"),
        "Keine Trennbleche: jeder Schlauch steckt unten im",
        "Halter und oben im Führungsbogen, dazwischen hängt",
        f"er frei. Zum Arm bleiben ≥ {de(g('act_arm'),0)} mm.",
        "",
        "OFFEN: Steht der Kopf tief und seitlich, läuft der",
        "aktive Schlauch im Modell quer durch die Reihe der",
        f"geparkten Tools ({TF.get('tool_contact',0)} von {TF.get('n',0)} Lagen, meist Düse z 0).",
        "Das gilt genauso für v7 / v8 mit Blechen (153 von",
        "540) und war dort nicht geprüft. Die 850 mm reichen",
        "nicht, um über die Reihe zu steigen. Die Schlauch-",
        "führung ist damit noch nicht gelöst.",
    ] if V9 else [
        "Ablauf Toolwechsel: Kopf fährt auf z 518, dann nach",
        "vorn in die Reihe (y −310 → −336,5). Die Schlaufe des",
        "eigenen Tools steht in der Gasse und folgt dem Kopf.",
        "Kein Schlauch kreuzt einen Arm, keine Rollen / Tänzer.",
    ]), fs=4.2, lh=3.4)
    s.save(pdf, os.path.join(OUT, f"{VAR}_blatt5.png"))

def sheet6(pdf):
    s = Sheet("Trockenboxen", "D5X-705", "1 : 7 / 1 : 3", 6, "Eigenbau, je 5 Spulenplätze (4 belegt), vorn links und vorn rechts")
    parts, info = B("ref")
    n = P.U(P.FACES[3][0]); r = np.array([-n[1], n[0]]); Pm = np.array([[r[0], r[1], 0], [0, 0, 1.0], [n[0], n[1], 0]])
    cL = P.BOX_L.mean(axis=0); uc = float(cL @ r); k = 1 / 7.0
    BX = lambda p: p["grp"] in ("box", "box_tuer", "spule", "spule_res", "tube_fest", "rahmen", "ring", "rollen") or p["name"].startswith(("Paneel_vorn_links", "Halter"))
    e = View4(s, (34 - (uc - 330) * k, 38 + 460 * k), k, Pm, "Trockenbox links von außen   1 : 7", (16, 280)); e.render(parts, (uc - 330, uc + 330, -460, 1010), BX)
    P3 = lambda u, z: np.array([cL[0] + r[0] * (u - uc), cL[1] + r[1] * (u - uc), z])
    for i in range(P.BOX_N):
        e.label(P3(uc - P.BOX_W / 2 - 14, P.spool_z(i)), f"Platz {i+1}" + ("" if i < P.BOX_USED else "\nReserve"), 4.2, ha="right", dx=-2)
    e.dim(P3(uc - P.BOX_W / 2, P.BOX_Z0 + P.BOX_H), P3(uc + P.BOX_W / 2, P.BOX_Z0 + P.BOX_H), 4, "h", text=f"{P.BOX_W:.0f}")
    e.dim(P3(uc + P.BOX_W / 2, P.BOX_Z0), P3(uc + P.BOX_W / 2, P.BOX_Z0 + P.BOX_H), 26, "v", text=f"{P.BOX_H:.0f}")
    e.dim(P3(uc + P.BOX_W / 2, P.spool_z(0)), P3(uc + P.BOX_W / 2, P.spool_z(1)), 8, "v", text=f"{P.BOX_PITCH:.0f}")
    e.leader(P3(uc - 60, P.BOX_Z0 + 70), -24, -14, "Heizmodul: PTC 100 W,\nLüfter, Fühler,\nTrockenmittel", 4.2, color="#A03030")
    e.leader(P3(uc + P.BOX_W / 2 - 20, 492), 30, 10, ("Schläuche gehen je Spule direkt\ndurch die Kammerwand" if V10 else "Schlauch-Sammler → Türsturz (z 486 … 496)"), 4.2, color="#2F5FB3")
    t = View4(s, (150 + 560 / 3.0, 270 + 300 / 3.0), 1 / 3.0, "top", f"Schnitt auf z {P.spool_z(1)+20:.0f} (Spulenplatz 2)   1 : 3", (150, 280)); t.render(parts, (-560, -170, -670, -300), lambda p: BX(p) or p["grp"] in ("paneel", "tuer", "gasse", "turm", "anker"), clip=P.spool_z(1) + 20)
    Z = P.spool_z(1) + 20
    t.leader((cL[0], cL[1], Z), -4, 40, "Spule Ø 200 × 67 auf Achse,\nflach an der Wand", 4.2); t.leader(tuple(P.HI[3]) + (Z,), -40, -16, "Türpfosten /\nEcke vorn links", 4.2)
    t.leader(tuple(P.U(210) * 400) + (Z,), 22, 30, "Turm A", 4.2)
    adim(t, P.BOX_L[0], P.BOX_L[1], -4, text=f"{P.BOX_DEP:.0f}")
    x0 = 150
    s.text(x0, 132, "Daten je Box", 6.0, bold=True)
    y = s.table(x0, 128, (44, 76), [
        ("Außenmaß", f"{P.BOX_W:.0f} breit × {P.BOX_DEP+6:.0f} tief × {P.BOX_H:.0f} hoch (z {P.BOX_Z0:.0f} … {P.BOX_Z0+P.BOX_H:.0f})"),
        ("Spulen", f"{P.BOX_N} Plätze übereinander, Teilung {P.BOX_PITCH:.0f}; Spule bis Ø 200 × 67 (1 kg)"),
        ("Bestückung", f"Platz 1 – {P.BOX_USED} belegt, Platz {P.BOX_N} vorbereitet (Achse, Durchführung, Sensorplatz)"),
        ("Gehäuse", "Alu-Verbund 3 mm + 10 mm Isolierung innen, Tür Polycarbonat 6 mm mit Dichtung"),
        ("Trocknung", "PTC 100 W + Radiallüfter 50 mm, Umluft von unten nach oben, 45 … 70 °C, Feuchtefühler"),
        ("Schlauchausgang", (f"PC4-M6 je Platz direkt durch die Kammerwand, innen an der Wand hoch zum Halter auf z {P.Z_H:.0f}" if V10 else "PC4-M6 je Platz, Sammler an der türseitigen Kante, dann durch den Pfosten in den Türsturz")),
        ("Schlauch fest", ("T1 … T4 (Spule 1 … 4): " if V10 else "T1 … T4: ") + " / ".join(f"{t_['fest']:.0f}" for t_ in info["tubes"][:4]) + " mm"),
    ], fs=4.2, rh=3.6, bold_first=True)
    x1 = 290
    s.text(x1, 280, "Aufrüsten auf 5 + 5", 6.0, bold=True)
    s.note(x1, 274.5, ([
        "Spulen: Platz 5 ist in beiden Boxen fertig vorbereitet –",
        "Achse einsetzen, Schlauch einstecken.",
        "",
        "Tools 9 und 10 gehen in v9 nicht ohne Umbau: Die",
        "Dockreihe hat 8 Plätze. An zwei weiteren Plätzen",
        "außen (x ± 225) stößt die zurückgesetzte Gelenk-",
        "platte an Turm A / B (im CAD geprüft).",
        "",
        "Ausweg, falls 10 Tools gebraucht werden: Türme",
        "30 mm weiter nach außen (Ausleger 140 statt 110),",
        "Reihe 10 × 50. Kostet etwa 40 mm Breite und",
        "weichere Wagen – noch nicht gerechnet.",
        "",
        "Bis dahin kann Platz 5 als Wechselspule dienen:",
        "gleiche Farbe vorgetrocknet, Schlauch umstecken.",
    ] if V9 else [
        "Spulen: Platz 5 ist in beiden Boxen fertig vorbereitet –",
        "Achse einsetzen, Schlauch einstecken.",
        "",
        "Docks: Die Reihe hat 10 Plätze. Platz 1 und 10 sind frei,",
        "Halter und Gassen dafür sind vorhanden. Tool 9 und 10",
        "brauchen nur Dock, Führungsbogen und Schlauch.",
        "",
        "Gerechnet ist alles mit 10 belegten Plätzen",
        "(Reichweite, Armwinkel 68,6° beim Andocken, Schlauch).",
        "Die Hauptplatine hat keinen freien Treiberplatz, braucht",
        "für Tool 9 / 10 aber auch keinen: der Extruder sitzt im",
        "INDX-Kopf. Es kommen nur 2 Laufsensoren dazu.",
    ] if V8 else [
        "Spulen: Platz 5 ist in beiden Boxen fertig vorbereitet –",
        "Achse einsetzen, Schlauch einstecken.",
        "",
        "Tools 9 und 10 brauchen aber auch zwei Dockplätze mehr.",
        "Das geht nicht ohne Umbau der Front:",
        "• Reihe 10 × 50 = 500 breit, Tür und Gassen werden",
        "   100 mm breiter, die schrägen Wände rücken nach außen.",
        "• Arme 660 statt 650 (Reichweite der Enddocks),",
        "   Höhe + 10.",
        "In v8 ist das von Anfang an so ausgelegt.",
        "",
        "Bis dahin kann Platz 5 als Wechselspule dienen:",
        "gleiche Farbe vorgetrocknet, Schlauch umstecken.",
    ]), fs=4.2, lh=3.45)
    s.text(x1, 210, "Spulenwechsel", 6.0, bold=True)
    s.note(x1, 204.5, [
        "Tür der Box öffnet nach außen, Spule von der Achse",
        "ziehen. Die Kammer bleibt zu, der Druck läuft weiter.",
        "Beide Boxen stehen neben der Tür – alles von vorn",
        "erreichbar, die Maschine kann mit den hinteren Seiten",
        "an der Wand stehen.",
    ], fs=4.2, lh=3.45)
    s.save(pdf, os.path.join(OUT, f"{VAR}_blatt6.png"))

def sheet7(pdf):
    s = Sheet("Rahmen", "D5X-706", "1 : 8 / 1 : 12", 7, "Bosch-Profile 40 × 40 / 40 × 80, Zuschnittliste")
    parts, info = B("ref"); FR = lambda p: p["grp"] in ("rahmen", "ring", "turm", "anker", "rollen") and not p["name"].startswith(("Schiene", "Bodenplatte"))
    k = 1 / 8.0
    t = View4(s, (20 + 570 * k, 125 + 640 * k), k, "top", "Rahmen von oben (Schnitt z 520)   1 : 8", (16, 280)); t.render(parts, (-570, 570, -640, 510), FR, clip=520.0)
    Hm = P.hexagon(22.0)
    for i in range(6): t.label(tuple(Hm[i] * 1.09) + (500.0,), f"P{i+1}", 4.6, bold=True)
    for i, nm in enumerate(bom7.FN):
        c, n, tt, ln = P.face_frame(i, 22.0); t.label(tuple(c - n * 34) + (500.0,), f"{ln-56:.0f}", 4.2, color="#1F4E79")
    for nm, ang in (("A", 210.0), ("B", 330.0), ("C", 90.0)): t.label(tuple(P.U(ang) * 335) + (500.0,), f"Turm {nm}", 4.2)
    k2 = 1 / 12.0
    f = View4(s, (360, 42 + 460 * k2), k2, "front", "Rahmen von vorn   1 : 12", (312, 214)); f.render(parts, (-570, 570, -460, 1520), FR)
    for z in P.RING_Z + (1000.0,): level(f, (xl - 30, 0, z), -5, f"Ring z {z:.0f}")
    level(f, (xl - 30, 0, P.Z_TOP - 20), -5, f"Kopfring z {P.Z_TOP-20:.0f}"); level(f, (xl - 30, 0, P.Z_BASE + 40), -5, "Grundrahmen 40 × 80")
    x0 = 172
    s.text(x0, 280, "Zuschnittliste Profile (Bosch Rexroth, Nut 10)", 6.0, bold=True)
    rows = [(n, p, f"{ln:.0f}", f"{q}", b) for n, p, ln, q, b in bom7.cutlist()]
    y = s.table(x0, 276, (36, 14, 12, 10, 62), rows, header=("Teil", "Profil", "Länge", "Stück", "Lage"), fs=4.0, rh=3.4, bold_first=True, align=("left", "left", "right", "right", "left"))
    tot = bom7.profile_totals()
    s.note(20, 116, [
        f"Summe 40 × 40: {de(tot['40 × 40']/1000,1)} m, 40 × 80: {de(tot['40 × 80']/1000,1)} m (ohne Verschnitt).",
        ("Die Ringe stoßen stumpf an die Pfosten. Die Ecken haben " + " … ".join(de(v, 1).replace(",0", "") + "°" for v in (lambda A: (min(A), max(A)))([180.0 - ((P.FACES[(i + 1) % 6][0] - P.FACES[i][0]) % 360.0) for i in range(6)])) + ", Würfelverbinder passen dort nicht:" if V9 else
         "Die Ringe stoßen stumpf an die Pfosten. Die Ecken haben 109° … 141°, Würfelverbinder passen dort nicht:"),
        "je Stoß ein Knotenblech 5 mm (gelasert) innen, oben und unten je eine gefräste Eckplatte.",
        "Türme über je 4 Ankerplatten (z −280 / 500 / 1000 / Decke) mit der Wand dahinter verschraubt.",
        "Bodenplatte Alu 10 mm trägt Bettantriebe und Turmfüße; Kammerboden und -decke 20 mm isoliert.",
    ], fs=4.2, lh=3.5)
    s.text(20, 92, "Paneele und Türen", 6.0, bold=True)
    s.table(20, 88, (60, 22, 22, 14), [(n, f"{w}", f"{h}", f"{q}") for n, w, h, q in bom7.panels()], header=("Teil", "Breite", "Höhe", "Stück"), fs=4.0, rh=3.4, bold_first=True, align=("left", "right", "right", "right"))
    s.note(145, 84, ["Paneele: Alu-Verbund 3 mm außen + 20 mm Isolierung (PIR) + Alu 1 mm innen.", "Türen: Rahmen 20 × 20, Doppelscheibe Polycarbonat 2 × 4 mm mit 12 mm Luft.",
                     "Haube oben: 5 Paneele wie die Wände, Deckel Alu-Verbund 3 mm, abnehmbar."], fs=4.2, lh=3.5)
    s.save(pdf, os.path.join(OUT, f"{VAR}_blatt7.png"))

def sheet8(pdf):
    s = Sheet("Nachweise und Vergleich", "D5X-707", "–", 8, "Neigungskarte, Abstände am CAD-Modell, Vergleich " + ("v7 / v8 / v9 / v10" if V10 else "v6 / v7 / v8 / v9" if V9 else "v5 / v6 / v7"))
    mx, my, cw, ch = 20, 266, 11.0, 8.6
    s.text(mx, 280, "Kopfneigung: kleinster erreichbarer Wert über alle Richtungen [°]", 6.2, bold=True)
    TM = SM.get("tilt", {})
    def col(t): return "#F4B6B0" if t < 10 else ("#FCE9A8" if t < 22.5 else "#CDE8C5")
    if TM:
        xs, ys = TM["xs"], TM["ys"]
        for m, (nm, ttl) in enumerate((("unten", "Düse z 0 … 250"), ("oben", "Düse z 300 … 500"))):
            ox = mx + 4 + m * (7 * cw + 14); s.text(ox, my + 2, ttl, 5.0, bold=True)
            for i, x in enumerate(reversed(xs)):
                for j, y in enumerate(reversed(ys)):
                    t = TM[nm][f"{x:.1f},{y:.1f}"]; px, py = ox + j * cw, my - 2 - (i + 1) * ch
                    s.ax.add_patch(Rectangle((px, py), cw, ch, fc=col(t), ec="0.4", lw=0.25, zorder=50)); s.text(px + cw / 2, py + ch / 2, f"{t:g}".replace(".", ","), 4.8, ha="center")
            s.text(ox + 3.5 * cw, my - 2 - 5 * ch - 2.8, "▼ vorn (Tür, Dockreihe)", 4.2, ha="center", color="0.25")
    yy = s.note(mx, my - 2 - 5 * ch - 9, [
        "Raster 7 × 5 über die Druckfläche. Grenzen: Luft zur Dockseite ≥ 8 mm, Armwinkel ≤ 68°, Gelenkkegel 55° / 40°, Wände (Gelenk + 26).",
        (f"Die Docks begrenzen nirgends. In den Ecken begrenzen die Gelenkwinkel der {P.ARM_L:.0f}er-Arme (v8 mit 660er-Armen: überall ≥ 27,5°). Das Bett neigt zusätzlich ± 15°." if V9 else
         f"v6 hatte im vorderen Streifen 0 … 5° und in den hinteren Ecken 7,5°. In {VAR} begrenzt nur noch die Kinematik selbst. Das Bett neigt zusätzlich ± 15°."),
    ], fs=4.4, lh=3.6)
    s.text(mx, yy - 5, "Abstände am CAD-Modell (kleinster Wert je Pose, Grenze 8 mm)", 6.2, bold=True)
    names = dict(ref="Mitte, Düse z 150", unten="Düse auf dem Bett (z 0,3)", oben="Düse z 500", kipp_tuer="vorn Mitte, 30° zur Tür, z 400", kipp_tuer_unten=f"Ecke vorn links, {de(cad7.KV,1)}° zur Tür, z 0", kipp_hinten=f"Ecke hinten rechts, {cad7.KH:.0f}°, z 500",
                 kipp_hl=f"Ecke hinten links, {cad7.KH:.0f}°, z 250", kipp_vr=f"Ecke vorn rechts, {de(cad7.KV,1)}°, z 250", kipp_mitte="Mitte 35° + Bett 12°", ecke_vl="Ecke vorn links, z 0", ecke_hr="Ecke hinten rechts, z 500",
                 dock0="Tool 1 im Dock", dock3="Tool 4 im Dock", dockN=f"Tool {P.N_TOOLS} im Dock", vor_dock3="26 mm vor Dock 4", leer_vor4="leerer Kopf vor Dock 5", leer_rand="leerer Kopf im Randplatz links (Platz 1)", bett_vorn="Bett 15° nach vorn", bett_hinten="Bett 15° nach hinten",
                 bett_links="Bett 15° nach links", bett_schraeg="Bett 15° schräg")
    rows = []
    for p_, v in CL.items():
        mn = v["min"]; rows.append((names.get(p_, p_), de(mn[0], 1), f"{mn[1]} / {mn[2]}".replace("_", " ")[:58], f"{v['theta_max']:.0f}°"))
    half = (len(rows) + 1) // 2
    for c_, blk in enumerate((rows[:half], rows[half:])):
        s.table(mx + c_ * 126, yy - 9, (44, 10, 60, 9), blk, header=("Pose", "min", "zwischen", "θ"), fs=3.7, rh=3.3, align=("left", "right", "left", "right"))
    yb = yy - 9 - (half + 1) * 3.3 - 4
    s.note(mx, yb, ["Werte unter 1 mm bei „Düse auf dem Bett“ sind gewollt (Düse berührt die Druckfläche). Alle anderen Paarungen ≥ 8 mm."], fs=4.2, lh=3.4)
    import importlib.util
    sp_ = importlib.util.spec_from_file_location("konzept6", os.path.join(os.path.dirname(OUT), "..", "v6", "konzept6.py")); K6 = importlib.util.module_from_spec(sp_); sp_.loader.exec_module(K6)
    gy = yb - 46; s.text(mx, yb - 8, "Stellfläche im Vergleich   1 : 20", 6.2, bold=True)
    from v3.dwg3 import View
    g = View(s, (mx + 36, gy - 4), 0.05, "top")
    g.poly([(-654, -441), (479, -441), (479, 439), (-654, 439)], fc="#F0F0F0", ec="k", lw=0.5, hull=False, z=10); g.poly([(479, 30), (589, 30), (589, 390), (479, 390)], fc="#FBE5CC", ec="#B45F06", lw=0.35, hull=False, z=10)
    g.label((0, 0), "v5\n1243 × 880\n1,04 m²", 4.8, bold=True)
    g2 = View(s, (mx + 112, gy - 2), 0.05, "top")
    g2.poly(K6.HO, fc="#F0F0F0", ec="k", lw=0.5, hull=False, z=10); g2.poly(K6.RACK, fc="#DCEFD8", ec="#2E7D32", lw=0.35, hull=False, z=11); g2.poly(K6.EB, fc="#FBE5CC", ec="#B45F06", lw=0.35, hull=False, z=11)
    g2.label((0, 0), "v6\n1106 × 1014\n0,81 m²", 4.8, bold=True)
    g3 = View(s, (mx + 186, gy), 0.05, "top")
    g3.poly(P.HO, fc="#F0F0F0", ec="k", lw=0.5, hull=False, z=10)
    for R_, fc_, ec_ in ((P.BOX_L, "#DCEFD8", "#2E7D32"), (P.BOX_R, "#DCEFD8", "#2E7D32"), (P.EB, "#FBE5CC", "#B45F06"), (P.FL, "#E3EBD8", "#5F7F3F")): g3.poly(R_, fc=fc_, ec=ec_, lw=0.35, hull=False, z=11)
    g3.poly([P.HO[3], P.HO[4], P.HI[4], P.HI[3]], fc="#D6E8F7", ec="#1F4E79", lw=0.4, hull=False, z=12)
    g3.label((0, 0), f"{VAR}\n{P.BB[1]-P.BB[0]:.0f} × {P.BB[3]-P.BB[2]:.0f}\n{de(P.A_ALL)} m²", 4.8, bold=True); g3.label((0, P.BB[2]), "Tür", 4.0, dy=-2.2, color="#1F4E79")
    x0 = 282
    s.text(x0, 280, "Vergleich", 6.2, bold=True)
    V7 = ("1069 × 1105", "1941", "0,97 m²", "≈ 1,17 m³", "650", "27,5 … 30°", "27,5°", "0,30 … 0,67 m", "1,3 … 1,65 m", "2 Boxen vorn", "8", "CAD")
    cur = (f"{P.BB[1]-P.BB[0]:.0f} × {P.BB[3]-P.BB[2]:.0f}", f"{P.HEIGHT:.0f}", f"{de(P.A_ALL)} m²", f"≈ {de(P.A_IN*(P.Z_CEIL-P.Z_FLOOR)/1000,2)} m³", f"{P.ARM_L:.0f}", "22,5 … 30°" if V9 else "27,5 … 30°", "20°" if V9 else "27,5°", FIXT, ("1,6 … 2,3 m" if V10 else "1,3 … 1,7 m"), "2 Boxen vorn", f"{P.N_SLOTS}", "CAD")
    V8T = ("1027 × 1120", "1951", "0,99 m²", "≈ 1,19 m³", "660", "27,5 … 30°", "27,5°", "0,33 … 0,70 m", "1,3 … 1,7 m", "2 Boxen vorn", "10", "CAD")
    lab = ("Über alles B × T", "Höhe", "belegte Fläche", "Kammer", "Arme", "Neigung vorn am Rand", "Neigung hintere Ecken", "Schlauch fest", "Schlauch gesamt", "Filament", "Dockplätze", "Stand")
    v5c = ("1243 × 880", "1858", "1,04 m²", "1,08 m³", "570", "12,5° (unter z 300)", "–", "0", "≈ 1,3 m", "Schrank links", "8", "CAD")
    v6c = ("1106 × 1014", "1863", "0,81 m²", "≈ 0,9 m³", "570", "0 … 5°", "7,5°", "1,1 … 1,5 m", "2,1 … 2,4 m", "2 Trockner h. links", "8", "Konzept")
    V9T = ("1037 × 1089", "1872", "0,95 m²", "≈ 1,09 m³", "570", "22,5 … 30°", "20°", "0,30 … 0,68 m", "1,3 … 1,7 m", "2 Boxen vorn", "8", "CAD")
    if V10: y = s.table(x0, 276, (30, 24, 24, 24, 24), [(l, a_, b_, c_, d_) for l, a_, b_, c_, d_ in zip(lab, V7, V8T, V9T, cur)], header=("", "v7", "v8", "v9", "v10"), fs=3.8, rh=3.6, bold_first=True)
    elif V9: y = s.table(x0, 276, (30, 24, 24, 24, 24), [(l, a_, b_, c_, d_) for l, a_, b_, c_, d_ in zip(lab, v6c, V7, V8T, cur)], header=("", "v6", "v7", "v8", "v9"), fs=3.8, rh=3.6, bold_first=True)
    elif V8: y = s.table(x0, 276, (30, 24, 24, 24, 24), [(l, a_, b_, c_, d_) for l, a_, b_, c_, d_ in zip(lab, v5c, v6c, V7, cur)], header=("", "v5", "v6", "v7", "v8"), fs=3.8, rh=3.6, bold_first=True)
    else: y = s.table(x0, 276, (32, 30, 30, 32), [(l, a_, b_, d_) for l, a_, b_, d_ in zip(lab, v5c, v6c, cur)], header=("", "v5", "v6", "v7"), fs=4.1, rh=3.6, bold_first=True)
    if V10:
        s.text(x0, y - 6, "Was v10 ändert", 6.0, bold=True)
        y = s.note(x0, y - 11.5, [
            f"• Tiefe {P.BB[3]-P.BB[2]:.0f} statt 1089, belegte Fläche {de(P.A_ALL)} statt",
            f"   0,95 m², Kammer ≈ {de(P.A_IN*(P.Z_CEIL-P.Z_FLOOR)/1000,2)} statt 1,09 m³.",
            f"• Schräge Seiten P4–P3 / P5–P6 innen {P.face_frame(5)[3]:.0f} statt 402,",
            f"   Tür {P.HI[4][0]-P.HI[3][0]:.0f} statt 480 breit.",
            "• Schläuche von oben: laufen nie mehr durch die",
            "   Reihe der geparkten Tools.",
            "• Teilewanne klein und auf dem Kammerboden.",
            f"• Breite {P.BB[1]-P.BB[0]:.0f} (v9 1037): E-Box und Abluftfilter",
            "   bestimmen sie, nicht mehr die Trockenboxen.",
            "• Schlauch je Tool länger (bis 2,3 m), mit Stützdraht.",
        ], fs=4.2, lh=3.45)
    elif V9:
        s.text(x0, y - 6, "Was v9 besser macht – und was es kostet", 6.0, bold=True)
        y = s.note(x0, y - 11.5, [
            f"• Höhe {P.HEIGHT:.0f} statt 1951 (− {1951-P.HEIGHT:.0f}): Arme {P.ARM_L:.0f} statt 660,",
            f"   weil die Platte {P.E_OFF:.0f} mm hinter der Düse sitzt.",
            f"• Tiefe {P.BB[3]-P.BB[2]:.0f} statt 1120, Breite {P.BB[1]-P.BB[0]:.0f} statt 1027.",
            "• Keine Trennbleche, keine große Wanne.",
            f"• Kosten: Neigung in den Ecken {de(cad7.KH,0)} / {de(cad7.KV,1)}° statt 27,5°",
            "   (Mitte weiter 35°).",
            f"• Verstärkung im ungünstigsten Punkt {de(KIN.get('amp_max',0),1)} statt 6,7",
            f"   (im Mittel {de(KIN.get('amp_med',0),2)} statt 4,44).",
            "• Nur 8 Dockplätze: Tool 9 / 10 nicht ohne Umbau.",
            f"• Wagen fahren bis z {KIN.get('zc',[0,0])[0]:.0f} herunter (v8: 665).",
        ], fs=4.2, lh=3.45)
    elif V8:
        s.text(x0, y - 6, "Was v8 besser macht – und was es kostet", 6.0, bold=True)
        y = s.note(x0, y - 11.5, [
            f"• Hülle {xr-xl:.0f} statt 1069 breit, über alles {P.BB[1]-P.BB[0]:.0f} statt 1069 –",
            "   obwohl die Dockreihe jetzt 10 Plätze hat.",
            "• Aufrüsten auf 5 + 5 Tools ohne Umbau des Rahmens.",
            "• Kopfplatte: die 3 Turmköpfe hängen an einer Scheibe.",
            "• Abstreifer, Abfallschacht, Offset-Sensor, Umluftfilter.",
            "• Kosten: Arme 660 (Höhe + 10), Armwinkel beim",
            "   Andocken 68,6° statt 66,5°; Fläche praktisch gleich.",
            "• Die Form ist kein gleichmäßiges Sechseck mehr:",
            "   hinten 605 breit, Seitenwände fast parallel.",
        ], fs=4.2, lh=3.45)
    else:
        s.text(x0, y - 6, "Was v7 kostet", 6.0, bold=True)
        y = s.note(x0, y - 11.5, [
            "• Freie Neigung vorn braucht 90 mm mehr Abstand der Dockreihe",
            "   und 80 mm längere Arme: Tiefe + 91, Höhe + 78 gegenüber v6.",
            "• Freie Neigung in den hinteren Ecken: Seitenwände + 56.",
            "• Die Maschine ist damit nicht kleiner als v6, sondern in der",
            f"   Fläche größer ({de(P.A_ALL)} statt 0,81 m²). Schmaler ist sie um 37 mm.",
            "• Längere Arme: Verstärkung 4,40 / 6,57 statt 4,11 / 5,96,",
            "   etwas weicher, mehr bewegte Masse.",
        ], fs=4.2, lh=3.45)
    s.text(x0, y - 4, "Offen", 6.0, bold=True)
    s.note(x0, y - 9.5, [
        "• INDX-Kopf und Werkzeuge sind als Hüllkörper modelliert.",
        "• Infinity Bed: Paketmaß angenommen (Gerät nicht gekauft).",
        "• Trockenbox: Dichtung, Türscharnier, Heizleistung im Detail.",
        "• Ecken des Sechsecks: gefräste Knotenplatten konstruieren.",
        "• Kammerheizung für das größere Volumen nachrechnen.",
    ] + ((["• Schlauchbögen bei geneigtem Kopf und beim Parken", "   (Blatt 5): Berührungen im Modell, am Prototyp prüfen.", "• Türbreite 433: reicht sie für das Bett?"] if V10 else
       ["• Schlauchführung: aktiver Schlauch streift bei tiefer Düse", "   geparkte Tools (Blatt 5) – neu auslegen.", "• Wanne am Bett: Befestigung am Infinity Bed klären."]) if V9 else []), fs=4.2, lh=3.45)
    s.save(pdf, os.path.join(OUT, f"{VAR}_blatt8.png"))

SHEETS = {5: sheet5, 6: sheet6, 7: sheet7, 8: sheet8}
