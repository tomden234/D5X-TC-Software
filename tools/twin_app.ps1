# D5X Twin als App: startet den Phantom-Drucker (falls er nicht schon laeuft) unsichtbar im Hintergrund und
# oeffnet die Live-Ansicht in einem eigenen Edge-App-Fenster. Nur Simulation, nur 127.0.0.1.
# -NurDienst: nur den Phantom-Drucker starten, kein Fenster (Autostart bei der Anmeldung).
param([switch]$NurDienst)
$ErrorActionPreference = "SilentlyContinue"
$twin = Split-Path -Parent $PSScriptRoot
$py = if ($env:D5X_PYTHON) { $env:D5X_PYTHON -replace 'python\.exe$', 'pythonw.exe' } else { "C:\dev\venvs\d5x\Scripts\pythonw.exe" }
$url = "http://127.0.0.1:7125/"
function Test-Phantom { try { (Invoke-WebRequest "$($url)server/info" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false } }
# Klipper-Modus: statt des Phantom-Druckers die Klipper-VM und die Live-Ansicht starten (nur wenn der Slicer fragt,
# nicht bei der Anmeldung: die VM belegt 4 GB Speicher).
if (Test-Path "$PSScriptRoot\klipper_modus") {
    $parent = (Get-CimInstance Win32_Process -Filter "ProcessId=$PID").ParentProcessId
    if ($NurDienst -and (Get-Process -Id $parent).Name -ne "orca-slicer") { exit 0 }
    & "$PSScriptRoot\klipper_start.ps1"
    if (-not $NurDienst) { Start-Process "http://127.0.0.1:7125/" }
    exit 0
}
if (-not (Test-Phantom)) {
    Start-Process -FilePath $py -ArgumentList "-m", "d5x_soak", "phantom" -WorkingDirectory $twin -WindowStyle Hidden
    for ($i = 0; $i -lt 60 -and -not (Test-Phantom); $i++) { Start-Sleep -Milliseconds 500 }
}
if ($NurDienst) { exit 0 }
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($edge) { Start-Process $edge -ArgumentList "--app=$url", "--window-size=1500,900" } else { Start-Process $url }
