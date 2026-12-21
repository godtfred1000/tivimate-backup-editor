@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1 || (echo Installer Python 3 fra https://www.python.org/downloads/windows/ og prov igjen. & pause & exit /b 1)
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv || goto error
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error
)
".venv\Scripts\python.exe" desktop.py
if errorlevel 1 goto error
exit /b 0
:error
echo Kunne ikke starte editoren. Slett .venv og prov igjen om installasjonen ble avbrutt.
pause
