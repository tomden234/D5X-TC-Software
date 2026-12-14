# Oeffnet den 3D-Twin als eigenes Fenster (Edge/Chrome im App-Modus, ohne Adressleiste).
# Startet vorher Simulation und Kameradienst, falls sie nicht laufen.
$ErrorActionPreference = "SilentlyContinue"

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
if (Show-Vorhanden "Digitaler Zwilling") { exit 0 }   # Twin schon offen: nur nach vorne holen
& "$PSScriptRoot\klipper_start.ps1"
for ($i = 0; $i -lt 40 -and -not (Get-NetTCPConnection -State Listen -LocalPort 8766); $i++) { Start-Sleep 1 }
$url = "http://127.0.0.1:8766/"
$exe = @("$env:ProgramFiles (x86)\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
         "$env:ProgramFiles\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
$profile = "$env:LOCALAPPDATA\DTC5X-Twin-Fenster"
if ($exe) { Start-Process $exe -ArgumentList "--app=$url", "--user-data-dir=`"$profile`"", "--window-size=1500,900" } else { Start-Process $url }
