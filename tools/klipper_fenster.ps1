# Oeffnet ein Firefox-Fenster mit der DTC-Oberflaeche. Wann, stellt man dort unter "Einstellungen" ein:
# "druck" (Standard): sobald ein Druck beginnt, "immer": bei jedem Slicer-Start, "nie".
# Laeuft unsichtbar weiter (von klipper_start.ps1 gestartet) und endet, wenn tools\klipper_modus fehlt.
$ErrorActionPreference = "SilentlyContinue"
$neu = $false
$mutex = New-Object System.Threading.Mutex($true, "DTC-Klipper-Fenster", [ref]$neu)
if (-not $neu) { exit 0 }   # laeuft schon
$url = "http://127.0.0.1:7125/"
$firefox = @("$env:LOCALAPPDATA\Mozilla Firefox\firefox.exe", "$env:ProgramFiles\Mozilla Firefox\firefox.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
function Get-Moonraker($pfad) { try { (Invoke-RestMethod "$url$pfad" -TimeoutSec 3 -ErrorAction Stop).result } catch { $null } }

# Vorhandenes Fenster suchen (Titel enthaelt $teil) und nach vorne holen; $true, wenn gefunden (Tom: kein zweites Fenster)
Add-Type -Namespace DTC -Name Win -MemberDefinition @"
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int c);
[DllImport("user32.dll")] public static extern bool IsWindowVisible(System.IntPtr h);
[DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(System.IntPtr h, System.Text.StringBuilder s, int n);
public delegate bool EnumProc(System.IntPtr h, System.IntPtr l);
[DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, System.IntPtr l);
"@
function Show-Vorhanden($teil) {
    $script:treffer = [IntPtr]::Zero
    [DTC.Win]::EnumWindows({ param($h, $l) if ([DTC.Win]::IsWindowVisible($h)) { $sb = New-Object System.Text.StringBuilder 512; [void][DTC.Win]::GetWindowText($h, $sb, 512)
        if ($sb.ToString() -like "*$teil*") { $script:treffer = $h; return $false } }; return $true }, [IntPtr]::Zero) | Out-Null
    if ($script:treffer -ne [IntPtr]::Zero) { [void][DTC.Win]::ShowWindow($script:treffer, 9); [void][DTC.Win]::SetForegroundWindow($script:treffer); return $true }
    return $false
}
# hoechstens ein Fenster je Sitzung; ist die DTC-Seite schon offen, nur nach vorne holen
function Open-Fenster {
    if (Show-Vorhanden "DTC (5X)") { return }
    if ($script:offen) { return }
    $script:offen = $true
    if ($firefox) { Start-Process $firefox -ArgumentList "-new-window", $url } else { Start-Process $url }
}
$lief = $false; $druckt = $null; $offen = $false
while (Test-Path "$PSScriptRoot\klipper_modus") {
    $laeuft = [bool](Get-Process -Name orca-slicer)
    $status = Get-Moonraker "printer/objects/query?print_stats"
    if ($status) {
        $jetzt = $status.status.print_stats.state -eq "printing"
        $wahl = (Get-Moonraker "server/database/item?namespace=dtc&key=settings").value.window
        if (-not $wahl) { $wahl = "druck" }
        if ($wahl -eq "immer" -and $laeuft -and -not $lief) { Open-Fenster }
        # $druckt ist beim ersten Durchlauf leer: dann zaehlt ein schon laufender Druck, wenn der Slicer offen ist
        if ($wahl -eq "druck" -and $jetzt -and $druckt -ne $true -and $laeuft) { Open-Fenster }
        $druckt = $jetzt
        $lief = $laeuft
    }
    Start-Sleep -Seconds 3
}
