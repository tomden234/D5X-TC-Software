# d5x_services/printer_hub – Moonraker-Mock und Tests der Druckerzentrale (AP2)

Lizenz AGPL-3.0. Kein Teil des CMake-Builds. Python 3.12, venv `C:\dev\venvs\d5x` (fastapi, uvicorn,
websockets, httpx, Pillow, pytest; für die Integrationstests zusätzlich `d5x_twin` aus dem Digital Twin).

| Datei | Inhalt |
| --- | --- |
| `d5x_moonraker_mock.py` | Moonraker/Klipper-Attrappe des D5X-TC (nur 127.0.0.1): REST, WebSocket, Datei-Upload, Druckstart, Webcam-Liste mit Testbildern (MJPEG), AP9-Verhalten (`d5x_kinematics`, 8 Positionswerte, Trockenlauf ignoriert Heizen, Kammer ≤ 55 °C, `SAVE_VARIABLE`, `T0…T7`), Fehlerfälle über `POST /mock/control` (Verzögerung, Klipper-Zustand, Trockenlauf, Heizung, Position). Eigene Kopie für AP2, der Mock im Twin (`d5x_twin.moonraker_mock`) bleibt unverändert. |
| `tests/test_mock.py` | Tests des Mocks selbst |
| `tests/test_integration.py` | C++-Kern (`d5x_hub_cli`) gegen Mock und echten Twin-Dienst: Status, Kameras, WebSocket, offline/Timeout, alle Ablehnungen (nichts wird gesendet), Dock-Ablauf T3, ganzer Anteach-Ablauf (12 Punkte, `slow`), Druckauftrag |

```powershell
cd C:\dev\wt\ap2\d5x_services\printer_hub
$env:PYTHONDONTWRITEBYTECODE=1
C:\dev\venvs\d5x\Scripts\python.exe -m pytest tests -p no:cacheprovider            # alles (ca. 5 min)
C:\dev\venvs\d5x\Scripts\python.exe -m pytest tests -p no:cacheprovider -m "not slow"
# Mock von Hand (z. B. für die Oberfläche):
C:\dev\venvs\d5x\Scripts\python.exe d5x_moonraker_mock.py --port 7125 --time-scale 10
```
`d5x_hub_cli.exe` wird unter `build\src\d5x\printer_hub\Release\` gesucht, sonst `D5X_HUB_CLI=<Pfad>` setzen.
Siehe `docs/d5x/DRUCKERZENTRALE.md`.
