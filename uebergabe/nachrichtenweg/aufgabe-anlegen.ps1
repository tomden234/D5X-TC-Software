# Einmalig als Hendrik ausfuehren (zeigt vorher, was angelegt wird). Legt die 5-Minuten-Aufgabe an.
$skript = Join-Path $env:USERPROFILE "dtc-nachrichten\check.ps1"
Write-Host "Aufgabe 'DTC Nachrichten' fuehrt alle 5 Minuten aus: powershell -File $skript"
if ((Read-Host "Anlegen? (ja/nein)") -ne "ja") { exit }
$a = New-ScheduledTaskAction -Execute "powershell" -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$skript`""
$t = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5)
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "DTC Nachrichten" -Action $a -Trigger $t -Settings $s -Description "Prueft GitHub-Issues an-hendrik" | Out-Null
Write-Host "Angelegt. Entfernen: Unregister-ScheduledTask -TaskName 'DTC Nachrichten' -Confirm:`$false"
