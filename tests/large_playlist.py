"""Run with PYTHONPATH=. python tests/large_playlist.py"""
import json
import app

def test_large_playlist():
    count = 272963
    data = json.dumps(dict(source='m3u', rows=[
        dict(name=f'TV {n}', group=f'Group {n//500}', favorite=False,
             epg=str(n), logo=f'https://example.invalid/logos/{n}.png',
             url=f'https://example.invalid/{"a"*110}/{n}.ts')
        for n in range(count)])).encode()
    assert app.MAX < len(data) <= app.PLAYLIST_MAX_BYTES
    db, _, _ = app.unpack(app.playlist_backup(json.loads(data)))
    try:
        assert db.execute('select count(*) from channels').fetchone()[0] == count
        assert len(app.list_groups(db,1)) == 546
        print('PASS', count, len(data))
    finally:
        db.close()

if __name__ == '__main__':
    test_large_playlist()
