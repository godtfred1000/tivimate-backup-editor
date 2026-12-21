"""Same-logo consensus with ambiguous EPG IDs; no EPG selector changes."""
import sqlite3,tempfile
from pathlib import Path
import app,epg_audit
old='https://example.invalid/old.png';new='https://example.invalid/padel.png'
c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
c.executescript("""
create table channels(id integer,playlist_id integer,deleted_time integer,position_in_playlist integer,name text,custom_name text,is_favorite integer,is_visible integer,logo text,tvg_id text,tvg_name text,user_tvg_id integer,user_tvg_source_id integer);
create table tvg_sources(id integer,name text,playlist_id integer,url text);
""")
for i,logo in [(5,''),(6,old),(7,''),(8,''),(9,old),(10,'')]:
    c.execute("insert into channels values(?,1,null,?,?,null,0,1,?,'','',null,null)",(i,i,f'SE: PadelTV Event {i}',logo))
with tempfile.TemporaryDirectory() as d:
    path=Path(d)/'guide.xml'
    entries=[]
    for i in range(5,11):
        for j in range(4):
            url=new
            if i==7 and j==3:url='https://example.invalid/conflict.png'
            if i==8 and j==3:url=''
            name=f'SE: PadelTV Event {i}'+(' HD' if i==10 else '')
            entries.append(f'<channel id="epgm.se.{i}-{j}"><display-name>{name}</display-name><icon src="{url}"/></channel>')
    path.write_text('<tv>'+''.join(entries)+'</tv>')
    rows=epg_audit.compare(app.list_channels(c,1),epg_audit.guide_index(path))['rows']
    assert [r['id'] for r in rows if r['logo_consensus'] and r['logo_repair_match']]==[5,6,9]
    assert all(r['epg']=='ambiguous' and not r['can_approve'] and not r['match_id'] and not r['can_apply'] for r in rows)
    def repair(i,old,status):
        app.mutate(c,dict(op='audit_apply',playlist=1,ids=[i],mode='logo_repair',logo_checks={str(i):dict(old=old,new=new,original=status,replacement='loaded')}),path,'https://example.invalid/guide.xml')
    repair(5,'','missing');repair(6,old,'failed_twice')
    for i,oldurl,status in [(7,'','missing'),(8,'','missing'),(9,old,'loaded'),(10,'','missing')]:
        try:repair(i,oldurl,status);raise AssertionError('unsafe replacement')
        except ValueError:pass
    assert [tuple(r) for r in c.execute('select logo,tvg_id,user_tvg_id from channels order by id')]==[(new,'',None),(new,'',None),('','',None),('','',None),(old,'',None),('','',None)]
print('PASS: same-logo ambiguous EPG hits; conflicting, missing, nonexact and working logos untouched; EPG IDs unchanged')
