# Zeigt den Fortschritt des Modell-Downloads (Thingi10K, 4,09 GB) live an.
$Host.UI.RawUI.WindowTitle = "DTC (5X) Modelle laden - Fortschritt"
$gesamt = 4085347936
$hub = Join-Path $env:USERPROFILE ".cache\huggingface\hub\datasets--Thingi10K--Thingi10K\blobs"
$log = "C:\dev\d5x-pruefstand\modelle_laden.log"
$vorher = $null; $t0 = Get-Date
while ($true) {
    $f = Get-ChildItem $hub -Filter "*.incomplete" -Force -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    # eine liegengebliebene Teildatei zählt nicht, wenn das Paket schon vollständig da ist
    if (Get-ChildItem $hub -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike "*.incomplete" -and $_.Length -eq $gesamt }) { $f = $null }
    Clear-Host
    Write-Host "DTC (5X) Modelle laden (Thingi10K, nur freie Lizenzen)`n"
    if ($f) {
        # die Verzeichnisangabe hinkt hinterher, die echte Größe liefert ein offenes Handle
        try { $s = [IO.File]::Open($f.FullName, 'Open', 'Read', 'ReadWrite'); $jetzt = $s.Length; $s.Close() } catch { $jetzt = $f.Length }
        $rate = if ($vorher -ne $null) { ($jetzt - $vorher) / 5 } else { 0 }
        $vorher = $jetzt
        $proz = 100 * $jetzt / $gesamt
        $rest = if ($rate -gt 0) { [TimeSpan]::FromSeconds(($gesamt - $jetzt) / $rate).ToString("mm\:ss") } else { "-" }
        $balken = ("#" * [int]($proz / 2.5)).PadRight(40, ".")
        Write-Host ("[{0}] {1,5:N1} %" -f $balken, $proz)
        Write-Host ("{0:N2} von {1:N2} GB   {2:N1} MB/s   Rest ca. {3} min" -f ($jetzt / 1GB), ($gesamt / 1GB), ($rate / 1MB), $rest)
    } elseif (Select-String -Path $log -Pattern "^fertig" -Quiet -ErrorAction SilentlyContinue) {
        Write-Host "Fertig."; Get-Content $log -Tail 3; break
    } else {
        Write-Host "Paket geladen (4,09 GB), Modelle werden ausgepackt und ausgewählt ..."
        $roh = (Get-ChildItem (Join-Path $env:USERPROFILE "Downloads\D5X-Modelle-Rohdaten") -Recurse -File -ErrorAction SilentlyContinue).Count
        Write-Host ("Ausgepackt: {0} von ca. 10.000 Dateien" -f $roh)
        $n = (Get-ChildItem (Join-Path $env:USERPROFILE "Downloads\D5X-Modelle") -Filter *.npz -ErrorAction SilentlyContinue).Count
        Write-Host "$n von 2000 Modellen fertig"
    }
    Start-Sleep 5
}
Read-Host "`nEnter schließt das Fenster"
