'use strict';
// Standalone regression: node tests/photo_preview_integration.cjs
const fs=require('node:fs');
const path=require('node:path');
function regression(source) {
 const results=[];
 const assert=(ok,msg)=>{if(!ok)throw Error(msg);};
 function setup(path){
  const listeners={},dialogs=[],images=[],draws=[];
  class E {constructor(type){this.type=type;}stopImmediatePropagation(){this.stopped=true;}preventDefault(){this.prevented=true;}}
  class Input {constructor(name){this.name=name;this.type="file";this.accept="image/*";this.multiple=false;this.files=[];this.form={querySelectorAll:()=>[this]};}set value(v){if(v==="")this.files=[];}focus(){}dispatchEvent(e){e.target=this;listeners[e.type]?.(e);if(!e.stopped)this.changes=(this.changes||0)+1;}}
  class Transfer {constructor(){this.files=[];this.items={add:f=>this.files.push(f)};}}
  class File {constructor(parts,name,opts){this.parts=parts;this.name=name;this.type=opts.type;}}
  class Image {constructor(){this.naturalWidth=1200;this.naturalHeight=900;images.push(this);}}
  const doc={addEventListener:(k,f)=>{listeners[k]=f;},body:{append:d=>{dialogs.push(d);}},createElement:()=>{
    const map={};for(const key of ["canvas","[data-zoom]","[data-x]","[data-y]","[data-confirm]","[data-message]",".nu-photo-label","[data-reset]","[data-cancel]"])map[key]={value:key==="[data-zoom]"?"1":"0",addEventListener(k,f){this[k]=f;}};
    Object.assign(map.canvas,{getContext:()=>({fillRect(){},drawImage(...args){draws.push(args);}}),toBlob(cb){this.pending=cb;},getBoundingClientRect:()=>({width:400,height:300}),setPointerCapture(){}});
    return {map,setAttribute(){},querySelector:k=>map[k],showModal(){},remove(){this.removed=true;},addEventListener(k,f){this[k]=f;}};
  }};
  new Function("location","document","HTMLInputElement","DataTransfer","File","Image","URL","Event","alert",source)({pathname:path},doc,Input,Transfer,File,Image,{createObjectURL:()=>"blob:test",revokeObjectURL(){}},E,()=>{});
  return {listeners,dialogs,images,draws,Input,E,select(input,file){input.files=[file];input.dispatchEvent(new E("change"));return dialogs.at(-1);}};
 }
 for(const route of ["/painel","/painel/meus-comercios143/demo"]){
  for(const name of ["cover",route==="/painel"?"avatar":"logo","photo"]){
   const s=setup(route),i=new s.Input(name),raw={name:"raw.png"},d=s.select(i,raw),m=d.map;
   assert(i.files.length===0 && !i.changes,"raw file leaked");
   const event=new s.E("submit");event.target=i.form;s.listeners.submit(event);assert(event.prevented,"submit not blocked");
   assert(m.canvas.width===(name==="cover"?1600:800)&&m.canvas.height===(name==="cover"?600:800),"wrong crop dimensions");
   s.images.at(-1).onload();assert(!m["[data-confirm]"].disabled,"confirm stays disabled");
   const before=s.draws.at(-1);m["[data-zoom]"].value="2";m["[data-zoom]"].input();assert(s.draws.at(-1)[3]>before[3],"zoom failed");
   const centered=s.draws.at(-1);m["[data-x]"].value="1";m["[data-x]"].input();assert(s.draws.at(-1)[1]!==centered[1],"horizontal crop failed");
   m["[data-y]"].value="1";m["[data-y]"].input();assert(s.draws.at(-1)[2]!==centered[2],"vertical crop failed");
   m["[data-confirm]"].onclick();assert(!i.files.length,"file sent before encoding");
   m.canvas.pending({});const approved=i.files[0];assert(approved?.type==="image/jpeg"&&i.changes===1&&d.removed,"confirmation failed");
   const next=s.select(i,{name:"next.png"});next.map["[data-cancel]"].onclick();assert(i.files[0]===approved&&i.changes===1&&next.removed,"cancel did not restore");
   const escape=s.select(i,{name:"escape.png"});escape.cancel(new s.E("cancel"));assert(i.files[0]===approved,"escape failed");
   const invalid=s.select(i,{name:"bad.png"});s.images.at(-1).onerror();assert(invalid.map["[data-message]"].textContent&&i.files.length===0,"invalid selection leaked");invalid.map["[data-cancel]"].onclick();assert(i.files[0]===approved,"invalid cancel failed");
   const late=s.select(i,{name:"late.png"});s.images.at(-1).onload();late.map["[data-confirm]"].onclick();late.map["[data-cancel]"].onclick();late.map.canvas.pending({});assert(i.files[0]===approved,"late encode overwrote approved file");
   const reset=new s.E("reset");reset.target=i.form;s.listeners.reset(reset);i.value="";const after=s.select(i,{name:"after.png"});after.map["[data-cancel]"].onclick();assert(i.files.length===0,"reset resurrected old file");
   results.push(route+" "+name+": PASS");
  }
 }
 const outside=setup("/");assert(!outside.listeners.change,"editor active outside merchant routes");results.push("public route excluded: PASS");
 return results;
}
const source=fs.readFileSync(path.join(__dirname,'../static/photo-preview-20261209.js'),'utf8');
for(const result of regression(source)) console.log(result);
