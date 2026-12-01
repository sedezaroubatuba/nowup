(()=>{'use strict';
 const root=document.getElementById('assistente-cadastro535');if(!root)return;
 const form=root.querySelector('[data-nu535-form]'),q=s=>form.querySelector(s),all=s=>[...form.querySelectorAll(s)],error=q('[data-nu535-error]');
 const field=n=>form.elements.namedItem(n),steps=all('[data-nu535-step]'),progress=q('[data-nu535-progress]');
 const names={info:'Informações',ingredients:'Ingredientes',extras:'Adicionais',rules:'Regras',preview:'Prévia'};
 const list=q('[data-nu535-ingredients]'),extraList=q('[data-nu535-extras]'),limit=q('[data-nu535-limit]'),notes=q('[data-nu535-notes]');
 let kind='simple',index=0,photoURL='';
 const mode=()=>field('nu535_mode').value,full=()=>mode()==='full',flow=()=>full()?['info','ingredients','extras','rules','preview']:['info','preview'];
 const norm=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim().toLowerCase();
 const money=c=>new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(c/100);
 const node=(tag,txt)=>{const n=document.createElement(tag);if(txt!==undefined)n.textContent=txt;return n;};
 const chosenExtras=()=>full()&&Number(limit.value)>0?all('[data-nu535-extra] input:checked'):[];
 function ingredients(){return [...list.querySelectorAll('[data-nu535-row]')].map(row=>({name:row.dataset.name,removable:row.querySelector('input').checked,...(row.dataset.id?{ingredient_id320:Number(row.dataset.id)}:{})}));}
 function addIngredient(name,id=''){
  name=String(name||'').trim();if(!name)return;if(name.length>100||ingredients().length>=40){error.textContent='Use até 40 ingredientes com até 100 caracteres.';return;}
  if(ingredients().some(i=>norm(i.name)===norm(name))){error.textContent='Este ingrediente já foi incluído.';return;}
  const row=node('div');row.dataset.nu535Row='';row.dataset.name=name;if(id)row.dataset.id=id;
  const label=node('label'),check=node('input');check.type='checkbox';check.checked=true;label.append(check,node('span','Pode retirar'));
  const remove=node('button','Remover');remove.type='button';remove.className='btn soft';remove.onclick=()=>row.remove();
  row.append(node('b',name),label,remove);list.append(row);error.textContent='';
 }
 function show(){
  const keys=flow();index=Math.min(index,keys.length-1);const active=keys[index];steps.forEach(s=>s.hidden=s.dataset.nu535Step!==active);
  progress.replaceChildren();keys.forEach((k,i)=>{const li=node('li',(i+1)+' · '+names[k]);if(i===index)li.setAttribute('aria-current','step');if(i<index)li.dataset.done='';progress.append(li);});
  q('[data-nu535-back]').hidden=index===0;q('[data-nu535-next]').hidden=index===keys.length-1;q('[data-nu535-submit]').hidden=index!==keys.length-1;
  q('[data-nu535-simple]').hidden=kind!=='simple';field('sold_cold').disabled=kind!=='simple';
  error.textContent='';if(active==='preview')preview();
 }
 function validateStep(){
  if(flow()[index]==='info'){for(const item of [field('name'),field('price')])if(!item.checkValidity()){item.reportValidity();return false;}if(!/^\d+(?:[,.]\d{1,2})?$/.test(field('price').value.trim())){error.textContent='Informe um preço válido, por exemplo 29,90.';return false;}}
  if(flow()[index]==='rules'&&(!limit.checkValidity()||Number(limit.value)<0)){limit.reportValidity();return false;}
  return true;
 }
 function preview(){
  q('[data-nu535-preview-name]').textContent=field('name').value;q('[data-nu535-preview-price]').textContent='R$ '+field('price').value.replace('.',',');q('[data-nu535-preview-description]').textContent=field('description').value;
  const ing=q('[data-nu535-preview-ingredients]');ing.replaceChildren();const removable=full()?ingredients().filter(i=>i.removable):[];if(removable.length){ing.append(node('h4','Retirar ingredientes'));removable.forEach(i=>{const label=node('label'),check=node('input');check.type='checkbox';check.disabled=true;label.append(check,node('span',i.name));ing.append(label);});}
  const extras=q('[data-nu535-preview-extras]');extras.replaceChildren();const selected=chosenExtras();if(selected.length){extras.append(node('h4','Adicionais · Escolha até '+Math.min(selected.length,Number(limit.value))));selected.forEach(ch=>{const row=ch.closest('[data-nu535-extra]'),label=node('label'),check=node('input');check.type='checkbox';check.disabled=true;label.append(check,node('span',row.dataset.name+' · + '+money(Number(row.dataset.price))));extras.append(label);});}
  q('[data-nu535-preview-notes]').textContent=!full()||notes.checked?'Observação opcional · Ex.: sem tomate':'';
  const photo=q('[data-nu535-photo]');photo.hidden=!photoURL;if(photoURL)photo.src=photoURL;
 }
 root.querySelectorAll('[data-nu535-kind]').forEach(b=>b.addEventListener('click',()=>{kind=b.dataset.nu535Kind;form.hidden=false;root.querySelectorAll('[data-nu535-kind]').forEach(t=>t.setAttribute('aria-pressed',String(t===b)));field('category').value=kind==='meal'?'Lanches e refeições':'Geral';field('nu535_mode').value=kind==='meal'?'full':'quick';index=0;show();}));
 all('[name=nu535_mode]').forEach(r=>r.addEventListener('change',()=>{index=0;show();}));
 q('[data-nu535-add-selected]').onclick=()=>{const picker=q('[data-nu535-ingredient-select]'),opt=picker.selectedOptions[0];if(opt?.value){addIngredient(opt.dataset.name,opt.value);picker.value='';}};
 q('[data-nu535-add-manual]').onclick=()=>{const input=q('[data-nu535-manual]');addIngredient(input.value);input.value='';};
 q('[data-nu535-extra-search]').oninput=e=>all('[data-nu535-extra]').forEach(row=>row.hidden=!norm(row.dataset.name).includes(norm(e.target.value)));
 q('[data-nu535-save-extra]').onclick=async()=>{const button=q('[data-nu535-save-extra]'),status=q('[data-nu535-extra-status]'),name=q('[data-nu535-extra-name]'),price=q('[data-nu535-extra-price]');if(!name.value.trim()||!/^\d+(?:[,.]\d{1,2})?$/.test(price.value.trim())||Number(price.value.replace(',','.'))<=0){status.textContent='Informe nome e preço maior que zero.';return;}button.disabled=true;try{const body=new FormData();body.set('name',name.value.trim());body.set('price',price.value.trim());body.set('inline_paid442','1');const response=await fetch('/painel/cardapio/ingredientes320',{method:'POST',body,credentials:'same-origin',headers:{Accept:'application/json'}});const data=await response.json();if(!response.ok||!data.id)throw new Error(typeof data.detail==='string'?data.detail:'Não foi possível salvar.');const row=node('label');row.dataset.nu535Extra='';row.dataset.name=data.name;row.dataset.price=String(data.price_cents);const check=node('input');check.type='checkbox';check.name='extra_ids';check.value=String(data.id);check.checked=true;row.append(check,node('span',data.name),node('b','+ '+money(data.price_cents)));extraList.append(row);name.value=price.value='';status.textContent='Adicional salvo na loja e selecionado.';}catch(e){status.textContent=e.message;}finally{button.disabled=false;}};
 field('photo').onchange=()=>{if(photoURL)URL.revokeObjectURL(photoURL);photoURL=field('photo').files[0]?URL.createObjectURL(field('photo').files[0]):'';};
 q('[data-nu535-back]').onclick=()=>{if(index>0){index--;show();}};
 q('[data-nu535-next]').onclick=()=>{if(validateStep()){index++;show();}};
 form.addEventListener('submit',e=>{if(flow()[index]!=='preview'){e.preventDefault();return;}if(!field('name').value.trim()||!/^\d+(?:[,.]\d{1,2})?$/.test(field('price').value.trim())){e.preventDefault();index=0;show();error.textContent='Confira nome e preço.';return;}
  const selected=chosenExtras();field('extras_mode').value=selected.length?'selected':'none';field('max_choices').value=String(selected.length?Math.min(20,Math.max(1,Number(limit.value))):1);
  all('[name=extra_ids]').forEach(e=>e.disabled=!selected.includes(e));
  field('customization192').value=JSON.stringify({is_meal317:kind==='meal',ingredients:full()?ingredients():[],groups:[],notes:!full()||notes.checked,utensils:false,free_enabled:false,free_count:0});
 });
})();
