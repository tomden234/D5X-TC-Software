# Simulation ohne VM und ohne systemd (Linux, z. B. Container)

So lief der Nachbau am 19.12.2026 (Ubuntu 24.04, 4 Kerne, root). Die Pfade in den Skripten zeigen auf
`/home/user/sim` (Inhalt wie `/home/vagrant` in der VM) und `/home/user/simrun`; für einen anderen Ort anpassen.

- `start.sh`: beide virtuellen Platinen, Klipper, Moonraker, Watcher, nginx (Port 80 = Druckeradresse, wie Port 7125 am Windows-PC).
- `klippy_loop.sh`: startet Klipper nach einem Ende wieder (Ersatz für `Restart=always`).
- `neustart.sh`: wie `tools\sim_neustart.ps1`, aber mit Rückmeldung, ob Klipper wieder bereit ist. Die Platinen laufen mit `chrt -r 5` (wie `CPUSchedulingPolicy=rr` in der VM).
- Twin dazu: `python -m d5x_soak.klipper_view --port 8766 --moonraker http://127.0.0.1:80`.

Gemessen im Nachbau: Testdruck `werkzeuge/vm/DTC_Test_Benchy_3Lagen.gcode` läuft bis zum Druckende; Wiedergabe 5/20/50/100× antwortet; Aufheizen überspringen verkürzt den Start von über 3 min auf knapp 2 min.
