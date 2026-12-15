(()=>{'use strict';
const form=document.querySelector('form[data-studio-original]');if(!form)return;
const preview=form.querySelector('[data-cover-preview]'),motion=form.elements.motion,duration=form.elements.duration,err=form.querySelector('[data-studio-error]'),file=form.querySelector('[data-studio-file]'),own=form.querySelector('[data-own-file]'),controls=form.querySelector('[data-studio-controls]'),canvas=form.querySelector('[data-studio-canvas]'),remove=form.elements.remove_white;
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
let timer, generation=0, source=null, original=null, cutout=null, confirmed=null, objectUrl='', ownUrl='', dragging=false, lastPoint=null, submitted=false;
const picker=form.querySelector('[data-cover-picker]'),choiceText=form.querySelector('[data-cover-choice]');
const selected=()=>form.querySelector('input[name=cover]:checked')||form.querySelector('input[name=cover]');
const isOwn=()=>selected()?.value==='own';
const load=src=>new Promise((resolve,reject)=>{const i=new Image();i.onload=()=>resolve(i);i.onerror=reject;i.src=src;});
function makeCanvas(w,h){const c=document.createElement('canvas');c.width=w;c.height=h;return c;}
function cutWhite(src){
 const w=src.width,h=src.height,c=makeCanvas(w,h),ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(src,0,0);
 const im=ctx.getImageData(0,0,w,h),d=im.data,n=w*h,seen=new Uint8Array(n),q=new Int32Array(n);let head=0,tail=0;
 if(d.some((v,i)=>i%4===3&&v<255))return c;
 function push(i){if(seen[i])return;seen[i]=1;const p=i*4,lo=Math.min(d[p],d[p+1],d[p+2]),hi=Math.max(d[p],d[p+1],d[p+2]);if(lo>=235&&hi-lo<=25)q[tail++]=i;}
 for(let x=0;x<w;x++){push(x);push((h-1)*w+x)}for(let y=0;y<h;y++){push(y*w);push(y*w+w-1)}
 while(head<tail){const i=q[head++],x=i%w;d[i*4+3]=0;if(x>0)push(i-1);if(x<w-1)push(i+1);if(i>=w)push(i-w);if(i<n-w)push(i+w)}
 if(tail<n)ctx.putImageData(im,0,0);return c;
}
async function initializeCutout(){
 if(cutout)return;
 if(!form.dataset.studioOriginal)return;
 source=await load(form.dataset.studioOriginal);
 const scale=Math.min(1,900/Math.max(source.naturalWidth,source.naturalHeight));
 original=makeCanvas(Math.max(1,Math.round(source.naturalWidth*scale)),Math.max(1,Math.round(source.naturalHeight*scale)));
 original.getContext('2d').drawImage(source,0,0,original.width,original.height);cutout=cutWhite(original);
 if(form.dataset.studioCover!=='own'&&form.dataset.studioSaved){try{const saved=await load(form.dataset.studioSaved);const c=cutout.getContext('2d');c.clearRect(0,0,cutout.width,cutout.height);c.drawImage(saved,0,0,cutout.width,cutout.height);}catch{}}
}
function paintCanvas(){if(!canvas||!cutout)return;canvas.width=cutout.width;canvas.height=cutout.height;canvas.getContext('2d').drawImage(cutout,0,0);}
function setConfirmed(blob){confirmed=blob;if(objectUrl)URL.revokeObjectURL(objectUrl);objectUrl=URL.createObjectURL(blob);form.elements.reset_photo.value='0';}
function toBlob(c){return new Promise((resolve,reject)=>c.toBlob(b=>b?resolve(b):reject(Error('Imagem inválida')),'image/png'))}
function addProgress(card){
 card.style.setProperty('--studio-duration',duration.value+'s');
 const bar=document.createElement('div');bar.className='studio-progress';card.append(bar);
 const seek=document.createElement('input');seek.type='range';seek.min=0;seek.max=Number(duration.value);seek.step=.01;seek.value=0;seek.className='studio-seek';seek.setAttribute('aria-label','Arrastar tempo da prévia');card.append(seek);
 seek.addEventListener('pointerdown',()=>clearTimeout(timer));
 seek.addEventListener('input',()=>{clearTimeout(timer);for(const a of card.getAnimations({subtree:true})){a.pause();a.currentTime=Number(seek.value)*1000;}});
 const resume=()=>{for(const a of card.getAnimations({subtree:true}))a.play();clearTimeout(timer);timer=setTimeout(cycle,Math.max(30,(Number(duration.value)-Number(seek.value))*1000));};
 seek.addEventListener('change',resume);seek.addEventListener('pointercancel',resume);
}
function draw(){
 const choice=selected();if(!choice)return;const card=choice.closest('label').querySelector('.nu-campaign').cloneNode(true);
 card.dataset.motion=motion.value;card.dataset.running='false';const img=card.querySelector('img');
 form.querySelector('[data-studio-own]').hidden=!isOwn();
 if(isOwn()){
  card.dataset.kind='banner';if(img){const url=ownUrl||(form.dataset.studioCover==='own'?form.dataset.studioSaved:'');if(url)img.src=url;else img.removeAttribute('src');}
 }else if(img){
  const frame=document.createElement('div');frame.className='nu-campaign__photo-frame';frame.dataset.polish=form.elements.polish?.checked?'1':'0';
  frame.style.setProperty('--nu-photo-zoom',String(Number(form.elements.zoom?.value||90)/100));frame.style.setProperty('--nu-photo-x',(form.elements.offset_x?.value||0)+'%');frame.style.setProperty('--nu-photo-y',(form.elements.offset_y?.value||0)+'%');img.replaceWith(frame);frame.append(img);
  if(remove?.checked&&cutout)img.src=objectUrl||cutout.toDataURL('image/png');
  else if(remove?.checked&&form.dataset.studioSaved&&form.dataset.studioCover!=='own')img.src=form.dataset.studioSaved;
  else if(form.dataset.studioOriginal)img.src=form.dataset.studioOriginal;
 }
 addProgress(card);preview.replaceChildren(card);if(!reduced.matches){void card.offsetWidth;card.dataset.running='true'}
}
function cycle(){clearTimeout(timer);draw();if(!document.hidden&&!reduced.matches)timer=setTimeout(cycle,Number(duration.value)*1000)}
async function updateCutout(){try{if(remove?.checked&&!isOwn()){await initializeCutout();if(!confirmed&&cutout) {const blob=await toBlob(cutout);setConfirmed(blob);}}cycle()}catch{err.textContent='Não foi possível recortar automaticamente. A foto original será preservada.';cycle()}}
function point(e){const rect=canvas.getBoundingClientRect();return [(e.clientX-rect.left)*canvas.width/rect.width,(e.clientY-rect.top)*canvas.height/rect.height]}
function stroke(a,b){const ctx=cutout.getContext('2d'),size=Number(form.querySelector('[data-studio-size]').value)*canvas.width/Math.max(1,canvas.getBoundingClientRect().width);ctx.save();ctx.lineWidth=size;ctx.lineCap='round';ctx.lineJoin='round';
 if(form.querySelector('[data-studio-brush]').value==='erase'){ctx.globalCompositeOperation='destination-out';ctx.strokeStyle='#000';ctx.beginPath();ctx.moveTo(a[0],a[1]);ctx.lineTo(b[0]+.01,b[1]);ctx.stroke();}
 else{const mask=makeCanvas(cutout.width,cutout.height),m=mask.getContext('2d');m.lineWidth=size;m.lineCap='round';m.beginPath();m.moveTo(a[0],a[1]);m.lineTo(b[0]+.01,b[1]);m.stroke();m.globalCompositeOperation='source-in';m.drawImage(original,0,0);ctx.drawImage(mask,0,0)}
 ctx.restore();paintCanvas();
}
if(canvas){
 canvas.addEventListener('pointerdown',e=>{if(!cutout)return;dragging=true;canvas.setPointerCapture(e.pointerId);lastPoint=point(e);stroke(lastPoint,lastPoint)});
 canvas.addEventListener('pointermove',e=>{if(!dragging)return;const p=point(e);stroke(lastPoint,p);lastPoint=p});
 for(const name of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(name,()=>{dragging=false;lastPoint=null});
 form.querySelector('[data-studio-edit]').addEventListener('click',async()=>{try{await initializeCutout();if(!cutout)return;paintCanvas();controls.hidden=false;remove.checked=true;err.textContent='';}catch{err.textContent='Não foi possível carregar a foto.'}});
 form.querySelector('[data-studio-reset]').addEventListener('click',()=>{if(original){cutout=cutWhite(original);paintCanvas()}});
 form.querySelector('[data-studio-confirm]').addEventListener('click',async()=>{try{setConfirmed(await toBlob(cutout));controls.hidden=true;cycle()}catch{err.textContent='Não foi possível confirmar o recorte.'}});
 form.querySelector('[data-studio-cancel]').addEventListener('click',async()=>{controls.hidden=true;if(confirmed){const old=await load(objectUrl);cutout.getContext('2d').clearRect(0,0,cutout.width,cutout.height);cutout.getContext('2d').drawImage(old,0,0,cutout.width,cutout.height)}else cutout=original?cutWhite(original):null;cycle()});
}
own?.addEventListener('change',async()=>{const f=own.files[0];if(!f)return;try{if(!['image/png','image/jpeg','image/webp'].includes(f.type)||f.size>5*1024*1024)throw Error('Use PNG, JPEG ou WebP de até 5 MB.');const url=URL.createObjectURL(f);const img=await load(url);if(img.naturalWidth*img.naturalHeight>24000000||img.naturalWidth<=img.naturalHeight){URL.revokeObjectURL(url);throw Error('Escolha uma arte horizontal válida.');}if(ownUrl)URL.revokeObjectURL(ownUrl);ownUrl=url;err.textContent='';cycle()}catch(e){own.value='';err.textContent=e.message||'Imagem inválida.'}});
form.addEventListener('input',e=>{if(e.target===remove){if(!remove.checked){form.elements.reset_photo.value='1';cycle()}else updateCutout()}else if(e.target===motion||e.target===duration||['zoom','offset_x','offset_y','polish'].includes(e.target.name))cycle()});
form.addEventListener('click',e=>{if(e.target.matches('input[name=cover]'))picker.open=false;});
form.addEventListener('change',e=>{if(e.target.name==='cover'){choiceText.textContent=e.target.value==='own'?'Meu próprio banner':'Arte '+e.target.value;picker.open=false;controls&&(controls.hidden=true);if(!isOwn())updateCutout();else cycle();}});
form.addEventListener('invalid',e=>{if(e.target.name==='cover')picker.open=true},true);
form.querySelector('[data-fit-photo]')?.addEventListener('click',()=>{form.elements.zoom.value=90;form.elements.offset_x.value=0;form.elements.offset_y.value=0;cycle()});
form.addEventListener('formdata',e=>{e.formData.set('remove_white',!isOwn()&&remove?.checked?'1':'0');e.formData.set('polish',form.elements.polish?.checked?'1':'0');});
form.addEventListener('submit',async e=>{e.preventDefault();e.stopImmediatePropagation();if(submitted)return;submitted=true;const submitButton=form.querySelector('button[type=submit]');if(submitButton)submitButton.disabled=true;err.textContent='';try{
 if(controls&&!controls.hidden)throw Error('Confirme ou cancele o recorte antes de salvar.');
 let blob=null;if(isOwn()){blob=own.files[0];if(blob&&!ownUrl)throw Error('Confira a arte antes de salvar.');if(!blob&&!(form.dataset.studioCover==='own'&&form.dataset.studioSaved))throw Error('Envie uma arte horizontal.');}
 else if(remove?.checked){await initializeCutout();blob=confirmed||(cutout?await toBlob(cutout):null);form.elements.reset_photo.value='0';}
 else form.elements.reset_photo.value='1';
 const data=new FormData(form);data.set('cover',selected().value);data.set('remove_white',!isOwn()&&remove?.checked?'1':'0');data.set('polish',form.elements.polish?.checked?'1':'0');
 if(blob)data.set('studio_photo',blob,blob instanceof File?blob.name:'recorte.png');else data.delete('studio_photo');
 const response=await fetch(form.action,{method:'POST',body:data,credentials:'same-origin',redirect:'follow'});
 if(!response.ok)throw Error('Não foi possível publicar a capa ('+response.status+'). Tente novamente.');
 if(!response.redirected||new URL(response.url).pathname!=='/painel/campanhas-animadas')throw Error('Não foi possível confirmar a publicação. Entre novamente se necessário.');
 location.assign('/painel/campanhas-animadas#ofertas-ativas');
 }catch(ex){submitted=false;if(submitButton)submitButton.disabled=false;err.textContent=ex.message||'Não foi possível confirmar a imagem.'}},true);
document.addEventListener('visibilitychange',()=>{if(document.hidden)clearTimeout(timer);else cycle()});cycle();updateCutout();
})();
