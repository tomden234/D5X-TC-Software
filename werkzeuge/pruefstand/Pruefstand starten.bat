@echo off
rem Pruefstand Detailerkennung D5X - Doppelklick startet 12-Stunden-Lauf mit Live-Fenster
cd /d "%~dp0"
python pruefstand.py %*
pause
