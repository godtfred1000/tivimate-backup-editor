const $=id=>document.getElementById(id);let playlists=[],groups=[],channels=[],epgs=[],p=0,g=null,page=0,selected=new Set(),drag=null;const PAGE=100;let activeGuide=null,mainAudit=new Map(),guideBusy=false;
function notice(t,err=false){$('notice').textContent=t;$('notice').className=err?'error':''}
async function api(path,body,raw=false){const opt=body===undefined?{}:{method:'POST',headers:{'Content-Type':raw?'application/octet-stream':'application/json'},body:raw?body:JSON.stringify(body)};const res=await fetch('/api/'+path,opt);let data=await res.json();if(!res.ok)throw Error(t(data.error||'Feil')+(data.detail?' ('+data.detail+')':''));return data}
function run(fn){return async e=>{try{await fn(e)}catch(x){notice(x.message,true)}}}
function show(id){for(const n of ['login','importPanel','workspace'])$(n).hidden=n!==id;$('logout').hidden=id==='login';$('status').textContent=id==='login'?t('Ikke innlogget'):id==='workspace'?t('Backup åpnet'):t('Klar til import')}
function el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e}
function option(v,t){const o=el('option',t);o.value=v;return o}
async function init(){try{if(location.hash.startsWith('#local=')){const password=location.hash.slice(7);history.replaceState(null,'',location.pathname);await api('login',{password});}const s=await api('status');if(s.ready){await load();show('workspace');await restoreOwnGuide()}else show('importPanel')}catch(e){show('login')}}
$('loginForm').onsubmit=run(async e=>{e.preventDefault();await api('login',{password:$('password').value});$('password').value='';show('importPanel');notice('')})
$('logout').onclick=run(async()=>{await api('logout',{});show('login');notice(t('Logget ut. Ulagrede endringer er slettet.'))})
$('importBtn').onclick=run(async()=>{const f=$('file').files[0];if(!f)throw Error(t('Velg en .tmb-fil.'));notice(t('Åpner og kontrollerer backup …'));await api('import',f,true);await load();show('workspace');notice(t('Backup åpnet. Originalfilen er urørt.'));await restoreOwnGuide()})
$('newBackup').onclick=()=>{if(confirm(t('Bytte backup? Eksporter endringene først.')))show('importPanel')}
function offerDriveCopy(blob,filename){
    const dialog=document.createElement('dialog');
    const save=el('button',t('Lagre kopi via Google Disk for datamaskiner'),'primary');
    const skip=el('button',t('Nei takk'));
    const web=el('a',t('Åpne Google Disk'));
    web.href='https://drive.google.com/drive/my-drive';
    web.target='_blank';
    web.rel='noopener noreferrer';
    const error=el('p','','error');
    error.setAttribute('role','alert');
    dialog.append(el('h2',t('Vil du også lagre en kopi på Google Disk?')),
        el('p',filename),el('p',t('Vises ikke backupen i TiviMate? Åpne .tmb-filen i en filbehandler på TV-boksen og velg «Åpne med» → TiviMate. Ta en kopi av dagens oppsett før du gjenoppretter.')),el('p',t('Velg Google Disk → Min disk → TiviMate → Backups. Backupen kan inneholde innloggingsopplysninger. Bruk en privat mappe.')));
    if(typeof window.showSaveFilePicker==='function')dialog.append(save);
    dialog.append(el('p',t('Bruker du Disk på nettet? Åpne Backups og last opp den nedlastede filen manuelt.')),web,error,skip);
    skip.onclick=()=>dialog.close();
    dialog.onclose=()=>dialog.remove();
    dialog.oncancel=e=>{if(save.disabled)e.preventDefault()};
    save.onclick=async()=>{
        save.disabled=skip.disabled=true;
        error.textContent='';
        try{
            const handle=await window.showSaveFilePicker({id:'tivimate-backups',suggestedName:filename});
            const writer=await handle.createWritable();
            await writer.write(blob);
            await writer.close();
            notice(t('Kopien er lagret i valgt mappe. Sjekk synkroniseringen i Google Disk.'));
            dialog.close();
        }catch(err){
            if(err.name!=='AbortError')error.textContent=t('Kunne ikke lagre kopien. Prøv igjen eller last opp filen manuelt.');
        }finally{save.disabled=skip.disabled=false;}
    };
    document.body.append(dialog);
    dialog.showModal();
}
$('export').onclick=run(async()=>{
    $('export').disabled=true;
    notice(t('Lagrer gjeldende backup med alle endringer …'));
    try{
        const res=await fetch('/api/export');
        if(!res.ok)throw Error(t('Kunne ikke eksportere backupen.'));
        const filename=res.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/)?.[1];
        if(!filename)throw Error(t('Eksport mangler filnavn.'));
        const blob=await res.blob();
        const url=URL.createObjectURL(blob);
        const a=document.createElement('a');a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),10000);
        notice(t('Backup eksportert: ')+filename+t(' (og lagret lokalt som Latest.tmb).'));
        offerDriveCopy(blob,filename);
    }finally{$('export').disabled=false;}
});
async function load(){activeGuide=null;mainAudit.clear();$('guideState').textContent=t('EPG ikke kontrollert');playlists=await api('playlists');epgs=await api('epg');$('playlist').replaceChildren(...playlists.map(x=>option(x.id,x.name)));p=Number($('playlist').value);g=null;await refresh()}
$('playlist').onchange=run(async()=>{p=Number($('playlist').value);g=null;mainAudit.clear();if(activeGuide?.kind==='provider')activeGuide=null;await refresh()})
async function refresh(){groups=await api('groups?p='+p);if(g!==null&&!groups.some(x=>x.id===g))g=null;renderGroups();await loadChannels()}
function renderGroups(){let root=$('groups');root.replaceChildren();const all=el('div',t('Alle kanaler'),'group'+(g===null?' active':''));all.onclick=run(async()=>{g=null;renderGroups();await loadChannels()});root.append(all);const s=$('groupSearch').value.toLowerCase();for(const x of groups.filter(x=>x.label.toLowerCase().includes(s))){const d=el('div',undefined,'group'+(g===x.id?' active':'')+(!x.visible?' hiddenGroup':''));d.append(el('span',(x.is_custom?'✦ ':'')+x.label),el('small',String(x.count)),el('span','⠿','grip'));d.draggable=!s;d.onclick=run(async()=>{g=x.id;renderGroups();await loadChannels()});d.ondragstart=e=>{drag={type:'group',id:x.id};e.dataTransfer.setData('text/plain',String(x.id));d.classList.add('dragging')};d.ondragend=()=>{drag=null;d.classList.remove('dragging')};d.ondragover=e=>{if(drag?.type==='group')e.preventDefault()};d.ondrop=run(async e=>{e.preventDefault();if(drag?.type!=='group')return;let ids=groups.map(y=>y.id),a=ids.indexOf(drag.id),b=ids.indexOf(x.id);ids.splice(a,1);ids.splice(b,0,drag.id);await mutate({op:'group_order',ids});await refresh()});root.append(d)};const customs=groups.filter(x=>x.is_custom);$('target').replaceChildren(...customs.map(x=>option(x.id,x.label)))}
$('groupSearch').oninput=renderGroups;
async function loadChannels(){const q=$('channelSearch').value;channels=await api('channels?p='+p+(g===null?'':'&g='+g)+'&q='+encodeURIComponent(q));page=0;selected.clear();mainAudit.clear();renderChannels();if(activeGuide)await refreshMainAudit()}
let timer;$('channelSearch').oninput=()=>{clearTimeout(timer);timer=setTimeout(run(loadChannels),250)}
function renderChannels(){$('approveSuggestions').hidden=![...mainAudit.values()].some(r=>r.can_approve);$('logoHeading').hidden=!$('showLogos').checked;$('guideState').textContent=activeGuide?'EPG: '+activeGuide.label:t('EPG ikke kontrollert');const group=groups.find(x=>x.id===g);$('groupTitle').textContent=group?.label||t('Alle kanaler');$('editGroup').hidden=!group;$('moveTop').hidden=!group;$('orderBtn').hidden=!group||!!$('channelSearch').value;$('count').textContent=channels.length.toLocaleString(locale)+t(' kanaler · ')+selected.size+t(' valgt');const start=page*PAGE,shown=channels.slice(start,start+PAGE);$('channels').replaceChildren();for(const x of shown){const tr=el('tr');const c=el('input');c.type='checkbox';c.checked=selected.has(x.id);c.onchange=()=>{c.checked?selected.add(x.id):selected.delete(x.id);$('count').textContent=channels.length+t(' kanaler · ')+selected.size+t(' valgt')};const td=el('td');td.append(c);const name=el('td',x.label,'name');if(x.label!==x.name)name.append(el('small',x.name));const edit=el('button',t('Rediger'));edit.onclick=()=>channelDialog(x);const editTd=el('td');editTd.append(edit);const logo=$('showLogos').checked?playlistLogoCell(x.logo):el('td');logo.hidden=!$('showLogos').checked;const epg=el('td');const r=mainAudit.get(x.id);epg.append(el('span',r?(r.epg==='match'?(r.approved?t('Godkjent EPG'):r.now?t('Program nå'):t('Ingen program nå')):epgLabels[r.epg]):t('Ikke kontrollert'),r?.epg==='match'&&(r.now||r.approved)?'auditOk':r?'auditWarn':'muted'));if(r?.now)epg.append(el('small',r.now.title));tr.append(td,logo,name,epg,el('td',x.favorite?'★':'☆'),el('td',x.visible?t('Ja'):t('Nei')),editTd);tr.draggable=!!group&&!$('channelSearch').value;tr.ondragstart=e=>{drag={type:'channel',id:x.id};e.dataTransfer.setData('text/plain',String(x.id))};tr.ondragend=()=>drag=null;tr.ondragover=e=>{if(drag?.type==='channel')e.preventDefault()};tr.ondrop=run(async e=>{e.preventDefault();if(drag?.type!=='channel')return;let ids=channels.map(y=>y.id),a=ids.indexOf(drag.id),b=ids.indexOf(x.id);ids.splice(a,1);ids.splice(b,0,drag.id);await mutate({op:'channel_order',ids});await loadChannels()});$('channels').append(tr)}$('pageInfo').textContent=channels.length?start+1+'–'+Math.min(start+PAGE,channels.length)+t(' av ')+channels.length:t('Ingen kanaler');$('prev').disabled=page===0;$('next').disabled=start+PAGE>=channels.length;$('selectAll').checked=channels.length>0&&channels.every(x=>selected.has(x.id))}
$('prev').onclick=()=>{if(page>0)page--;renderChannels()};$('next').onclick=()=>{page++;renderChannels()};$('selectAll').onchange=()=>{selected=$('selectAll').checked?new Set(channels.map(x=>x.id)):new Set();renderChannels()};
$('bulkAction').onchange=()=>{$('target').hidden=!['copy','move'].includes($('bulkAction').value)}
async function mutate(a){const result=await api('mutate',{playlist:p,group:g||0,...a});if(result.autosave===false){alert(t('Endringen ligger i arbeidskopien, men automatisk backup feilet. Prøv Eksporter .tmb før du avslutter.'));notice(t('Automatisk lagring feilet.'),true);}else notice(t('Endring lagret automatisk i Latest.tmb.'));}
$('applyBulk').onclick=run(async()=>{await mutate({op:'bulk',ids:[...selected],action:$('bulkAction').value,target:$('target').value});await refresh()})
$('orderBtn').onclick=run(async()=>{await mutate({op:'channel_order',ids:[...channels].sort((a,b)=>a.label.localeCompare(b.label,locale,{numeric:true})).map(x=>x.id)});await loadChannels()})
function dialog(title,fields,save){$('dialogTitle').textContent=title;const root=$('fields');root.replaceChildren();const refs={};for(const f of fields){let lab=el('label',f.label,f.type==='checkbox'?'check':'');let inp=el(f.type==='select'?'select':'input');if(f.type==='select')inp.replaceChildren(...f.options.map(o=>option(o[0],o[1])));else inp.type=f.type||'text';if(f.type==='checkbox')inp.checked=!!f.value;else inp.value=f.value??'';lab.append(inp);root.append(lab);refs[f.key]=inp}$('editForm').onsubmit=run(async e=>{e.preventDefault();let data={};for(const [k,v] of Object.entries(refs))data[k]=v.type==='checkbox'?v.checked:v.value;await save(data);$('dialog').close()});$('dialog').showModal()}
$('cancel').onclick=()=>$('dialog').close();
async function moveGroupTop(id){const current=await api('groups?p='+p);const ids=[id,...current.filter(x=>x.id!==id).map(x=>x.id)];await mutate({op:'group_order',ids});g=id;$('groupSearch').value='';await refresh();$('groups').scrollTop=0;}
$('addGroup').onclick=()=>dialog(t('Ny gruppe'),[{label:t('Gruppenavn'),key:'name'}],async v=>{const before=new Set((await api('groups?p='+p)).map(x=>x.id));await mutate({op:'new_group',...v});const created=(await api('groups?p='+p)).find(x=>!before.has(x.id));if(!created)throw Error(t('Gruppen ble opprettet, men kunne ikke finnes i listen.'));await moveGroupTop(created.id);notice(t('Ny gruppe plassert øverst.'))})
$('moveTop').onclick=run(async()=>{if(g!==null){await moveGroupTop(g);notice(t('Gruppen er flyttet øverst.'))}})
$('editGroup').onclick=()=>{const x=groups.find(x=>x.id===g);dialog(t('Rediger gruppe'),[{label:t('Gruppenavn'),key:'name',value:x.label},{label:t('Synlig'),key:'visible',type:'checkbox',value:x.visible}],async v=>{await mutate({op:'group_edit',...v});await refresh()})}
function channelDialog(x){dialog(t('Rediger kanal'),[{label:t('Kanalnavn'),key:'name',value:x.label},{label:t('Favoritt'),key:'favorite',type:'checkbox',value:x.favorite},{label:t('Synlig'),key:'visible',type:'checkbox',value:x.visible},{label:'Logo (URL)',key:'logo',value:x.logo},{label:t('Manuell EPG-ID (original: ')+x.tvg_id+')',key:'epg',value:x.user_tvg_id},{label:t('EPG-kilde'),key:'source',type:'select',value:x.user_tvg_source_id??'',options:[['',t('Automatisk')],...epgs.map(s=>[s.id,s.name])]}],async v=>{await mutate({op:'channel_edit',id:x.id,...v});await loadChannels()})}
$('epgBtn').onclick=()=>{if(!epgs.length){notice(t('Ingen EPG-kilder i backupen.'));return}dialog(t('Velg EPG-kilde'),[{label:t('Kilde'),key:'id',type:'select',value:epgs[0].id,options:epgs.map(x=>[x.id,x.name])}],async v=>{const x=epgs.find(x=>x.id===Number(v.id));setTimeout(()=>dialog(t('Rediger EPG-kilde'),[{label:t('Navn'),key:'name',value:x.name},{label:'URL',key:'url',value:x.url}],async v=>{await mutate({op:'epg_edit',id:x.id,...v});epgs=await api('epg')}),0)})}
let auditRows=[],auditSelected=new Set(),auditPage=0,auditIndex=new Map(),auditLoading=false,auditSourceRegistered=false,auditSourceCanRegister=false;
const epgLabels={match:t('ID + navn samsvarer'),suggestion:t('Forslag fra navn'),uncertain:t('ID funnet, navn avviker'),ambiguous:t('Flere mulige treff'),missing:t('Ingen treff i XMLTV')};
const logoLabels={same:t('Lik logo-URL'),different:t('Ulik logo-URL'),unknown:t('Ingen EPG-logo å sammenligne med'),missing:t('Backup-logo mangler')};
function auditShown(){return auditRows.filter(r=>(!$('auditSuggestions').checked||r.epg==='suggestion')&&(!$('auditProblems').checked||r.epg!=='match'||!r.now||r.logo_status!=='same'))}
function selectable(r){return $('auditSuggestions').checked?r.can_approve:(r.can_apply||r.logo_repair_match)}
function validLogo(url){try{const u=new URL(url);return ['http:','https:'].includes(u.protocol)&&!u.username&&!u.password?url:'';}catch{return '';}}
// A successfully decoded original is protected for the whole desktop session.
const workingLogos=new Set();
let logoRepairBusy=false;
function probeLogo(url,timeout=7000){
    return new Promise(resolve=>{
        if(!validLogo(url)){resolve('unknown');return;}
        const im=new Image();im.referrerPolicy='no-referrer';
        let finished=false;
        const finish=result=>{if(finished)return;finished=true;clearTimeout(timer);im.onload=im.onerror=null;if(result==='loaded')workingLogos.add(url);resolve(result);};
        const timer=setTimeout(()=>finish('unknown'),timeout);
        im.onload=()=>finish(im.naturalWidth>0?'loaded':'unknown');im.onerror=()=>finish('failed');im.src=url;
    });
}
async function checkRepair(r,old){
    if(!r.logo_repair_match||!r.guide_logo||old===r.guide_logo||workingLogos.has(old))return null;
    if(old.trim()&&!validLogo(old))return null;
    if(await probeLogo(r.guide_logo)!=='loaded')return null;
    if(!old.trim())return {old,new:r.guide_logo,original:'missing',replacement:'loaded'};
    if(workingLogos.has(old)||await probeLogo(old)!=='failed')return null;
    await new Promise(resolve=>setTimeout(resolve,300));
    if(workingLogos.has(old)||await probeLogo(old)!=='failed'||workingLogos.has(old))return null;
    return {old,new:r.guide_logo,original:'failed_twice',replacement:'loaded'};
}
function playlistLogoCell(url){const td=el('td',undefined,'playlistLogo');const safe=validLogo(url);if(!safe){td.append(el('small',url?t('Ugyldig URL'):t('Mangler'),'auditWarn'));return td;}const im=el('img');im.className='auditLogo';im.alt=t('Kanallogo');im.loading='lazy';im.referrerPolicy='no-referrer';const status=el('small',t('Venter …'),'muted');im.onload=()=>{workingLogos.add(safe);status.textContent=t('Lastet');status.className='auditOk'};im.onerror=()=>{im.hidden=true;status.textContent=t('Kan ikke lastes');status.className='auditWarn'};td.append(im,status);im.src=safe;return td;}
$('showLogos').onchange=renderChannels;
async function refreshMainAudit(){const pp=p,gg=g,qq=$('channelSearch').value;try{const data=await api('audit?p='+pp+(gg===null?'':'&g='+gg)+'&q='+encodeURIComponent(qq));if(pp!==p||gg!==g||qq!==$('channelSearch').value)return;mainAudit=new Map(data.rows.map(r=>[r.id,r]));renderChannels();}catch(e){notice(e.message,true);}}
function auditLogoCell(url){const td=el('td');if(!validLogo(url)){td.textContent='—';return td}const im=el('img');im.className='auditLogo';im.alt=t('Kanallogo');im.loading='lazy';im.referrerPolicy='no-referrer';im.onload=()=>{if(im.naturalWidth>0)workingLogos.add(url);};im.onerror=()=>{im.replaceWith(el('small',t('Kan ikke lastes')));};im.src=url;td.append(im);return td;}
function auditProgram(x){if(!x)return '—';const fmt=t=>new Date(t*1000).toLocaleTimeString(locale,{hour:'2-digit',minute:'2-digit'});return fmt(x.start)+'–'+fmt(x.stop)+' '+x.title;}
function renderAudit(){const all=auditShown();const shown=all.slice(auditPage*50,auditPage*50+50);$('auditRows').replaceChildren();for(const r of shown){const tr=el('tr'),box=el('input');box.type='checkbox';box.disabled=!selectable(r);box.checked=auditSelected.has(r.id);box.onchange=()=>{box.checked?auditSelected.add(r.id):auditSelected.delete(r.id);$('auditSelect').checked=shown.filter(selectable).every(x=>auditSelected.has(x.id));};const pick=el('td');pick.append(box);const ch=auditIndex.get(r.id);const name=el('td',ch?.label||String(r.id),'name');name.append(el('small','Backup-ID: '+(r.original_id||'—')));if(r.match_id)name.append(el('small','EPG-ID: '+r.match_id));if(r.guide_name)name.append(el('small',r.guide_name));if(r.epg==='suggestion'&&!r.can_approve)name.append(el('small',t('Ikke godkjennbar: mangler program eller har manuell kobling')));const status=el('td');status.append(el('span',r.approved?t('Godkjent EPG'):epgLabels[r.epg],r.epg==='match'?'auditOk':'auditWarn'),el('small',logoLabels[r.logo_status]),el('small',r.logo_family?t('Logo fra samme tjeneste: ')+r.logo_family:r.logo_consensus?t('Logo: flere treff – samme logo'):r.epg==='suggestion'&&r.logo_repair_match?t('Logo: eksakt navnetreff'):''),el('small',r.now?t('Program nå funnet'):t('Ingen programinfo nå')));const programme=el('td');programme.append(el('div',t('Nå: ')+auditProgram(r.now)),el('small',t('Neste: ')+auditProgram(r.next)));tr.append(pick,name,auditLogoCell(r.backup_logo),auditLogoCell(r.guide_logo),status,programme);$('auditRows').append(tr);}const eligible=shown.filter(selectable);$('auditSelect').checked=eligible.length>0&&eligible.every(x=>auditSelected.has(x.id));$('auditPage').textContent=all.length?(auditPage*50+1)+'–'+Math.min(auditPage*50+50,all.length)+t(' av ')+all.length:t('Ingen treff');$('auditPrev').disabled=auditPage===0;$('auditNext').disabled=(auditPage+1)*50>=all.length;}
async function openAudit(suggestions=false,preselected=[]){if(auditLoading)return;auditLoading=true;$('auditBtn').disabled=true;notice(t('Leser valgt XMLTV-kilde …'));try{const currentP=p,currentG=g,query=$('channelSearch').value;const data=await api('audit?p='+p+(g===null?'':'&g='+g)+'&q='+encodeURIComponent(query));if(p!==currentP||g!==currentG||query!==$('channelSearch').value)return;auditRows=data.rows;auditSourceRegistered=data.source_registered;auditSourceCanRegister=data.source_can_register;mainAudit=new Map(data.rows.map(r=>[r.id,r]));renderChannels();auditIndex=new Map(channels.map(x=>[x.id,x]));auditSelected.clear();$('auditSuggestions').checked=suggestions;$('auditProblems').checked=false;for(const r of auditRows)if(suggestions&&r.can_approve&&preselected.includes(r.id))auditSelected.add(r.id);auditPage=0;$('auditSummary').textContent=auditRows.length+t(' kanaler · ')+auditRows.filter(r=>r.epg==='match').length+t(' ID/navnetreff · ')+t(data.source)+' · EPG lest '+new Date(data.updated*1000).toLocaleString(locale);$('auditNote').textContent=t('Ingen endringer gjort. XMLTV-kilden er kun kontrollgrunnlaget; aktiv kilde i TiviMate kan være en annen.');renderAudit();if(!$('auditDialog').open)$('auditDialog').showModal();notice(t('Kontroll ferdig.'));}finally{auditLoading=false;$('auditBtn').disabled=false;}}
$('approveSuggestions').onclick=run(()=>openAudit(true,[...selected]));$('auditSuggestions').onchange=()=>{auditSelected.clear();auditPage=0;renderAudit()};$('selectSuggestions').onclick=()=>{$('auditSuggestions').checked=true;$('auditProblems').checked=false;auditSelected=new Set(auditRows.filter(r=>r.can_approve).map(r=>r.id));auditPage=0;renderAudit()};$('auditBtn').onclick=run(async()=>{if(!activeGuide){await openProvider();return;}await openAudit();});$('auditClose').onclick=()=>$('auditDialog').close();$('auditProblems').onchange=()=>{auditPage=0;auditSelected.clear();renderAudit()};$('auditPrev').onclick=()=>{auditPage--;renderAudit()};$('auditNext').onclick=()=>{auditPage++;renderAudit()};$('auditSelect').onchange=()=>{const checked=$('auditSelect').checked;for(const r of auditShown().slice(auditPage*50,auditPage*50+50)){if(selectable(r)){checked?auditSelected.add(r.id):auditSelected.delete(r.id)}}renderAudit()};
async function applyAudit(mode){if(logoRepairBusy)return;try{
const selectedRows=auditRows.filter(r=>auditSelected.has(r.id));
const eligible=selectedRows.filter(r=>mode==='logo'?r.can_apply&&r.guide_logo&&!String(auditIndex.get(r.id)?.logo||'').trim():r.can_approve);
if(!eligible.length)throw Error(mode==='logo'?t('Velg kanaler uten eksisterende logo.'):t('Velg minst ett forslag med program og uten manuell EPG-kobling.'));
const skipped=selectedRows.length-eligible.length;
if(mode!=='logo'&&!auditSourceRegistered&&!auditSourceCanRegister)throw Error(t('Hent EPG fra en URL før du godkjenner. En lokal XMLTV-fil kan bare brukes til kontroll.'));
const warning=mode==='logo'?t('Eksisterende logoer beholdes.'):t('Kontroller at forslagene faktisk gjelder riktig kanal. Dette er ikke en kontroll av leverandørens EPG; en manuell kobling kan overstyre den automatiske EPG-en.');
if(!confirm(t('Oppdater ')+eligible.length+t(' valgte kanaler i arbeidskopien? ')+(skipped?t('Hopper over ')+skipped+t(' øvrige kanaler. '):'')+warning+(mode!=='logo'&&!auditSourceRegistered?t(' EPG-kilden registreres automatisk som ekstra EPG-kilde i backupen.'):' ')))return;
await mutate({op:'audit_apply',ids:eligible.map(r=>r.id),mode:mode==='logo'?'logo':'suggestions',allow_add_source:mode!=='logo'&&auditSourceCanRegister,expected:Object.fromEntries(eligible.map(r=>[r.id,r.match_id]))});
epgs=await api('epg');await loadChannels();await openAudit(false);$('auditNote').textContent=eligible.length+t(' kanaler oppdatert. Eksporter backupen og oppdater EPG i TiviMate.');
}catch(e){$('auditNote').textContent=e.message;}}
$('auditEpg').onclick=()=>applyAudit('suggestions');
async function repairLogos(){
    if(logoRepairBusy)return;
    logoRepairBusy=true;
    const controls=['auditLogo','auditEpg','auditClose','auditPrev','auditNext','auditSelect','auditSuggestions','auditProblems','selectSuggestions'];
    const currentP=p,currentG=g,currentRows=auditRows;
    const dialog=$('auditDialog');
    const stopClose=e=>e.preventDefault();dialog.addEventListener('cancel',stopClose);
    for(const id of controls)$(id).disabled=true;
    try{
        const chosen=auditSelected.size?auditRows.filter(r=>auditSelected.has(r.id)):auditShown().slice(auditPage*50,auditPage*50+50);
        if(!chosen.length)throw Error(t('Ingen kanaler å kontrollere.'));
        const checks={};let next=0,done=0;
        $('auditNote').textContent=t('Kontrollerer ')+chosen.length+t(' logoer. Fungerende logoer beholdes …');
        // Cache results per original/replacement/EPG-match combination within this operation.
        const pending=new Map();
        async function worker(){
            while(next<chosen.length){
                const r=chosen[next++],old=String(auditIndex.get(r.id)?.logo||'');
                const key=JSON.stringify([old,r.guide_logo,r.logo_repair_match]);
                if(!pending.has(key))pending.set(key,checkRepair(r,old));
                const proof=await pending.get(key);
                if(proof)checks[r.id]=proof;
                $('auditNote').textContent=t('Kontrollert ')+(++done)+t(' av ')+chosen.length+t(' logoer …');
            }
        }
        await Promise.all(Array.from({length:Math.min(6,chosen.length)},worker));
        for(const [id,proof] of Object.entries(checks))if(workingLogos.has(proof.old))delete checks[id];
        if(p!==currentP||g!==currentG||auditRows!==currentRows||!dialog.open)throw Error(t('Kontrollen ble endret. Ingen logoer ble lagret.'));
        const ids=Object.keys(checks).map(Number);
        if(!ids.length){$('auditNote').textContent=t('Ingen logoer kunne repareres. Fungerende originaler, usikre navnetreff og logoer som ikke besto bildesjekken, beholdes.');return;}
        const missing=Object.values(checks).filter(x=>x.original==='missing').length;
        const failed=ids.length-missing;
        const families=chosen.filter(r=>checks[r.id]&&r.logo_family).length;
        if(!confirm(t('Fyll ')+missing+t(' manglende logoer og erstatt ')+failed+t(' logoer som ikke kunne lastes ved to forsøk? ')+(chosen.length-ids.length)+t(' øvrige kanaler beholdes. Alle nye logoer er lastet og kontrollert i nettleseren.')+(families?' '+families+t(' bruker felles logo fra samme sportstjeneste, uten å endre EPG.'):''))){$('auditNote').textContent=t('Avbrutt. Ingen logoer endret.');return;}
        // Late successful loads must also protect the original.
        for(const [id,proof] of Object.entries(checks))if(workingLogos.has(proof.old))delete checks[id];
        const finalIds=Object.keys(checks).map(Number);
        if(!finalIds.length){$('auditNote').textContent=t('Originalene ble lastet. Ingen logoer endret.');return;}
        await mutate({op:'audit_apply',mode:'logo_repair',ids:finalIds,logo_checks:checks});
        await loadChannels();await openAudit(false);
        $('auditNote').textContent=finalIds.length+t(' logoer oppdatert. Fungerende originallogoer er beholdt. Eksporter backupen.');
    }catch(e){$('auditNote').textContent=e.message;}
    finally{logoRepairBusy=false;dialog.removeEventListener('cancel',stopClose);for(const id of controls)$(id).disabled=false;renderAudit();}
}
$('auditLogo').onclick=repairLogos;
async function restoreOwnGuide(){
    try{
        const preferred=await api('desktop/own-epg?p='+p);
        $('guideUrl').value=preferred.url||'';
        if(preferred.active){activeGuide={kind:'own',label:t('Egen EPG-URL')};renderChannels();if(g!==null)await refreshMainAudit();}
        else if(preferred.url)await loadGuide('url',true);
    }catch(e){notice(t('Egen EPG kunne ikke gjenopprettes. Åpne Egen EPG for å prøve igjen.'),true);}
}
$('desktopGuideBtn').onclick=run(async()=>{if(!$('guideUrl').value){const preferred=await api('desktop/own-epg?p='+p);$('guideUrl').value=preferred.url||'';}$('guideDialog').showModal();});
$('guideClose').onclick=()=>$('guideDialog').close();
$('providerClose').onclick=()=>$('providerDialog').close();
async function openProvider(){const sources=await api('desktop/provider-sources?p='+p);const sel=$('providerSource');sel.replaceChildren(...sources.map(x=>option(x.id,x.name)));const name=playlists.find(x=>x.id===p)?.name||'';const preferred=sources.find(x=>x.name===name)||sources.find(x=>x.playlist_id===p);if(preferred)sel.value=preferred.id;$('loadProvider').disabled=guideBusy||!sources.length;$('providerNote').textContent=sources.length?t('Velg leverandørens kilde.'):t('Ingen EPG-kilde er lagret i denne backupen.');$('providerDialog').showModal();}
$('providerBtn').onclick=run(openProvider);
function sleep(ms){return new Promise(r=>setTimeout(r,ms));}
async function loadGuide(kind,automatic=false){if(guideBusy)return;guideBusy=true;const buttons=['loadGuideFile','loadGuideUrl','loadProvider','playlist','newBackup','importBtn','auditBtn','epgBtn'];for(const id of buttons)$(id).disabled=true;const provider=kind==='provider',note=$(provider?'providerNote':'guideNote');const dlg=$(provider?'providerDialog':'guideDialog');const pp=p;let label=provider?$('providerSource').selectedOptions[0]?.textContent:kind==='file'?t('Egen XMLTV-fil'):t('Egen EPG-URL');note.textContent=t('Henter programguide. Store EPG-filer kan ta flere minutter …');notice(t('Henter EPG …'));try{if(kind==='file'){const f=$('guideFile').files[0];if(!f)throw Error(t('Velg XMLTV-fil.'));await api('desktop/guide-file',f,true);}else{if(provider){await api('desktop/guide-provider',{id:Number($('providerSource').value),playlist:pp});}else{const url=$('guideUrl').value.trim();if(!url)throw Error(t('Skriv inn URL.'));await api('desktop/guide-url',{url});}while(true){await sleep(1000);const job=await api('desktop/guide-status');if(job.state==='ready')break;if(job.state==='error'||job.state==='idle')throw Error(t(job.message||'EPG-hentingen ble avbrutt.'));}}activeGuide={kind:provider?'provider':'own',label};mainAudit.clear();note.textContent=t('EPG-kilden er klar.');if(dlg.open)dlg.close();if(automatic){renderChannels();if(g!==null)await refreshMainAudit();notice(t('Egen EPG gjenopprettet automatisk.'));}else await openAudit();}catch(e){note.textContent=e.message==='Failed to fetch'?t('Mistet kontakten med den lokale editoren. Prøv igjen.'):e.message;notice(note.textContent,true);}finally{guideBusy=false;for(const id of buttons)$(id).disabled=false;}}
$('loadGuideFile').onclick=()=>loadGuide('file');$('loadGuideUrl').onclick=()=>loadGuide('url');$('loadProvider').onclick=()=>loadGuide('provider');
$('quitBtn').onclick=run(async()=>{if(confirm(t('Avslutte editoren? Eksporter endringene først.'))){await api('desktop/quit',{});document.body.replaceChildren(el('p',t('Editoren er avsluttet. Du kan lukke dette nettleservinduet.')));}});
init();

// Xtream stays in browser memory. No provider data enters backup autosave.
;(()=>{
 const dialog=$('xt'), form=$('xtLogin'), filter=$('xtFilter'), search=$('xtSearch');
 let guide='', rows=[], matches=[], offset=0, prefix='', dirty=false, generation=0;
 function close(){
  if(!dirty||confirm(t('Forkaste endringene i spillelisten?')))dialog.close();
 }
 let mode='xtream';
 function openSource(kind,title){
  mode=kind;
  dialog.querySelector('h2').textContent=main.querySelector('strong').textContent=title;
  $('m3Options').hidden=kind!=='m3u';
  $('xtAuth').hidden=kind==='m3u';
  $('xtPass').required=$('xtUser').required=kind==='xtream';
  $('xtServer').required=kind!=='m3u';
  $('xtServer').placeholder=kind==='m3u'?'https://example.org/list.m3u':'https://example.org:8443';
  dialog.showModal();
 }
 $('xtOpen').onclick=()=>openSource('xtream','Xtream API');
 $('m3Open').onclick=()=>openSource('m3u','M3U / M3U Plus / M3U8');
 $('xtLogos').onchange=()=>render(offset);
 $('xtClose').onclick=close;
 dialog.oncancel=e=>{e.preventDefault();close()};
 const main=$('xtMain'), panel=$('xtEditor'), save=$('xtSave'), bar=save.parentElement;
 let inMain=false, dragged=null;
 async function fullEditor(){
  const chosen=rows.filter(r=>r.include&&r.url!=='').map(r=>({
   name:r.name.trim()||String(r.id),group:r.group,epg:r.epg,logo:validLogo(r.logo)?r.logo:'',
   favorite:!!r.favorite,url:r.url??(prefix+r.id+'.ts')
  }));
  if(!chosen.length||!confirm(t('Lag en statisk 5.3.3-liste? Lokale sikkerhetskopier kan inneholde passord. Ikke del dem.')+' '+$('xtSkipped').textContent))return;
  const buttons=['xtFull','xtEnter','xtQuick','xtBack','xtClose'].map($);
  buttons.forEach(b=>b.disabled=true);
  const token=generation;
  try{
   const status=t('Legger inn kanaler …');
   if(dialog.open)$('xtStatus').textContent=status;else notice(status);
   await api('playlist-import',{rows:chosen,source:mode,guide});
   if(token!==generation)return;
   dirty=false;
   if(inMain)leave();else dialog.close();
   $('groupSearch').value=$('channelSearch').value='';
   selected.clear();page=0;
   await load();show('workspace');notice('');await restoreOwnGuide();
  }catch(err){
   if(dialog.open)$('xtStatus').textContent=err.message;else notice(err.message,true);
  }finally{buttons.forEach(b=>b.disabled=false);count()}
 }
 $('xtFull').onclick=$('xtEnter').onclick=fullEditor;
 $('xtQuick').onclick=()=>{
  rows=rows.filter(r=>r.include);
  if(!rows.length)return;
  inMain=true;
  dialog.close();
  $('importPanel').hidden=true;
  main.hidden=false;
  $('xtPane').append(panel);
  main.querySelector('.actions').append(save);
  save.classList.add('primary');
  filter.hidden=$('xtQuick').hidden=$('xtEnter').hidden=true;
  $('status').textContent=main.querySelector('strong').textContent;
  search.value='';notice('');
  groups();render();
 };
 function leave(){
  if(dirty&&!confirm(t('Forkaste endringene i spillelisten?')))return false;
  inMain=false;
  main.hidden=true;
  dialog.append(panel);
  bar.insertBefore(save,$('xtQuick'));
  save.classList.remove('primary');
  filter.hidden=$('xtQuick').hidden=$('xtEnter').hidden=false;
  $('xtGroups').replaceChildren();$('xtFind').value='';$('xtTitle').textContent='';
  dragged=null;reset();show('importPanel');
  return true;
 }
 $('xtBack').onclick=leave;
 $('logout').addEventListener('click',e=>{
  if(inMain&&!leave())e.stopImmediatePropagation();
 },true);
 window.addEventListener('beforeunload',e=>{
  if(dirty){e.preventDefault();e.returnValue=''}
 });
 function sidebar(){
  const list=$('xtGroups'), counts=new Map();
  for(const r of rows)counts.set(r.group,(counts.get(r.group)||0)+1);
  const y=list.scrollTop;
  list.replaceChildren();
  const query=$('xtFind').value.toLowerCase();
  for(const [name,n] of [['',rows.length],...counts]){
   if(name&&!name.toLowerCase().includes(query))continue;
   const b=el('button',undefined,'group'+(filter.value===name?' active':''));
   b.append(el('span',name||t('Alle grupper')),el('small',n));
   b.onclick=()=>{filter.value=name;search.value='';render()};
   if(name){
    b.draggable=true;
    b.ondragstart=e=>{dragged=name;e.dataTransfer.setData('text/plain',name)};
    b.ondragend=()=>dragged=null;
    b.ondragover=e=>e.preventDefault();
    b.ondrop=e=>{
     e.preventDefault();
     if(typeof dragged!=='string'||dragged===name)return;
     const order=[...counts.keys()],from=order.indexOf(dragged),to=order.indexOf(name);
     if(from<0)return;
     order.splice(from,1);order.splice(to,0,dragged);
     const rank=new Map(order.map((g,i)=>[g,i]));
     rows.sort((a,b)=>rank.get(a.group)-rank.get(b.group));
     dragged=null;dirty=true;groups(filter.value);render();
    };
   }
   list.append(b);
  }
  list.scrollTop=y;
  $('xtTitle').textContent=filter.value||t('Alle grupper');
 }
 $('xtFind').oninput=sidebar;
 $('xtMove').onclick=()=>{
  const chosen=matches.filter(r=>r.include);
  if(!chosen.length)return;
  const name=prompt(t('Flytt valgte treff')+' ('+chosen.length+')')?.trim();
  if(!name)return;
  chosen.forEach(r=>r.group=name);
  search.value=$('xtFind').value='';dirty=true;groups(name);render();
 };
 dialog.onclose=()=>{if(!inMain)reset()};
 function reset(){
  generation++; $('xtLogos').checked=false; rows=[]; matches=[]; guide=''; prefix=''; dirty=false;
  form.reset(); form.hidden=false; form.querySelector('button').disabled=false;
  $('xtEditor').hidden=true; $('xtRows').replaceChildren(); filter.replaceChildren();
  search.value=''; $('xtStatus').textContent='';
 };
 function groups(selected=''){
  const all=[...new Set(rows.map(r=>r.group))];
  filter.replaceChildren(option('',t('Alle grupper')),...all.map(g=>option(g,g)));
  filter.value=all.includes(selected)?selected:'';
  $('xtRename').disabled=!filter.value;
 }
 function count(){
  const n=rows.filter(r=>r.include).length;
  $('xtCount').textContent=t('Valgt')+' '+n+' / '+rows.length;
  $('xtEnter').textContent=t('Legg inn i editoren')+' ('+n+')';
  const missing=rows.filter(r=>r.include&&r.url==='').length;
  $('xtSkipped').textContent=missing?t('Uten direkte lenke, utelates ved eksport')+' · '+missing:'';
  save.disabled=n===missing;
  $('xtEnter').disabled=$('xtFull').disabled=n===missing;
  $('xtQuick').disabled=!n;
  $('xtMove').disabled=!matches.some(r=>r.include);
 }
 function render(start=0){
  const query=search.value.toLowerCase();
  matches=rows.filter(r=>(!filter.value||filter.value===r.group)&&r.name.toLowerCase().includes(query));
  offset=matches.length?Math.max(0,Math.min(start,Math.floor((matches.length-1)/50)*50)):0;
  $('xtRename').disabled=!filter.value;
  $('xtPrev').disabled=!offset; $('xtNext').disabled=offset+50>=matches.length;
  $('xtPage').textContent=matches.length?(offset+1)+'–'+Math.min(offset+50,matches.length)+' / '+matches.length:'0';
  if(inMain)sidebar();
  const body=$('xtRows'); body.replaceChildren();
  body.closest('.xtTable').scrollTop=0;
  for(const row of matches.slice(offset,offset+50)){
   const tr=body.insertRow();
   if(inMain){
    tr.ondragover=e=>{if(dragged&&typeof dragged==='object')e.preventDefault()};
    tr.ondrop=e=>{
     if(!dragged||typeof dragged!=='object'||dragged===row)return;
     e.preventDefault();
     const from=rows.indexOf(dragged),to=rows.indexOf(row);
     if(from<0)return;
     rows.splice(from,1);rows.splice(to,0,dragged);
     dragged=null;dirty=true;render(offset);
    };
   }
   for(const key of ['include','name','group','epg']){
    const input=el('input');tr.insertCell().append(input);
    input.setAttribute('aria-label',panel.querySelectorAll('th')[input.parentNode.cellIndex].textContent);
    if(key==='include'){
     if(inMain){
      const grip=el('span','⠿','xtGrip');
      grip.draggable=true;
      grip.ondragstart=e=>{dragged=row;e.dataTransfer.setData('text/plain',row.name)};
      grip.ondragend=()=>dragged=null;
      input.before(grip);
     }
     input.type='checkbox';input.checked=row.include;
     if(row.url==='')input.after(el('small',t('Ingen direkte lenke')));
     if($('xtLogos').checked&&validLogo(row.logo)){
      const img=el('img');img.alt='';img.loading='lazy';img.referrerPolicy='no-referrer';
      img.src=row.logo;input.after(img);
     }
     input.onchange=()=>{row.include=input.checked;dirty=true;count()};
    }else{
     input.value=row[key];
     input.oninput=()=>{row[key]=input.value;dirty=true};
     if(key==='group')input.onchange=()=>{
      row.group=input.value=input.value.trim()||t('Uten gruppe');
      groups(filter.value);if(inMain)sidebar();
     };
    }
   }
   const fav=el('input');fav.type='checkbox';fav.checked=!!row.favorite;
   fav.setAttribute('aria-label',t('Favoritt'));
   fav.onchange=()=>{row.favorite=fav.checked;dirty=true};
   tr.insertCell().append(fav);
  }
  count();
 }
 search.oninput=filter.onchange=()=>render();
 $('xtPrev').onclick=()=>render(offset-50);
 $('xtNext').onclick=()=>render(offset+50);
 $('xtExcludeVod').onclick=()=>{
  for(const r of matches){
   const path=(r.url||'').split(/[?#]/,1)[0];
   if(/\/(movie|series)\/|\.(mp4|mkv|avi|mov|m4v|webm)$/i.test(path))r.include=false;
  }
  dirty=true;render(offset);
 };
 for(const id of ['xtAll','xtNone'])$(id).onclick=()=>{
  matches.forEach(r=>r.include=id==='xtAll');dirty=true;render(offset);
 };
 $('xtRename').onclick=()=>{
  const group=filter.value, name=prompt(t('Endre gruppenavn'),group)?.trim();
  if(!name||!group)return;
  for(const row of rows)if(row.group===group)row.group=name;
  dirty=true;groups(name);render();
 };
 form.onsubmit=async e=>{
  e.preventDefault();
  const server=$('xtServer').value.trim();
  const file=$('m3File').files[0];
  if(mode==='m3u'&&(!server===!file||file?.size>134217728)){
   $('xtStatus').textContent=t('Velg enten én fil på maks 128 MiB eller en nettadresse.');return;
  }
  const user=$('xtUser').value, password=$('xtPass').value;
  const allowHttp=/^http:/i.test(server);
  if(allowHttp&&!confirm(t('HTTP sender innloggingen ukryptert. Fortsette?')))return;
  const token=++generation;
  form.querySelector('button').disabled=true;
  $('xtStatus').textContent=t('Henter kanaler …');
  try{
   const source=mode;
   const payload=source==='m3u'?(file?file:{server,allowHttp}):{server,user,password,allowHttp};
   if(token!==generation||!dialog.open)return;
   const data=await api(source,payload,source==='m3u'&&!!file);
   if(token!==generation||!dialog.open)return;
   guide=source==='xtream'?server.replace(/[/]+$/,'')+'/xmltv.php?'+new URLSearchParams({username:user,password}):'';
   prefix=server.replace(/\/+$/,'')+'/live/'+encodeURIComponent(user)+'/'+encodeURIComponent(password)+'/';
   rows=data.map(r=>({...r,group:r.group.trim()||t('Uten gruppe'),include:true}));
   $('xtExcludeVod').hidden=source!=='m3u';
   form.reset();form.hidden=true;$('xtEditor').hidden=false;
   $('xtStatus').textContent='';groups();render();
  }catch(err){
   if(token===generation)$('xtStatus').textContent=err.message;
  }finally{if(token===generation)form.querySelector('button').disabled=false}
 };
 $('xtSave').onclick=()=>{
  const warning=t('Endringer lagres ved eksport. M3U-filen kan inneholde innloggingen din. Ikke del den.')+' '+$('xtSkipped').textContent;
  if(!confirm(warning))return;
  const clean=s=>s.replace(/[\x00-\x1f"\u2028\u2029]/g,' ').trim();
  const lines=['#EXTM3U'];
  for(const r of rows)if(r.include&&r.url!==''){
   const logo=/^https?:\/\//i.test(r.logo)?clean(r.logo):'';
   lines.push('#EXTINF:-1 tvg-id="'+clean(r.epg)+'" tvg-logo="'+logo+'" group-title="'+clean(r.group)+'",'+(clean(r.name)||r.id),r.url??(prefix+r.id+'.ts'));
   if(r.favorite)lines.push('#EXTINF:-1 tvg-id="'+clean(r.epg)+'" tvg-logo="'+logo+'" group-title="'+t('Favoritter')+'",'+(clean(r.name)||r.id),lines[lines.length-1]);
  }
  const a=el('a');a.download=mode+'-live.m3u';
  a.href=URL.createObjectURL(new Blob([lines.join('\n')+'\n'],{type:'audio/x-mpegurl'}));
  document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
  dirty=false;
 };
})();
