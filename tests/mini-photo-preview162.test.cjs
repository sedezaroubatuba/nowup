const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {JSDOM}=require('jsdom');
const script=fs.readFileSync('static/photo-preview-20261209.js','utf8');
const template=fs.readFileSync('templates/merchant_draft_editor143.html','utf8');
test('mini catalog loads photo editor for cover, logo and products',()=>{
  assert.match(template,/photo-preview-20261209\.css/);
  assert.match(template,/photo-preview-20261209\.js/);
  for(const name of ['cover','logo','photo']) assert.match(template,new RegExp('type="file" name="'+name+'"'));
});
for(const name of ['cover','logo','photo']){
  test('mandatory image preview, cancel and confirmation: '+name,()=>{
    const dom=new JSDOM('<form><input type="file" name="'+name+'" accept="image/jpeg"><button>Salvar</button></form>',{url:'https://nowup.test/painel/meus-comercios143/1',runScripts:'outside-only'});
    const w=dom.window,doc=w.document,input=doc.querySelector('input'),form=doc.querySelector('form');
    try{
      let selected=[];
      Object.defineProperty(input,'files',{get:()=>selected,set:v=>{selected=Array.from(v)}});
      Object.defineProperty(input,'value',{get:()=>selected.length?'selected':'',set:v=>{if(v==='')selected=[]}});
      w.DataTransfer=class{constructor(){this.files=[];this.items={add:f=>this.files.push(f)}}};
      w.URL.createObjectURL=()=> 'blob:preview';w.URL.revokeObjectURL=()=>{};
      w.Image=class{constructor(){this.naturalWidth=1200;this.naturalHeight=900}set src(v){this.onload()}};
      w.HTMLCanvasElement.prototype.getContext=()=>({fillRect(){},drawImage(){}});
      w.HTMLCanvasElement.prototype.toBlob=function(cb){cb(new w.Blob(['cropped'],{type:'image/jpeg'}))};
      w.HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','')};
      let emitted=0;input.addEventListener('change',()=>emitted++);
      w.eval(script);
      const select=()=>{selected=[new w.File(['original'],'photo.png',{type:'image/png'})];input.dispatchEvent(new w.Event('change',{bubbles:true}))};
      select();
      let dialog=doc.querySelector('dialog');
      assert.ok(dialog);
      assert.equal(emitted,0);
      const canvas=dialog.querySelector('canvas');
      assert.equal(canvas.width,name==='cover'?1600:800);
      assert.equal(canvas.height,name==='cover'?600:800);
      assert.equal(form.dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true})),false);
      dialog.querySelector('[data-cancel]').click();
      assert.equal(selected.length,0);
      assert.equal(doc.querySelector('dialog'),null);
      select();dialog=doc.querySelector('dialog');
      dialog.querySelector('[data-zoom]').value='2';
      dialog.querySelector('[data-zoom]').dispatchEvent(new w.Event('input'));
      dialog.querySelector('[data-confirm]').click();
      assert.equal(selected[0].name,'photo.jpg');
      assert.equal(selected[0].type,'image/jpeg');
      assert.equal(doc.querySelector('dialog'),null);
      const approved=selected[0];
      select();doc.querySelector('[data-cancel]').click();
      assert.equal(selected[0],approved);
      assert.equal(form.dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true})),true);
    }finally{w.close()}
  });
}
