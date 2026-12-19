# Simulations-VM auf einem anderen PC aufbauen

Nur nötig, um Twin und Klipper-Code zu testen. Für den Slicer und den Nachrichtenweg nicht.
**In einer frischen VM nicht getestet.** Am 19.12. hat Hendriks Claude `setup.sh` in einem Ubuntu-24.04-Container ohne systemd nachgebaut (siehe `ohne_systemd/`); dabei gefundene Lücken (`-lm`, `head_hull_v15.json`, cffi, Spätgrenze der virtuellen Platine) sind in `setup.sh` behoben. Downloads und Installationen nur mit Hendriks Ja.

1. VirtualBox und Vagrant installieren.
2. Arbeitsordner anlegen, `werkzeuge/vm/Vagrantfile` und `werkzeuge/vm/kalico.tgz` sowie den Inhalt von `uebergabe/vm/` hineinkopieren.
3. Im Vagrantfile unter `config.vm.box = ...` ergänzen (öffentliche Box eines Dritten, ca. mehrere GB):
   `config.vm.box_url = "https://hel1.your-objectstorage.com/kraeml-bayern/ubuntu-2404-desktop/metadata.json"`
4. `vagrant up`, dann `vagrant ssh-config > ssh_config`.
5. `scp -F ssh_config -r . default:setup` und `vagrant ssh -c "sed -i 's/\r$//' setup/setup.sh && bash setup/setup.sh"`.
6. Prüfen: http://127.0.0.1:7125 (DTC-Oberfläche), http://127.0.0.1:8110 (Mainsail).
7. Twin: Zweig `twin`, Python-Umgebung `C:\dev\venvs\d5x`, Start mit `tools\klipper_start.ps1`.

Fehlt bewusst: `dtc-watch/model.onnx` (Fehlererkennung, ca. 200 MB, zu groß für GitHub). Ohne die Datei läuft `dtc-watch` vermutlich nicht: `sudo systemctl disable --now dtc-watch`, oder die Datei bei Tom anfragen.

## Bestehende VM reparieren (19.12.)
`reparatur_1912.sh` (Kopf der Datei lesen): cffi 1.17.1, virtuelle Platine neu bauen, `/instant/heat`, Dienste neu starten. Im Nachbau geprüft, in Toms VM noch nicht gelaufen.
