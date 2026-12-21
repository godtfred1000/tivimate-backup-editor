import io
import zipfile
import app
import backup_formats as fmt


def sample_zip(name, encrypted):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr(name, b'synthetic')
    data = bytearray(buf.getvalue())
    if encrypted:
        # Only simulate ZIP metadata. No real backup or password is needed.
        for offset in (6, data.index(b'PK\x01\x02') + 8):
            data[offset:offset+4] = bytes([1, 0, 99, 0])
    return bytes(data)


for data, kind in [
    (sample_zip('TvPlayer.db', True), fmt.ZIP52),
    (sample_zip('TvPlayer.db', False), fmt.UNKNOWN),
    (sample_zip('other.db', True), fmt.UNKNOWN),
    (b'PK\x03\x04' + bytes(100), fmt.UNKNOWN),
    (b'\x02' + bytes(100), fmt.V2),
    (b'\x02', fmt.UNKNOWN),
    (b'', fmt.UNKNOWN),
]:
    assert fmt.identify(data) == kind
    for operation, arg in [(app.unpack, data), (app.pack, {'backup_format': kind})]:
        try:
            operation(arg)
        except ValueError as error:
            assert str(error) == fmt.ERRORS[kind]
        else:
            raise AssertionError(kind)
print('PASS: format recognition and unsupported import/export guards')
