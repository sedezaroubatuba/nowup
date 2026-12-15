/* Independent public campaign rotator; never changes product or cart state. */
(()=>{'use strict';
const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');
for(const root of document.querySelectorAll('[data-campaign-feed]')){
 if(root.dataset.campaignInitialized==='1')continue;
 root.dataset.campaignInitialized='1';
 const mobileOnly=root.classList.contains('nu167-mobile-feed');
 const mobile=window.matchMedia('(max-width:759px)');
 let automatic=[];
 try{automatic=JSON.parse(root.querySelector('[data-auto-promos]')?.textContent||'[]');}catch{}
 const slug=root.dataset.campaignFeed;
 const endpoint=root.dataset.campaignScope==='merchant-home'?'/api/vitrine/campanhas-animadas?'+new URLSearchParams({stores:root.dataset.campaignStores||''}):root.dataset.campaignScope==='global'?'/api/campanhas-animadas':'/api/loja/'+encodeURIComponent(slug)+(root.dataset.campaignScope==='store-presentation'?'/apresentacao':'/campanhas-animadas');
 const slot=root.querySelector('[data-campaign-slot]'),pause=root.querySelector('[data-campaign-pause]'),next=root.querySelector('[data-campaign-next]');
 let items=[],index=0,timer=null,paused=reduced.matches,visible=true;
 let swipe=null,suppressClickUntil=0;
 slot.style.touchAction='pan-y pinch-zoom';
 function advance(direction){if(items.length<2)return;index=(index+direction+items.length)%items.length;render(direction);}
 const cutouts=new Map();
 function cutout(img,src){
  if(cutouts.has(src)){img.src=cutouts.get(src);return;}
  img.addEventListener('load',()=>{try{
   const factor=Math.min(1,640/Math.max(img.naturalWidth,img.naturalHeight));
   const w=Math.max(1,Math.round(img.naturalWidth*factor)),h=Math.max(1,Math.round(img.naturalHeight*factor));
   const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
   const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.drawImage(img,0,0,w,h);
   const pixels=ctx.getImageData(0,0,w,h),d=pixels.data;
   if(d.some((v,i)=>i%4===3&&v<255))return;
   const seen=new Uint8Array(w*h),queue=new Int32Array(w*h);let head=0,tail=0;
   function visit(x,y){if(x<0||x>=w||y<0||y>=h)return;const p=y*w+x,i=p*4;if(seen[p])return;seen[p]=1;if(d[i+3]===0||(Math.min(d[i],d[i+1],d[i+2])>=235&&Math.max(d[i],d[i+1],d[i+2])-Math.min(d[i],d[i+1],d[i+2])<=18)){queue[tail++]=p;d[i+3]=0;}}
   for(let x=0;x<w;x++){visit(x,0);visit(x,h-1);}for(let y=0;y<h;y++){visit(0,y);visit(w-1,y);}
   while(head<tail){const p=queue[head++],x=p%w,y=Math.floor(p/w);visit(x-1,y);visit(x+1,y);visit(x,y-1);visit(x,y+1);}
   if(tail===w*h)return;ctx.putImageData(pixels,0,0);const url=canvas.toDataURL('image/png');if(cutouts.size>=32)cutouts.delete(cutouts.keys().next().value);cutouts.set(src,url);img.src=url;
  }catch{}},{once:true});
 }

 const money=n=>new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(n/100);
 function schedule(remaining){clearTimeout(timer);if(paused||!visible||document.hidden||!items.length||(mobileOnly&&!mobile.matches))return;timer=setTimeout(()=>{if(paused||document.hidden||!root.isConnected)return;if(items.length===1){const card=slot.querySelector('.nu-campaign');if(card&&!reduced.matches){card.dataset.running='false';void card.offsetWidth;card.dataset.running='true';}schedule();}else{advance(1);}},remaining??items[index].duration*1000);}
 function render(direction=0){const c=items[index];if(!c)return;const card=document.createElement('article');card.className='nu-campaign';card.dataset.kind=c.kind||'product';card.dataset.bg=c.background;card.dataset.motion=c.motion;card.dataset.running=String(!paused&&visible&&!reduced.matches);card.style.setProperty('--studio-duration',c.duration+'s');
 const img=document.createElement('img');img.className='nu-campaign__image';img.alt='';const src='/uploads/'+encodeURIComponent(c.photo);if(c.automatic&&c.remove_white)cutout(img,src);if(!cutouts.has(src)||!c.automatic||!c.remove_white)img.src=src;
 if(c.automatic&&c.background!=='own'){const frame=document.createElement('div');frame.className='nu-campaign__photo-frame';frame.dataset.polish=c.polish?'1':'0';frame.style.setProperty('--nu-photo-zoom',String((c.zoom||90)/100));frame.style.setProperty('--nu-photo-x',(c.offset_x||0)+'%');frame.style.setProperty('--nu-photo-y',(c.offset_y||0)+'%');frame.append(img);card.append(frame);}else card.append(img);
 const copy=document.createElement('div');copy.className='nu-campaign__copy';
 const hasDiscount=c.kind!=='banner'&&Number.isSafeInteger(c.old_cents)&&Number.isSafeInteger(c.price_cents)&&c.old_cents>c.price_cents&&c.price_cents>0;
 const discount=hasDiscount?Math.round(100*(c.old_cents-c.price_cents)/c.old_cents):0;
 for(const [tag,cls,txt] of [['span','label',c.label],['h3','title',c.title],['del','old',hasDiscount?'De '+money(c.old_cents):''],['strong','price',c.kind==='banner'?'':(hasDiscount?'Por ':'')+money(c.price_cents)]]){const el=document.createElement(tag);el.className='nu-campaign__'+cls;el.textContent=txt;if(c.kind==='banner'&&(cls==='price'||cls==='old'))continue;copy.append(el);}
 if(discount>0){const el=document.createElement('span');el.className='nu-campaign__discount';el.textContent='Economize '+discount+'%';copy.append(el);}
 if(typeof c.target==='string'&&c.target.startsWith('/')&&!c.target.startsWith('//')&&!c.target.includes('\\')){const a=document.createElement('a');a.className='nu-campaign__link';a.href=c.target;a.textContent='Saiba mais';copy.append(a);}
 else if(Number.isSafeInteger(c.product_id)&&c.product_id>0&&typeof c.product_store_slug==='string'&&c.product_store_slug.length>0){const a=document.createElement('a');a.className='nu-campaign__link';a.href='/p/'+encodeURIComponent(c.product_store_slug)+'/menu?produto='+c.product_id+'#produto-'+c.product_id;a.textContent='Ver produto';a.setAttribute('aria-label','Ver produto: '+c.title);copy.append(a);}
 card.append(copy);
 const progress=document.createElement('div');progress.className='studio-progress';card.append(progress);
 const seek=document.createElement('input');seek.type='range';seek.min=0;seek.max=c.duration;seek.step=.01;seek.value=0;seek.className='studio-seek';seek.setAttribute('aria-label','Arrastar tempo da apresentação');seek.hidden=reduced.matches;card.append(seek);
 seek.addEventListener('pointerdown',e=>{e.stopPropagation();clearTimeout(timer);});seek.addEventListener('pointerup',e=>e.stopPropagation());
 seek.addEventListener('input',()=>{clearTimeout(timer);for(const a of card.getAnimations({subtree:true})){a.pause();a.currentTime=Number(seek.value)*1000;}});
 function resumeSeek(){for(const a of card.getAnimations({subtree:true}))a.play();schedule(Math.max(30,(c.duration-Number(seek.value))*1000));}
 seek.addEventListener('change',resumeSeek);seek.addEventListener('pointercancel',resumeSeek);seek.addEventListener('keydown',e=>e.stopPropagation());
 slot.replaceChildren(card);if(direction&&!reduced.matches&&typeof card.animate==='function'){card.animate([{transform:`translateX(${direction*100}%)`},{transform:'translateX(0)'}],{duration:320,easing:'ease-out'});}if(pause)pause.hidden=true;if(next)next.hidden=items.length<2||!reduced.matches;schedule();}
 pause?.addEventListener('click',()=>{if(!items.length)return;paused=!paused;render();});
 next?.addEventListener('click',()=>advance(1));
 slot.style.overflow='hidden';
 slot.addEventListener('pointerdown',e=>{if(items.length<2||!e.isPrimary||e.button!==0)return;swipe={id:e.pointerId,x:e.clientX,y:e.clientY};});
 slot.addEventListener('pointercancel',()=>{swipe=null;});
 slot.addEventListener('pointerup',e=>{if(!swipe||swipe.id!==e.pointerId)return;const dx=e.clientX-swipe.x,dy=e.clientY-swipe.y;swipe=null;if(Math.abs(dx)<45||Math.abs(dx)<Math.abs(dy)*1.3)return;suppressClickUntil=Date.now()+500;advance(dx<0?1:-1);});
 slot.addEventListener('click',e=>{if(Date.now()<suppressClickUntil){e.preventDefault();e.stopPropagation();}},true);
 slot.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();advance(e.key==='ArrowRight'?1:-1);}});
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
  if(refreshing||document.hidden||!root.isConnected||(mobileOnly&&!mobile.matches))return;
  refreshing=true;
  try{
   const r=await fetch(endpoint,{cache:'no-store',credentials:'same-origin'});
   const data=r.ok?await r.json():null;
   const fresh=Array.isArray(data?.items)?data.items.filter(c=>/^[A-Za-z0-9_-]{1,100}\.(jpg|jpeg|png|webp)$/.test(c.photo)&&[3,5,8,10].includes(c.duration)&&(c.kind==='banner'||(Number.isInteger(c.price_cents)&&c.price_cents>0))):[];
   applyItems(fresh);
  }catch{applyItems([]);}
  finally{refreshing=false;}
 }
 const interval=setInterval(()=>{if(!root.isConnected){clearInterval(interval);clearTimeout(timer);document.removeEventListener('visibilitychange',visibility);return;}refresh();},30000);
 function visibility(){if(document.hidden){clearTimeout(timer);const c=slot.querySelector('.nu-campaign');if(c)c.dataset.running='false';}else{refresh();if(items.length)render();}}
 if('IntersectionObserver' in window){const observer=new IntersectionObserver(entries=>{if(!root.isConnected){observer.disconnect();return;}const state=entries[0].isIntersecting;if(state===visible)return;visible=state;if(!visible){clearTimeout(timer);const c=slot.querySelector('.nu-campaign');if(c)c.dataset.running='false';}else if(items.length)render();});observer.observe(slot);}
 document.addEventListener('visibilitychange',visibility);
 if(mobileOnly)mobile.addEventListener('change',()=>{if(mobile.matches){refresh();schedule();}else{clearTimeout(timer);root.hidden=true;items=[];}});
 if(!mobileOnly||mobile.matches){if(automatic.length)applyItems(automatic);refresh();}
}
})();