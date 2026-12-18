# Benennt die Startmenue-Eintraege D5X bzw. DTC -> "DTC (5X)" um (nur Umbenennen, nichts wird geloescht)
$d = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
$m = [ordered]@{ 'D5X DX5 II Slicer.lnk'='DTC (5X) Slicer.lnk'; 'DTC Slicer.lnk'='DTC (5X) Slicer.lnk';
                 'D5X Phantom-Drucker.lnk'='DTC (5X) Phantom-Drucker.lnk'; 'DTC Phantom-Drucker.lnk'='DTC (5X) Phantom-Drucker.lnk';
                 'D5X Prüfstand.lnk'='DTC (5X) Prüfstand.lnk'; 'DTC Prüfstand.lnk'='DTC (5X) Prüfstand.lnk';
                 'D5X Twin.lnk'='DTC (5X) Twin.lnk'; 'DTC Twin.lnk'='DTC (5X) Twin.lnk' }
foreach ($k in $m.Keys) { $p = Join-Path $d $k; if ((Test-Path $p) -and -not (Test-Path (Join-Path $d $m[$k]))) { Rename-Item $p $m[$k]; "ok: $($m[$k])" } elseif (Test-Path $p) { "schon da: $($m[$k]), $k bleibt" } else { "fehlt: $k" } }
