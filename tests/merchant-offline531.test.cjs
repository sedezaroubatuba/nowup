const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),{JSDOM}=require('jsdom'),{IDBFactory}=require('fake-indexeddb');
const code=fs.readFileSync('static/merchant-offline531.js','utf8');
const wait=()=>new Promise(r=>setTimeout(r,30));
const fixture=owner=>`<div class="pro-dashboard" data-merchant228><p data-connection531 hidden></p><a id="remote" href="/painel/caixa">Caixa</a><a id="local" href="#rascunhos-offline">Rascunhos</a><form id="native" action="/painel/caixa" method="post"></form><section id="rascunhos-offline" data-offline-owner531="${owner}"><span data-net531></span><p data-draft-feedback531></p><span data-count531></span><form data-draft-form531><input name="name"><select name="category"><option>Geral</option><option>Cervejas</option></select><select name="subcategory_id261"><option value="0">Sem</option><option value="7" data-parent531="Cervejas">Latas</option></select><input name="price"><input name="barcode456"><textarea name="description"></textarea><input name="available" type="checkbox" checked><input name="sold_cold" type="checkbox"><input name="photo" type="file"><span data-photo531></span><button type="submit" data-save531 disabled>Salvar</button><button type="button" data-new531>Novo</button></form><div data-draft-list531></div></section></div>`;
function setup(db,owner,url='https://nowup.test/painel'){
 const dom=new JSDOM(fixture(owner),{url,runScripts:'outside-only',pretendToBeVisual:true});
 const w=dom.window;Object.defineProperty(w,'indexedDB',{value:db});Object.defineProperty(w.navigator,'onLine',{value:false,configurable:true});w.confirm=()=>true;w.eval(code);return dom;
}
test('offline draft saves locally, survives reload, and never crosses authenticated store owners',async()=>{
 const db=new IDBFactory(),a=setup(db,'1:2');let w=a.window,d=w.document;await wait();
 const form=d.querySelector('[data-draft-form531]');form.elements.name.value='Cerveja local';form.elements.category.value='Cervejas';form.elements.category.dispatchEvent(new w.Event('change'));form.elements.subcategory_id261.value='7';form.elements.price.value='5,90';
 const e=new w.Event('submit',{bubbles:true,cancelable:true});assert.equal(form.dispatchEvent(e),false);await wait();
 assert.match(d.querySelector('[data-draft-list531]').textContent,/Cerveja local/);assert.equal(d.querySelector('[data-resume531]').disabled,true);
 const nativeSubmit=new w.Event('submit',{bubbles:true,cancelable:true});assert.equal(d.querySelector('#native').dispatchEvent(nativeSubmit),false);
 const link=new w.MouseEvent('click',{bubbles:true,cancelable:true});assert.equal(d.getElementById('remote').dispatchEvent(link),false);
 a.window.close();
 const b=setup(db,'1:2');await wait();assert.match(b.window.document.querySelector('[data-draft-list531]').textContent,/Cerveja local/);
 const c=setup(db,'3:4');await wait();assert.doesNotMatch(c.window.document.querySelector('[data-draft-list531]').textContent,/Cerveja local/);
 b.window.close();c.window.close();
});
