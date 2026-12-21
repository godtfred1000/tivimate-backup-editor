# TiviMate Backup Editor 2.0 — Public
Independent offline desktop utility by Hansen IT Support. Not affiliated with TiviMate.

**English · Norsk · Deutsch · Français** — choose your language in the top bar. The interface defaults to your browser language. Channel names and programme titles remain in the source language.

## Compatibility / Kompatibilitet / Kompatibilität / Compatibilité
- macOS Apple Silicon (arm64); Windows x64.
- TiviMate **5.3.3** legacy .tmb backup format. **Native 6.0 (format v2) backups cannot be opened.**
- No playlist, channel streams, personal EPG URL, or backup is included.
- No Raspberry Pi, Cloudflare or remote server integration. All edits are local. Fetching a chosen XMLTV URL or showing remote logos makes network requests to those sources.
- This is the public release based on the public 1.8 editor, not the private 1.9.x edition.

## Getting started
1. Open the Mac app or Windows executable. Your browser opens a local editor automatically.
2. Import a copy of your own 5.3.3 .tmb backup.
3. Edit channel names, groups, favourites and visibility; reorder groups and channels. Load your own or your provider’s EPG to inspect matches and fill missing or broken logos. Working original logos are protected.
4. Export a new .tmb and restore it in TiviMate. Keep your original backup.

The Mac build is ad-hoc signed, not Apple-notarized; Windows is not code-signed. Verify the source and checksums before running. Native Windows execution must be tested on Windows before release.

## Norsk
Åpne programmet, velg Norsk og importer din egen 5.3.3-backup. Rediger grupper, kanaler, logoer og EPG-koblinger. Eksporter en ny .tmb. Originalen endres ikke. TiviMate 6.0-backuper støttes ikke.
## Deutsch
Öffnen Sie die App, wählen Sie Deutsch und importieren Sie Ihre eigene 5.3.3-Sicherung. Bearbeiten Sie Gruppen, Sender, Logos und EPG-Zuordnungen. Exportieren Sie eine neue .tmb-Datei. Das Original bleibt unverändert. Sicherungen aus TiviMate 6.0 werden nicht unterstützt.
## Français
Ouvrez l’application, choisissez Français et importez votre sauvegarde 5.3.3. Modifiez les groupes, chaînes, logos et associations EPG. Exportez un nouveau fichier .tmb. L’original reste intact. Les sauvegardes TiviMate 6.0 ne sont pas prises en charge.

## Build from source
Use Python 3.11+ and install dependencies from requirements.txt. Run desktop.py for development. On macOS, run build-mac.command. On Windows run build-windows.cmd (or the GitHub workflow). Use your own test backup, never commit it.
```sh
python -m pip install -r requirements.txt
python desktop.py --self-test self-test.txt
```

## License
MIT — see LICENSE.

## Donations
The app is free; donations are optional. A donation dialog is included. [Support the developer through PayPal](https://paypal.me/godtfred). No payment data is collected by the app.

## Release checklist
Verify donation link, run packaged tests on both operating systems, inspect all four interface languages, publish release artifacts and checksums. Do not publish private backups or configuration.
