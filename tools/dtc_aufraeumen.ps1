# Beim Schliessen alles beenden (Tom 20.12.): Laeuft unsichtbar neben der Simulation (von klipper_start.ps1 gestartet).
# Sind Slicer, Twin-Fenster und Handy-App-Fenster alle zu (15 s lang), endet alles, was fuer sie gestartet wurde:
# Twin-Server (Port 8766) samt Kamera-Renderer (Edge ohne Fenster), klipper_fenster.ps1, das Firefox-Fenster der
# Klipper-Oberflaeche wird NICHT geschlossen (das hat der Nutzer selbst offen), die Sim-VM wird sauber ausgeschaltet.
# Beim naechsten Oeffnen startet klipper_start.ps1 alles wieder. Protokoll: tools\dtc_aufraeumen.log (vorher/nachher).
$ErrorActionPreference = "SilentlyContinue"
$neu = $false
$mutex = New-Object System.Threading.Mutex($true, "DTC-Aufraeumen", [ref]$neu)
if (-not $neu) { exit 0 }   # laeuft schon
$log = "$PSScriptRoot\dtc_aufraeumen.log"
$vbox = "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe"
function Log($t) { Add-Content -Path $log -Value ("{0:HH:mm:ss} {1}" -f (Get-Date), $t) }
function Offen {
    if (Get-Process -Name "orca-slicer", "D5XSlicer", "d5x-slicer" -ErrorAction SilentlyContinue) { return $true }
    $edge = Get-CimInstance Win32_Process -Filter "Name='msedge.exe' OR Name='chrome.exe'" | Where-Object {
        $_.CommandLine -match "DTC5X-Twin-Fenster|DTC5X-App-Fenster|handy-app-edge" -and $_.CommandLine -notmatch "--type=" }
    return [bool]$edge
}
function Liste {
    $p = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "klipper_view|kamera-renderer|klipper_fenster\.ps1|VBoxHeadless|dtc_watch" }
    ($p | ForEach-Object { "{0} {1}" -f $_.ProcessId, $_.Name }) -join ", "
}
# erst warten, bis eines der drei Programme offen war (sonst wuerde der Start selbst gleich wieder beendet)
# Tom 21.12.: der Twin-Server lief 2 Minuten nach dem Slicer-Start nicht mehr. Frueher ging es nach 120 s auch ohne
# offenes Programm weiter und beendete 15 s spaeter alles. Jetzt: war in 120 s nichts offen, endet nur der Waechter.
$warOffen = $false
for ($i = 0; $i -lt 120; $i++) { if (Offen) { $warOffen = $true; break }; Start-Sleep 1 }
if (-not $warOffen) { Log "In 120 s kein Slicer/Twin/Handy-App-Fenster erkannt: Waechter endet, nichts beendet. $(Liste)"; $mutex.ReleaseMutex(); exit 0 }
$zu = 0
while ($true) {
    Start-Sleep 5
    if (Offen) { $zu = 0; continue }
    $zu += 5
    if ($zu -lt 15) { continue }
    Log "Slicer, Twin und Handy-App zu. Vorher: $(Liste)"
    # Twin-Server und alles, was er gestartet hat (Kamera-Renderer)
    $tw = (Get-NetTCPConnection -State Listen -LocalPort 8766).OwningProcess | Select-Object -Unique
    foreach ($id in $tw) { & taskkill /PID $id /T /F | Out-Null }
    Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "kamera-renderer|klipper_fenster\.ps1" } |
        ForEach-Object { & taskkill /PID $_.ProcessId /T /F | Out-Null }
    # Sim-VM sauber herunterfahren (ACPI), nach 60 s hart ausschalten
    if (& $vbox list runningvms | Select-String '"d5x-klipper-sim"') {
        & $vbox controlvm d5x-klipper-sim acpipowerbutton | Out-Null
        for ($i = 0; $i -lt 60 -and (& $vbox list runningvms | Select-String '"d5x-klipper-sim"'); $i++) { Start-Sleep 1 }
        if (& $vbox list runningvms | Select-String '"d5x-klipper-sim"') { & $vbox controlvm d5x-klipper-sim poweroff | Out-Null; Log "VM hart ausgeschaltet" }
    }
    Start-Sleep 3
    $frei = -not (Get-NetTCPConnection -State Listen -LocalPort 8766)
    Log "Nachher: $(Liste) | Port 8766 frei: $frei"
    break
}
$mutex.ReleaseMutex()
