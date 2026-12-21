#!/bin/bash
set -e
cd "$(dirname "$0")"
python3 -m venv .build-venv
.build-venv/bin/python -m pip install -r requirements.txt pyinstaller
.build-venv/bin/python -m PyInstaller --noconfirm --clean --windowed --name "TiviMate Backup Editor Public" --osx-bundle-identifier no.hansenitsupport.tivimatebackupeditor.public --add-data "index.html:." --add-data "app.js:." --add-data "i18n.js:." --add-data "LICENSE:." --add-data "style.css:." desktop.py
echo "Ferdig: dist/TiviMate Backup Editor Public.app"
