# Legt im Startmenü die Verknüpfung "DTC (5X) Prüfstand" an (nur für den eigenen Benutzer, keine Installation).
# Danach findet die Windows-Suche den Prüfstand unter "Prüfstand".
# Aufruf: Rechtsklick > "Mit PowerShell ausführen" (im Ordner C:\dev\d5x-pruefstand)
$ordner = Split-Path -Parent $MyInvocation.MyCommand.Path
$ziel = Join-Path $ordner "Pruefstand starten.bat"
$startmenue = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
$link = Join-Path $startmenue "DTC (5X) Prüfstand.lnk"
$shell = New-Object -ComObject WScript.Shell
$v = $shell.CreateShortcut($link)
$v.TargetPath = $ziel
$v.WorkingDirectory = $ordner
$v.Description = "DTC (5X) Prüfstand Detailerkennung (Live-Fenster, Abstimmung, Bericht)"
$v.IconLocation = "$env:SystemRoot\System32\imageres.dll,144"
$v.Save()
Write-Host "Verknüpfung angelegt: $link"
