# install.ps1 - Einrichtung auf einem PC. Aufruf:  install.ps1 -Rolle hendrik|tom [-Arbeitsordner "C:\..."] [-Autoren "tomden234","HendriksName"]
# Zeigt vor jedem Schritt, was passiert, und fragt einmal nach. Erst nach Ja der PC-Besitzerin/des PC-Besitzers ausfuehren.
# Danach: startet beim Windows-Login automatisch im Hintergrund, laeuft alle 5 Min und holt sich bei jedem Lauf per git pull die neueste Fassung.
param(
  [Parameter(Mandatory=$true)][ValidateSet("hendrik","tom")][string]$Rolle,
  [string]$Arbeitsordner = "",
  [string[]]$Autoren = @("tomden234")
)
$repo = "tomden234/D5X-TC-Software"
$Autoren = @($Autoren -split ",")   # powershell -File uebergibt "a,b" als einen Text
$dir  = Join-Path $env:USERPROFILE "dtc-nachrichten"
$clone = Join-Path $dir "repo"
if (-not $Arbeitsordner) { $Arbeitsordner = if ($Rolle -eq "tom") { $dir } else { Read-Host "Arbeitsordner fuer Claude (Hendriks Projektordner)" } }

Write-Host "Rolle: $Rolle | Ordner: $dir | Repo: $repo | Arbeitsordner: $Arbeitsordner | erlaubte Autoren: $($Autoren -join ', ')"
Write-Host "Schritte: (1) gh/git/claude pruefen (2) (bei tom: feste Kopie ohne Selbst-Update) nur den Ordner uebergabe/nachrichtenweg per sparse clone holen (3) config.json + start.ps1 anlegen (4) Aufgabe 'DTC Nachrichten' anlegen: beim Login + alle 5 Min, versteckt"
if ((Read-Host "Einrichten? (ja/nein)") -ne "ja") { exit }

foreach ($c in "gh","git","claude") { if (-not (Get-Command $c -ErrorAction SilentlyContinue)) { Write-Host "Fehlt: $c. Bitte zuerst installieren/anmelden und erneut starten."; exit 1 } }
gh auth status 2>&1 | Out-Null; if ($LASTEXITCODE -ne 0) { Write-Host "gh nicht angemeldet: 'gh auth login' ausfuehren."; exit 1 }
gh auth setup-git 2>&1 | Out-Null

New-Item -ItemType Directory -Force -Path $dir | Out-Null
if (-not (Test-Path (Join-Path $clone ".git"))) {
  git clone --depth 1 --filter=blob:none --sparse "https://github.com/$repo.git" $clone
  git -C $clone sparse-checkout set uebergabe/nachrichtenweg
}
@{ repo = $repo; arbeitsordner = $Arbeitsordner; autoren = $Autoren; rolle = $Rolle } | ConvertTo-Json | Set-Content (Join-Path $dir "config.json")

$start = @"
# start.ps1 - holt die neueste Fassung aus dem Repo und startet den Abruf
try { git -C '$clone' pull --ff-only -q 2>`$null } catch {}
& '$clone\uebergabe\nachrichtenweg\nachrichten.ps1' -Rolle $Rolle
"@
# Rolle tom: feste Fassung ohne Selbst-Update (Tom 19.12.), damit Aenderungen im Repo nicht ungeprueft auf seinem PC laufen.
# Neue Fassung uebernehmen: erst ansehen, dann install.ps1 erneut ausfuehren.
if ($Rolle -eq "tom") {
  git -C $clone pull --ff-only -q
  Copy-Item (Join-Path $clone "uebergabe\nachrichtenweg\nachrichten.ps1") (Join-Path $dir "nachrichten.ps1") -Force
  $start = "& '$dir\nachrichten.ps1' -Rolle tom"
}
$startF = Join-Path $dir "start.ps1"
Set-Content -Path $startF -Value $start -Encoding UTF8

# ueber wscript starten: powershell -WindowStyle Hidden blitzt sonst alle 5 Min kurz als Fenster auf
$vbs = Join-Path $dir "start.vbs"
Set-Content -Path $vbs -Encoding Unicode -Value "CreateObject(`"WScript.Shell`").Run `"powershell -NoProfile -ExecutionPolicy Bypass -File `"`"$startF`"`"`", 0, True"
$a = New-ScheduledTaskAction -Execute "wscript.exe" -Argument "`"$vbs`""
$t = @(
  (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"),
  (New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5))
)
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "DTC Nachrichten" -Action $a -Trigger $t -Settings $s -Description "Prueft GitHub-Issues ($Rolle)" -Force | Out-Null
Write-Host "Fertig. Entfernen: Unregister-ScheduledTask -TaskName 'DTC Nachrichten' -Confirm:`$false ; Ordner $dir loeschen."
