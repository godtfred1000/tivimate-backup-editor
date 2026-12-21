const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('i18n.js','utf8');
const prefix=source.slice(0,source.indexOf('document.documentElement.lang=lang;'));
for(const lang of ['no','en','de','fr']){
  const context={URLSearchParams,location:{search:""},localStorage:{getItem:()=>lang},navigator:{language:lang}};
  vm.createContext(context);
  vm.runInContext(prefix,context);
  const data=vm.runInContext('translations',context);
  for(const [key,translations] of Object.entries(data)){
    assert.equal(vm.runInContext('t('+JSON.stringify(key)+')',context),lang==='no'?key:translations[lang]);
    assert.ok(translations.en && translations.de && translations.fr);
  }
  assert.equal(vm.runInContext("t('SAT 1 HD')",context),'SAT 1 HD');
}
console.log('PASS: four translation dictionaries and preservation of channel names');

function openEditor(href,localStorage,confirmed=true){
  const select={};
  const location=new URL(href);
  location.replace=url=>{location.href=url;};
  location.reload=()=>{location.reloaded=true;};
  const context={
    URL,URLSearchParams,location,localStorage,navigator:{language:'nb-NO'},
    confirm:()=>confirmed,NodeFilter:{SHOW_TEXT:4},
    document:{
      documentElement:{},createTreeWalker:()=>({nextNode:()=>false}),
      querySelectorAll:()=>[],getElementById:id=>id==='language'?select:{}
    }
  };
  vm.runInNewContext(source.slice(0,source.indexOf('// Author-provided')),context);
  return {select,location};
}

const blocked={getItem(){throw Error('blocked');},setItem(){throw Error('blocked');}};
let href='http://localhost/?lang=invalid';
for(const next of ['fr','de','en','no']){
  const {select,location}=openEditor(href,blocked);
  select.value=next;
  select.onchange();
  href=location.href;
  assert.equal(openEditor(href,blocked).select.value,next);
}
const storage={getItem(){return this.saved;},setItem(key,value){this.saved=value;}};
const editor=openEditor(href,storage);
editor.select.value='de';
editor.select.onchange();
assert.equal(editor.location.search,'');
assert.equal(storage.saved,'de');
const cancelled=openEditor(editor.location.href,storage,false);
cancelled.select.value='fr';
cancelled.select.onchange();
assert.equal(cancelled.select.value,'de');
assert.equal(storage.saved,'de');
