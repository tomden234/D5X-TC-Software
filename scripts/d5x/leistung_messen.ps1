# D5XSlicer (DTC) - Leistungsmessung vorher/nachher auf Toms Laptop (Issue 17, 21.12.2026).
# Misst fuer EINE Slicer-exe: Start bis Fenster antwortet, Laden einer Datei, CPU und Speicher im Leerlauf,
# Schliessen bis der Prozess weg ist, uebrig gebliebene Prozesse, zweiter Start direkt danach.
# Nichts wird installiert, nichts geloescht. Ergebnis: <Ausgabe>\messung_<Name>.csv und .txt
#
# Beispiel (einmal alter Stand, einmal neuer Stand, gleiche Datei):
#   powershell -ExecutionPolicy Bypass -File leistung_messen.ps1 -Exe "C:\dev\slicer-alt\orca-slicer.exe" -Datei "C:\modelle\8farben.3mf" -Name vorher
#   powershell -ExecutionPolicy Bypass -File leistung_messen.ps1 -Exe "C:\dev\D5XSlicer\build-d5x\src\Release\orca-slicer.exe" -Datei "C:\modelle\8farben.3mf" -Name nachher
# Hinweis: Laptop am 100-W-Netzteil, Energiemodus wie immer; beide Laeufe unter gleichen Bedingungen.
param(
    [Parameter(Mandatory = $true)][string]$Exe,
    [string]$Datei = "",
    [string]$Name = "messung",
    [string]$Ausgabe = "$env:USERPROFILE\Desktop\d5x_messung",
    [int]$LeerlaufSekunden = 60
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $Ausgabe | Out-Null
$csv = Join-Path $Ausgabe "messung_$Name.csv"
$txt = Join-Path $Ausgabe "messung_$Name.txt"
"zeit_s;phase;cpu_prozent;ram_mb;threads;antwortet" | Set-Content $csv
$kerne = [Environment]::ProcessorCount
$ergebnis = [ordered]@{ name = $Name; exe = $Exe; datei = $Datei; kerne = $kerne }

function Probe($p, $phase, $t0, [ref]$last) {
    $p.Refresh()
    $now = Get-Date
    $cpu = $p.TotalProcessorTime.TotalMilliseconds
    $pct = 0
    if ($last.Value) {
        $dt = ($now - $last.Value.t).TotalMilliseconds
        if ($dt -gt 0) { $pct = [math]::Round(100 * ($cpu - $last.Value.cpu) / $dt / $kerne, 1) }
    }
    $last.Value = @{ t = $now; cpu = $cpu }
    $line = "{0:F1};{1};{2};{3:F0};{4};{5}" -f ($now - $t0).TotalSeconds, $phase, $pct, ($p.WorkingSet64 / 1MB), $p.Threads.Count, $p.Responding
    Add-Content $csv $line
    return $pct
}

function Warte-Fenster($p, $t0, $phase, $grenze) {
    $last = $null
    while ((Get-Date) -lt $t0.AddSeconds($grenze)) {
        Start-Sleep -Milliseconds 500
        if ($p.HasExited) { return -1 }
        Probe $p $phase $t0 ([ref]$last) | Out-Null
        if ($p.MainWindowHandle -ne 0 -and $p.Responding) { return ((Get-Date) - $t0).TotalSeconds }
    }
    return -1
}

function Andere {
    Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match "orca-slicer|D5XSlicer" -or $_.CommandLine -match "twin_app\.ps1|klipper_start\.ps1|d5x_soak|klipper_view"
    } | ForEach-Object { "{0} {1}" -f $_.ProcessId, $_.Name }
}

$ergebnis.vorher_laufend = (Andere) -join ", "

# 1. Start (mit Datei: Start + Laden)
$t0 = Get-Date
if ($Datei) { $p = Start-Process -FilePath $Exe -ArgumentList "`"$Datei`"" -PassThru }
else { $p = Start-Process -FilePath $Exe -PassThru }
$ergebnis.start_bis_fenster_s = [math]::Round((Warte-Fenster $p $t0 "start" 600), 1)

# 2. Laden fertig = 10 s am Stueck antwortet das Fenster und CPU < 15 %
$ruhig = 0; $last = $null; $tl = Get-Date
while ($ruhig -lt 20 -and (Get-Date) -lt $tl.AddSeconds(900) -and -not $p.HasExited) {
    Start-Sleep -Milliseconds 500
    $pct = Probe $p "laden" $t0 ([ref]$last)
    if ($p.Responding -and $pct -lt 15) { $ruhig++ } else { $ruhig = 0 }
}
$ergebnis.start_bis_ruhig_s = [math]::Round(((Get-Date) - $t0).TotalSeconds - 10, 1)
if ($p.HasExited) { $ergebnis.absturz_beim_laden = "JA, Exitcode $($p.ExitCode)" } else { $ergebnis.absturz_beim_laden = "nein" }

# 3. Leerlauf: nichts anfassen
$werte = @(); $ram = @(); $last = $null; $tl = Get-Date
while ((Get-Date) -lt $tl.AddSeconds($LeerlaufSekunden) -and -not $p.HasExited) {
    Start-Sleep -Milliseconds 500
    $werte += Probe $p "leerlauf" $t0 ([ref]$last)
    $p.Refresh(); $ram += $p.WorkingSet64 / 1MB
}
if ($werte.Count -gt 2) {
    $ergebnis.leerlauf_cpu_mittel_prozent = [math]::Round(($werte | Select-Object -Skip 1 | Measure-Object -Average).Average, 2)
    $ergebnis.leerlauf_ram_mb = [math]::Round(($ram | Measure-Object -Maximum).Maximum, 0)
    $ergebnis.leerlauf_threads = $p.Threads.Count
}

# 4. Schliessen wie mit dem X (Projekt-Frage beantwortet der Messende von Hand mit "Nein")
if (-not $p.HasExited) {
    $tc = Get-Date
    $p.CloseMainWindow() | Out-Null
    $last = $null
    while (-not $p.HasExited -and (Get-Date) -lt $tc.AddSeconds(120)) {
        Start-Sleep -Milliseconds 500
        try { Probe $p "schliessen" $t0 ([ref]$last) | Out-Null } catch {}
    }
    $ergebnis.schliessen_s = if ($p.HasExited) { [math]::Round(((Get-Date) - $tc).TotalSeconds, 1) } else { "> 120 (haengt)" }
    Start-Sleep -Seconds 20
    $ergebnis.nach_schliessen_uebrig = (Andere) -join ", "
}

# 5. Zweiter Start direkt danach (Neustart-Einfrieren)
$t0 = Get-Date
$p2 = Start-Process -FilePath $Exe -PassThru
$ergebnis.neustart_bis_fenster_s = [math]::Round((Warte-Fenster $p2 $t0 "neustart" 600), 1)
Start-Sleep -Seconds 5
if (-not $p2.HasExited) { $p2.CloseMainWindow() | Out-Null }

$logdir = @("$env:APPDATA\D5XSlicer\log", "$env:APPDATA\OrcaSlicer\log") | Where-Object { Test-Path $_ } | Select-Object -First 1
$ergebnis.log_ordner = "$logdir (Zeilen 'D5X Start:', 'D5X: Detailerkennung', 'shutdown', 'did not finish closing')"
# Startphasen (Tom 21.12.: Start ca. 4 min): die Zeilen "D5X Start: <Phase> nach <ms> ms (+<ms> ms)" des letzten Logs
if ($logdir) {
    $log = Get-ChildItem $logdir -File | Sort-Object LastWriteTime -Descending | Select-Object -First 3
    $phasen = $log | ForEach-Object { Select-String -Path $_.FullName -Pattern "D5X Start: (.+) nach (\d+) ms \(\+(\d+) ms\)" } |
        ForEach-Object { [pscustomobject]@{ datei = $_.Filename; phase = $_.Matches[0].Groups[1].Value; seit_start_ms = [int]$_.Matches[0].Groups[2].Value; dauer_ms = [int]$_.Matches[0].Groups[3].Value } }
    if ($phasen) {
        $phasen | Export-Csv -NoTypeInformation -Encoding UTF8 (Join-Path $Ausgabe "startphasen_$Name.csv")
        $ergebnis.startphasen = ($phasen | ForEach-Object { "{0} {1:N1} s" -f $_.phase, ($_.dauer_ms / 1000) }) -join " | "
    } else { $ergebnis.startphasen = "keine Zeilen 'D5X Start:' (Stand ohne diesen PR?)" }
}
$ergebnis.GetEnumerator() | ForEach-Object { "{0}: {1}" -f $_.Key, $_.Value } | Set-Content $txt
Get-Content $txt
Write-Host "Fertig. Dateien: $csv und $txt"
