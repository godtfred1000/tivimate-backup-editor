"""Event provider fallback without changing any EPG association."""
import sqlite3,tempfile
from pathlib import Path
import app,epg_audit
c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
c.executescript("""
create table channels(id integer,playlist_id integer,deleted_time integer,position_in_playlist integer,name text,custom_name text,is_favorite integer,is_visible integer,logo text,tvg_id text,tvg_name text,user_tvg_id text,user_tvg_source_id integer);
create table tvg_sources(id integer,name text,playlist_id integer,url text);
""")
old='https://example.invalid/old.png'
examples=[
 ('[HBOMax SE] (20/12) 12:30 Cortina', '[HBOMax SE] (20/12) 14:30 Bobsleigh','hbo'),
 ('SE: DAZN Event 77','[daznSE] (20/12) 13:30 Football','dazn'),
 ('SE: PadelTV Event 77','SE: Padel-TV 9','padel'),
 ('[Viaplay NO] (20/12) 09:00 Ski','[Viaplay NO] (20/12) 10:00 Ski','viaplay'),
 ('SE: Eurosport Extra Play 77 FHD','SE: Eurosport Extra Play 1 FHD','eurosport'),
]
logo=lambda brand:'https://example.invalid/'+brand+'.png'
entries=[(src,logo(brand)) for _,src,brand in examples]
# Missing source icons cannot overturn known matching provider icons.
entries += [('[HBOMax SE] test without logo',''),('[HBOMax DK] (20/12) Other',logo('hbo-dk')),
            ('[Viaplay SE] Event A',logo('viaplay-se1')),('[Viaplay SE] Event B',logo('viaplay-se2')),
            ('SE: DAZN F1',logo('f1')),('SE: Eurosport 1 FHD',logo('linear'))]
targets=[(name, old if i%2==0 else '') for i,(name,_,_) in enumerate(examples)]
targets += [('[HBOMax NO] Event',''),('[Viaplay SE] Event C',''),('SE: Eurosport 2 FHD',''),
            ('SE: DAZN F1 Event 77',''),('NO: Some movie about Viaplay',''),
            ('[HBOMax SE] (20/12) 12:30 Cortina',old)]
for i,(name,original) in enumerate(targets,1):
    c.execute("insert into channels values(?,1,null,?,?,null,0,1,?,'original.id','', 'custom.id',9)",(i,i,name,original))
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'guide.xml'
    p.write_text('<tv>'+''.join(f'<channel id="epgm.{i}"><display-name>{n}</display-name><icon src="{u}"/></channel>' for i,(n,u) in enumerate(entries))+'</tv>')
    rows=epg_audit.compare(app.list_channels(c,1),epg_audit.guide_index(p))['rows']
    assert [r['id'] for r in rows if r['logo_family']]==[1,2,3,4,5,11],rows
    assert all(r['epg']=='missing' and not r['can_apply'] and not r['can_approve'] and r['match_id'] is None for r in rows)
    def repair(i,state,new):
        app.mutate(c,dict(op='audit_apply',playlist=1,ids=[i],mode='logo_repair',logo_checks={str(i):dict(old=targets[i-1][1],new=new,original=state,replacement='loaded')}),p,'https://example.invalid/guide.xml')
    for i,(_,_,brand) in enumerate(examples,1):repair(i,'failed_twice' if i%2 else 'missing',logo(brand))
    try:repair(11,'loaded',logo('hbo'));raise AssertionError('working logo overwritten')
    except ValueError:pass
    assert [tuple(r) for r in c.execute('select logo,tvg_id,user_tvg_id,user_tvg_source_id from channels order by id')]==[(logo(b),'original.id','custom.id',9) for _,_,b in examples]+[(v,'original.id','custom.id',9) for _,v in targets[5:]]
print('PASS: HBO Max, DAZN, PadelTV, Viaplay, Eurosport Extra fallback; no cross-country, conflicting or linear channel logos, working original and EPG preserved')
