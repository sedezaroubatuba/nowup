/* V531 — local product drafts only. No offline POST queue or cached private pages. */
(()=>{
 'use strict';
 const root=document.querySelector('.pro-dashboard[data-merchant228]');
 if(!root)return;
 const section=root.querySelector('[data-offline-owner531]'),banner=root.querySelector('[data-connection531]');
 let wasOffline=false;
 const online=()=>navigator.onLine!==false;
 function connection(){
  const connected=online();
  if(!connected)wasOffline=true;
  if(banner){banner.hidden=connected&&!wasOffline;banner.dataset.online=String(connected);
   banner.textContent=connected?'Conexão restabelecida. Confira os dados online antes de operar e publique seus rascunhos manualmente.':'Sem conexão — os dados exibidos são da última conexão. Navegue pelas áreas já carregadas; pedidos, caixa, pagamentos e alterações no servidor exigem internet.';}
  const status=section?.querySelector('[data-net531]');if(status)status.textContent=connected?'● Online':'● Offline';
  section?.querySelectorAll('[data-resume531]').forEach(b=>b.disabled=!connected);
 }
 window.addEventListener('online',connection);window.addEventListener('offline',connection);connection();
 function warn(message){if(banner){banner.hidden=false;banner.textContent=message;banner.scrollIntoView?.({block:'nearest'});}}
 // Do not leave the currently loaded dashboard for an unavailable server page.
 window.addEventListener('click',event=>{
  if(online()||event.defaultPrevented)return;
  const a=event.target.closest?.('a[href]');if(!a||!(root.contains(a)||a.closest('.nu457-merchant-bottom')))return;
  if(a.hasAttribute('download'))return;
  const u=new URL(a.href,location.href),href=a.getAttribute('href')||'';
  if(href.startsWith('#')||(u.origin===location.origin&&u.pathname===location.pathname&&u.hash&&document.getElementById(u.hash.slice(1))))return;
  event.preventDefault();event.stopImmediatePropagation();warn('Sem conexão. Esta tela precisa da internet; mantenha o painel aberto para continuar nos rascunhos.');
 },true);
 window.addEventListener('submit',event=>{
  if(online()||!root.contains(event.target)||event.target.matches('[data-draft-form531]'))return;
  event.preventDefault();event.stopImmediatePropagation();
  warn('Sem conexão. Nada foi enviado. Seus dados continuam no formulário; use Rascunhos offline para preparar novos produtos.');
  if(section&&event.target.closest('#novo-produto')&&event.target.matches('form.product-form')&&event.target.elements.is_combo256?.value!=='1'){
   copyNative(event.target).catch(()=>warn('Não foi possível preparar o rascunho. Os dados do cadastro original continuam no formulário.'));
  }
 },true);
 if(!section)return;
 const owner=section.dataset.offlineOwner531,form=section.querySelector('[data-draft-form531]'),list=section.querySelector('[data-draft-list531]'),feedback=section.querySelector('[data-draft-feedback531]'),count=section.querySelector('[data-count531]');
 const fields=['name','category','subcategory_id261','price','barcode456','description'];
 let active=null,photo=null,busy=false,dbPromise=null;
 const msg=text=>{feedback.textContent=text;};
 function openDB(){
  if(!dbPromise)dbPromise=new Promise((resolve,reject)=>{
   if(!window.indexedDB){reject(new Error('Armazenamento local indisponível.'));return;}
   const r=indexedDB.open('nowup-merchant-drafts531',1);
   r.onupgradeneeded=()=>{const s=r.result.createObjectStore('drafts',{keyPath:'id'});s.createIndex('owner','owner',{unique:false});};
   r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);r.onblocked=()=>reject(new Error('Armazenamento bloqueado.'));
  });
  return dbPromise;
 }
 async function readAll(){
  const db=await openDB();
  return new Promise((resolve,reject)=>{const tx=db.transaction('drafts','readonly'),r=tx.objectStore('drafts').index('owner').getAll(owner);r.onsuccess=()=>resolve(r.result.sort((a,b)=>b.updated-a.updated));r.onerror=()=>reject(r.error);});
 }
 async function write(record){
  const db=await openDB();
  return new Promise((resolve,reject)=>{
   const tx=db.transaction('drafts','readwrite'),store=tx.objectStore('drafts'),r=store.get(record.id);let limit=false;
   r.onsuccess=()=>{if(r.result&&r.result.owner!==owner){tx.abort();return;}if(r.result){store.put(record);return;}const c=store.index('owner').count(owner);c.onsuccess=()=>{if(c.result>=50){limit=true;tx.abort();}else store.add(record);};};
   tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(new Error(limit?'Limite de 50 rascunhos atingido.':'Não foi possível gravar.'));
  });
 }
 async function remove(id){
  const db=await openDB();
  return new Promise((resolve,reject)=>{const tx=db.transaction('drafts','readwrite'),s=tx.objectStore('drafts'),r=s.get(id);r.onsuccess=()=>{if(r.result?.owner===owner)s.delete(id);};tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error);});
 }
 function setSubcategory(desired='0'){
  const parent=form.elements.category.value.trim().toLocaleLowerCase('pt-BR'),select=form.elements.subcategory_id261;
  for(const option of select.options){const valid=option.value==='0'||(option.dataset.parent531||'').trim().toLocaleLowerCase('pt-BR')===parent;option.hidden=!valid;option.disabled=!valid;}
  select.value=[...select.options].some(o=>o.value===desired&&!o.disabled)?desired:'0';
 }
 form.elements.category.addEventListener('change',()=>setSubcategory());
 function newDraft(){active=null;photo=null;form.reset();setSubcategory();section.querySelector('[data-photo531]').textContent='';}
 function load(d){active=d;photo=d.photo||null;for(const k of fields){if(k==='subcategory_id261')continue;form.elements[k].value=d.fields[k]||'';}setSubcategory(d.fields.subcategory_id261||'0');form.elements.available.checked=d.available;form.elements.sold_cold.checked=d.sold_cold;form.elements.photo.value='';section.querySelector('[data-photo531]').textContent=photo?'Foto armazenada neste aparelho: '+photo.name:'';msg('Editando rascunho. Salve as alterações antes de publicar.');}
 async function copyNative(native){
  if(form.elements.name.value&&!window.confirm('Substituir os campos ainda não salvos do formulário de rascunho?'))return;
  const token=new URL(native.action,location.href).searchParams.get('draft531');
  const previous=token?(await readAll()).find(d=>d.id===token):null;
  newDraft();if(previous){active=previous;photo=previous.photo||null;}
  for(const k of fields){const input=native.elements[k];if(input&&k!=='subcategory_id261')form.elements[k].value=input.value;}
  setSubcategory(native.elements.subcategory_id261?.value||'0');
  form.elements.available.checked=!!native.elements.available?.checked;
  form.elements.sold_cold.checked=!!native.elements.sold_cold?.checked;
  if(native.elements.photo?.files?.[0])photo=native.elements.photo.files[0];
  if(photo?.size>5*1024*1024){photo=null;msg('A foto excede 5 MB. Anexe uma foto menor.');}
  section.querySelector('[data-photo531]').textContent=photo?'Foto selecionada: '+(photo.name||'Produto'):'';
  history.pushState(null,'','#rascunhos-offline');window.dispatchEvent(new Event('nowup:panelnavigate'));
  msg('Campos básicos copiados. Confira e salve o rascunho neste aparelho. Opções avançadas não foram copiadas e continuam no formulário original.');
  section.scrollIntoView?.({block:'start'});
 }
 function el(tag,text){const e=document.createElement(tag);if(text)e.textContent=text;return e;}
 function button(text,fn){const b=el('button',text);b.type='button';b.className='btn soft';b.addEventListener('click',fn);return b;}
 function id(){return [...crypto.getRandomValues(new Uint8Array(16))].map(n=>n.toString(16).padStart(2,'0')).join('');}
 form.elements.photo.addEventListener('change',()=>{const file=form.elements.photo.files?.[0];if(file){if(file.size>5*1024*1024){form.elements.photo.value='';msg('A foto deve ter até 5 MB.');return;}photo=file;section.querySelector('[data-photo531]').textContent='Foto selecionada: '+file.name;}});
 section.querySelector('[data-new531]').addEventListener('click',()=>{newDraft();msg('Novo rascunho.');});
 form.addEventListener('submit',async e=>{
  e.preventDefault();if(busy)return;busy=true;
  const values=Object.fromEntries(fields.map(k=>[k,form.elements[k].value]));
  if(!values.name.trim()){busy=false;msg('Informe o nome do produto.');return;}
  const d={id:active?.id||id(),owner,fields:values,photo,available:form.elements.available.checked,sold_cold:form.elements.sold_cold.checked,review:!!active?.review,updated:Date.now()};
  try{await write(d);newDraft();msg('Rascunho salvo neste aparelho. Ainda não publicado.');await refresh();}catch(_){msg('Não foi possível salvar neste aparelho. Verifique se há espaço ou se o armazenamento local está permitido. Seus campos foram mantidos.');}finally{busy=false;}
 });
 async function resume(d){
  if(!online()){msg('Conecte-se à internet para publicar.');return;}
  if(busy)return;
  if(d.review&&!window.confirm('Este rascunho já foi aberto para publicação. Confira se o produto não foi cadastrado antes de continuar. Deseja abrir novamente?'))return;
  busy=true;
  try{
   await write({...d,review:true,updated:Date.now()});
   // A fresh authenticated editor cannot accidentally inherit another product's advanced options.
   location.assign('/painel?abrirRascunho531='+encodeURIComponent(d.id)+'#novo-produto');
  }catch(_){msg('Não foi possível abrir o rascunho. Tente novamente.');busy=false;}
 }
 async function populateReview(d){
  if(!online())return;
  const target=root.querySelector('#novo-produto form.product-form');if(!target){msg('Cadastro indisponível neste painel.');return;}
  try{
   target.closest('details').open=true;
   window.NOWUP_EDITORS328?.(target.closest('details'));window.NOWUP_COMPACT328?.(target.closest('details'));
   await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
   const action=new URL(target.action,location.href);action.searchParams.delete('draft531');target.action=action.pathname+action.search;
   if(d.fields.category!=='Geral'&&![...target.elements.category.options].some(o=>o.value===d.fields.category)){warn('A categoria não existe mais. Escolha uma categoria válida no rascunho e tente novamente.');return;}
   if(target.elements.is_combo256){target.elements.is_combo256.value='0';target.elements.is_combo256.dispatchEvent(new Event('change',{bubbles:true}));}
   for(const k of fields){
    const input=target.elements[k];if(!input){if(d.fields[k]&&k==='barcode456'){warn('O campo de código de barras não está pronto. Abra o rascunho novamente.');return;}continue;}
    input.value=d.fields[k]||'';
    if(k==='subcategory_id261'&&d.fields[k]!=='0'&&input.value!==d.fields[k]){warn('A subcategoria não existe mais. Atualize o rascunho antes de publicar.');return;}
    input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));
   }
   target.elements.available.checked=d.available;target.elements.sold_cold.checked=d.sold_cold;
   const upload=target.elements.photo;upload.value='';
   let missingPhoto=false;
   if(d.photo){try{const dt=new DataTransfer();dt.items.add(new File([d.photo],d.photo.name||'produto.jpg',{type:d.photo.type}));upload.files=dt.files;if(!upload.files.length)throw Error();}catch(_){missingPhoto=true;upload.required=true;}}
   upload.dispatchEvent(new Event('change',{bubbles:true}));
   action.searchParams.set('draft531',d.id);target.action=action.pathname+action.search;
   warn(missingPhoto?'A foto está no rascunho, mas este navegador não consegue transferi-la. Volte a Rascunhos offline, baixe a foto e anexe-a manualmente antes de salvar.':'Rascunho aberto no cadastro normal. Confira todos os campos, a foto e as opções avançadas antes de clicar em Salvar produto.');
   target.scrollIntoView?.({block:'start'});
  }catch(_){msg('Não foi possível abrir o rascunho. Tente novamente.');}
  finally{busy=false;await refresh();}
 }
 async function refresh(){
  try{const rows=await readAll();count.textContent='('+rows.length+')';list.replaceChildren();
   if(!rows.length){list.append(el('p','Nenhum rascunho salvo neste aparelho.'));return;}
   for(const d of rows){const row=el('article');row.className='nu531-draft-row';const info=el('div');info.append(el('strong',d.fields.name),el('small',d.fields.category+' · '+(d.fields.price?'R$ '+d.fields.price:'Sem preço')+(d.review?' · Confira se já foi publicado':' · Pendente de publicação')));const actions=el('div');actions.className='row';
    actions.append(button('Editar rascunho',()=>load(d)));const publish=button('Abrir para cadastrar',()=>resume(d));publish.dataset.resume531='';publish.disabled=!online();actions.append(publish);
    if(d.photo)actions.append(button('Baixar foto',()=>{const url=URL.createObjectURL(d.photo),a=el('a');a.href=url;a.download=d.photo.name||'produto.jpg';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),3000);}));
    actions.append(button('Excluir',async()=>{if(!window.confirm('Excluir este rascunho apenas deste aparelho?'))return;try{await remove(d.id);if(active?.id===d.id)newDraft();await refresh();msg('Rascunho excluído do aparelho.');}catch(_){msg('Não foi possível excluir.');}}));row.append(info,actions);list.append(row);
   }
  }catch(_){msg('Rascunhos locais indisponíveis neste navegador. Nenhum dado será enviado ao servidor.');}
 }
 async function acknowledge(){
  const q=new URLSearchParams(location.search),token=q.get('rascunho531');
  if(!/^[a-f0-9]{32}$/.test(token||'')||!['produto','combo','refeicao'].includes(q.get('ok')))return;
  try{const d=(await readAll()).find(row=>row.id===token&&row.review);if(d){await remove(token);msg('Produto cadastrado com sucesso. Rascunho local removido.');}q.delete('rascunho531');history.replaceState(null,'',location.pathname+(q.size?'?'+q.toString():'')+location.hash);}catch(_){/* preserve draft if acknowledgement cannot be persisted */}
 }
 section.querySelector('[data-save531]').disabled=false;setSubcategory();acknowledge().then(async()=>{
  await refresh();
  const token=new URLSearchParams(location.search).get('abrirRascunho531');
  if(!/^[a-f0-9]{32}$/.test(token||'')||!online())return;
  try{const d=(await readAll()).find(row=>row.id===token&&row.review);if(d)await populateReview(d);else warn('Rascunho não encontrado neste aparelho ou nesta loja.');}catch(_){warn('Não foi possível recuperar o rascunho local.');}
 });
})();
