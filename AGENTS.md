# Public TiviMate Backup Editor
- Keep the public app independent from private Raspberry Pi, Cloudflare, provider credentials and backups. Never commit real .tmb, private EPG URLs, tokens or account information.
- Support the tested legacy 5.3.3 backup format; do not claim native 6.0/v2 support until independently verified.
- Preserve working logos and original backups; use synthetic fixtures for tests.
- Maintain interface translations for Norwegian, English, German and French in i18n.js and translations.tsv.
- Run all test*.py, node --test test_logo_checks.js test_i18n.js, and python desktop.py --self-test self-test.txt. Run packaged self-tests on macOS and Windows before releasing.
- Retain MIT copyright and optional donation URL https://paypal.me/godtfred. Do not make donations a requirement.
