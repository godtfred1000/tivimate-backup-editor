# TiviMate Backup Editor 2.0.3 — Test
Independent local desktop utility by Hansen IT Support. Not affiliated with TiviMate.

**English · Norsk · Deutsch · Français** — choose your language in the top bar. The interface defaults to your browser language. Channel names and programme titles remain in the source language.

## Download / Last ned / Herunterladen / Télécharger

### [⬇ macOS — Download DMG (Apple Silicon / M-series)](https://github.com/godtfred1000/tivimate-backup-editor/releases/download/v2.0.2/TiviMate-Backup-Editor-Mac-arm64-v2.0.2.dmg)

### [⬇ Windows — Download EXE (64-bit)](https://github.com/godtfred1000/tivimate-backup-editor/releases/download/v2.0.2/TiviMate-Backup-Editor-Windows-x64-v2.0.2.exe)

[Release v2.0.2 — files and release notes](https://github.com/godtfred1000/tivimate-backup-editor/releases/tag/v2.0.2)

The links above are for 2.0.2. Pre-release · unsigned/not notarized · Mac Intel not included.

## Compatibility / Kompatibilitet / Kompatibilität / Compatibilité
- macOS Apple Silicon (arm64); Windows x64.
- **Backup input:** a `.tmb` backup originally created in TiviMate **5.3.3**.
- The editor recognizes encrypted ZIP backups like those from 5.2 and flags possible v2 files from 6.0. Neither format can be imported or exported. A rejected file leaves the current session open.
- **Backup output:** a new legacy `.tmb` backup, intended for restoration in TiviMate 5.3.3 or migration to TiviMate 6.0.0. Restoration of 5.3.3 backups in **6.0.0 Beta 2** has been [reported by users](https://www.reddit.com/r/TiviMate/comments/1ymc2su/tivimate_600_beta_2/); restoration of editor-modified files in that beta has not been independently verified for all devices/builds.
- **Not supported by the editor:** opening or editing backups originally created in TiviMate 6.0.0 (format v2). Keep a copy of the original backup before upgrading.
- No playlist, channel streams, personal EPG URL, or backup is included.
- No Raspberry Pi or Cloudflare integration. Online imports contact the selected provider. All edits are local. Fetching a chosen XMLTV URL or showing remote logos makes network requests to those sources.
- This is the public release based on the public 1.8 editor, not the private 1.9.x edition.

## Getting started
1. Open the Mac app or Windows executable. Your browser opens a local editor automatically.
2. Choose Xtream API, M3U (file or URL) or Stalker to edit a live playlist and export M3U. For backup editing, import a copy of your own 5.3.3 .tmb backup.
3. Edit channel names, groups, favourites and visibility; reorder groups and channels. Load your own or your provider’s EPG to inspect matches and fill missing or broken logos. Working original logos are protected.
4. Export a new .tmb and restore it in TiviMate 5.3.3, or try restoring it in 6.0.0 Beta 2. Keep your original backup.

The Mac build is ad-hoc signed, not Apple-notarized; Windows is not code-signed. Verify the source and checksums before running. Packaged self-tests passed on macOS and Windows through GitHub Actions; manual testing with real backups is still recommended.

## Optional Google Drive copy
After each export, Chrome and Edge can save the same file in your synced Google Drive folder. Choose My Drive → TiviMate → Backups in Drive for desktop. Check that sync finishes before restoring. With Drive on the web, open Backups and upload the downloaded file manually. Keep backups private because they may contain provider credentials.

## Norsk
Åpne programmet, velg Norsk og importer din egen 5.3.3-backup. Rediger grupper, kanaler, logoer og EPG-koblinger. Eksporter en ny .tmb. Originalen endres ikke. Den eksporterte 5.3.3-backupen kan også forsøkes gjenopprettet i TiviMate 6.0.0 Beta 2, hvor brukere har rapportert at eldre backuper kan importeres. Editorens eksport er ikke verifisert på alle 6.0.0-enheter. Backuper opprettet direkte i 6.0.0 (format v2) kan ikke åpnes i editoren.
## Deutsch
Öffnen Sie die App, wählen Sie Deutsch und importieren Sie Ihre eigene 5.3.3-Sicherung. Bearbeiten Sie Gruppen, Sender, Logos und EPG-Zuordnungen. Exportieren Sie eine neue .tmb-Datei. Das Original bleibt unverändert. Die exportierte 5.3.3-Sicherung kann auch in TiviMate 6.0.0 Beta 2 zur Wiederherstellung versucht werden; Nutzer berichten, dass ältere Sicherungen importiert werden können. Der Export des Editors wurde nicht auf allen 6.0.0-Geräten verifiziert. Direkt in 6.0.0 erstellte Sicherungen (Format v2) kann der Editor nicht öffnen.
## Français
Ouvrez l’application, choisissez Français et importez votre sauvegarde 5.3.3. Modifiez les groupes, chaînes, logos et associations EPG. Exportez un nouveau fichier .tmb. L’original reste intact. La sauvegarde 5.3.3 exportée peut aussi être essayée dans TiviMate 6.0.0 bêta 2 ; des utilisateurs ont signalé que les anciennes sauvegardes peuvent être restaurées. L’export de l’éditeur n’a pas été vérifié sur tous les appareils 6.0.0. L’éditeur ne peut pas ouvrir les sauvegardes créées directement dans 6.0.0 (format v2).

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

## Xtream API live TV
Choose Xtream API on the desktop import screen. Enter the trusted provider base URL including port, username and password. Prefer HTTPS. HTTP discloses credentials in transit. The provider receives two read requests for categories and live streams and may log their URLs. Redirects are disabled.

Filter groups, rename a selected group or edit individual names, groups and EPG IDs. Include/exclude applies to all search results across pages. Choose Add to editor to open all checked channels in the main view. Drag groups or channel handles to reorder them. Export includes all checked channels in the current order, even outside the current filter. This builds a local M3U with standard /live/ MPEG-TS URLs. Keep it private because the links contain credentials. Import it as a local M3U playlist in TiviMate. Edits are lost on close or reload. No provider changes, VOD or series.

## Live playlist workspace
The three live playlist sources share the two-pane editor. Select channels, add them to the editor, edit, then export before closing. Favorites are copied into a separate group on export. Hidden (unchecked) channels are omitted. Logo previews are optional and contact remote hosts. EPG IDs are editable. Choose M3U for the lightweight workspace. In the 2.0.3 test build, Add to editor creates a static 5.3.3 database with automatic playlist updates disabled. Export .tmb works without a template. Xtream adds a provider XMLTV address. Local recovery copies and exports can contain credentials. Never share them.

- M3U/M3U8 and M3U Plus accept lists up to 128 MiB (including gzip, UTF-8, UTF-16 with BOM and Windows-1252) with HTTP(S) streams from a local file or direct URL. Relative paths need a remote list. HLS segments, custom player directives and DRM are not imported.
- Stalker is experimental. Enter the provider URL or endpoint, your registered MAC and optional account credentials. Only direct HTTP(S) playback links are exported. Device-bound sessions, temporary commands and alternative portal APIs may be incompatible. No playback guarantee.
- Original 5.3.3 backups open in the same editor.

## Restore / Gjenopprett / Wiederherstellung / Restauration

Vises ikke backupen i TiviMate? Åpne .tmb-filen i en filbehandler på TV-boksen og velg «Åpne med» → TiviMate. Ta en kopi av dagens oppsett før du gjenoppretter.

Backup missing in TiviMate? Open the .tmb file in a file manager on your TV device and choose “Open with” → TiviMate. Back up your current setup before restoring.

Sicherung in TiviMate nicht sichtbar? Öffnen Sie die .tmb-Datei im Dateimanager der TV-Box und wählen Sie „Öffnen mit“ → TiviMate. Sichern Sie vorher Ihre aktuellen Einstellungen.

Sauvegarde invisible dans TiviMate ? Ouvrez le fichier .tmb dans le gestionnaire de fichiers du boîtier TV et choisissez « Ouvrir avec » → TiviMate. Sauvegardez vos réglages actuels avant la restauration.
