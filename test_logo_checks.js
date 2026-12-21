const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const src=fs.readFileSync(__dirname+'/app.js','utf8');
const code=src.slice(src.indexOf('function validLogo('),src.indexOf('function playlistLogoCell('));
const results=new Map(),calls=[];
class MockImage {
 set src(url){calls.push(url); const seq=results.get(url)||['failed'];const outcome=seq.length>1?seq.shift():seq[0]; if(outcome==='unknown')return; this.naturalWidth=outcome==='loaded'?100:0;queueMicrotask(()=>outcome==='loaded'?this.onload?.():this.onerror?.());}
}
const context=vm.createContext({URL,Image:MockImage,setTimeout:(f,ms)=>setTimeout(f,Math.min(ms,5)),clearTimeout});vm.runInContext(code,context);
const original='https://example.invalid/original.png',replacement='https://example.invalid/new.png';
const row={can_apply:true,logo_repair_match:true,guide_logo:replacement,epg:'match'};
(async()=>{
 results.set(replacement,['loaded']);
 results.set(original,['loaded']);
 assert.equal(await context.checkRepair(row,original),null);
 calls.length=0;
 results.set(original,['failed']);
 assert.equal(await context.checkRepair(row,original),null);assert.equal(calls.length,0);
 vm.runInContext('workingLogos.clear()',context);
 results.set(original,['failed','loaded']);assert.equal(await context.checkRepair(row,original),null);
 vm.runInContext('workingLogos.clear()',context);
 results.set(original,['unknown']);assert.equal(await context.checkRepair(row,original),null);
 results.set(original,['failed']);assert.equal((await context.checkRepair(row,original)).original,'failed_twice');
 assert.equal((await context.checkRepair(row,'')).original,'missing');
 assert.equal((await context.checkRepair({...row,epg:'suggestion'},original)).original,'failed_twice');
 assert.equal(await context.checkRepair({...row,epg:'suggestion',logo_repair_match:false},original),null);
 results.set(replacement,['failed']);assert.equal(await context.checkRepair(row,''),null);
 assert.equal(await context.checkRepair({...row,guide_logo:original},original),null);
 console.log('PASS: browser protects loaded and timeout logos, retries errors, verifies replacement, handles empty logos');
})().catch(e=>{console.error(e);process.exitCode=1;});
