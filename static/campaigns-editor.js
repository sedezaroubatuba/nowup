/* Preview and mandatory crop confirmation for the campaign editor. */
(()=>{'use strict';
const root=document.querySelector('[data-campaign-editor]');if(!root)return;
const card=root.querySelector('.nu-campaign'), image=card.querySelector('.nu-campaign__image');
const fields=Object.fromEntries([...root.querySelectorAll('[data-field]')].map(el=>[el.dataset.field,el]));
const names=['Vermelho oferta','Roxo neon','Azul elétrico','Laranja explosão','Preto e dourado','Verde vibrante','Azul gelado','Amarelo solar','Violeta','Vermelho neon','Azul oceano','Madeira','Roxo urbano','Verão','Gelo','Verde natural','Desconto dourado','Natal','Violeta premium','Ouro escuro'];
const gallery=root.querySelector('[data-gallery]'),error=root.querySelector('[data-error]');
const confirmed=root.querySelector('[data-confirmed]'), controls=root.querySelector('[data-photo-controls]'), canvas=root.querySelector('[data-crop]');
const initialSrc=image.getAttribute('src');let objectUrl='',sourceUrl='',source=null,generation=0;
const currentBg=fields.background?.value||card.dataset.bg||'01';
names.forEach((name,i)=>{const id=String(i+1).padStart(2,'0');const b=document.createElement('button');b.type='button';b.className='nu-campaign';b.dataset.bg=id;b.textContent=name;b.style.cssText='min-height:64px;aspect-ratio:2/1;display:block;font-size:12px;text-shadow:0 1px 4px black';b.setAttribute('aria-pressed',String(id===currentBg));b.addEventListener('click',()=>{gallery.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));card.dataset.bg=id;if(fields.background)fields.background.value=id;});gallery.append(b);});
function sync(){card.querySelector('.nu-campaign__title').textContent=fields.title.value||'Nome do produto';card.querySelector('.nu-campaign__label').textContent=fields.label.value||'OFERTA';card.querySelector('.nu-campaign__price').textContent=fields.price.value?'R$ '+fields.price.value:'R$ 0,00';card.querySelector('.nu-campaign__old').textContent=fields.old.value?'R$ '+fields.old.value:'';card.dataset.motion=fields.motion.value;}
function showUrl(url){if(objectUrl)URL.revokeObjectURL(objectUrl);objectUrl=url||'';if(url){image.src=url;image.hidden=false;}else if(initialSrc){image.src=initialSrc;image.hidden=false;}else{image.removeAttribute('src');image.hidden=true;}}
function reset(){generation++;if(sourceUrl)URL.revokeObjectURL(sourceUrl);sourceUrl='';source=null;fields.photo.value='';if(confirmed)confirmed.value='0';if(controls)controls.hidden=true;showUrl('');}
function draw(){if(!source||!canvas)return;const ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height;const zoom=Number(root.querySelector('[data-zoom]').value);const scale=Math.min(w/source.naturalWidth,h/source.naturalHeight)*zoom;const sw=source.naturalWidth*scale,sh=source.naturalHeight*scale;const x=(w-sw)/2+Number(root.querySelector('[data-x]').value)/100*Math.max(Math.abs(w-sw)/2,w*.2);const y=(h-sh)/2+Number(root.querySelector('[data-y]').value)/100*Math.max(Math.abs(h-sh)/2,h*.2);ctx.clearRect(0,0,w,h);ctx.drawImage(source,x,y,sw,sh);if(root.querySelector('[data-remove-white]')?.checked)removeWhite(ctx,w,h);}
// Remove only near-white regions connected to the outer edge, preserving interior details.
function removeWhite(ctx,w,h){
const data=ctx.getImageData(0,0,w,h),p=data.data,n=w*h,seen=new Uint8Array(n),q=new Int32Array(n);let tail=0,head=0;
function visit(i){if(seen[i])return;seen[i]=1;const k=i*4;if(p[k+3]===0||(Math.min(p[k],p[k+1],p[k+2])>=240&&Math.max(p[k],p[k+1],p[k+2])-Math.min(p[k],p[k+1],p[k+2])<=18)){q[tail++]=i;p[k+3]=0;}}
for(let x=0;x<w;x++){visit(x);visit((h-1)*w+x);}for(let y=0;y<h;y++){visit(y*w);visit(y*w+w-1);}
while(head<tail){const i=q[head++],x=i%w;if(x>0)visit(i-1);if(x<w-1)visit(i+1);if(i>=w)visit(i-w);if(i<n-w)visit(i+w);}ctx.putImageData(data,0,0);
}
root.querySelector('[data-remove-white]')?.addEventListener('change',draw);
root.addEventListener('input',sync);
// Selecting a catalogue product fills the campaign title without locking it.
const productSelect=root.querySelector('[name="product_id"]');
productSelect?.addEventListener('change',()=>{if(!productSelect.value)return;const option=productSelect.selectedOptions[0];if(!option)return;fields.title.value=(option.dataset.productName||option.textContent).trim().slice(0,fields.title.maxLength>0?fields.title.maxLength:100);sync();});
fields.photo.addEventListener('change',()=>{const file=fields.photo.files[0];if(!file)return;const token=++generation;if(sourceUrl)URL.revokeObjectURL(sourceUrl);sourceUrl='';source=null;if(confirmed)confirmed.value='0';if(controls)controls.hidden=true;showUrl('');
if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>5*1024*1024){reset();error.textContent='Escolha JPEG, PNG ou WebP de até 5 MB.';return;}
error.textContent='';if(!controls){showUrl(URL.createObjectURL(file));return;}sourceUrl=URL.createObjectURL(file);const img=new Image();
img.onload=()=>{if(token!==generation)return;if(img.naturalWidth*img.naturalHeight>24000000){reset();error.textContent='Imagem acima da resolução permitida.';return;}source=img;root.querySelector('[data-zoom]').value=1;root.querySelector('[data-x]').value=0;root.querySelector('[data-y]').value=0;controls.hidden=false;draw();};
img.onerror=()=>{if(token!==generation)return;reset();error.textContent='Não foi possível abrir a imagem.';};img.src=sourceUrl;});
if(controls){for(const selector of ['[data-zoom]','[data-x]','[data-y]'])root.querySelector(selector).addEventListener('input',draw);
root.querySelector('[data-photo-cancel]').addEventListener('click',()=>{reset();error.textContent='';});
root.querySelector('[data-photo-confirm]').addEventListener('click',()=>{if(!source)return;const token=generation;draw();canvas.toBlob(blob=>{if(token!==generation)return;try{if(!blob||blob.size>5*1024*1024)throw Error();const transfer=new DataTransfer();transfer.items.add(new File([blob],'campanha.png',{type:'image/png'}));fields.photo.files=transfer.files;confirmed.value='1';controls.hidden=true;showUrl(URL.createObjectURL(blob));error.textContent='';}catch{error.textContent='Este navegador não permite confirmar o recorte. Use uma versão atualizada.';}},'image/png');});
root.addEventListener('submit',e=>{if(fields.photo.files.length&&confirmed.value!=='1'){e.preventDefault();error.textContent='Confirme o recorte antes de salvar.';}});}
root.querySelector('[data-play]').addEventListener('click',()=>{sync();card.dataset.running='false';void card.offsetWidth;card.dataset.running='true';});
sync();
})();