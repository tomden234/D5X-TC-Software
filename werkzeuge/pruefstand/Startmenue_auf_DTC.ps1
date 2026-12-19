# Benennt die Startmenue-Eintraege D5X -> DTC um (nur Umbenennen, nichts wird geloescht)
$d = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
$m = @{ 'D5X DX5 II Slicer.lnk'='DTC Slicer.lnk'; 'D5X Phantom-Drucker.lnk'='DTC Phantom-Drucker.lnk'; 'D5X Prüfstand.lnk'='DTC Prüfstand.lnk'; 'D5X Twin.lnk'='DTC Twin.lnk' }
foreach ($k in $m.Keys) { $p = Join-Path $d $k; if (Test-Path $p) { Rename-Item $p $m[$k]; "ok: $($m[$k])" } else { "fehlt: $k" } }
