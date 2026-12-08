const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),{JSDOM}=require('jsdom');const tick=()=>new Promise(r=>setImmediate(r));
test('cost fields are optional with 20% illustrative margin and preserve actual costs regardless of legacy switch',async()=>{for(const enabled of [false,true]){const dom=new JSDOM('<div class="pro-dashboard"><form class="product-form" action="/painel/cardapio/produtos"><section class="nu410-basic"></section></form><form class="product-form" action="/painel/cardapio/produtos/125"><section class="nu410-basic"></section></form></div>',{runScripts:'outside-only',url:'https://nowup.test/painel',pretendToBeVisual:true}),w=dom.window;try{w.fetch=async()=>({ok:true,json:async()=>({enabled,costs:{'125':400}})});w.eval(fs.readFileSync('static/costs413.js','utf8'));await tick();await tick();const fields=w.document.querySelectorAll('[name=cost_price413]');assert.equal(fields.length,2);{assert(!fields[0].required);assert(!fields[1].required);assert.match(fields[0].placeholder,/20%/);assert.equal(fields[1].value,'4,00');}}finally{w.close();}}});

test('editing before the cost response or after network failure does not clear a saved cost',async()=>{
 const dom=new JSDOM('<div class="pro-dashboard"><form class="product-form" action="/painel/cardapio/produtos/125"><section class="nu410-basic"></section></form></div>',{runScripts:'outside-only',url:'https://nowup.test/painel',pretendToBeVisual:true}),w=dom.window;
 try{let reject;w.fetch=()=>new Promise((_,r)=>{reject=r});w.eval(fs.readFileSync('static/costs413.js','utf8'));
 const form=w.document.querySelector('form');assert.equal(new w.FormData(form).has('cost_price413'),false);assert.equal(new w.FormData(form).has('cost_present456'),false);
 reject(Error('offline'));await tick();assert.equal(new w.FormData(form).has('cost_present456'),false);
 }finally{w.close()}
});
