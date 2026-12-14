# Startet die Klipper-Simulation: Linux-VM (echter Klipper, Mainsail) und den Zwilling mit den Kameras.
# Der Slicer ruft das ueber twin_app.ps1 auf, solange die Datei tools\klipper_modus existiert.
# Zurueck zum alten Phantom-Drucker: die Datei tools\klipper_modus loeschen und die VM ausschalten.
$ErrorActionPreference = "SilentlyContinue"
$twin = Split-Path -Parent $PSScriptRoot
$vbox = "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe"
# Firefox-Fenster mit der Klipper-Oberflaeche bei jedem Slicer-Start (nur eine Instanz)
Start-Process powershell.exe -ArgumentList "-NoProfile", "-File", "`"$PSScriptRoot\klipper_fenster.ps1`"" -WindowStyle Hidden
if (-not (& $vbox list runningvms | Select-String '"d5x-klipper-sim"')) {
    & $vbox startvm d5x-klipper-sim --type headless | Out-Null
}
if (-not (Get-NetTCPConnection -State Listen -LocalPort 8766)) {
    Start-Process -FilePath "C:\dev\venvs\d5x\Scripts\python.exe" -ArgumentList "-m", "d5x_soak.klipper_view", "--port", "8766" -WorkingDirectory $twin -WindowStyle Hidden
}
