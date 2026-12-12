/* Preview only. Persistence, authorization and publication belong to server integration. */
(()=>{'use strict';
const root=document.querySelector('[data-campaign-editor]');if(!root)return;
const card=root.querySelector('.nu-campaign'), image=card.querySelector('.nu-campaign__image');
const fields=Object.fromEntries([...root.querySelectorAll('[data-field]')].map(el=>[el.dataset.field,el]));
const names=['Vermelho oferta','Roxo neon','Azul elétrico','Laranja explosão','Preto e dourado','Verde vibrante','Azul gelado','Amarelo solar','Violeta','Vermelho neon','Azul oceano','Madeira','Roxo urbano','Verão','Gelo','Verde natural','Desconto dourado','Natal','Violeta premium','Ouro escuro'];
const gallery=root.querySelector('[data-gallery]');let objectUrl='';
names.forEach((name,i)=>{const id=String(i+1).padStart(2,'0');const b=document.createElement('button');b.type='button';b.className='nu-campaign';b.dataset.bg=id;b.textContent=name;b.style.cssText='min-height:64px;aspect-ratio:2/1;display:block;font-size:12px;text-shadow:0 1px 4px black';b.setAttribute('aria-pressed',String(i===0));b.addEventListener('click',()=>{gallery.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));card.dataset.bg=id;});gallery.append(b);});
function sync(){card.querySelector('.nu-campaign__title').textContent=fields.title.value||'Nome do produto';card.querySelector('.nu-campaign__label').textContent=fields.label.value||'OFERTA';card.querySelector('.nu-campaign__price').textContent=fields.price.value?'R$ '+fields.price.value:'R$ 0,00';const old=card.querySelector('.nu-campaign__old');old.textContent=fields.old.value?'R$ '+fields.old.value:'';card.dataset.motion=fields.motion.value;}
root.addEventListener('input',sync);
fields.photo.addEventListener('change',()=>{const file=fields.photo.files[0];if(!file)return;if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>5*1024*1024){fields.photo.value='';root.querySelector('[data-error]').textContent='Escolha JPEG, PNG ou WebP de até 5 MB.';return;}root.querySelector('[data-error]').textContent='';if(objectUrl)URL.revokeObjectURL(objectUrl);objectUrl=URL.createObjectURL(file);image.src=objectUrl;image.hidden=false;});
root.querySelector('[data-play]').addEventListener('click',()=>{sync();card.dataset.running='false';void card.offsetWidth;card.dataset.running='true';});
sync();
})();