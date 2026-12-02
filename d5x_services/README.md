# d5x_services – Python-Dienste von D5XSlicer

Platz für die Python-Dienste des D5X-TC-Forks, zum Beispiel den lokalen Segmentierungsdienst
für die KI-Teileerkennung (AP5, Schnittstelle I2 `POST /segment`) und Hilfsdienste für die
Druckerzentrale (AP2).

Stand AP5: `segment/` – Segmentierungsdienst und Plugin „D5X Teile erkennen“ (KI-Teileerkennung,
Schnittstelle I2, siehe `segment/README.md`). Die Dienste sind nicht Teil des CMake-Builds.

## Regeln
- Ein Unterordner pro Dienst (`d5x_services/<dienst>/`) mit eigenem `README.md`,
  `pyproject.toml` (oder `requirements.txt`) und Tests (`pytest`).
- Lizenz AGPL-3.0; Abhängigkeiten nur mit AGPL-kompatibler Lizenz.
- Laut Entscheidung G4 (`ANTWORTEN.md`) läuft die KI-Teileerkennung lokal und eingebaut im Slicer,
  ohne zusätzliches Programm für Tom. Ein Dienst hier muss deshalb vom Slicer selbst gestartet und
  beendet werden (und mit ausgeliefert werden). Orca bringt dafür bereits eine eingebettete
  Python-Laufzeit für Plugins mit (`src/slic3r/plugin/`, Paketinstallation über `uv`); ob die
  Dienste diese nutzen, entscheidet AP5.
- Dienste, die den Drucker bewegen können, brauchen einen Trockenlauf-Modus und konservative Grenzen.
