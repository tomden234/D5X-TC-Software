@echo off
rem Laedt die freien Thingi10K-Modelle nach Downloads\D5X-Modelle. Bricht die Verbindung ab, wird es nach 30 s erneut versucht.
title DTC (5X) Modelle laden
cd /d "%~dp0"
set HF_HUB_DISABLE_XET=1
set PYTHONIOENCODING=utf-8
:nochmal
python -u modelle_laden.py --anzahl 2000 > modelle_laden.log 2>&1
findstr /c:"Modelle in" modelle_laden.log >nul && goto ende
echo Abgebrochen, neuer Versuch in 30 s ...
timeout /t 30 /nobreak >nul
goto nochmal
:ende
echo fertig>> modelle_laden.log
