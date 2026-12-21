const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('i18n.js','utf8');
const prefix=source.slice(0,source.indexOf('document.documentElement.lang=lang;'));
for(const lang of ['no','en','de','fr']){
  const context={localStorage:{getItem:()=>lang},navigator:{language:lang}};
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
