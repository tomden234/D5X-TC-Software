"""DTC (5X) Fehlererkennung: Bewerter für den Drucker (Mini-PC), nur numpy + Pillow, ohne torch.

    python bewerten.py arbeit\\export --bild K1_000120.jpg [--maske "x0,y0,x1,y1; ..."]
    python bewerten.py arbeit\\export --server --port 3334 --mask-k1 "..." --mask-k2 "..."

--server: gleiche Schnittstelle wie die Obico-ML-API, damit die Moonraker-Komponente d5x_fehler mit
backend d5x unverändert arbeitet: GET /p/?img=<Schnappschuss-URL>[&cam=K1]
-> {"detections": [[klasse, wahrscheinlichkeit, []]]}  (leere Box: schon ausgeblendet, nicht erneut filtern).
Ausblendzonen werden VOR dem Modell geschwärzt. Nur 127.0.0.1, ein Bild nach dem anderen (geringe Last).
"""
import argparse
import io
import json
import sys
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np

from export import numpy_vorwaerts


def lade(ordner):
    ordner = Path(ordner)
    gew = dict(np.load(ordner / "modell.npz"))
    info = json.loads((ordner / "modell.json").read_text(encoding="utf-8"))
    return gew, info


def masken(text):
    out = []
    for t in (text or "").split(";"):
        if t.strip():
            v = [float(x) for x in t.split(",")]
            if len(v) != 4:
                raise ValueError("Ausblendzone: vier Werte")
            out.append(tuple(v))
    return out


def bewerte_bild(gew, info, bild_bytes_oder_pfad, maske=()):
    """-> (klasse, wahrscheinlichkeit der Klasse, score = 1 - P(ok))."""
    from PIL import Image
    g = info["groesse"]
    quelle = io.BytesIO(bild_bytes_oder_pfad) if isinstance(bild_bytes_oder_pfad, (bytes, bytearray)) else bild_bytes_oder_pfad
    with Image.open(quelle) as im:
        a = np.asarray(im.convert("RGB").resize((g, g), Image.BILINEAR), np.float32) / 255.0
    a = a.copy()
    for x0, y0, x1, y1 in maske:
        a[int(y0 * g):int(round(y1 * g)), int(x0 * g):int(round(x1 * g))] = 0.0
    x = (a.transpose(2, 0, 1) - np.array(info["mittel"], np.float32)[:, None, None]) / np.array(info["streuung"], np.float32)[:, None, None]
    p = numpy_vorwaerts(gew, x[None])[0]
    k = int(np.argmax(p))
    ok = info["klassen"].index("ok")
    return info["klassen"][k], float(p[k]), float(1 - p[ok])


def antwort(gew, info, bild, maske):
    kl, pk, score = bewerte_bild(gew, info, bild, maske)
    if kl == "ok":
        return {"detections": []} if score < 0.05 else {"detections": [["fehler", round(score, 3), []]]}
    return {"detections": [[kl, round(score, 3), []]]}


def baue_server(gew, info, port, mj):
    """-> HTTPServer auf 127.0.0.1:port (0 = freier Port), noch nicht gestartet."""
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(u.query)
            if u.path.rstrip("/") != "/p" or "img" not in q:
                self.send_response(404)
                self.end_headers()
                return
            try:
                with urllib.request.urlopen(q["img"][0], timeout=5) as r:
                    data = r.read()
                cam = (q.get("cam", [""])[0] or ("K2" if "webcam2" in q["img"][0] else "K1")).upper()
                body = json.dumps(antwort(gew, info, data, mj.get(cam, []))).encode()
                self.send_response(200)
            except Exception as e:                       # noqa: BLE001 - Kamera weg: 502, Klipper sieht "offline"
                body = json.dumps({"fehler": str(e)[:100]}).encode()
                self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    return HTTPServer(("127.0.0.1", port), H)


def server(gew, info, port, mj):
    s = baue_server(gew, info, port, mj)
    print(f"Bewerter läuft auf http://127.0.0.1:{s.server_address[1]}/p/?img=...  (Strg+C beendet)", flush=True)
    s.serve_forever()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export_ordner")
    ap.add_argument("--bild")
    ap.add_argument("--maske", default="")
    ap.add_argument("--server", action="store_true")
    ap.add_argument("--port", type=int, default=3334)
    ap.add_argument("--mask-k1", default="")
    ap.add_argument("--mask-k2", default="")
    a = ap.parse_args(argv)
    gew, info = lade(a.export_ordner)
    if a.server:
        server(gew, info, a.port, {"K1": masken(a.mask_k1), "K2": masken(a.mask_k2)})
        return 0
    if not a.bild:
        ap.error("--bild oder --server")
    kl, pk, score = bewerte_bild(gew, info, a.bild, masken(a.maske))
    print(json.dumps(dict(klasse=kl, wahrscheinlichkeit=round(pk, 3), score=round(score, 3))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
