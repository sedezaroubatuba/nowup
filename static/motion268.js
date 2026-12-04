/* Customer motion: uses existing category events and native page navigation. */
(() => {
 'use strict';
 const reduce=matchMedia('(prefers-reduced-motion: reduce)'),mobile=matchMedia('(max-width:900px)');
 let current=null, pending=null, replay=false;
 const rootSelector='[data-native-menu]';
 function switchView(update,dir=1){
   if(current){pending=[update,dir];current.skipTransition();return;}
   if(reduce.matches||!document.startViewTransition){update();if(!reduce.matches)document.querySelector('.nu191-category-view:not([hidden]),.nu190-showcase:not([hidden])')?.animate?.([{transform:'translateX('+(dir*32)+'px)',opacity:.7},{transform:'translateX(0)',opacity:1}],{duration:250,easing:'ease-out'});return;}
   const html=document.documentElement;html.classList.add('nu268-switching');html.style.setProperty('--nu268-in',dir>0?'100%':'-100%');html.style.setProperty('--nu268-out',dir>0?'-100%':'100%');
   current=document.startViewTransition(update);
   current.finished.catch(()=>{}).finally(()=>{current=null;html.classList.remove('nu268-switching');const next=pending;pending=null;if(next)switchView(...next);});
 }
 function markTabs(nav,button){
   if(!nav||!button)return;if(!nav.classList.contains('nu268-tabs'))nav.classList.add('nu268-tabs');
   let marker=nav.querySelector(':scope > .nu268-marker');
   if(!marker){marker=document.createElement('span');marker.className='nu268-marker';marker.setAttribute('aria-hidden','true');nav.prepend(marker);}
   const pos=()=>{if(button.offsetWidth){marker.style.width=button.offsetWidth+'px';marker.style.transform='translateX('+button.offsetLeft+'px)';}};
   pos();if(nav.dataset.nu268Active!==button.textContent){nav.dataset.nu268Active=button.textContent;requestAnimationFrame(()=>{pos();nav.scrollTo({left:Math.max(0,button.offsetLeft-(nav.clientWidth-button.offsetWidth)/2),behavior:reduce.matches?'auto':'smooth'});});}
 }
 function swipe(node,fn){let start=null;node.addEventListener('touchstart',e=>{if(e.touches.length!==1||e.target.closest('input,textarea,select,button,a,label,summary,[contenteditable],dialog')){start=null;return;}const t=e.touches[0];start=[t.clientX,t.clientY];},{passive:true});node.addEventListener('touchcancel',()=>start=null,{passive:true});node.addEventListener('touchend',e=>{if(!start)return;const t=e.changedTouches[0],dx=start[0]-t.clientX,dy=start[1]-t.clientY;start=null;if(Math.abs(dx)>55&&Math.abs(dx)>Math.abs(dy)*1.6)fn(dx>0?1:-1);},{passive:true});}
 function carousel(title,cards){
   const section=document.createElement('section');section.className='nu268-feature';section.setAttribute('aria-label',title);
   const header=document.createElement('header'),heading=document.createElement('h2');heading.textContent=title;
   const pause=document.createElement('button');pause.type='button';pause.className='nu268-pause';
   header.append(heading,pause);const track=document.createElement('div');track.className='nu268-feature-track';track.tabIndex=0;track.setAttribute('aria-label',title+'; deslize para ver mais');track.append(...cards);section.append(header,track);
   let paused=reduce.matches,visible=false,touch=false,timer=0;
   const syncMotion=()=>section.toggleAttribute('data-nu269-paused',paused||!visible||touch||document.hidden||reduce.matches);
   const cardObserver=typeof IntersectionObserver==='function'?new IntersectionObserver(entries=>{for(const entry of entries)entry.target.classList.toggle('nu269-visible',entry.isIntersecting&&entry.intersectionRatio>=.55);},{root:track,threshold:[0,.55]}):null;
   for(const card of cards){if(card.querySelector(':scope > img')){const shine=document.createElement('span');shine.className='nu269-shine';shine.setAttribute('aria-hidden','true');card.append(shine);}if(cardObserver)cardObserver.observe(card);else card.classList.add('nu269-visible');}
   syncMotion();
   function move(){if(!section.isConnected){clearInterval(timer);observer?.disconnect();cardObserver?.disconnect();return;}if(cards.length<2||!visible||!mobile.matches||reduce.matches||paused||touch||document.hidden||section.contains(document.activeElement))return;const next=cards.find(card=>card.offsetLeft>track.scrollLeft+3);track.scrollTo({left:next?next.offsetLeft:0,behavior:'smooth'});}
   function update(){syncMotion();pause.hidden=cards.length<2||!mobile.matches;pause.textContent=paused?'Reproduzir':'Pausar';pause.setAttribute('aria-label',(paused?'Reproduzir ':'Pausar ')+title);}
   pause.onclick=()=>{paused=!paused;update();pause.blur();};track.addEventListener('touchstart',()=>{touch=true;syncMotion();},{passive:true});for(const evt of ['touchend','touchcancel'])track.addEventListener(evt,()=>{touch=false;syncMotion();},{passive:true});
   const observer=typeof IntersectionObserver==='function'?new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;syncMotion();}):null;if(observer)observer.observe(section);else {visible=true;syncMotion();}
   timer=setInterval(()=>{syncMotion();move();},2000);update();mobile.addEventListener('change',update);return section;
 }
 window.NowUpMotion268={carousel};
 function init(){
   const root=document.querySelector(rootSelector);if(!root||!document.body.dataset.store187Ready)return;
   const nav=root.querySelector('.menu-category-nav'),sticky=root.querySelector('.nu-menu-sticky'),view=root.querySelector('.nu191-category-view');
   if(!nav||!sticky||!view)return;
   const subwrap=view.querySelector('.nu261-filter-wrap'),subnav=subwrap?.querySelector('.nu261-pills');
   let queued=false;
   function sync(){
     queued=false;
     if(nav.parentElement!==sticky)sticky.append(nav);
     if(subwrap&&subwrap.parentElement!==sticky)sticky.append(subwrap);
     if(subwrap&&nav.nextElementSibling!==subwrap)nav.after(subwrap);
     markTabs(nav,nav.querySelector('button.active'));
     if(subnav){if(document.body.classList.contains('nu191-category')&&!subwrap.hidden&&subnav.hidden)subnav.hidden=false;markTabs(subnav,subnav.querySelector('button.nu261-active'));}
   }
   function schedule(){if(!queued){queued=true;requestAnimationFrame(sync);}}
   const obs=new MutationObserver(schedule);obs.observe(root,{childList:true,subtree:true,attributes:true,attributeFilter:['class','hidden','aria-pressed']});window.addEventListener('resize',schedule,{passive:true});sync();
   window.addEventListener('click',e=>{
     if(replay||!document.body.dataset.store187Ready||!(e.target instanceof Element))return;
     const button=e.target.closest('[data-category-filter],.nu261-pills button,.nu190-category>header>button,.nu219-less');
     if(!button||!root.contains(button)||button.disabled||button.classList.contains('active')||button.classList.contains('nu261-active'))return;
     const siblings=[...button.parentElement.querySelectorAll('button')],old=siblings.findIndex(b=>b.classList.contains('active')||b.classList.contains('nu261-active')),next=siblings.indexOf(button);
     e.preventDefault();e.stopImmediatePropagation();
     switchView(()=>{replay=true;try{button.click();if(button.closest('.nu261-pills'))window.scrollTo({top:0,behavior:'instant'});}finally{replay=false;}sync();},button.classList.contains('nu219-less')||next<old?-1:1);
   },true);
   swipe(view,dir=>{
     if(!document.body.classList.contains('nu191-category')||root.querySelector('[data-product-search]')?.value.trim()||document.querySelector('dialog[open]'))return;
     const subs=subwrap&&!subwrap.hidden?[...subnav.querySelectorAll('button')]:[];
     const i=subs.findIndex(b=>b.classList.contains('nu261-active'));
     if(subs[i+dir]){subs[i+dir].click();return;}
     const tabs=[...nav.querySelectorAll('[data-category-filter]')],index=tabs.findIndex(b=>b.classList.contains('active'));tabs[index+dir]?.click();
   });
 }
 document.addEventListener('DOMContentLoaded',()=>requestAnimationFrame(init),{once:true});
})();