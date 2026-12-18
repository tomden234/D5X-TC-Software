@echo off
title DTC (5X) Modelle auspacken (schonend)
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8

echo Packt die Modelle schonend aus (niedrige Prioritaet). Fenster schliessen bricht ab, Neustart setzt fort.
echo.
start /b /wait /low python -u auspacken.py || goto ende
echo Waehle 2000 freie Modelle aus ...
start /b /wait /low python -u modelle_laden.py --anzahl 2000
:ende
echo.
pause
