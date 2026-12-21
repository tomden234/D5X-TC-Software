# Handy-App DTC Control am PC: eigenes Edge-App-Fenster, Inhalt so gross wie auf einem Galaxy S23 Ultra (412 x 915, Tom 20./21.12.).
# EIN Skript fuer alle Wege: Startmenue, Slicer und der Link "Handy-App oeffnen" im Twin (der Twin ruft es ueber
# POST /phantom/app/fenster auf). Die App kommt vom Twin (http://127.0.0.1:8766/dtc/) und ist mit demselben Drucker
# verbunden wie Slicer und Twin.
# - Eigenes Edge-Profil: im Profil des Twin-Fensters blieb das App-Fenster schwarz (Tom 21.12.).
# - --window-size allein reicht bei Windows-Skalierung nicht (Fenster ging mit 1263 x 1386 auf): nach dem Start wird die
#   Innengroesse gemessen, gesetzt und nachgeprueft, erst wenn die Zeichenflaeche der Seite da ist (Toms Korrektur f438e33).
# - Ist das Fenster schon offen, wird es nur nach vorn geholt und wieder auf 412 x 915 gebracht.
$ErrorActionPreference = "SilentlyContinue"
$port = 8766
$url = "http://127.0.0.1:$port/dtc/"
$profil = Join-Path $env:LOCALAPPDATA "DTC5X-App-Fenster"
Add-Type -Namespace DTC -Name App -MemberDefinition @"
[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
[DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern System.IntPtr FindWindow(string c, string t);
[DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern System.IntPtr FindWindowEx(System.IntPtr p, System.IntPtr a, string c, string t);
[DllImport("user32.dll")] public static extern uint GetDpiForWindow(System.IntPtr h);
[DllImport("user32.dll")] public static extern bool GetWindowRect(System.IntPtr h, int[] r);
[DllImport("user32.dll")] public static extern bool SetWindowPos(System.IntPtr h, System.IntPtr a, int x, int y, int w, int n, uint f);
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int c);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);
"@
[void][DTC.App]::SetProcessDPIAware()
function Fenster { [DTC.App]::FindWindow("Chrome_WidgetWin_1", "DTC Control") }
$h = Fenster
if ($h -eq [IntPtr]::Zero) {
    # Twin noch nicht da (z. B. Startmenue vor dem Slicer): starten und bis 40 s warten
    if (-not (Get-NetTCPConnection -State Listen -LocalPort $port)) { & "$PSScriptRoot\klipper_start.ps1" }
    for ($i = 0; $i -lt 40 -and -not (Get-NetTCPConnection -State Listen -LocalPort $port); $i++) { Start-Sleep 1 }
    $edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $edge) { Start-Process $url; exit 0 }      # ohne Edge: im Standard-Browser, ohne feste Groesse
    New-Item -ItemType Directory -Force -Path $profil | Out-Null
    Start-Process $edge -ArgumentList "--app=$url", "--user-data-dir=`"$profil`"", "--no-first-run", "--window-size=430,960"
    for ($i = 0; $i -lt 40 -and ($h = Fenster) -eq [IntPtr]::Zero; $i++) { Start-Sleep -Milliseconds 500 }
    Start-Sleep 2
}
if ($h -eq [IntPtr]::Zero) { exit 1 }
[void][DTC.App]::ShowWindow($h, 9); Start-Sleep -Milliseconds 500; [void][DTC.App]::SetForegroundWindow($h)
# Die Zeichenflaeche entsteht erst, wenn die Seite geladen ist: ohne sie waere die Rechnung falsch
# (Fenster dann 1263 px breit, 21.12.). Also warten, anpassen, nachpruefen.
for ($versuch = 0; $versuch -lt 60; $versuch++) {
    $inhalt = [DTC.App]::FindWindowEx($h, [IntPtr]::Zero, "Chrome_RenderWidgetHostHWND", [NullString]::Value)
    $s = [DTC.App]::GetDpiForWindow($h) / 96
    $a = New-Object int[] 4; $i = New-Object int[] 4
    [void][DTC.App]::GetWindowRect($h, $a); [void][DTC.App]::GetWindowRect($inhalt, $i)
    if ($inhalt -ne [IntPtr]::Zero -and $i[2] -gt $i[0]) {
        if ([math]::Abs($i[2] - $i[0] - 412 * $s) -le 2 -and [math]::Abs($i[3] - $i[1] - 915 * $s) -le 2) { exit 0 }
        $w = $a[2] - $a[0] + [int](412 * $s) - ($i[2] - $i[0])
        $n = $a[3] - $a[1] + [int](915 * $s) - ($i[3] - $i[1])
        [void][DTC.App]::SetWindowPos($h, [IntPtr]::Zero, $a[0], 0, $w, $n, 0x4)   # 0x4: Reihenfolge behalten
    }
    Start-Sleep -Milliseconds 500
}
exit 2
