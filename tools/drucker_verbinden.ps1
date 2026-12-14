# Verbindet Twin und Kameras mit einem echten Drucker statt der Simulation.
# Aufruf: .\tools\drucker_verbinden.ps1 -Ip 192.168.1.50   (ohne -Ip: Simulation 127.0.0.1)
param([string]$Ip = "127.0.0.1", [int]$Port = 7125, [int]$ViewPort = 8766)
$url = "http://${Ip}:${Port}"
try {
  $r = Invoke-RestMethod "$url/server/info" -TimeoutSec 5
  "Moonraker erreichbar: $url (Klippy: $($r.result.klippy_state))"
} catch { "FEHLER: $url nicht erreichbar. IP, Netzwerk und Moonraker prüfen."; exit 1 }
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'klipper_view' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Start-Sleep 2
Start-Process -FilePath "C:\dev\venvs\d5x\Scripts\python.exe" -ArgumentList "-m","d5x_soak.klipper_view","--port",$ViewPort,"--moonraker",$url -WorkingDirectory (Split-Path $PSScriptRoot) -WindowStyle Hidden
"Twin läuft auf http://127.0.0.1:$ViewPort und folgt $url"
