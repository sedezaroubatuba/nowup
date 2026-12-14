(()=>{'use strict';
const form=document.querySelector('form[action$="/capa"]');if(!form||!form.querySelector('[data-cover-preview]'))return;
const preview=form.querySelector('[data-cover-preview]'),play=form.querySelector('[data-play-cover]'),motion=form.elements.motion,duration=form.elements.duration;
let timer=null,playing=false,generation=0;
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
function removeWhite(img){
 const c=document.createElement('canvas'),scale=Math.min(1,640/Math.max(img.naturalWidth,img.naturalHeight));
 c.width=Math.max(1,Math.round(img.naturalWidth*scale));c.height=Math.max(1,Math.round(img.naturalHeight*scale));
 const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(img,0,0,c.width,c.height);
 const w=c.width,h=c.height,n=w*h,im=ctx.getImageData(0,0,w,h),d=im.data,seen=new Uint8Array(n),q=new Int32Array(n);
 // An already-cut-out PNG should default to preserving its original white details.
 let hasAlpha=false;for(let i=3;i<d.length;i+=4){if(d[i]<255){hasAlpha=true;break;}}
 let head=0,tail=0;
 function push(i){if(seen[i])return;seen[i]=1;const p=i*4;const lo=Math.min(d[p],d[p+1],d[p+2]),hi=Math.max(d[p],d[p+1],d[p+2]);if(d[p+3]===0||(lo>=235&&hi-lo<=18)){q[tail++]=i;}}
 for(let x=0;x<w;x++){push(x);push((h-1)*w+x);}for(let y=0;y<h;y++){push(y*w);push(y*w+w-1);}
 while(head<tail){const i=q[head++],x=i%w;d[i*4+3]=0;if(x>0)push(i-1);if(x<w-1)push(i+1);if(i>=w)push(i-w);if(i<n-w)push(i+w);}
 ctx.putImageData(im,0,0);return {canvas:c,hasAlpha};
}
function draw(){const token=++generation;const choice=form.querySelector('input[name=cover]:checked')||form.querySelector('input[name=cover]');if(!choice)return;
const card=choice.closest('label').querySelector('.nu-campaign').cloneNode(true);
card.dataset.motion=motion.value;card.dataset.running='false';const img=card.querySelector('img');
if(img){const frame=document.createElement('div');frame.className='nu-campaign__photo-frame';frame.dataset.polish=form.elements.polish?.checked?'1':'0';
frame.style.setProperty('--nu-photo-zoom',String(Number(form.elements.zoom?.value||90)/100));frame.style.setProperty('--nu-photo-x',(form.elements.offset_x?.value||0)+'%');frame.style.setProperty('--nu-photo-y',(form.elements.offset_y?.value||0)+'%');
img.replaceWith(frame);frame.append(img);
if(form.elements.remove_white?.checked){const apply=()=>{if(token!==generation)return;try{const r=removeWhite(img);if(!r.hasAlpha){const pixels=r.canvas.getContext('2d').getImageData(0,0,r.canvas.width,r.canvas.height).data;if(pixels.some((v,i)=>i%4===3&&v>0))img.src=r.canvas.toDataURL('image/png');}}catch{}};if(img.complete&&img.naturalWidth)apply();else img.addEventListener('load',apply,{once:true});}}
preview.replaceChildren(card);if(playing&&!reduced.matches){void card.offsetWidth;card.dataset.running='true';}}
function cycle(){clearTimeout(timer);draw();if(playing&&!document.hidden)timer=setTimeout(cycle,Number(duration.value)*1000);}
const picker=form.querySelector('[data-cover-picker]'),choiceText=form.querySelector('[data-cover-choice]');
form.addEventListener('input',cycle);form.addEventListener('change',e=>{if(e.target.name==='cover'){choiceText.textContent='Arte '+e.target.value;picker.open=false;picker.querySelector('summary').focus();}cycle();});
form.addEventListener('invalid',e=>{if(e.target.name==='cover')picker.open=true;},true);
play.addEventListener('click',()=>{playing=!playing;play.textContent=playing?'Pausar prévia':'Reproduzir prévia';play.setAttribute('aria-pressed',String(playing));cycle();});
form.querySelector('[data-fit-photo]')?.addEventListener('click',()=>{form.elements.zoom.value=90;form.elements.offset_x.value=0;form.elements.offset_y.value=0;cycle();});
form.addEventListener('formdata',e=>{e.formData.set('remove_white',form.elements.remove_white?.checked?'1':'0');e.formData.set('polish',form.elements.polish?.checked?'1':'0');});
document.addEventListener('visibilitychange',()=>{if(document.hidden)clearTimeout(timer);else cycle();});cycle();
})();