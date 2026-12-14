# Setzt die Klipper-Simulation sauber zurueck (Klipper und beide virtuellen Platinen zusammen, dann Kameradienst).
# Hilft bei: Fuehler steht, "Tower did not reach end stop", haengendem Druck. Dauert etwa 1 Minute.
$ErrorActionPreference = "SilentlyContinue"
$vm = "C:\dev\vm\d5x-klipper-vm"
$ssh = "ssh"
Push-Location $vm
& $ssh -F ssh_config -o ConnectTimeout=20 default "sudo systemctl stop klipper; sudo systemctl restart sim-mcu-kraken sim-mcu-octopus; sleep 3; sudo systemctl start klipper"
Pop-Location
$ok = $false
for ($i = 0; $i -lt 40 -and -not $ok; $i++) {
    Start-Sleep 3
    try { $ok = (Invoke-RestMethod "http://127.0.0.1:7125/server/info" -TimeoutSec 4).result.klippy_state -eq "ready" } catch {}
}
if ($ok) { "Simulation bereit." } else { "Klipper meldet sich nicht, bitte tools\klipper_start.ps1 starten." }
