@echo off
rem SPDX-License-Identifier: AGPL-3.0-or-later
setlocal
set "PYTHONPATH=%~dp0..;%PYTHONPATH%"
python -m d5x_check %*
exit /b %ERRORLEVEL%
