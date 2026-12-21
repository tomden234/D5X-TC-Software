# Startet die Klipper-Simulation: Linux-VM (echter Klipper, Mainsail) und den Zwilling mit den Kameras.
# Der Slicer ruft das ueber twin_app.ps1 auf, solange die Datei tools\klipper_modus existiert.
# Zurueck zum alten Phantom-Drucker: die Datei tools\klipper_modus loeschen und die VM ausschalten.
$ErrorActionPreference = "SilentlyContinue"
$twin = Split-Path -Parent $PSScriptRoot
$vbox = "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe"
# Firefox-Fenster mit der Klipper-Oberflaeche bei jedem Slicer-Start (nur eine Instanz)
Start-Process powershell.exe -ArgumentList "-NoProfile", "-File", "`"$PSScriptRoot\klipper_fenster.ps1`"" -WindowStyle Hidden
# Waechter: beendet alles wieder, sobald Slicer, Twin und Handy-App zu sind (Tom 20.12.)
Start-Process powershell.exe -ArgumentList "-NoProfile", "-File", "`"$PSScriptRoot\dtc_aufraeumen.ps1`"" -WindowStyle Hidden
# Twin first (Tom 2026-12-20: the twin connects at once): its page shows "Simulation startet" while the VM boots.
# Python wie in twin_app.ps1: D5X_PYTHON, sonst der venv am Laptop, sonst der py-Starter. Frueher fest
# C:\dev\venvs\d5x: fehlte der Ordner (anderer PC), startete der Twin still nicht. Jetzt steht es im Protokoll.
$log = "$PSScriptRoot\klipper_start.log"
$py = @($env:D5X_PYTHON, "C:\dev\venvs\d5x\Scripts\python.exe") | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not (Get-NetTCPConnection -State Listen -LocalPort 8766)) {
    if ($py) { Start-Process -FilePath $py -ArgumentList "-m", "d5x_soak.klipper_view", "--port", "8766" -WorkingDirectory $twin -WindowStyle Hidden }
    else { Start-Process -FilePath "py" -ArgumentList "-3", "-m", "d5x_soak.klipper_view", "--port", "8766" -WorkingDirectory $twin -WindowStyle Hidden; $py = "py -3" }
    Add-Content -Path $log -Value ("{0:HH:mm:ss} Twin-Server gestartet mit {1}" -f (Get-Date), $py)
    $twinNeu = $true
}
if (-not (& $vbox list runningvms | Select-String '"d5x-klipper-sim"')) {
    Set-Content -Path "$PSScriptRoot\.sim_startet" -Value (Get-Date -Format o)
    & $vbox startvm d5x-klipper-sim --type headless | Out-Null
}
# erst nach dem VM-Start: kurz pruefen, ob der Twin-Server wirklich lauscht, und ins Protokoll schreiben
if ($twinNeu) {
    for ($i = 0; $i -lt 30 -and -not (Get-NetTCPConnection -State Listen -LocalPort 8766); $i++) { Start-Sleep 1 }
    Add-Content -Path $log -Value ("{0:HH:mm:ss} Port 8766 {1}" -f (Get-Date), $(if (Get-NetTCPConnection -State Listen -LocalPort 8766) { "offen" } else { "nach 30 s noch zu: Python/venv pruefen" }))
}
