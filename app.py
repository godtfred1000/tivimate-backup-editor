import backup_formats as formats
import os, sqlite3, io, zipfile, hashlib, hmac, secrets, json, time, threading, argparse, tempfile, gzip, urllib.request, shutil
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, urlsplit
from http.cookies import SimpleCookie
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
import epg_audit
import urllib.error
import socket
import xml.etree.ElementTree as ET

MAX=64*1024*1024
PLAYLIST_MAX_BYTES=192*1024*1024
PLAYLIST_MAX_ROWS=300000
PASSWORD_BYTES=bytes([2,48,98,48,96,13,22,25,55,42,47,2,98,6,4,1,28,13,2,1,64,2,4,108,4,55,6])
class PlaylistSizeError(ValueError): pass

def playlist_backup(payload):
    import schema533
    items = payload['rows']
    if not items or len(items)>PLAYLIST_MAX_ROWS:
        raise ValueError()
    c = sqlite3.connect(':memory:')
    files = {
        'ar.tvplayer.tv_preferences.xml': b'<map><int name="tvPlayerBgMigrationVersion" value="2"/><int name="prefVersion" value="1"/></map>',
        'ar.tvplayer.tv_playlist_categories_prefs.xml': b'<map><int name="prefVersion" value="1"/></map>'
    }
    flags = bytes([2,2])
    try:
        c.executescript(schema533.SQL)
        pid = c.execute("""insert into playlists
            (name,url,is_vod,is_enabled,auto_update,update_interval_hours,last_update_time,
            include_tv_channels,include_vod,is_expanded,is_expanded_in_movies,is_expanded_in_series,
            tvg_urls,tvg_shift,channel_count,movie_count,series_count,is_visible_in_all_channels,
            is_visible_in_all_favorites,logos_priority,groups_sorting,prev_groups_sorting,
            movie_groups_sorting,prev_movie_groups_sorting,series_groups_sorting,prev_series_groups_sorting,
            are_new_groups_visible,are_new_movie_groups_visible,are_new_series_groups_visible)
            values(?,?,0,1,0,24,?,1,0,1,1,1,'',0,?,0,0,1,1,1,1,1,1,1,1,1,1,1,1)""",
            ({'xtream':'Xtream API','m3u':'M3U'}.get(payload.get('source'),'TV')+' · '+time.strftime('%Y-%m-%d %H%M%S'),
             'https://example.invalid/'+secrets.token_hex(8)+'.m3u',int(time.time()*1000),len(items))).lastrowid
        c.execute("insert into playlist_tvg_source_assignments(playlist_id,priority) values(?,0)",(pid,))
        guide = payload.get('guide')
        if guide:
            parsed = urlsplit(guide)
            if parsed.scheme not in ('https','http') or not parsed.hostname or parsed.username is not None:
                raise ValueError()
            sid = c.execute("insert into tvg_sources(playlist_id,type,name,url,time_offset,last_update_time) values(?,1,'Xtream XMLTV',?,0,0)",(pid,guide)).lastrowid
            c.execute("update playlist_tvg_source_assignments set tvg_source_id=? where playlist_id=?",(sid,pid))
        groups = {}
        for pos, item in enumerate(items):
            url = item['url']
            parsed = urlsplit(url)
            if parsed.scheme not in ('http','https','rtsp','rtmp','udp','rtp') or not parsed.netloc or any(ord(ch)<32 for ch in url):
                raise ValueError()
            group = item['group'].strip() or 'TV'
            if group not in groups:
                gid = c.execute("""insert into channel_groups(playlist_id,name,is_custom,position_in_playlist)
                    values(?,?,0,?)""",(pid,group,len(groups))).lastrowid
                groups[group] = [gid,0]
            gid, index = groups[group]
            groups[group][1] += 1
            cid = c.execute("""insert into channels
                (playlist_id,name,url,logo,original_group_id,tvg_id,tvg_name,tvg_shift,tvg_ch_no,
                drm_scheme,drm_license_url,position_in_playlist,position_in_group,is_visible,is_blocked,
                is_favorite,last_turn_on_time,last_group_type_id,last_group_playlist_id,watch_time,
                display_mode,user_tvg_id,blocked_tvg_ids)
                values(?,?,?,?,?,?,'',0,-1,'','',?,?,1,0,?,0,0,0,0,1,'','')""",
                (pid,item['name'],url,item['logo'],gid,item['epg'],pos,index,int(bool(item['favorite'])))).lastrowid
            c.execute('insert into channel_group_links(channel_id,group_id) values(?,?)',(cid,gid))
        c.commit()
        result = pack(dict(db=c,files=files,flags=flags))
        if len(result)>MAX:
            raise PlaylistSizeError('Den nye backupen er over 64 MiB. Velg færre kanaler.')
        return result
    finally:
        c.close()

def key(s): return hashlib.pbkdf2_hmac('sha256',PASSWORD_BYTES,s+b'k9Hm4xRpQ2nVbT7w',100000,32)
def unpack(data):
    kind = formats.identify(data) if len(data) <= MAX else formats.UNKNOWN
    if kind != formats.V1:
        raise ValueError(formats.ERRORS[kind])
    return unpack_v1(data)


def unpack_v1(data):
    k=key(data[1:17])
    if not hmac.compare_digest(hmac.digest(k,data[:-32],'sha256'),data[-32:]): raise ValueError('Ugyldig eller ikke støttet backup.')
    dec=Cipher(algorithms.AES(k),modes.CTR(data[21:37])).decryptor()
    with zipfile.ZipFile(io.BytesIO(dec.update(data[37:-32])+dec.finalize())) as z:
        if len(z.infolist())>32 or sum(i.file_size for i in z.infolist())>256*1024*1024: raise ValueError('Backupen er for stor.')
        originals={n:z.read(n) for n in z.namelist()}
    db=originals.pop('TvPlayer.db')
    conn=sqlite3.connect(':memory:',check_same_thread=False)
    conn.row_factory=sqlite3.Row
    raw=db[:18]+b'\x01\x01'+db[20:]
    if hasattr(conn,'deserialize'):conn.deserialize(raw)
    else:
        # Python 3.9/3.10 on macOS: import into memory through a private temp file.
        with tempfile.TemporaryDirectory() as d:
            fp=Path(d)/'db.sqlite';fp.write_bytes(raw)
            source=sqlite3.connect(str(fp))
            try:source.backup(conn)
            finally:source.close()
    if conn.execute('pragma quick_check').fetchone()[0]!='ok': raise ValueError('Databasen er skadet.')
    required={'channels','channel_groups','playlists','channel_group_options','channel_group_links','channel_manual_positions','tvg_sources'}
    if not required <= {r[0] for r in conn.execute("select name from sqlite_master where type='table'")}: raise ValueError('Ukjent databasestruktur.')
    return conn,originals,db[18:20]
def pack(session):
    kind = session.get('backup_format', formats.V1)
    if kind != formats.V1:
        raise ValueError(formats.ERRORS.get(kind, formats.ERRORS[formats.UNKNOWN]))
    return pack_v1(session)


def pack_v1(session):
    c=session['db']
    if c.execute('pragma integrity_check').fetchone()[0]!='ok': raise ValueError('Databasekontroll mislyktes.')
    if hasattr(c,'serialize'):db=c.serialize()
    else:
        with tempfile.TemporaryDirectory() as d:
            fp=Path(d)/'db.sqlite';dest=sqlite3.connect(str(fp))
            try:c.backup(dest)
            finally:dest.close()
            db=fp.read_bytes()
    db=db[:18]+session['flags']+db[20:]
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,v in session['files'].items():z.writestr(n,v)
        z.writestr('TvPlayer.db',db)
    salt=secrets.token_bytes(16);iv=secrets.token_bytes(16);k=key(salt)
    enc=Cipher(algorithms.AES(k),modes.CTR(iv)).encryptor()
    result=b'\x01'+salt+(100000).to_bytes(4,'big')+iv+enc.update(b.getvalue())+enc.finalize()
    return result+hmac.digest(k,result,'sha256')
def rows(c,q,args=()):return [dict(r) for r in c.execute(q,args)]
def options(c,g):
    row=c.execute('select playlist_id from channel_groups where id=? and deleted_time is null',(g,)).fetchone()
    if row is None or row[0] is None:raise ValueError('Ukjent gruppe.')
    p=row[0]
    c.execute('insert or ignore into channel_group_options(type,playlist_id,group_id,sorting,prev_sorting,is_visible,are_favorites_only) values(4,?,?,1,1,1,0)',(p,g))
    return p
def list_groups(c,p):
    return rows(c,"select g.id,g.name,coalesce(o.custom_group_name,g.name) label,g.is_custom,coalesce(o.is_visible,1) visible,(select count(*) from channel_group_links l join channels ch on ch.id=l.channel_id where l.group_id=g.id and ch.deleted_time is null) count from channel_groups g left join channel_group_options o on o.group_id=g.id and o.type=4 and o.playlist_id=g.playlist_id where g.playlist_id=? and g.deleted_time is null order by coalesce(o.manual_position,g.position_in_playlist),g.id",(p,))
def list_channels(c,p,g=None,q=''):
    where=['ch.playlist_id=?','ch.deleted_time is null'];args=[p]
    if g is not None:where.append('exists(select 1 from channel_group_links l where l.channel_id=ch.id and l.group_id=?)');args.append(g)
    if q: where.append("coalesce(nullif(ch.custom_name,''),ch.name) like ?");args.append('%'+q+'%')
    sort='ch.position_in_playlist'
    if g is not None:sort='coalesce((select position from channel_manual_positions m where m.channel_id=ch.id and m.group_id='+str(int(g))+' and m.type=4),ch.position_in_group)'
    return rows(c,"select ch.id,ch.name,coalesce(nullif(ch.custom_name,''),ch.name) label,ch.is_favorite favorite,ch.is_visible visible,ch.logo,ch.tvg_id,ch.tvg_name,ch.user_tvg_id,ch.user_tvg_source_id from channels ch where "+' and '.join(where)+' order by '+sort+',ch.id',args)
def group_order(c,p,ids):
    current=list_groups(c,p)
    if len(ids)!=len(set(ids)) or set(ids)!={r['id'] for r in current}:raise ValueError('Gruppelisten har endret seg.')
    visible={r['id']:bool(r['visible']) for r in current}
    c.execute('update playlists set prev_groups_sorting=case when groups_sorting<>4 then groups_sorting else prev_groups_sorting end, groups_sorting=4 where id=?',(p,))
    visible_pos=0
    for i,g in enumerate(ids):
        options(c,g)
        manual=visible_pos if visible[g] else i
        if visible[g]:visible_pos+=1
        c.execute('update channel_group_options set manual_position=? where group_id=? and type=4 and playlist_id=?',(manual,g,p))
        c.execute('update channel_groups set position_in_playlist=? where id=?',(i,g))
def guide_source_id(c,p,url):
    if not url:return None
    row=c.execute('select id from tvg_sources where url=? and (playlist_id is null or playlist_id=?)',(url,p)).fetchone()
    return row[0] if row else None

def ensure_guide_source(c,p,url,allow_add=False):
    sid=guide_source_id(c,p,url)
    if sid is None:
        if not allow_add:raise ValueError('EPG-kilden er ikke registrert i backupen.')
        if not url or len(url)>5000:raise ValueError('Bruk en EPG-URL, ikke en lokal XMLTV-fil.')
        u=urlsplit(url)
        if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.fragment:
            raise ValueError('Bruk en gyldig HTTP(S)-adresse til EPG-kilden.')
        if c.execute('select id from tvg_sources where url=?',(url,)).fetchone():
            raise ValueError('Denne EPG-kilden tilhører en annen spilleliste. Ingen endring ble gjort.')
        # TiviMate 5.3.3: type 1 is the XMLTV URL source, verified in the user's original backup.
        # Global source, enabled only for the current playlist; empty HTTP cache forces an initial refresh.
        sid=c.execute('insert into tvg_sources(playlist_id,type,name,url,time_offset,etag,last_modified,last_file_size,last_update_time) values(null,1,?,?,0,null,null,null,0)',('Egen EPG – Backup Editor',url)).lastrowid
    if not c.execute('select 1 from playlist_tvg_source_assignments where playlist_id=? and tvg_source_id=?',(p,sid)).fetchone():
        priority=c.execute('select coalesce(max(priority),-1)+1 from playlist_tvg_source_assignments where playlist_id=?',(p,)).fetchone()[0]
        c.execute('insert into playlist_tvg_source_assignments(playlist_id,tvg_source_id,priority) values(?,?,?)',(p,sid,priority))
    return sid

def mutate(c,a,guide_path=None,guide_url=None,provider=False):
    op=a['op'];p=int(a.get('playlist',0));g=int(a.get('group',0))
    if op=='new_group':
        if not c.execute('select id from playlists where id=?',(p,)).fetchone():raise ValueError('Ugyldig spilleliste.')
        name=str(a['name']).strip()
        if not name:raise ValueError('Gruppen må ha navn.')
        pos=c.execute('select coalesce(max(position_in_playlist),-1)+1 from channel_groups where playlist_id=?',(p,)).fetchone()[0]
        g=c.execute('insert into channel_groups(playlist_id,name,is_custom,position_in_playlist) values(?,?,1,?)',(p,name[:200],pos)).lastrowid
        options(c,g)
        c.execute('update channel_group_options set sorting=5,manual_position=? where group_id=? and type=4',(pos,g))
        group_order(c,p,[g]+[r['id'] for r in list_groups(c,p) if r['id']!=g])
    elif op=='group_edit':
        p=options(c,g)
        c.execute('update channel_group_options set custom_group_name=?,is_visible=? where group_id=? and type=4',(str(a['name']).strip()[:200] or None,int(bool(a['visible'])),g))
        if c.execute('select groups_sorting from playlists where id=?',(p,)).fetchone()[0]==4:group_order(c,p,[r['id'] for r in list_groups(c,p)])
    elif op=='group_order':
        ids=[int(i) for i in a['ids']]
        group_order(c,p,ids)
    elif op=='channel_edit':
        cid=int(a['id']);src=a.get('source')
        if src not in ('',None) and not c.execute('select id from tvg_sources where id=?',(int(src),)).fetchone():raise ValueError('Ukjent EPG-kilde.')
        c.execute('update channels set custom_name=?,is_favorite=?,is_visible=?,logo=?,user_tvg_id=?,user_tvg_source_id=? where id=? and playlist_id=?',(str(a['name']).strip()[:250] or None,int(bool(a['favorite'])),int(bool(a['visible'])),str(a['logo'])[:4000],str(a['epg'])[:1000],int(src) if src not in ('',None) else None,cid,p))
    elif op=='bulk':
        ids=list(dict.fromkeys(int(x) for x in a['ids']))
        if not ids:raise ValueError('Velg kanaler først.')
        for cid in ids:
            if not c.execute('select id from channels where id=? and playlist_id=? and deleted_time is null',(cid,p)).fetchone():raise ValueError('Ukjent kanal.')
        if a['action'] in ('hide','show','favorite','unfavorite'):
            col='is_visible' if a['action'] in ('hide','show') else 'is_favorite';val=int(a['action'] in ('show','favorite'))
            c.executemany('update channels set '+col+'=? where id=?',[(val,cid) for cid in ids])
        else:
            target=int(a['target'])
            t=c.execute('select playlist_id,is_custom from channel_groups where id=? and deleted_time is null',(target,)).fetchone()
            if not t or t[0]!=p or not t[1]:raise ValueError('Målgruppen må være en egen gruppe i samme spilleliste.')
            c.executemany('insert or ignore into channel_group_links(channel_id,group_id) values(?,?)',[(cid,target) for cid in ids])
            if a['action']=='move' and g and g!=target:c.executemany('delete from channel_group_links where channel_id=? and group_id=?',[(cid,g) for cid in ids])
    elif op=='channel_order':
        ids=[int(x) for x in a['ids']]
        if options(c,g)!=p or len(ids)!=len(set(ids)) or set(ids)!={r['id'] for r in list_channels(c,p,g)}:raise ValueError('Vis hele gruppen før sortering.')
        c.execute('update channel_group_options set sorting=5 where group_id=? and type=4',(g,))
        c.execute('delete from channel_manual_positions where type=4 and group_id=? and playlist_id=?',(g,p))
        c.executemany('insert into channel_manual_positions(channel_id,type,playlist_id,group_id,position) values(?,4,?,?,?)',[(cid,p,g,i) for i,cid in enumerate(ids)])
    elif op=='audit_apply':
        ids=set(map(int,a.get('ids',[])))
        if not ids:raise ValueError('Velg kanaler først.')
        mode=a.get('mode')
        if mode not in ('epg','logo','logo_repair','suggestions'):raise ValueError('Ukjent kontrollhandling.')
        allrows=list_channels(c,p)
        chosen=[x for x in allrows if x['id'] in ids]
        if len(chosen)!=len(ids):raise ValueError('Ukjent kanal.')
        audit=epg_audit.compare(chosen,epg_audit.guide_index(guide_path or epg_audit.GUIDE),provider=provider,source_id=guide_source_id(c,p,guide_url or epg_audit.GUIDE_URL))['rows']
        valid=[r for r in audit if (r['logo_repair_match'] and r['guide_logo'] if mode=='logo_repair' else r['can_apply'] and (r['guide_logo'] if mode=='logo' else r['match_id']))]
        if mode=='suggestions':
            expected=a.get('expected',{})
            valid=[r for r in valid if r['can_approve'] and expected.get(str(r['id']))==r['match_id']]
            if len(valid)!=len(ids):raise ValueError('Forslagene har endret seg, mangler program eller har en manuell EPG-kobling. Kontroller på nytt.')
        if mode=='logo':
            missing={r['id'] for r in chosen if not str(r.get('logo') or '').strip()}
            valid=[r for r in valid if r['id'] in missing]
            if len(valid)!=len(ids):raise ValueError('Bare kanaler uten eksisterende logo kan fylles. Kontroller på nytt.')
        if mode=='logo_repair':
            # The desktop browser checks actual image decoding. Never accept a stale
            # result or replace a nonempty URL without reliable logo identity.
            proof=a.get('logo_checks',{})
            original={r['id']:r.get('logo') or '' for r in chosen}
            def allowed(r):
                item=proof.get(str(r['id']),{})
                old=original[r['id']]
                if item.get('old')!=old or item.get('new')!=r['guide_logo'] or item.get('replacement')!='loaded':return False
                if not r['logo_repair_match']:return False
                if not old.strip():return item.get('original')=='missing'
                return (epg_audit.safe_url(old) and old!=r['guide_logo']
                        and item.get('original')=='failed_twice')
            valid=[r for r in valid if allowed(r)]
            if len(valid)!=len(ids):raise ValueError('Logokontrollen er endret, eller en logo er ikke bekreftet som manglende/defekt. Kontroller på nytt.')
        if not valid:raise ValueError('Ingen sikre navnetreff å oppdatere.')
        if mode in ('logo','logo_repair'):
            c.executemany('update channels set logo=? where playlist_id=? and id=?',[(r['guide_logo'],p,r['id']) for r in valid])
        else:
            if guide_path and not guide_url:raise ValueError('XMLTV-fil gir kontroll og logoer, men EPG-koblinger krever en registrert EPG-URL.')
            sid=ensure_guide_source(c,p,guide_url or epg_audit.GUIDE_URL,allow_add=mode=='suggestions' and a.get('allow_add_source') is True and not provider and bool(guide_url))
            c.executemany('update channels set user_tvg_id=?,user_tvg_source_id=? where playlist_id=? and id=?',[(r['match_id'],sid,p,r['id']) for r in valid])
    elif op=='epg_edit':
        c.execute('update tvg_sources set name=?,url=? where id=?',(str(a['name'])[:200],str(a['url'])[:5000],int(a['id'])))
    else:raise ValueError('Ukjent handling.')
    c.commit()
SESSIONS={}; LOCK=threading.RLock()
DESKTOP_GUIDE_MAX=350*1024*1024
def guide_error(e):
    # Never return request URLs, which may include provider credentials.
    if isinstance(e,urllib.error.HTTPError):return f'EPG-serveren svarte HTTP {e.code}. Kontroller abonnement og tilkobling.'
    if isinstance(e,(TimeoutError,socket.timeout)):return 'EPG-serveren svarte ikke innen tidsfristen. Prøv igjen.'
    if isinstance(e,urllib.error.URLError):return 'Kunne ikke koble til EPG-serveren. Kontroller nettverk, DNS og om serveren er tilgjengelig.'
    if isinstance(e,(ET.ParseError,EOFError,StopIteration,OSError)):return 'Kunne ikke lese XMLTV-filen. Serveren kan ha sendt en feilside eller avbrutt overføringen.'
    if isinstance(e,ValueError):return 'Ugyldig XMLTV eller fil over 350 MB.'
    return 'Kunne ikke hente programguiden.'
def provider_sources(c,p):
    return rows(c,"select id,name,playlist_id from tvg_sources where (playlist_id is null or playlist_id=?) and url is not null and url<>'' order by case when playlist_id=? then 0 else 1 end,id",(p,p))
def start_guide_job(s,home,url,kind,label,p,settings_home=None):
    if s.get('guide_job',{}).get('state')=='loading':raise ValueError('En EPG-kilde lastes allerede.')
    if urlsplit(url).scheme not in ('http','https') or not urlsplit(url).hostname:raise ValueError('Skriv en gyldig HTTP(S)-URL.')
    job={'state':'loading','message':'Henter og kontrollerer XMLTV …'};s['guide_job']=job
    # Fetch off the request thread, so a slow provider cannot time out browser requests.
    def worker():
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (TiviMate Backup Editor)','Accept':'application/xml,text/xml,*/*','Accept-Encoding':'gzip'})
            with urllib.request.urlopen(req,timeout=90) as f:path=save_guide(f,home)
            epg_audit.guide_index(path)
            with LOCK:
                if s.get('guide_job') is job:
                    old=s.get('guide_path')
                    s.update(guide_path=path,guide_url=url,guide_kind=kind,guide_label=label,guide_playlist=p)
                    if old and old!=path and old.parent.parent==home.parent and old.parent!=home.parent:shutil.rmtree(old.parent,ignore_errors=True)
                    job.update(state='ready',message='EPG-kilden er klar.')
                    if kind=='own' and settings_home is not None:
                        try:write_private(settings_home/'Own-EPG.json',json.dumps({'url':url}).encode())
                        except OSError:job['message']='EPG lastet, men URL kunne ikke lagres lokalt.'
                else:shutil.rmtree(home,ignore_errors=True)
        except Exception as e:
            shutil.rmtree(home,ignore_errors=True)
            with LOCK:job.update(state='error',message=guide_error(e))
    threading.Thread(target=worker,daemon=True).start()

def write_private(path,data):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,tmp=tempfile.mkstemp(dir=str(path.parent))
    try:
        with os.fdopen(fd,'wb') as out:out.write(data)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def own_epg_preference(c,p,home):
    def safe(v):
        try:
            u=urlsplit(v or '')
            return v if len(v)<=5000 and u.scheme in ('http','https') and u.hostname and not u.username and not u.password and not u.fragment else ''
        except (ValueError,TypeError):return ''
    try:remembered=safe(json.loads((home/'Own-EPG.json').read_text()).get('url',''))
    except (OSError,ValueError,AttributeError):remembered=''
    try:
        registered=list(dict.fromkeys(safe(r[0]) for r in c.execute(
            "select url from tvg_sources where name='Egen EPG – Backup Editor' and (playlist_id is null or playlist_id=?)",(p,)) if safe(r[0])))
    except sqlite3.OperationalError:registered=[]
    # Automatically fetch only a previously selected URL, or a unique explicitly
    # designated own source in the user's imported backup.
    if remembered in registered:return remembered
    if len(registered)==1:return registered[0]
    if len(registered)>1:return ''
    return remembered

def save_latest(s,data=None):
    data=pack(s) if data is None else data
    write_private(s['backup_dir']/'Latest.tmb',data)
    return data

def save_guide(stream,home):
    home.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,tmp=tempfile.mkstemp(dir=str(home));total=0
    try:
        with os.fdopen(fd,'wb') as out:
            while True:
                b=stream.read(1024*1024)
                if not b:break
                total+=len(b)
                if total>DESKTOP_GUIDE_MAX:raise ValueError('EPG-filen er for stor (maks 350 MB).')
                out.write(b)
        # Expand gzip with a bounded output size.
        with open(tmp,'rb') as f:compressed=f.read(2)==b'\x1f\x8b'
        if compressed:
            with gzip.open(tmp,'rb') as gz:
                return save_guide(gz,home)
        with open(tmp,'rb') as f:
            import xml.etree.ElementTree as ET
            _,root=next(ET.iterparse(f,events=('start',)))
            if root.tag!='tv':raise ValueError('Filen er ikke XMLTV.')
        target=home/'guide.xml';os.replace(tmp,target)
        return target
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
class LimitedBody:
    def __init__(self,stream,n):self.stream=stream;self.n=n
    def read(self,size):
        if self.n==0:return b''
        b=self.stream.read(min(size,self.n));self.n-=len(b)
        if not b and self.n:raise ValueError('Ufullstendig filoverføring.')
        return b

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,code,data,typ='application/json',cookie=None,filename=None):
        if isinstance(data,(dict,list)):data=json.dumps(data,ensure_ascii=False).encode()
        if isinstance(data,str):data=data.encode()
        self.send_response(code);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: http: https:; frame-ancestors 'none'")
        if cookie:self.send_header('Set-Cookie','session='+cookie+'; HttpOnly; SameSite=Strict; Path=/')
        if filename:self.send_header('Content-Disposition','attachment; filename="'+filename+'"')
        self.end_headers();self.wfile.write(data)
    def session(self):
        try:
            c=SimpleCookie(self.headers.get('Cookie',''));return SESSIONS.get(c['session'].value)
        except (KeyError,ValueError):return None
    def body(self,limit=MAX):
        n=int(self.headers.get('Content-Length','0'))
        if n<1 or n>limit:raise ValueError('Ugyldig filstørrelse.')
        return self.rfile.read(n)
    def desktop_guard(self):
        if not getattr(self.server,'desktop',False):return True
        if self.headers.get('Host') not in ('127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port)):return False
        origin=self.headers.get('Origin')
        return not origin or origin in ('http://127.0.0.1:'+str(self.server.server_port),'http://localhost:'+str(self.server.server_port))
    def do_GET(self):
        if not self.desktop_guard():return self.reply(403,{'error':'Kun lokal tilgang.'})
        path=urlparse(self.path).path
        if path in ('/','/app.js','/i18n.js','/style.css'):
            fn={'/':'index.html','/app.js':'app.js','/i18n.js':'i18n.js','/style.css':'style.css'}[path]
            return self.reply(200,(Path(__file__).parent/fn).read_bytes(),{'/':'text/html; charset=utf-8','/app.js':'text/javascript; charset=utf-8','/i18n.js':'text/javascript; charset=utf-8','/style.css':'text/css; charset=utf-8'}[path])
        with LOCK:
            s=self.session()
            if not s:return self.reply(401,{'error':'Logg inn først.'})
            if path=='/api/status':return self.reply(200,{'ready':'db' in s,'desktop':getattr(self.server,'desktop',False),'guide':bool(s.get('guide_path'))})
            if 'db' not in s:return self.reply(400,{'error':'Importer en backup først.'})
            c=s['db'];q=parse_qs(urlparse(self.path).query)
            try:
                p=int(q.get('p',['0'])[0]);g=int(q['g'][0]) if 'g' in q else None
                if path=='/api/playlists':return self.reply(200,rows(c,'select id,name from playlists order by position,id'))
                if path=='/api/groups':return self.reply(200,list_groups(c,p))
                if path=='/api/channels':return self.reply(200,list_channels(c,p,g,q.get('q',[''])[0]))
                if path=='/api/audit':
                    if getattr(self.server,'desktop',False) and not s.get('guide_path'):
                        return self.reply(400,{'error':'Velg en lokal XMLTV-fil eller EPG-URL først.'})
                    if s.get('guide_kind')=='provider' and s.get('guide_playlist')!=p:
                        return self.reply(400,{'error':'Hent leverandørens EPG for denne spillelisten først.'})
                    sid=guide_source_id(c,p,s.get('guide_url') or epg_audit.GUIDE_URL)
                    result=epg_audit.compare(list_channels(c,p,g,q.get('q',[''])[0]),epg_audit.guide_index(s.get('guide_path',epg_audit.GUIDE)),provider=s.get('guide_kind')=='provider',source_id=sid)
                    result.update(source=s.get('guide_label','XMLTV'),source_registered=sid is not None,source_can_register=bool(s.get('guide_url')) and s.get('guide_kind')=='own');return self.reply(200,result)
                if path=='/api/epg':return self.reply(200,rows(c,'select id,name,url,playlist_id from tvg_sources'))
                if path=='/api/desktop/provider-sources':return self.reply(200,provider_sources(c,p))
                if path=='/api/desktop/own-epg' and getattr(self.server,'desktop',False):
                    return self.reply(200,{'url':own_epg_preference(c,p,self.server.data_dir),'active':bool(s.get('guide_path') and s.get('guide_kind')=='own')})
                if path=='/api/desktop/guide-status':return self.reply(200,s.get('guide_job',{'state':'idle'}))
                if path=='/api/export':
                    data=pack(s)
                    if getattr(self.server,'desktop',False):save_latest(s,data)
                    filename='TiviMate_backup_'+time.strftime('%Y%m%d_%H%M%S')+'_'+secrets.token_hex(6)+'_v5332.tmb'
                    return self.reply(200,data,'application/octet-stream',filename=filename)
                return self.reply(404,{'error':'Ikke funnet.'})
            except Exception:return self.reply(400,{'error':'Kunne ikke lese eller eksportere backupen.'})
    def do_POST(self):
        if self.path in ("/api/xtream", "/api/m3u"):
            import xtream, playlist_sources as sources
            fetch, error = {
                '/api/xtream': (xtream.fetch_live, xtream.ERROR),
                '/api/m3u': (sources.m3u, sources.INVALID),
            }[self.path]
            if not (getattr(self.server, "desktop", False) and self.desktop_guard() and self.session()):
                return self.reply(403, {"error": "Kun lokal tilgang."})
            try:
                if self.path=='/api/m3u' and self.headers.get_content_type()=='application/octet-stream':
                    channels = fetch({'raw':self.body(sources.PLAYLIST_LIMIT)})
                else:
                    channels = fetch(json.loads(self.body()))
            except sources.Oversize:
                return self.reply(400, {"error": sources.TOO_LARGE})
            except Exception:
                return self.reply(400, {"error": error})
            return self.reply(200, channels)
        if not self.desktop_guard():return self.reply(403,{'error':'Kun lokal tilgang.'})
        path=urlparse(self.path).path
        with LOCK:
            try:
                for token,old in list(SESSIONS.items()):
                    if time.time()-old['time']>12*3600:
                        if 'db' in old:old['db'].close()
                        del SESSIONS[token]
                if path=='/api/login':
                    if not hmac.compare_digest(json.loads(self.body()).get('password',''),self.server.password):return self.reply(403,{'error':'Feil passord.'})
                    token=secrets.token_urlsafe(32);SESSIONS[token]={'time':time.time()};return self.reply(200,{'ok':True},cookie=token)
                s=self.session()
                if not s:return self.reply(401,{'error':'Logg inn først.'})
                if getattr(self.server,'desktop',False) and path=='/api/desktop/quit':
                    self.reply(200,{'ok':True})
                    threading.Thread(target=self.server.shutdown,daemon=True).start()
                    return
                if getattr(self.server,'desktop',False) and path in ('/api/desktop/guide-file','/api/desktop/guide-url','/api/desktop/guide-provider'):
                    if 'db' not in s:raise ValueError('Importer en backup først.')
                    if s.get('guide_job',{}).get('state')=='loading':raise ValueError('En EPG-kilde lastes allerede.')
                    home=self.server.data_dir/'Guide'/secrets.token_hex(8)
                    if path.endswith('-file'):
                        n=int(self.headers.get('Content-Length','0'))
                        if not 0<n<=DESKTOP_GUIDE_MAX:raise ValueError('Velg XMLTV-fil under 350 MB.')
                        try:
                            path_saved=save_guide(LimitedBody(self.rfile,n),home)
                            epg_audit.guide_index(path_saved)
                        except Exception as e:
                            shutil.rmtree(home,ignore_errors=True);raise ValueError(guide_error(e))
                        old=s.get('guide_path')
                        if old and old.parent.parent==home.parent:shutil.rmtree(old.parent,ignore_errors=True)
                        s.update(guide_path=path_saved,guide_url=None,guide_kind='own',guide_label='Egen XMLTV-fil',guide_playlist=None,guide_job={'state':'ready','message':'EPG-kilden er klar.'})
                    else:
                        data=json.loads(self.body())
                        if path.endswith('-provider'):
                            p=int(data['playlist']);sid=int(data['id'])
                            if not any(x['id']==sid for x in provider_sources(s['db'],p)):raise ValueError('Ugyldig EPG-kilde.')
                            source=s['db'].execute('select name,url from tvg_sources where id=?',(sid,)).fetchone()
                            start_guide_job(s,home,source['url'],'provider',source['name'],p)
                        else:
                            start_guide_job(s,home,data.get('url','').strip(),'own','Egen EPG-URL',None,self.server.data_dir)
                    return self.reply(200,{'ok':True})
                if path=='/api/import' or (path=='/api/playlist-import' and getattr(self.server,'desktop',False)):
                    if path=='/api/playlist-import':
                        try:
                            payload=json.loads(self.body(PLAYLIST_MAX_BYTES))
                        except ValueError:
                            raise ValueError('Velg færre kanaler. Maks 300 000 oppføringer og 192 MiB ved overføring.') from None
                        if isinstance(payload,dict) and isinstance(payload.get('rows'),list) and len(payload['rows'])>PLAYLIST_MAX_ROWS:
                            raise ValueError('Velg færre kanaler. Maks 300 000 oppføringer og 192 MiB ved overføring.')
                        try:
                            raw=playlist_backup(payload)
                            del payload
                        except PlaylistSizeError:
                            raise
                        except Exception:
                            raise ValueError('Handlingen kunne ikke fullføres. Ingen endring ble lagret.') from None
                    else:
                        raw=self.body()
                    c,files,flags=unpack(raw)
                    if getattr(self.server,'desktop',False):
                        stamp=time.strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)
                        s['backup_dir']=self.server.data_dir/'Backups'/stamp
                        write_private(s['backup_dir']/'Original.tmb',raw)
                        save_latest(s,raw)
                    if 'db' in s:s['db'].close()
                    for attr in ('guide_path','guide_url','guide_kind','guide_label','guide_playlist','guide_job'):s.pop(attr,None)
                    s.update(db=c,files=files,flags=flags,backup_format=formats.V1);return self.reply(200,{'ok':True})
                if path=='/api/mutate':
                    if 'db' not in s:raise ValueError('Importer en backup først.')
                    try:
                        action=json.loads(self.body())
                        if getattr(self.server,'desktop',False):
                            write_private(s['backup_dir']/'Before-last-edit.tmb',pack(s))
                        if action.get('op')=='audit_apply':
                            if not s.get('guide_path'):raise ValueError('Hent EPG først.')
                            if s.get('guide_kind')=='provider' and s.get('guide_playlist')!=int(action['playlist']):raise ValueError('Hent EPG for denne spillelisten først.')
                        mutate(s['db'],action,s.get('guide_path'),s.get('guide_url'),provider=s.get('guide_kind')=='provider')
                    except Exception:s['db'].rollback();raise
                    if getattr(self.server,'desktop',False):
                        try:save_latest(s)
                        except Exception:return self.reply(200,{'ok':True,'autosave':False})
                    return self.reply(200,{'ok':True,'autosave':True})
                if path=='/api/logout':
                    if 'db' in s:s['db'].close()
                    c=SimpleCookie(self.headers.get('Cookie',''));SESSIONS.pop(c['session'].value,None)
                    return self.reply(200,{'ok':True})
                return self.reply(404,{'error':'Ikke funnet.'})
            except ValueError as e:return self.reply(400,{'error':str(e)})
            except Exception:return self.reply(400,{'error':'Handlingen kunne ikke fullføres. Ingen endring ble lagret.'})
if __name__=='__main__':
    from desktop import main
    main()
