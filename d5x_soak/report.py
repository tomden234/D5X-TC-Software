# SPDX-License-Identifier: AGPL-3.0-or-later
"""ZWISCHENBERICHT.md, BERICHT.md, PROTOKOLL.md/.html/.pdf. Everything comes from protokoll.jsonl."""
from __future__ import annotations

import html
import re
import shutil
import subprocess
import time
from collections import Counter
from pathlib import Path

from .store import Store

EDGE = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]
HEAD = ["Zeit", "Auftrag / Seed", "Art", "Signatur", "Ursache", "Wie behoben (Stufe)", "Branch", "Commit", "Test", "Prüfung", "Wiederholt"]
PICS = ("fehlerrate.png", "abweichung.png", "zeitleiste.png")


def clock(z: str) -> str:
    return z[11:19]


def reviews(st: Store) -> dict:
    """Lines 'PRUEFUNG <signatur>: <text>' written by the supervising AI or by Tom."""
    p = st.path("AUFSICHT.md")
    if not p.exists():
        return {}
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^PR(?:UE|Ü)FUNG\s+(\S+?):\s*(.+)$", p.read_text(encoding="utf-8", errors="replace"), re.M)}


def collect(st: Store, run="last") -> dict:
    ev = st.events(run)
    start = next((e for e in ev if e["typ"] == "start"), None)
    end = next((e for e in reversed(ev) if e["typ"] == "ende"), None)
    err = [e for e in ev if e["typ"] == "fehler"]
    rounds = [e for e in ev if e["typ"] == "runde"]
    rv = reviews(st)
    rows = []
    for e in err:
        a = e["aktion"]
        rows.append([e["zeit"][:10] + " " + clock(e["zeit"]), f"{e['auftrag'] or 'Prüfsatz'}" + (f" (Seed {e['seed']}, Runde {e['runde']})" if e["seed"] is not None else ""),
                     e["text"] + (f" [{e['code']}]" if e["code"] else ""), e["signatur"], e["ursache"], f"{a['wie']} (Stufe {a['stufe']})", a["branch"] or "kein Branch",
                     a["commit"] or "-", a["test"] or "-", rv.get(e["signatur"], "offen"), f"ja ({e['anzahl']}.)" if e["wiederholt"] else "nein"])
    dur = ((end or ev[-1])["t"] - start["t"]) / 3600 if start else 0
    sig = Counter(e["signatur"] for e in err)
    fixed = {e["signatur"] for e in err if e["aktion"]["stufe"] == 1 and e["aktion"]["test"] in ("bestanden", "schon vorhanden")}
    return {"start": start, "end": end, "errors": err, "rounds": rounds, "rows": rows, "hours": dur, "sig": sig, "fixed": fixed,
            "inj": [e for e in ev if e["typ"] == "injektion"]}


def summary(d: dict) -> list[tuple[str, str]]:
    r, e = d["rounds"], d["errors"]
    dev = [x["werte"]["deviation_mm"] for x in r if x["werte"].get("deviation_mm") is not None]
    n_rep = sum(x["wiederholt"] for x in e)
    return [("Beginn", d["start"]["zeit"] if d["start"] else "-"), ("Ende", d["end"]["zeit"] if d["end"] else "läuft noch"),
            ("Grund des Endes", d["end"]["grund"] if d["end"] else "-"), ("Dauer", f"{d['hours']:.2f} h"), ("Runden", str(len(r))),
            ("Runden mit Fehler", str(sum(x["fehler"] > 0 for x in r))), ("Fehler gesamt", str(len(e))), ("Verschiedene Signaturen", str(len(d["sig"]))),
            ("Neue Fehler", str(len(e) - n_rep)), ("Wiederholte Fehler", str(n_rep)),
            ("Mit geprüftem Korrekturvorschlag", str(len(d["fixed"]))), ("Offene Signaturen", str(len(d["sig"]) - len(d["fixed"]))),
            ("Fehlerinjektion", f"{100 * min(x['rate'] for x in d['inj']):.0f} % erkannt (schlechtester Wert aus {len(d['inj'])} Prüfungen)" if d["inj"] else "-"),
            ("Größte Abweichung Twin und Firmware-Kinematik", f"{max(dev):.2e} mm" if dev else "-"),
            ("Mittlere Rundenzeit", f"{sum(x['gesamt_s'] for x in r) / len(r):.0f} s" if r else "-"),
            ("Demo-Fehler eingebaut", "ja" if d["start"] and d["start"]["demo"] else "nein")]


def charts(st: Store, d: dict) -> list[str]:
    for p in PICS:
        st.path(p).unlink(missing_ok=True)
    if not d["rounds"]:
        return []
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t0 = d["start"]["t"]
    x = [(r["t"] - t0) / 60 for r in d["rounds"]]
    bad = [r["fehler"] > 0 for r in d["rounds"]]
    rate = [100 * sum(bad[max(0, i - 19):i + 1]) / min(20, i + 1) for i in range(len(bad))]
    dev = [max(r["werte"].get("deviation_mm") or 1e-16, 1e-16) for r in d["rounds"]]
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25, "axes.titlelocation": "left"})
    out = []
    for name, y, lab in (("fehlerrate", rate, "Fehlerrate der letzten 20 Runden in %"), ("abweichung", dev, "Abweichung Twin und Firmware in mm")):
        fig, ax = plt.subplots(figsize=(8, 2.9), dpi=130)
        ax.plot(x, y, color="#1f6f8b", lw=2, marker="o", ms=3)
        ax.set(xlabel="Minuten seit Start", title=lab)
        if name == "abweichung":
            ax.set_yscale("log")
            ax.set_ylim(1e-16, 1)
            ax.axhline(0.00625, color="#b3541e", lw=1.2, ls="--")
            ax.text(x[0], 0.02, "Grenze: ein halber Schritt, 0,00625 mm", color="#b3541e", fontsize=9)
        else:
            ax.set_ylim(0, 105)
        fig.tight_layout()
        fig.savefig(st.path(f"{name}.png"))
        plt.close(fig)
        out.append(f"{name}.png")
    if d["errors"]:
        sig = list(d["sig"])[:25]
        fig, ax = plt.subplots(figsize=(8, 1.2 + 0.32 * len(sig)), dpi=130)
        for e in d["errors"]:
            if e["signatur"] in sig:
                ax.plot((e["t"] - t0) / 60, sig.index(e["signatur"]), "o", color="#b3541e" if e["anzahl"] == 1 else "#999999", ms=7)
        ax.set_yticks(range(len(sig)), [s[:48] for s in sig], fontsize=8)
        ax.set(xlabel="Minuten seit Start", title="Fehler (orange: erstes Auftreten, grau: Wiederholung)")
        ax.set_xlim(left=0)
        ax.set_ylim(len(sig) - 0.5, -0.5)
        fig.tight_layout()
        fig.savefig(st.path("zeitleiste.png"))
        plt.close(fig)
        out.append("zeitleiste.png")
    return out


def md_table(head, rows):
    def esc(s):
        return str(s).replace("|", "/").replace("\n", " ")
    return "\n".join(["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)] + ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows])


def interim(st: Store, cfg: dict) -> None:
    d = collect(st)
    last, first = {}, {}
    for e in d["errors"]:
        first.setdefault(e["signatur"], e)
        last[e["signatur"]] = e
    rows = [[s, n, clock(last[s]["zeit"]), first[s]["aktion"]["wie"]] for s, n in d["sig"].most_common(50)]
    lines = ["# Zwischenbericht Dauerlauf (nur Simulation)", "", md_table(["Größe", "Wert"], summary(d)), "", "## Signaturen", "",
             md_table(["Signatur", "Anzahl", "Letzte Zeit", "Aktion"], rows) if rows else "Bisher keine Fehler.", "",
             "Aufsicht: Prüfnotizen in `AUFSICHT.md`, je Signatur eine Zeile `PRUEFUNG <signatur>: <text>`. Stopp: leere Datei `STOP` anlegen.", ""]
    st.write("ZWISCHENBERICHT.md", "\n".join(lines))


CSS = ("@page{size:A4 landscape;margin:10mm}body{font:10.5pt 'Segoe UI',sans-serif;color:#1c2429;margin:16px}h1{font-size:18pt}h2{font-size:13pt;margin-top:18px}"
       "table{border-collapse:collapse;width:100%}table.k{width:auto}th,td{border-bottom:1px solid #cfd6da;padding:3px 6px;text-align:left;vertical-align:top;"
       "overflow-wrap:anywhere;font-size:8pt}td.n{white-space:nowrap}table.k th,table.k td{font-size:10pt}thead{display:table-header-group}tr{break-inside:avoid}"
       "img{max-width:100%;max-height:150mm;break-inside:avoid;display:block;margin:8px 0}")


def protocol(st: Store) -> dict:
    """PROTOKOLL.md and PROTOKOLL.html from the same data; PDF with Edge (headless, local file)."""
    d = collect(st)
    pics = charts(st, d)
    sm = summary(d)
    note = ("Nur Simulation. Die Branches liegen im privaten Klon repo/ des Arbeitsordners und als Bundle in Software/Backups/. Nichts wurde gemergt. "
            "Auftrag wiederholen: python -m d5x_soak replay --seed S --round R.")
    st.write("PROTOKOLL.md", "\n".join(["# Protokoll Dauerlauf", "", note, "", md_table(["Größe", "Wert"], sm), "", "## Fehler", "",
                                       md_table(HEAD, d["rows"]) if d["rows"] else "Keine Fehler gefunden.", "", "## Diagramme", ""] + [f"![{p}]({p})\n" for p in pics]) + "\n")
    h = html.escape
    body = ["<h1>Protokoll Dauerlauf</h1>", f"<p>{h(note)}</p>", "<table class=k>"] + [f"<tr><th>{h(a)}</th><td>{h(b)}</td></tr>" for a, b in sm] + ["</table><h2>Fehler</h2>"]
    if d["rows"]:
        body += ["<table><thead><tr>" + "".join(f"<th>{h(c)}</th>" for c in HEAD) + "</tr></thead><tbody>"]
        body += ["<tr>" + "".join(f"<td{' class=n' if i in (7, 8, 10) else ''}>{h(str(c))}</td>" for i, c in enumerate(r)) + "</tr>" for r in d["rows"]] + ["</tbody></table>"]
    else:
        body.append("<p>Keine Fehler gefunden.</p>")
    body += ["<h2>Diagramme</h2>"] + [f"<img src='{p}' alt='{p}'>" for p in pics]
    st.write("PROTOKOLL.html", f"<!doctype html><html lang=de><meta charset=utf-8><title>Protokoll Dauerlauf</title><style>{CSS}</style><body>{''.join(body)}</body></html>")
    edge = next((e for e in EDGE if Path(e).exists()), None)
    if edge:
        st.path("PROTOKOLL.pdf").unlink(missing_ok=True)
        try:
            subprocess.run([edge, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={st.path('edge')}", f"--print-to-pdf={st.path('PROTOKOLL.pdf')}",
                            st.path("PROTOKOLL.html").resolve().as_uri()], capture_output=True, timeout=90)
        except subprocess.TimeoutExpired:
            pass
        for _ in range(60):                                # Edge may return before the file is written
            if st.path("PROTOKOLL.pdf").exists() and st.path("PROTOKOLL.pdf").stat().st_size:
                break
            time.sleep(0.5)
        for _ in range(10):                                # Edge helpers need a moment to let go of the profile
            shutil.rmtree(st.path("edge"), ignore_errors=True)
            if not st.path("edge").exists():
                break
            time.sleep(1)
    return d


def final(st: Store, cfg: dict) -> None:
    d = protocol(st)
    interim(st, cfg)
    kinds = Counter(r["kind"] for r in d["rounds"])
    kbad = Counter(r["kind"] for r in d["rounds"] if r["fehler"])
    hrs: dict[int, list] = {}
    for r in d["rounds"]:
        hrs.setdefault(int((r["t"] - d["start"]["t"]) // 3600), []).append(r)
    new = [e for e in d["errors"] if e["anzahl"] == 1]
    L = ["# Bericht Dauerlauf (Morgenbericht)", "", md_table(["Größe", "Wert"], summary(d)), "", "## Je Stunde", "",
         md_table(["Stunde", "Runden", "Runden mit Fehler", "Rundenzeit"],
                  [[h + 1, len(v), sum(r["fehler"] > 0 for r in v), f"{sum(r['gesamt_s'] for r in v) / len(v):.0f} s"] for h, v in hrs.items()]), "",
         "## Je Auftragsart", "", md_table(["Art", "Runden", "mit Fehler"], [[k, n, kbad[k]] for k, n in kinds.most_common()]), "", "## Gefundene Fehler und Vorschläge", ""]
    L += [f"- **{e['signatur']}** ({clock(e['zeit'])}, {d['sig'][e['signatur']]}-mal): {e['text']}. {e['aktion']['wie']}" +
          (f", Branch `{e['aktion']['branch']}`." if e["aktion"]["branch"] else ".") for e in new] or ["Keine."]
    L += ["", "## Offen", "", "Vorschläge prüfen (Claude), über die Übernahme entscheiden (Tom). Es wurde nichts übernommen.", "", "## Diagramme", ""]
    L += [f"![{p}]({p})\n" for p in PICS if st.path(p).exists()]
    st.write("BERICHT.md", "\n".join(L) + "\n")
    if cfg.get("report_dir"):
        out = Path(cfg["report_dir"])
        out.mkdir(parents=True, exist_ok=True)
        for n in ("BERICHT.md", "PROTOKOLL.md", "PROTOKOLL.html", "PROTOKOLL.pdf", "ZWISCHENBERICHT.md", "protokoll.jsonl", *PICS):
            if st.path(n).exists():
                shutil.copy2(st.path(n), out / n)
