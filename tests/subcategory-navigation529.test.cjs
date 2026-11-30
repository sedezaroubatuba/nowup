const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),{JSDOM}=require('jsdom');
const source=file=>fs.readFileSync('static/'+file,'utf8');
test('subcategory switches hide nonmatching cards even when theme forces display',()=>{
 const card=(id,name,sub)=>`<article data-product data-id="${id}" data-name="${name}" data-category="cervejas" data-subcategory261="${sub}" data-combo256="0" data-available256="1" data-price="500" data-regular256="500" data-max="99"><div class="menu-product-info"><small>Cervejas</small><p>Descrição</p><input data-product-quantity value="1"><button data-add>Adicionar</button></div></article>`;
 const dom=new JSDOM(`<body class="public-profile-area nu233-store nu232-store"><template id="nu187-store-template"><section class="nu187-intro"><h1>Loja</h1></section></template><main data-native-menu data-carousel-layout="compact"><div class="nu-menu-sticky"><div class="nu83-catalog-heading"><button class="nu168-trigger">☰</button><label class="nu83-search"><input data-product-search></label></div><nav class="menu-category-nav"><button data-category-filter="all">Todos</button><button data-category-filter="cervejas">Cervejas</button></nav></div><div hidden><span data-scid261="1" data-parent261="cervejas" data-name261="Latas"></span><span data-scid261="2" data-parent261="cervejas" data-name261="Long neck"></span></div><div class="menu-layout"><div class="menu-products">${card(1,'Lata',1)}${card(2,'Long neck',2)}${card(3,'Sem subcategoria',0)}</div></div></main></body>`,{url:'https://nowup.test/p/loja',runScripts:'outside-only',pretendToBeVisual:true});
 const w=dom.window,d=w.document;w.matchMedia=()=>({matches:false,addEventListener(){},removeEventListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollTo=function(){};w.HTMLElement.prototype.scrollIntoView=function(){};w.NowUpCategory230={create:()=>d.createElement('span')};
 w.eval(source('storefront187.js'));d.dispatchEvent(new w.Event('DOMContentLoaded'));
 d.querySelector('[data-category-filter="cervejas"]').click();
 const buttons=[...d.querySelectorAll('.nu465-subcategories button')],grid=d.querySelector('.nu191-grid');
 assert.equal(buttons.length,3);
 const visible=()=>[...grid.children].filter(e=>!e.hidden).map(e=>e.querySelector('h3').textContent);
 buttons[1].click();assert.deepEqual(visible(),['Lata']);
 for(const n of [...grid.children].filter(e=>e.hidden)){assert.equal(n.style.display,'none');assert.equal(n.style.getPropertyPriority('display'),'important');}
 buttons[2].click();assert.deepEqual(visible(),['Long neck']);
 buttons[0].click();assert.equal(visible().length,3);assert.ok([...grid.children].every(n=>n.style.display!=='none'));
 w.close();
});
test('absolute bottom shortcuts switch local panel after a save without requesting the document again',()=>{
 const dom=new JSDOM('<div class="pro-dashboard" data-merchant228><main><section id="inicio"></section><section id="cardapio"></section><section id="pedidos-ativos"></section></main></div><nav class="nu457-merchant-bottom"><a href="/painel#cardapio">Cadastro</a><a href="/painel#inicio">Início</a></nav>',{url:'https://nowup.test/painel?ok=produto#inicio',runScripts:'outside-only'});
 const w=dom.window,d=w.document;w.HTMLElement.prototype.scrollIntoView=function(){};w.requestAnimationFrame=fn=>fn();
 w.eval(source('pro198.js'));d.dispatchEvent(new w.Event('DOMContentLoaded'));
 const a=d.querySelector('nav a');const event=new w.MouseEvent('click',{bubbles:true,cancelable:true,button:0});
 assert.equal(a.dispatchEvent(event),false);assert.equal(w.location.hash,'#cardapio');assert.equal(w.location.search,'');assert.equal(d.querySelector('#cardapio').hidden,false);
 d.querySelector('nav a:last-child').click();assert.equal(w.location.hash,'#inicio');assert.equal(d.querySelector('#cardapio').hidden,true);
 w.close();
});
