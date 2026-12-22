import app

def test_new_backup():
    items = [dict(name=f'TV {n}',url=f'https://example.invalid/{n}',group=f'Group {n//100}',
                  favorite=n%5==0,epg=str(n),logo='') for n in range(6721)]
    result = app.playlist_backup(dict(rows=items))
    db,files,flags = app.unpack(result)
    try:
        assert len(app.list_groups(db,1))==68
        assert not db.execute('pragma foreign_key_check').fetchall()
        assert db.execute('pragma user_version').fetchone()[0]==60
        assert db.execute('select count(*) from channels_fts').fetchone()[0]==6721
        assert db.execute('select count(*) from channel_group_links').fetchone()[0]==6721
        actual=db.execute('select name,url,is_favorite,tvg_id from channels order by position_in_playlist')
        assert [tuple(r) for r in actual]==[(r['name'],r['url'],r['favorite'],r['epg']) for r in items]
        assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
    finally:
        db.close()

if __name__=='__main__':
    test_new_backup()
    print('PASS 6721 channels, 68 groups')
