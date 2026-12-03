@echo off
rem D5X Phantom-Drucker: der Digital Twin als Drucker fuer den Slicer (nur Simulation).
rem Im Slicer: Drucker vom Typ Moonraker, Adresse 127.0.0.1:7125
cd /d "%~dp0.."
if "%D5X_PYTHON%"=="" set "D5X_PYTHON=C:\dev\venvs\d5x\Scripts\python.exe"
start "" http://127.0.0.1:7125/
"%D5X_PYTHON%" -m d5x_soak phantom %*
pause
