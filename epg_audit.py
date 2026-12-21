"""Read-only comparison against the local XMLTV guide. No arbitrary URL fetches."""
import datetime as dt
import re
import threading
import time
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

GUIDE=Path.home()/'.tivimate-editor'/'epg.xml'
GUIDE_URL=''
_CACHE=None
_LOCK=threading.Lock()
def safe_url(value):
    try:
        u=urlsplit(value or '')
        return value if u.scheme in ('http','https') and u.hostname and not u.username and not u.password else ''
    except ValueError:
        return ''
def norm(value):
    s=unicodedata.normalize('NFKC',value or '').casefold().strip()
    # Remove quality suffixes only, never channel numbers/regions.
    s=re.sub(r'\s*\[(?:multi-audio|test)\]\s*$', '',s)
    s=re.sub(r'(?:\s+(?:uhd|fhd|hd|sd|4k|hevc|h265|h264))+$','',s)
    return re.sub(r'[^\w]+','',s)
def timestamp(v):
    try:
        return dt.datetime.strptime(v[:20],'%Y%m%d%H%M%S %z').timestamp()
    except (ValueError,TypeError):
        return None
def guide_index(path=GUIDE):
    global _CACHE
    path=Path(path)
    st=path.stat(); key=(str(path),st.st_mtime_ns,st.st_size)
    with _LOCK:
        if _CACHE and _CACHE[0]==key and time.time()-_CACHE[1]<90:return _CACHE[2]
        if st.st_size>350*1024*1024:raise ValueError('EPG-filen er for stor for kontrollen.')
        now=time.time(); channels={}; names=defaultdict(list); current={}; upcoming={}
        with path.open('rb') as fh:
            it=ET.iterparse(fh,events=('start','end')); _,root=next(it)
            for event,e in it:
                if event!='end':continue
                if e.tag=='channel':
                    cid=e.get('id','')
                    nn=[x.text.strip() for x in e.findall('display-name') if x.text and x.text.strip()]
                    icon=e.find('icon'); logo=safe_url(icon.get('src')) if icon is not None else ''
                    if cid and nn:
                        channels[cid]={'id':cid,'names':nn,'logo':logo}
                        for k in set(map(norm,nn)):
                            if k:names[k].append(cid)
                    root.remove(e)
                elif e.tag=='programme':
                    cid=e.get('channel',''); start=timestamp(e.get('start','')); stop=timestamp(e.get('stop',''))
                    if start is not None and stop is not None and stop>start and stop>now:
                        title=e.findtext('title') or ''
                        rec={'title':title[:300],'start':start,'stop':stop}
                        if start<=now:
                            if cid not in current or start>current[cid]['start']:current[cid]=rec
                        elif cid not in upcoming or start<upcoming[cid]['start']:upcoming[cid]=rec
                    root.remove(e)
        data=(channels,names,current,upcoming,st.st_mtime)
        _CACHE=(key,time.time(),data)
        return data
# Only explicit event-channel labels, never the name of a sport inside a title.
# Keep countries separate and never borrow logos from linear channels.
_FAMILY_NAMES={'hbomax':'HBO Max','dazn':'DAZN','padeltv':'PadelTV','viaplay':'Viaplay','eurosportextra':'Eurosport Extra'}
_COUNTRIES=r'(?:se|no|dk|fi|is|uk|ie|us|au|nz|pl|de|es|it|fr|nl|be|pt|ch|at|ca)'
def event_family(value):
    s=unicodedata.normalize('NFKC',value or '').casefold().strip()
    m=re.match(r'^\[\s*(hbo\s*max|dazn|viaplay|padel[- ]?tv|eurosport\s+extra)\s*('+_COUNTRIES+r')?\s*\](?:\s|$)',s)
    if m:
        brand=re.sub(r'[-\s]','',m[1])
        region=m[2] or ''
        # Untagged PadelTV is a distinct event label in XMLTV guides.
        return (brand,region) if region or brand=='padeltv' else None
    m=re.match(r'^('+_COUNTRIES+r')\s*:\s*(.*)$',s)
    if not m:return None
    region,tail=m.groups()
    tail=re.sub(r'\s*\[live during events only\]\s*$','',tail)
    tail=re.sub(r'(?:\s+(?:uhd|fhd|hd|sd|4k|hevc|h265|h264))+$','',tail)
    patterns=[
        ('hbomax',r'hbo\s*max\s+(?:event|extra|play)\s*\d+'),
        ('dazn',r'dazn\s+event\s*\d+'),
        ('padeltv',r'padel[- ]?tv\s+(?:event\s*)?\d+'),
        ('viaplay',r'viaplay\s+(?:event|extra|ppv)\s*\d+'),
        ('eurosportextra',r'eurosport\s+extra\s+(?:play(?:er)?\s*)?\d+'),
    ]
    for brand,pattern in patterns:
        if re.fullmatch(pattern,tail):return brand,region
    return None

def family_logo_index(guide):
    logos=defaultdict(set)
    for row in guide.values():
        logo=safe_url(row.get('logo'))
        if not logo:continue
        families={event_family(name) for name in row['names']}
        families.discard(None)
        # An XMLTV record with two different provider or country tags is not evidence.
        if len(families)==1:logos[next(iter(families))].add(logo)
    return {key:next(iter(urls)) for key,urls in logos.items() if len(urls)==1}

def compare(channels,index,provider=False,source_id=None):
    guide,names,current,upcoming,mtime=index
    out=[]
    families=family_logo_index(guide)
    for c in channels:
        manual_id=str(c.get('user_tvg_id') or '').strip()
        selected_manual=bool(manual_id and source_id is not None and c.get('user_tvg_source_id')==source_id)
        orig=((manual_id if selected_manual or (source_id is None and not provider and c.get('user_tvg_source_id') in (None,'',0,-1)) else '') or c.get('tvg_id') or '').strip()
        # Match the original channel identity, not a user-renamed event title.
        cn=norm(c.get('name')); al=norm(c.get('label')); tn=norm(c.get('tvg_name'))
        exact=guide.get(orig)
        exact_name=bool(exact and any(norm(n) in (cn,al,tn) for n in exact['names']))
        ids=names.get(cn,[]) or names.get(tn,[]) or names.get(al,[])
        # EPG Manager publishes several alias IDs for the same channel.
        # Select its stable canonical id when there is exactly one such match.
        stable=[x for x in ids if x.startswith('epgm.')]
        candidate=stable[0] if len(stable)==1 else ids[0] if len(ids)==1 else None
        if exact and exact_name:
            status='match'; chosen=orig
        elif candidate:
            status='suggestion';chosen=candidate
        elif exact:
            status='uncertain';chosen=orig
        elif ids:
            status='ambiguous';chosen=None
        else:
            status='missing';chosen=None
        match=guide.get(chosen,{})
        backup_logo=safe_url(c.get('logo'))
        guide_logo=match.get('logo','')
        # Logo matching is independent of EPG matching. Exact original channel
        # names may have several EPG IDs; require unanimous nonempty logo URLs.
        full_name=' '.join(str(c.get('name') or '').casefold().split())
        logo_candidates=[guide[cid] for cid in names.get(cn,[])]
        exact_logo_names=[g for g in logo_candidates if any(
            ' '.join(n.casefold().split())==full_name for n in g['names'])]
        candidate_logos={g.get('logo','') for g in logo_candidates}
        consensus_logo=next(iter(candidate_logos)) if (
            full_name and exact_logo_names and len(candidate_logos)==1 and '' not in candidate_logos) else ''
        # Keep EPG ID/now/next untouched even if the EPG match is ambiguous.
        if consensus_logo and status in ('ambiguous','suggestion','missing','uncertain'):
            guide_logo=consensus_logo
        logo_consensus=bool(consensus_logo and guide_logo==consensus_logo and len(logo_candidates)>1)
        id_logo_match=bool(status=='match' and guide_logo and (
            not exact_logo_names or all(g.get('logo')==guide_logo for g in exact_logo_names)))
        logo_repair_match=bool(id_logo_match or (consensus_logo and guide_logo==consensus_logo))
        # Last resort: a uniquely identified event provider has one common logo
        # in this guide. No guessed EPG ID, no overriding contradictory direct hits.
        family_label=''
        if not logo_repair_match and not guide_logo and status=='missing' and not ids and not exact:
            family=event_family(c.get('name'))
            fallback=families.get(family)
            if fallback:
                guide_logo=fallback
                logo_repair_match=True
                family_label=_FAMILY_NAMES[family[0]]+(' '+family[1].upper() if family[1] else '')
        if not backup_logo:ls='missing'
        elif not guide_logo:ls='unknown'
        elif backup_logo==guide_logo:ls='same'
        else:ls='different'
        out.append({'id':c['id'],'epg':status,'approved':bool(selected_manual and status=='match'),'original_id':orig,'match_id':chosen,'guide_name':' / '.join(match.get('names',[])[:3]),'backup_logo':backup_logo,'guide_logo':guide_logo,'logo_status':ls,'logo_repair_match':logo_repair_match,'logo_consensus':logo_consensus,'logo_family':family_label,'now':current.get(chosen),'next':upcoming.get(chosen),'can_apply':status in ('match','suggestion'),'can_approve':status=='suggestion' and bool(cn and any(norm(n)==cn for n in match.get('names',[]))) and bool(current.get(chosen) or upcoming.get(chosen)) and not (str(c.get('user_tvg_id') or '').strip() or c.get('user_tvg_source_id') not in (None,'',0,-1))})
    return {'rows':out,'updated':mtime}
