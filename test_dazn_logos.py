"""Regression: DAZN event names have no tvg_id nor required current programme."""
import sqlite3,tempfile
from pathlib import Path
import app,epg_audit
c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
c.executescript("""
create table channels(id integer,playlist_id integer,deleted_time integer,position_in_playlist integer,name text,custom_name text,is_favorite integer,is_visible integer,logo text,tvg_id text,tvg_name text,user_tvg_id text,user_tvg_source_id integer);
create table tvg_sources(id integer,name text,playlist_id integer,url text);
""")
old='https://example.invalid/broken.png';new='https://example.invalid/dazn.png'
for i,name,logo in [(1,'SE: DAZN Event 1',old),(2,'SE: DAZN Event 2',old),(3,'SE: DAZN Event 3',old),(4,'SE: DAZN Event 4','https://example.invalid/working.png'),(5,'SE: DAZN Event 5','')]:
    c.execute("insert into channels values(?,1,null,?,?,null,0,1,?,'','',null,null)",(i,i,name,logo))
with tempfile.TemporaryDirectory() as d:
    path=Path(d)/'guide.xml'
    entries=[(f'epgm.se.event-{i}',f'SE: DAZN Event {i}',new) for i in range(1,6)]
    entries.append(('conflict','SE: DAZN Event 3','https://example.invalid/wrong.png'))
    # A normalized-only match is not sufficient to replace an existing logo.
    entries[1]=('epgm.se.event-2','SE: DAZN Event 2 HD',new)
    path.write_text('<tv>'+''.join(f'<channel id="{cid}"><display-name>{n}</display-name><icon src="{url}"/></channel>' for cid,n,url in entries)+'</tv>')
    result=epg_audit.compare(app.list_channels(c,1),epg_audit.guide_index(path))['rows']
    assert [r['id'] for r in result if r['logo_repair_match']]==[1,4,5]
    assert not any(r['can_approve'] for r in result)
    def repair(id,original,url):
        app.mutate(c,dict(op='audit_apply',playlist=1,ids=[id],mode='logo_repair',logo_checks={str(id):dict(old=url,new=new,original=original,replacement='loaded')}),path,'https://example.invalid/guide.xml')
    for i,state,url in [(2,'failed_twice',old),(3,'failed_twice',old),(4,'loaded','https://example.invalid/working.png')]:
        try:repair(i,state,url);raise AssertionError('unsafe replacement')
        except ValueError:pass
    repair(1,'failed_twice',old);repair(5,'missing','')
    assert [tuple(r) for r in c.execute('select logo,tvg_id,user_tvg_id from channels order by id')]==[(new,'',None),(old,'',None),(old,'',None),('https://example.invalid/working.png','',None),(new,'',None)]
print('PASS: DAZN logos without EPG ID or programme; ambiguous, partial, and working logos untouched; EPG ID unchanged')
