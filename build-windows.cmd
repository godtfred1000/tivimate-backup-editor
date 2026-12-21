@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1 || (echo Installer Python 3.11 eller nyere fra python.org, og prov igjen. & pause & exit /b 1)
py -3 -m venv .build-venv || goto error
".build-venv\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller || goto error
".build-venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --name TiviMate-Backup-Editor --add-data "index.html;." --add-data "app.js;." --add-data "i18n.js;." --add-data "LICENSE;." --add-data "style.css;." desktop.py || goto error
echo Ferdig: dist\TiviMate-Backup-Editor.exe
pause
exit /b 0
:error
echo Bygging mislyktes.
pause
exit /b 1
