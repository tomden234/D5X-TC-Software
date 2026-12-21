# Handy-App DTC Control am PC: eigenes Edge-App-Fenster in der Groesse eines Galaxy S23 Ultra (412 x 915, Tom 20.12.).
# Die App kommt vom Twin (http://127.0.0.1:8766/dtc/) und ist mit demselben Drucker verbunden wie Slicer und Twin.
# Eigener Edge-Datenordner, damit Edge keine alte Fenstergroesse dieser App wiederherstellt.
$ErrorActionPreference = "SilentlyContinue"
$url = "http://127.0.0.1:8766/dtc/"
$data = Join-Path $env:LOCALAPPDATA "DTC\handy-app-edge"
New-Item -ItemType Directory -Force -Path $data | Out-Null
Remove-Item -Force (Join-Path $data "Default\Preferences") -ErrorAction SilentlyContinue   # Groesse nicht merken
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($edge) {
    Start-Process $edge -ArgumentList "--app=$url", "--window-size=412,915", "--user-data-dir=`"$data`"", "--no-first-run"
} else {
    Start-Process $url
}
