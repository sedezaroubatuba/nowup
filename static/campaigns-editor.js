/* Preview and mandatory crop confirmation for the campaign editor. */
(()=>{'use strict';
const root=document.querySelector('[data-campaign-editor]');if(!root)return;
const card=root.querySelector('.nu-campaign'), image=card.querySelector('.nu-campaign__image');
const fields=Object.fromEntries([...root.querySelectorAll('[data-field]')].map(el=>[el.dataset.field,el]));
const names=["Impacto vermelho","Preço explosivo","Oferta amarela","Black Friday","Vermelho clássico","Luxo dourado","Diamante","Black premium","Vinho elegante","Verde esmeralda","Azul polar","Oceano","Verão tropical","Pôr do sol","Gelo cristal","Neon roxo","Cyber azul","Pink elétrico","Verde neon","Galáxia","Minimalista branco","Cinza moderno","Creme retrô","Azul editorial","Preto e branco","Liquidação laranja","Festival de ofertas","Mercado verde","Atacado azul","Super desconto","Rosa pastel","Chocolate","Noite estrelada","Papel kraft","NowUp assinatura","Ouro luminoso","Prata metalizada","Rubi brilhante","Neon roxo luminoso","Azul elétrico luminoso","Esmeralda luminosa","Metal escovado","Galáxia rosa","Ondas de fogo","Champagne","Gelo brilhante","Black diamond","Meu próprio banner"];
const gallery=root.querySelector('[data-gallery]'),error=root.querySelector('[data-error]');
const confirmed=root.querySelector('[data-confirmed]'), controls=root.querySelector('[data-photo-controls]'), canvas=root.querySelector('[data-crop]');
const initialSrc=image.getAttribute('src');let objectUrl='',sourceUrl='',source=null,cutout=null,generation=0;
const currentBg=fields.background?.value||card.dataset.bg||'01';
names.forEach((name,i)=>{const id=i===47?'own':String(i+1).padStart(2,'0');const b=document.createElement('button');b.type='button';b.className='nu-campaign';b.dataset.bg=id;b.textContent=name;b.style.cssText='min-height:64px;aspect-ratio:2/1;display:block;font-size:12px;text-shadow:0 1px 4px black';b.setAttribute('aria-pressed',String(id===currentBg));b.addEventListener('click',()=>{gallery.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));card.dataset.bg=id;if(fields.background)fields.background.value=id;if(id==='own'){kind.value='banner';syncKind();sync();}const picker=root.querySelector('[data-background-picker]');if(picker){picker.querySelector('[data-background-choice]').textContent='Arte '+id;picker.open=false;picker.querySelector('summary').focus();}});gallery.append(b);});
const kind=root.querySelector('[data-kind]');
function syncKind(){const banner=kind?.value==='banner';root.querySelectorAll('[data-product-field]').forEach(el=>{el.hidden=banner;el.querySelectorAll('input,select').forEach(x=>{x.disabled=banner;});});fields.price.required=!banner;card.querySelector('.nu-campaign__price').hidden=banner;card.querySelector('.nu-campaign__old').hidden=banner;card.dataset.kind=banner?'banner':'product';if(!banner&&fields.background.value==='own'){fields.background.value='01';card.dataset.bg='01';}if(source){canvas.width=banner?1000:800;canvas.height=banner?488:800;draw();}}
kind?.addEventListener('change',()=>{syncKind();sync();});syncKind();
function sync(){card.querySelector('.nu-campaign__title').textContent=fields.title.value||'Nome do produto';card.querySelector('.nu-campaign__label').textContent=fields.label.value||'OFERTA';card.querySelector('.nu-campaign__price').textContent=fields.price.value?'R$ '+fields.price.value:'R$ 0,00';card.querySelector('.nu-campaign__old').textContent=fields.old.value?'R$ '+fields.old.value:'';card.dataset.motion=fields.motion.value;const price=Number(fields.price.value.replace(',','.')),old=Number(fields.old.value.replace(',','.'));const valid=kind?.value!=='banner'&&Number.isFinite(price)&&Number.isFinite(old)&&price>0&&old>price;const discount=valid?Math.round(100*(old-price)/old):0;card.querySelector('.nu-campaign__old').textContent=valid?'De R$ '+fields.old.value:'';if(valid)card.querySelector('.nu-campaign__price').textContent='Por R$ '+fields.price.value;const badge=card.querySelector('.nu-campaign__discount');if(badge)badge.textContent=discount>0?'Economize '+discount+'%':'';}
function showUrl(url){if(objectUrl)URL.revokeObjectURL(objectUrl);objectUrl=url||'';if(url){image.src=url;image.hidden=false;}else if(initialSrc){image.src=initialSrc;image.hidden=false;}else{image.removeAttribute('src');image.hidden=true;}}
function reset(){generation++;if(sourceUrl)URL.revokeObjectURL(sourceUrl);sourceUrl='';source=null;cutout=null;fields.photo.value='';fields.photo.dispatchEvent(new Event('nowup-upload-reset250',{bubbles:true}));if(confirmed)confirmed.value='0';if(controls)controls.hidden=true;showUrl('');}
// Flood only near-white pixels connected to the image boundary. Interior white
// product details remain intact. No external service or original image upload.
function removeWhite(img){
 const c=document.createElement('canvas'),scale=Math.min(1,1000/Math.max(img.naturalWidth,img.naturalHeight));
 c.width=Math.max(1,Math.round(img.naturalWidth*scale));c.height=Math.max(1,Math.round(img.naturalHeight*scale));
 const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(img,0,0,c.width,c.height);
 const w=c.width,h=c.height,n=w*h,im=ctx.getImageData(0,0,w,h),d=im.data,seen=new Uint8Array(n),q=new Int32Array(n);
 // An already-cut-out PNG should default to preserving its original white details.
 let hasAlpha=false;for(let i=3;i<d.length;i+=4){if(d[i]<255){hasAlpha=true;break;}}
 let head=0,tail=0;
 function push(i){if(seen[i])return;seen[i]=1;const p=i*4;const lo=Math.min(d[p],d[p+1],d[p+2]),hi=Math.max(d[p],d[p+1],d[p+2]);if(d[p+3]===0||(lo>=235&&hi-lo<=25)){q[tail++]=i;}}
 for(let x=0;x<w;x++){push(x);push((h-1)*w+x);}for(let y=0;y<h;y++){push(y*w);push(y*w+w-1);}
 while(head<tail){const i=q[head++],x=i%w;d[i*4+3]=0;if(x>0)push(i-1);if(x<w-1)push(i+1);if(i>=w)push(i-w);if(i<n-w)push(i+w);}
 ctx.putImageData(im,0,0);return {canvas:c,hasAlpha};
}
function draw(){if(!source||!canvas)return;const ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height;const zoom=Number(root.querySelector('[data-zoom]').value);const selected=root.querySelector('[data-remove-white]').checked?cutout:source;const iw=selected.naturalWidth||selected.width,ih=selected.naturalHeight||selected.height;const scale=Math.min(w/iw,h/ih)*zoom;const sw=iw*scale,sh=ih*scale;const x=(w-sw)/2+Number(root.querySelector('[data-x]').value)/100*Math.max(Math.abs(w-sw)/2,w*.2);const y=(h-sh)/2+Number(root.querySelector('[data-y]').value)/100*Math.max(Math.abs(h-sh)/2,h*.2);ctx.clearRect(0,0,w,h);ctx.drawImage(selected,x,y,sw,sh);}

let brushDown=false,lastBrush=null;
function brushAt(e){const rect=canvas.getBoundingClientRect(),w=canvas.width,h=canvas.height,zoom=Number(root.querySelector('[data-zoom]').value),scale=Math.min(w/cutout.width,h/cutout.height)*zoom,sw=cutout.width*scale,sh=cutout.height*scale,x=(w-sw)/2+Number(root.querySelector('[data-x]').value)/100*Math.max(Math.abs(w-sw)/2,w*.2),y=(h-sh)/2+Number(root.querySelector('[data-y]').value)/100*Math.max(Math.abs(h-sh)/2,h*.2);return {x:((e.clientX-rect.left)*w/rect.width-x)/scale,y:((e.clientY-rect.top)*h/rect.height-y)/scale,size:Number(root.querySelector('[data-brush-size]').value)*w/rect.width/scale};}
function brushStroke(a,b){const ctx=cutout.getContext('2d'),tool=root.querySelector('[data-brush]').value;ctx.save();ctx.lineWidth=b.size;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x+.01,b.y);if(tool==='erase'){ctx.globalCompositeOperation='destination-out';ctx.stroke();}else{const tmp=document.createElement('canvas');tmp.width=cutout.width;tmp.height=cutout.height;const m=tmp.getContext('2d');m.lineWidth=b.size;m.lineCap='round';m.beginPath();m.moveTo(a.x,a.y);m.lineTo(b.x+.01,b.y);m.stroke();m.globalCompositeOperation='source-in';m.drawImage(source,0,0,tmp.width,tmp.height);ctx.drawImage(tmp,0,0);}ctx.restore();root.querySelector('[data-remove-white]').checked=true;draw();}
if(canvas&&root.querySelector('[data-brush]')){
 canvas.addEventListener('pointerdown',e=>{if(!cutout||root.querySelector('[data-brush]').value==='none')return;canvas.style.touchAction='none';canvas.setPointerCapture(e.pointerId);brushDown=true;lastBrush=brushAt(e);brushStroke(lastBrush,lastBrush);});
 canvas.addEventListener('pointermove',e=>{if(brushDown){const b=brushAt(e);brushStroke(lastBrush,b);lastBrush=b}});
 for(const n of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(n,()=>{brushDown=false;lastBrush=null;});
 root.querySelector('[data-brush]').addEventListener('change',e=>{canvas.style.touchAction=e.target.value==='none'?'auto':'none'});
 root.querySelector('[data-brush-reset]').addEventListener('click',()=>{if(source){cutout=removeWhite(source).canvas;draw()}});
}

root.addEventListener('input',sync);
const product=root.querySelector('[name=product_id]');
product?.addEventListener('change',()=>{const opt=product.selectedOptions[0];if(opt?.value){fields.title.value=(opt.dataset.title||opt.textContent).slice(0,100);fields.price.value=(opt.dataset.price||'').replace('.',',');sync();}});
fields.photo.addEventListener('change',()=>{const file=fields.photo.files[0];if(!file)return;const token=++generation;if(sourceUrl)URL.revokeObjectURL(sourceUrl);sourceUrl='';source=null;if(confirmed)confirmed.value='0';if(controls)controls.hidden=true;showUrl('');
if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>5*1024*1024){reset();error.textContent='Escolha JPEG, PNG ou WebP de até 5 MB.';return;}
error.textContent='';if(!controls){showUrl(URL.createObjectURL(file));return;}sourceUrl=URL.createObjectURL(file);const img=new Image();
img.onload=()=>{if(token!==generation)return;if(img.naturalWidth*img.naturalHeight>24000000){reset();error.textContent='Imagem acima da resolução permitida.';return;}source=img;canvas.width=kind?.value==='banner'?1000:800;canvas.height=kind?.value==='banner'?488:800;const result=removeWhite(img);cutout=result.canvas;root.querySelector('[data-remove-white]').checked=kind?.value!=='banner'&&!result.hasAlpha;root.querySelector('[data-zoom]').value=1;root.querySelector('[data-x]').value=0;root.querySelector('[data-y]').value=0;controls.hidden=false;draw();};
img.onerror=()=>{if(token!==generation)return;reset();error.textContent='Não foi possível abrir a imagem.';};img.src=sourceUrl;});
if(controls){for(const selector of ['[data-zoom]','[data-x]','[data-y]','[data-remove-white]'])root.querySelector(selector).addEventListener('input',draw);
root.querySelector('[data-photo-cancel]').addEventListener('click',()=>{reset();error.textContent='';});
root.querySelector('[data-photo-confirm]').addEventListener('click',()=>{if(!source)return;const token=generation;draw();canvas.toBlob(blob=>{if(token!==generation)return;try{if(!blob||blob.size>5*1024*1024)throw Error();const transfer=new DataTransfer();transfer.items.add(new File([blob],'campanha.png',{type:'image/png'}));fields.photo.files=transfer.files;fields.photo.dispatchEvent(new Event('nowup-upload-reset250',{bubbles:true}));confirmed.value='1';controls.hidden=true;showUrl(URL.createObjectURL(blob));error.textContent='';}catch{error.textContent='Este navegador não permite confirmar o recorte. Use uma versão atualizada.';}},'image/png');});
root.addEventListener('submit',e=>{if(fields.photo.files.length&&confirmed.value!=='1'){e.preventDefault();error.textContent='Confirme o recorte antes de salvar.';}});}
const play=root.querySelector('[data-play]'),duration=root.querySelector('[name=duration]'),reduced=window.matchMedia('(prefers-reduced-motion: reduce)');
let previewPlaying=true,previewTimer;const progress=document.createElement('div');progress.className='studio-progress';card.append(progress);
function previewCycle(){clearTimeout(previewTimer);if(!previewPlaying||document.hidden||!root.isConnected)return;sync();card.style.setProperty('--studio-duration',duration.value+'s');card.dataset.running='false';void card.offsetWidth;card.dataset.running='true';previewTimer=setTimeout(previewCycle,Number(duration.value)*1000);}
play.addEventListener('click',()=>{previewPlaying=!previewPlaying;play.textContent=previewPlaying?'Pausar prévia':'Reproduzir prévia';play.setAttribute('aria-pressed',String(previewPlaying));if(previewPlaying)previewCycle();else{clearTimeout(previewTimer);card.dataset.running='false';}});
duration.addEventListener('change',()=>{if(previewPlaying)previewCycle();});
document.addEventListener('visibilitychange',()=>{if(document.hidden)clearTimeout(previewTimer);else if(previewPlaying)previewCycle();});
sync();previewCycle();
})();