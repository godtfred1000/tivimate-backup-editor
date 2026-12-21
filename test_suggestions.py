"""Offline approval, conflict, stale proposal and logo preservation tests."""
from pathlib import Path
import sqlite3, datetime as dt, tempfile
import app, epg_audit
def test():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.executescript("""
    create table channels(id integer,playlist_id integer,deleted_time integer,position_in_playlist integer,name text,custom_name text,is_favorite integer,is_visible integer,logo text,tvg_id text,tvg_name text,user_tvg_id text,user_tvg_source_id integer);
    create table tvg_sources(id integer primary key autoincrement,playlist_id integer,type integer not null,name text not null,url text not null unique,time_offset integer not null,etag text,last_modified text,last_file_size integer,last_update_time integer not null);
    create table playlist_tvg_source_assignments(playlist_id integer,tvg_source_id integer,priority integer);
    insert into tvg_sources(id,playlist_id,type,name,url,time_offset,last_update_time) values(1,null,1,'provider','https://example.invalid/provider',0,123);
    insert into playlist_tvg_source_assignments values(1,1,0);
    """)
    for i,name,logo,manual in [(1,'SE: SVT 1 HD','https://example.invalid/original.png',''),(2,'SE: SVT 1 FHD','',''),(3,'SE: SVT 1','','manual'),(4,'SE: SVT 2','',''),(5,'SE: Unknown','','')]:
        c.execute('insert into channels values(?,1,null,?, ?,null,0,1,?,\'old\',\'\',?,?)',(i,i,name,logo,manual,1 if manual else None))
    now=dt.datetime.now(dt.timezone.utc)
    def stamp(t):return t.strftime('%Y%m%d%H%M%S %z')
    xml='<tv><channel id="epgm.se.svt1"><display-name>SE: SVT 1</display-name><icon src="https://example.invalid/new.png"/></channel><channel id="epgm.se.svt2"><display-name>SE: SVT 2</display-name></channel><programme channel="epgm.se.svt1" start="'+stamp(now-dt.timedelta(minutes=5))+'" stop="'+stamp(now+dt.timedelta(minutes=5))+'"><title>Test</title></programme></tv>'
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'guide.xml';path.write_text(xml)
        rows=epg_audit.compare(app.list_channels(c,1),epg_audit.guide_index(path))['rows']
        assert [r['id'] for r in rows if r['can_approve']]==[1,2]
        def mutate(ids,mode,expected=None,allow_add=True,url='https://example.invalid/own'):
            app.mutate(c,dict(op='audit_apply',playlist=1,ids=ids,mode=mode,expected=expected or {},allow_add_source=allow_add),path,url)
        for ids,expect in [([3],{'3':'epgm.se.svt1'}),([4],{'4':'epgm.se.svt2'}),([1],{'1':'incorrect'})]:
            try:mutate(ids,'suggestions',expect);raise AssertionError('unexpected approval')
            except ValueError:pass
        assert c.execute('select count(*) from tvg_sources').fetchone()[0]==1
        for allow,url in [(False,'https://example.invalid/own'),(True,None),(True,'file:///tmp/guide.xml')]:
            try:mutate([1],'suggestions',{'1':'epgm.se.svt1'},allow,url);raise AssertionError('invalid new source')
            except ValueError:pass
        assert c.execute('select count(*) from tvg_sources').fetchone()[0]==1
        mutate([1,2],'suggestions',{'1':'epgm.se.svt1','2':'epgm.se.svt1'})
        assert tuple(c.execute('select playlist_id,type,time_offset,last_update_time from tvg_sources where id=2').fetchone())==(None,1,0,0)
        assert app.ensure_guide_source(c,1,'https://example.invalid/own',True)==2
        assert c.execute('select count(*) from tvg_sources').fetchone()[0]==2
        approved=epg_audit.compare(app.list_channels(c,1),epg_audit.guide_index(path),source_id=2)['rows']
        assert [r['id'] for r in approved if r['approved']]==[1,2]
        assert all(r['epg']=='match' and not r['can_approve'] for r in approved if r['approved'])
        assert epg_audit.compare(app.list_channels(c,1),epg_audit.guide_index(path),provider=True,source_id=1)['rows'][0]['original_id']=='old'

        assert [tuple(r) for r in c.execute('select user_tvg_id,user_tvg_source_id from channels where id in (1,2)')]==[('epgm.se.svt1',2)]*2
        assert [tuple(r) for r in c.execute('select tvg_source_id,priority from playlist_tvg_source_assignments order by priority')]==[(1,0),(2,1)]
        try:mutate([1],'logo');raise AssertionError('logo overwrite')
        except ValueError:pass
        mutate([2],'logo')
        assert [tuple(r) for r in c.execute('select logo from channels where id in (1,2)')]==[('https://example.invalid/original.png',),('https://example.invalid/new.png',)]
        assert c.execute('select user_tvg_id from channels where id=3').fetchone()[0]=='manual'
        def repair(i,original,old='https://example.invalid/original.png',new='https://example.invalid/new.png',replacement='loaded'):
            app.mutate(c,dict(op='audit_apply',playlist=1,ids=[i],mode='logo_repair',logo_checks={str(i):dict(old=old,new=new,original=original,replacement=replacement)}),path,'https://example.invalid/own')
        for status,old,new,replacement in [
            ('loaded','https://example.invalid/original.png','https://example.invalid/new.png','loaded'),
            ('unknown','https://example.invalid/original.png','https://example.invalid/new.png','loaded'),
            ('failed_twice','https://example.invalid/stale.png','https://example.invalid/new.png','loaded'),
            ('failed_twice','https://example.invalid/original.png','https://example.invalid/stale.png','loaded'),
            ('failed_twice','https://example.invalid/original.png','https://example.invalid/new.png','failed')]:
            try:repair(1,status,old,new,replacement);raise AssertionError('unsafe logo replacement')
            except ValueError:pass
        assert c.execute('select logo from channels where id=1').fetchone()[0]=='https://example.invalid/original.png'
        # Exact original name is safe independently of EPG approval.
        c.execute("update channels set logo='https://example.invalid/original.png' where id=3")
        repair(3,'failed_twice')
        assert c.execute('select logo,user_tvg_id from channels where id=3').fetchone()[:]==('https://example.invalid/new.png','manual')
        repair(1,'failed_twice')
        assert c.execute('select logo from channels where id=1').fetchone()[0]=='https://example.invalid/new.png'
        print('PASS: repair protects loaded, untested, stale and uncertain logos; accepts verified broken logo')
        print('PASS: suggestions, manual links protected, no-program/stale proposal rejected, source priority, original logo protected')
if __name__=='__main__':test()
