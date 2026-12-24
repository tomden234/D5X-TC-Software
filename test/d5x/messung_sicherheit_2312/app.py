"""Ganzer Ablauf in der Oberfläche: python app.py [Bildordner]

Startet die Klipper-Simulation (Schutzfunktionen wie am Drucker, siehe messen.py), Moonraker und einen Webserver und lässt
app_test.js alle 7 Tests im Browser durchklicken. Braucht zusätzlich moonraker (MOONRAKER=<Programm>), nginx, node mit
playwright (NODE_PATH). Ergebnis: Blatt und Bilder im Bildordner."""

import os
import pathlib
import shutil
import subprocess
import sys
import time

HIER = pathlib.Path(__file__).parent
sys.path[:0] = [str(HIER.parent / "messung_weiterdrucken_2212"), str(HIER)]
os.environ["SIM_LAUF"] = "app"
import sim  # noqa: E402
from messen import ECHT  # noqa: E402

UI = HIER.parents[2] / "deploy/d5x/ui"
MOON = os.environ.get("MOONRAKER", "/home/user/mrenv/bin/moonraker")
BILDER = pathlib.Path(
    sys.argv[1] if len(sys.argv) > 1 else HIER / "bilder"
).resolve()

NGINX = """
daemon off; pid %(d)s/nginx.pid; error_log %(d)s/nginx.log;
events {}
http { include /etc/nginx/mime.types; access_log off; client_body_temp_path %(d)s;
 server { listen 127.0.0.1:8088; root %(ui)s; index index.html;
  location ~ ^/(printer|api|access|machine|server)/ { proxy_pass http://127.0.0.1:7135; proxy_read_timeout 600; } } }
"""
MOONRAKER = """
[server]
host: 127.0.0.1
port: 7135
klippy_uds_address: %s
[authorization]
trusted_clients:
    127.0.0.0/8
[machine]
provider: none
validate_service: False
[history]
"""


def main():
    sim.setup()
    data = sim.HOME / "printer_data"
    with open(data / "config/printer.cfg", "a") as f:
        f.write(ECHT)
    (data / "config/moonraker.conf").write_text(MOONRAKER % sim.SOCK)
    (sim.HOME / "nginx.conf").write_text(NGINX % {"d": sim.HOME, "ui": UI})
    shutil.rmtree(BILDER, ignore_errors=True)
    BILDER.mkdir(parents=True)
    extra = []
    sim.start()
    try:
        extra.append(
            subprocess.Popen(
                [MOON, "-d", str(data)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        )
        extra.append(
            subprocess.Popen(["nginx", "-c", str(sim.HOME / "nginx.conf")])
        )
        time.sleep(4)
        return subprocess.run(
            [
                "node",
                str(HIER / os.environ.get("APP_TEST", "app_test.js")),
                str(BILDER),
            ],
            timeout=280,
        ).returncode
    finally:
        for p in extra:
            p.terminate()
        sim.kill()


if __name__ == "__main__":
    sys.exit(main())
