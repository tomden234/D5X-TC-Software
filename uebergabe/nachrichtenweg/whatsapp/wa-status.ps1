# wa-status.ps1 - schickt Tom eine kurze WhatsApp-Statusmeldung.
# UNGETESTET (keine Windows-Umgebung hier): erster Lauf mit -Test bitte beobachten.
# Aufruf (Claude Code macht das zur vollen und halben Stunde):
#   powershell -ExecutionPolicy Bypass -File wa-status.ps1 -Status "Slicer-Build laeuft" -Rest "ca. 40 Min" -Erledigt "Patch 3, Tests gruen" -Fragen "Frage 1?","Frage 2?"
#   powershell -ExecutionPolicy Bypass -File wa-status.ps1 -Test
# Zugangsdaten stehen NUR in %USERPROFILE%\dtc-nachrichten\whatsapp.json (nie ins Repo), Vorlage: whatsapp.json.beispiel
param(
  [string]$Status = "",
  [string]$Rest = "",
  [string]$Erledigt = "",
  [string[]]$Fragen = @(),
  [switch]$Test
)
$ErrorActionPreference = "Stop"
$dir = Join-Path $env:USERPROFILE "dtc-nachrichten"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$log = Join-Path $dir "whatsapp.log"
function Log($t) { Add-Content -Path $log -Value ("{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $t) }

$cfgF = Join-Path $dir "whatsapp.json"
if (-not (Test-Path $cfgF)) { Write-Error "whatsapp.json fehlt in $dir (Vorlage: whatsapp.json.beispiel)"; exit 2 }
$cfg = Get-Content $cfgF -Raw | ConvertFrom-Json

if ($Test) {
  $Status = "Testnachricht von Hendriks Claude"; $Rest = "-"; $Erledigt = "WhatsApp-Weg eingerichtet"; $Fragen = @()
}

# Nachricht bauen (kurz halten, WhatsApp-Fettschrift mit *...*)
$zeit = Get-Date -Format "HH:mm"
$lines = @("*DTC Status $zeit*")
if ($Status)   { $lines += "Status: $Status" }
if ($Rest)     { $lines += "Restdauer: $Rest" }
if ($Erledigt) { $lines += "Erledigt: $Erledigt" }
if ($Fragen.Count -gt 0) {
  $lines += "Fragen:"
  $i = 1; foreach ($f in $Fragen) { $lines += "$i) $f"; $i++ }
} else { $lines += "Fragen: keine" }
$text = $lines -join "`n"
if ($text.Length -gt 900) { $text = $text.Substring(0, 897) + "..." }

try {
  switch ($cfg.anbieter) {
    "callmebot" {
      # https://www.callmebot.com/blog/free-api-whatsapp-messages/  (nur persoenliche Nutzung, nur an die eigene Nummer)
      $url = "https://api.callmebot.com/whatsapp.php?phone=" + [uri]::EscapeDataString($cfg.telefon) +
             "&text=" + [uri]::EscapeDataString($text) + "&apikey=" + [uri]::EscapeDataString($cfg.apikey)
      $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 30
      Log "callmebot HTTP $($r.StatusCode)"
    }
    "meta" {
      # WhatsApp Cloud API. Freier Text geht nur innerhalb 24 h nach Toms letzter Nachricht, sonst Vorlage (Template) mit EINER Variable.
      $body1 = ($text -replace "`r?`n", " | ")
      $payload = @{
        messaging_product = "whatsapp"; to = $cfg.telefon; type = "template"
        template = @{ name = $cfg.vorlage; language = @{ code = $cfg.sprache }
          components = @(@{ type = "body"; parameters = @(@{ type = "text"; text = $body1 }) }) }
      } | ConvertTo-Json -Depth 8
      $h = @{ Authorization = "Bearer $($cfg.token)" }
      $u = "https://graph.facebook.com/v21.0/$($cfg.phone_number_id)/messages"
      $r = Invoke-RestMethod -Method Post -Uri $u -Headers $h -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($payload))
      Log "meta ok $($r.messages[0].id)"
    }
    default { throw "anbieter in whatsapp.json muss 'callmebot' oder 'meta' sein" }
  }
  Write-Output "gesendet"
} catch {
  Log "FEHLER: $($_.Exception.Message)"
  Write-Error "WhatsApp-Senden fehlgeschlagen: $($_.Exception.Message) (siehe $log)"
  exit 1
}
