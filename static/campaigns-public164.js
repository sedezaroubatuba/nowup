/* Independent public campaign rotator; never changes product or cart state. */
(()=>{'use strict';
const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');
for(const root of document.querySelectorAll('[data-campaign-feed]')){
 if(root.dataset.campaignInitialized==='1')continue;
 root.dataset.campaignInitialized='1';
 const slug=root.dataset.campaignFeed;
 const endpoint=root.dataset.campaignScope==='global'?'/api/campanhas-animadas':'/api/loja/'+encodeURIComponent(slug)+'/campanhas-animadas';
 const slot=root.querySelector('[data-campaign-slot]'),pause=root.querySelector('[data-campaign-pause]'),next=root.querySelector('[data-campaign-next]');
 let items=[],index=0,timer=null,paused=reduced.matches;
 const money=n=>new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(n/100);
 function schedule(){clearTimeout(timer);if(paused||document.hidden||!items.length)return;timer=setTimeout(()=>{if(paused||document.hidden||!root.isConnected)return;if(items.length===1){const card=slot.querySelector('.nu-campaign');if(card&&!reduced.matches){card.dataset.running='false';void card.offsetWidth;card.dataset.running='true';}schedule();}else{index=(index+1)%items.length;render();}},items[index].duration*1000);}
 function render(){const c=items[index];if(!c)return;const card=document.createElement('article');card.className='nu-campaign';card.dataset.bg=c.background;card.dataset.motion=c.motion;card.dataset.running=String(!paused&&!reduced.matches);
 const img=document.createElement('img');img.className='nu-campaign__image';img.alt='';img.src='/uploads/'+encodeURIComponent(c.photo);card.append(img);
 const copy=document.createElement('div');copy.className='nu-campaign__copy';
 for(const [tag,cls,txt] of [['span','label',c.label],['h3','title',c.title],['del','old',c.old_cents?money(c.old_cents):''],['strong','price',money(c.price_cents)]]){const el=document.createElement(tag);el.className='nu-campaign__'+cls;el.textContent=txt;copy.append(el);}
 if(Number.isSafeInteger(c.product_id)&&c.product_id>0&&typeof c.product_store_slug==='string'&&c.product_store_slug.length>0){const a=document.createElement('a');a.className='nu-campaign__link';a.href='/p/'+encodeURIComponent(c.product_store_slug)+'/menu?produto='+c.product_id+'#produto-'+c.product_id;a.textContent='Ver produto';a.setAttribute('aria-label','Ver produto: '+c.title);copy.append(a);}
 card.append(copy);slot.replaceChildren(card);pause.hidden=items.length<2&&reduced.matches;next.hidden=items.length<2;pause.textContent=paused?'Reproduzir':'Pausar';pause.setAttribute('aria-pressed',String(paused));schedule();}
 pause.addEventListener('click',()=>{if(!items.length)return;paused=!paused;render();});
 next.addEventListener('click',()=>{if(!items.length)return;index=(index+1)%items.length;render();});
 // Revalidate schedules, paused campaigns and store eligibility while the
 // page remains open (including a PWA resumed from the background).
 let refreshing=false;
 function applyItems(fresh){
  if(JSON.stringify(fresh)===JSON.stringify(items))return;
  const current=items[index]?.campaign_key;
  items=fresh;
  index=Math.max(0,items.findIndex(c=>c.campaign_key===current));
  if(!items.length){clearTimeout(timer);slot.replaceChildren();root.hidden=true;return;}
  root.hidden=false;render();
 }
 async function refresh(){
  if(refreshing||document.hidden||!root.isConnected)return;
  refreshing=true;
  try{
   const r=await fetch(endpoint,{cache:'no-store',credentials:'same-origin'});
   const data=r.ok?await r.json():null;
   const fresh=Array.isArray(data?.items)?data.items.filter(c=>/^[A-Za-z0-9_-]{1,100}\.(jpg|jpeg|png|webp)$/.test(c.photo)&&[3,5,8,10].includes(c.duration)&&Number.isInteger(c.price_cents)&&c.price_cents>0):[];
   applyItems(fresh);
  }catch{applyItems([]);}
  finally{refreshing=false;}
 }
 const interval=setInterval(()=>{if(!root.isConnected){clearInterval(interval);clearTimeout(timer);document.removeEventListener('visibilitychange',visibility);return;}refresh();},30000);
 function visibility(){if(document.hidden)clearTimeout(timer);else{refresh();schedule();}}
 document.addEventListener('visibilitychange',visibility);
 refresh();
}
})();