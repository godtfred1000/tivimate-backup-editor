"""Identify containers without opening the protected contents."""
import io
import zipfile

V1 = 'v1'
V2 = 'v2'
ZIP52 = 'zip52'
UNKNOWN = 'unknown'

ERRORS = {
    ZIP52: 'Kryptert ZIP-backup som i TiviMate 5.2. Editorens import støtter bare 5.3.3.',
    V2: 'Filen ser ut til å bruke format v2 fra TiviMate 6.0. Velg en backup laget i 5.3.3.',
    UNKNOWN: 'Ukjent eller ufullstendig backup. Velg en original .tmb-fil fra TiviMate 5.3.3.',
}


def identify(data):
    # A format marker is a hint, never proof of validity or app version.
    if len(data) < 70:
        return UNKNOWN
    if data[0] == 1 and int.from_bytes(data[17:21], 'big') == 100000:
        return V1
    if data[0] == 2:
        return V2
    if data.startswith(b'PK\x03\x04'):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                db = archive.getinfo('TvPlayer.db')
                if db.flag_bits & 1 and db.compress_type == 99:
                    return ZIP52
        except (KeyError, zipfile.BadZipFile, ValueError, NotImplementedError):
            pass
    return UNKNOWN
