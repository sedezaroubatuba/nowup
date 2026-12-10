/* NowUp: preview and explicit approval of selected merchant images. */
(()=>{'use strict';
 if(!/^\/painel(?:\/|$)/.test(location.pathname))return;
 const names=/^(photo|avatar|logo|cover|featured_image|slide_image|image|image_file|product_photo)$/i;
 const approved=new WeakMap(), replay=new WeakSet(), thumbs=new WeakMap();
 function showThumb(input,file){let t=thumbs.get(input);if(t){URL.revokeObjectURL(t.url);t.node.remove();thumbs.delete(input);}if(!file)return;const node=document.createElement('img'),url=URL.createObjectURL(file);node.src=url;node.alt='Nova foto confirmada';node.className='nu-approved-thumb';if(input.name==='cover')node.classList.add('nu-approved-cover');input.after(node);thumbs.set(input,{node,url});}
 let current=null;
 function isImage(input){return input instanceof HTMLInputElement && input.type==='file' && !input.multiple && (names.test(input.name)||/^image\//i.test(input.accept)) && !/receipt|comprovante|document|attachment/i.test(input.name);}
 function assign(input,file){
   if(!file){input.value='';return;}
   const transfer=new DataTransfer();transfer.items.add(file);input.files=transfer.files;
   if(input.files.length!==1)throw Error('Não foi possível aplicar o recorte.');
 }
 function emit(input){replay.add(input);try{input.dispatchEvent(new Event('change',{bubbles:true}));}finally{replay.delete(input);}}
 function close(state,restore){
   if(current!==state)return;
   current=null; URL.revokeObjectURL(state.url);state.dialog.remove();
   if(restore){try{assign(state.input,approved.get(state.input));}catch(_){state.input.value='';approved.delete(state.input);}emit(state.input);}
   state.input.focus({preventScroll:true});
 }
 function error(state,message){state.message.textContent=message;state.confirm.disabled=false;}
 function open(input,file){
   if(current)close(current,true);
   const label=/cover|featured|slide/i.test(input.name)?'Capa':/avatar|logo/i.test(input.name)?'Perfil / logotipo':'Foto do produto';
   const aspect=label==='Capa'?8/3:1;
   const dialog=document.createElement('dialog');dialog.className='nu-photo-editor';
   dialog.setAttribute('aria-label','Prévia e enquadramento da foto');
   dialog.innerHTML='<div class="nu-photo-box"><h2>Prévia da foto</h2><p class="nu-photo-label"></p><p>Arraste a foto ou ajuste o zoom e a posição. Confira antes de confirmar.</p><canvas aria-label="Prévia do recorte" tabindex="0"></canvas><label>Zoom <input type="range" min="1" max="3" step=".01" value="1" data-zoom></label><label>Posição horizontal <input type="range" min="-1" max="1" step=".01" value="0" data-x></label><label>Posição vertical <input type="range" min="-1" max="1" step=".01" value="0" data-y></label><p role="status" data-message></p><div class="nu-photo-actions"><button type="button" data-fit>Imagem inteira</button><button type="button" data-reset>Centralizar</button><button type="button" data-cancel>Cancelar</button><button type="button" data-confirm disabled>Usar esta foto</button></div><small>A foto só será enviada quando você salvar o formulário. O tamanho do cartão pode variar conforme a tela.</small></div>';
   const canvas=dialog.querySelector('canvas'),zoom=dialog.querySelector('[data-zoom]'),x=dialog.querySelector('[data-x]'),y=dialog.querySelector('[data-y]'),confirm=dialog.querySelector('[data-confirm]'),message=dialog.querySelector('[data-message]');
   dialog.querySelector('.nu-photo-label').textContent=label+' · '+(aspect===1?'quadrado':'horizontal');
   canvas.width=aspect===1?800:1600;canvas.height=Math.round(canvas.width/aspect);
   const ctx=canvas.getContext('2d');const url=URL.createObjectURL(file),img=new Image();
   const state={input,dialog,url,confirm,message};current=state;
   let loaded=false,drag=null;
   function geometry(){
     const scale=Math.max(canvas.width/img.naturalWidth,canvas.height/img.naturalHeight)*Number(zoom.value);
     const w=img.naturalWidth*scale,h=img.naturalHeight*scale;
     return {w,h,dx:Math.max(0,(w-canvas.width)/2),dy:Math.max(0,(h-canvas.height)/2)};
   }
   function draw(){if(!loaded||current!==state)return;const {w,h,dx,dy}=geometry();ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(img,(canvas.width-w)/2+Number(x.value)*dx,(canvas.height-h)/2+Number(y.value)*dy,w,h);}
   function reset(){zoom.value='1';x.value=y.value='0';draw();}
   [zoom,x,y].forEach(el=>el.addEventListener('input',draw));
   canvas.addEventListener('pointerdown',e=>{if(!loaded)return;drag={id:e.pointerId,x:e.clientX,y:e.clientY,ox:Number(x.value),oy:Number(y.value)};canvas.setPointerCapture(e.pointerId);});
   canvas.addEventListener('pointermove',e=>{if(!drag||drag.id!==e.pointerId)return;const g=geometry(),r=canvas.getBoundingClientRect();if(g.dx)x.value=String(Math.max(-1,Math.min(1,drag.ox+(e.clientX-drag.x)*canvas.width/r.width/g.dx)));if(g.dy)y.value=String(Math.max(-1,Math.min(1,drag.oy+(e.clientY-drag.y)*canvas.height/r.height/g.dy)));draw();});
   ['pointerup','pointercancel','lostpointercapture'].forEach(name=>canvas.addEventListener(name,()=>{drag=null;}));
   dialog.querySelector('[data-reset]').onclick=reset;dialog.querySelector('[data-fit]').onclick=()=>{zoom.value=zoom.min;x.value=y.value='0';draw();};
   dialog.querySelector('[data-cancel]').onclick=()=>close(state,true);
   dialog.addEventListener('cancel',e=>{e.preventDefault();close(state,true);});
   confirm.onclick=()=>{if(!loaded||current!==state)return;confirm.disabled=true;message.textContent='Preparando foto…';try{canvas.toBlob(blob=>{if(current!==state)return;if(!blob){error(state,'Não foi possível preparar a foto.');return;}try{const cropped=new File([blob],file.name.replace(/\.[^.]+$/,'')+'.jpg',{type:'image/jpeg'});assign(input,cropped);approved.set(input,cropped);showThumb(input,cropped);close(state,false);emit(input);}catch(_){error(state,'Seu navegador não conseguiu aplicar o recorte. Tente no navegador atualizado.');}},'image/jpeg',.88);}catch(_){error(state,'Não foi possível preparar a foto.');}};
   img.onload=()=>{if(current!==state)return;loaded=!!img.naturalWidth&&!!img.naturalHeight;if(!loaded){message.textContent='Imagem inválida.';return;}const cover=Math.max(canvas.width/img.naturalWidth,canvas.height/img.naturalHeight),contain=Math.min(canvas.width/img.naturalWidth,canvas.height/img.naturalHeight);zoom.min=String(contain/cover);zoom.step='any';draw();confirm.disabled=false;};
   img.onerror=()=>{if(current===state)message.textContent='Não foi possível abrir essa imagem. Use JPG, PNG ou WebP.';};
   document.body.append(dialog);try{dialog.showModal();}catch(_){dialog.setAttribute('open','');}
   img.src=url;
 }
 document.addEventListener('change',e=>{const input=e.target;if(!isImage(input)||replay.has(input))return;const file=input.files?.[0];if(!file){approved.delete(input);showThumb(input,null);return;}e.stopImmediatePropagation();try{open(input,file);}catch(_){try{assign(input,approved.get(input));}catch(__){input.value='';}emit(input);alert('Não foi possível abrir a prévia. Escolha outra imagem.');}},true);
 document.addEventListener('submit',e=>{if(current&&current.input.form===e.target){e.preventDefault();e.stopImmediatePropagation();current.message.textContent='Confirme ou cancele a foto antes de salvar.';}},true);
})();