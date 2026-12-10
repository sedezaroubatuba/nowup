"""Five explicitly fictional mini catalogs, isolated from accounts, orders and billing."""
from html import escape
from nowup_categories230 import normalize

PREFIX = "demo-mini-20261210-"
DEMO = {
 "sabor-e-cia": ("Sabor & Cia Lanchonete","lanchonete","Lanches tradicionais e porções","🍔","#a63820","catalog",[
 ("Lanches","X-Burguer",1990,"Pão, hambúrguer, queijo, alface, tomate e maionese","🍔"),
 ("Lanches","X-Salada",2090,"Hambúrguer, queijo e salada","🍔"),
 ("Lanches","X-Bacon",2290,"Hambúrguer, queijo e bacon","🍔"),
 ("Lanches","X-Egg",2390,"Hambúrguer, queijo e ovo","🍔"),
 ("Lanches","X-Tudo",2790,"Hambúrguer, queijo, presunto, bacon, ovo e salada","🍔"),
 ("Porções","Batata frita",1890,"Porção tradicional","🍟"),
 ("Porções","Batata cheddar e bacon",2890,"Batata frita com cheddar e bacon","🍟"),
 ("Dogs","Cachorro completo",1790,"Salsicha, molho, milho e batata palha","🌭"),
 ("Bebidas","Refrigerante lata",650,"350 ml","🥤"),
 ("Sobremesas","Petit gateau",1490,"Bolo quente com sorvete","🍨")]),
 "burguer-da-orla": ("Burguer da Orla","hamburgueria","Hambúrgueres e combos","🍔","#9c4d09","catalog",[
 ("Lanches","Orla Classic",2490,"Hambúrguer artesanal, queijo e salada","🍔"),
 ("Lanches","Orla Bacon",3290,"Hambúrguer artesanal, bacon e cheddar","🍔"),
 ("Lanches","Double Smash",3590,"Dois hambúrgueres e queijo","🍔"),
 ("Lanches","X-Frango",2490,"Frango empanado e salada","🍔"),
 ("Porções","Batata rústica",1990,"Batatas temperadas","🍟"),
 ("Porções","Onion rings",2490,"Anéis empanados","🧅"),
 ("Combos","Combo Clássico",3490,"Burger, batata e refrigerante","🍔"),
 ("Combos","Combo Duplo",4490,"Double smash, batata e refrigerante","🍔"),
 ("Bebidas","Refrigerante lata",650,"350 ml","🥤"),
 ("Sobremesas","Milk shake",1790,"Chocolate","🥤")]),
 "sabor-da-villa": ("Sabor da Villa Pizzaria","pizzaria","Pizzas artesanais e bebidas","🍕","#a12824","catalog",[
 ("Pizzas tradicionais","Calabresa",4990,"Calabresa, muçarela e orégano","🍕"),
 ("Pizzas tradicionais","Marguerita",4890,"Muçarela, tomate e manjericão","🍕"),
 ("Pizzas tradicionais","Muçarela",4590,"Muçarela e orégano","🍕"),
 ("Pizzas tradicionais","Portuguesa",5490,"Presunto, ovo, cebola e muçarela","🍕"),
 ("Pizzas especiais","Quatro queijos",5490,"Seleção de quatro queijos","🍕"),
 ("Pizzas especiais","Frango com catupiry",5290,"Frango e requeijão cremoso","🍕"),
 ("Pizzas especiais","Villa especial",6490,"Calabresa, bacon, frango e queijo","🍕"),
 ("Pizzas doces","Chocolate",4590,"Chocolate ao leite","🍫"),
 ("Bebidas","Refrigerante 2 L",1290,"Garrafa de dois litros","🥤"),
 ("Combos","Combo da Villa",5990,"Pizza grande e refrigerante 2 L","🍕")]),
 "estilo-urbano": ("Estilo Urbano","roupas-e-calcados","Moda e acessórios — consulte modelos","👕","#37343b","gallery",[
 ("Novidades","Camiseta premium",5990,"Consulte tamanhos e cores","👕"),
 ("Novidades","Moletom canguru",14990,"Consulte modelos","🧥"),
 ("Masculino","Bermuda cargo",8990,"Diversos tamanhos","🩳"),
 ("Masculino","Calça jeans",12990,"Consulte a numeração","👖"),
 ("Feminino","Blusa casual",6990,"Diversas cores","👚"),
 ("Feminino","Vestido casual",11990,"Consulte tamanhos","👗"),
 ("Acessórios","Boné ajustável",4990,"Diversos modelos","🧢"),
 ("Acessórios","Óculos de sol",7990,"Consulte modelos","🕶"),
 ("Promoções","Camiseta básica",3990,"Preço demonstrativo","👕"),
 ("Queima de estoque","Tênis casual",9990,"Consulte numerações","👟")]),
 "acai-do-litoral": ("Açaí do Litoral","acai","Açaí, cremes e copos especiais","🍓","#7c246f","catalog",[
 ("Açaí tradicional","Açaí 300 ml",1490,"Dois complementos","🍓"),
 ("Açaí tradicional","Açaí 500 ml",1890,"Três complementos","🍓"),
 ("Açaí tradicional","Açaí 700 ml",2490,"Quatro complementos","🍓"),
 ("Copos especiais","Copo Litoral",2690,"Açaí, frutas e creme de avelã","🍓"),
 ("Copos especiais","Copo cookies",2790,"Açaí, creme e biscoitos","🍨"),
 ("Cremes","Creme de cupuaçu",1690,"300 ml","🍨"),
 ("Complementos","Granola",250,"Porção extra","🥣"),
 ("Complementos","Leite em pó",300,"Porção extra","🥛"),
 ("Sucos","Suco de morango",990,"400 ml","🧃"),
 ("Combos","Combo dois açaís",3390,"Dois copos de 500 ml","🍓")])
}

def find(draft_id):
    return DEMO.get(draft_id[len(PREFIX):]) if draft_id.startswith(PREFIX) else None

def enabled(conn, draft_id):
    if not find(draft_id): return False
    row=conn.execute("SELECT value FROM site_settings WHERE key=?",("mini_demo_enabled:"+draft_id,)).fetchone()
    return not row or row["value"]!="0"

def set_enabled(conn,draft_id,value):
    if not find(draft_id): raise ValueError("Unknown demo")
    key="mini_demo_enabled:"+draft_id
    conn.execute("INSERT OR IGNORE INTO site_settings(key,value) VALUES(?,?)",(key,"1"))
    conn.execute("UPDATE site_settings SET value=? WHERE key=?",("1" if value else "0",key))

def admin_rows(conn):
    return [{"id":PREFIX+k,"name":d[0],"enabled":enabled(conn,PREFIX+k)} for k,d in DEMO.items()]

def listing(conn,city,q="",category="",open_now=""):
    if normalize(city) not in ("ubatuba","ubatuba sp","ubatuba sao paulo"):return []
    result=[]
    for k,d in DEMO.items():
        draft_id=PREFIX+k
        if category and category!=d[1]:continue
        cat=conn.execute("SELECT name FROM categories WHERE slug=? AND active=1",(d[1],)).fetchone()
        if not cat or not enabled(conn,draft_id):continue
        if q and normalize(q) not in normalize(" ".join([d[0],d[2],cat["name"]]+[p[1] for p in d[6]])):continue
        result.append(dict(id=draft_id,name=d[0]+" · DEMO",description=d[2],city="Ubatuba",is_open=True,has_logo=True,category_slug=d[1],category_name=cat["name"],owner_city="Ubatuba",is_demo=True))
    return result

def context(draft_id):
    d=find(draft_id)
    draft=dict(id=draft_id,name=d[0],description=d[2],phone="",display_mode=d[5],plan_kind="showcase")
    brand=dict(cover_b64=True,logo_b64=True,city="Ubatuba/SP",hours="Horários ilustrativos",is_open=True)
    products=[dict(id=str(i),name=p[1],price_cents=p[2],category=p[0],subcategory="",description=p[3],unit="unit",image_filename="private-jpeg",catalog_only=int(d[5]=="gallery")) for i,p in enumerate(d[6])]
    return dict(draft=draft,brand=brand,products=products,is_public=False,is_demo=True,image_base="/mini/"+draft_id)

def svg(draft_id,kind,index=None):
    d=find(draft_id)
    if not d:return None
    name,_,tag,emoji,color,_,items=d
    if kind=="product":
        if index is None or not 0<=index<len(items):return None
        title=items[index][1]; icon=items[index][4]; w,h=280,280
        body=f'<text x="140" y="145" font-size="100" text-anchor="middle">{escape(icon)}</text><text x="140" y="215" font-size="15" text-anchor="middle" fill="#fff">{escape(title[:30])}</text>'
    elif kind=="logo":
        w,h=300,300
        words=name.split(); split=max(1,len(words)//2)
        body=f'<circle cx="150" cy="150" r="135" fill="none" stroke="#f4bd69" stroke-width="5"/><text x="150" y="120" text-anchor="middle" font-size="68">{emoji}</text><text x="150" y="177" fill="white" font-size="24" font-weight="bold" text-anchor="middle">{escape(" ".join(words[:split]))}</text><text x="150" y="207" fill="#f4bd69" font-size="23" font-weight="bold" text-anchor="middle">{escape(" ".join(words[split:]))}</text>'
    elif kind=="cover":
        w,h=960,360
        body=f'<circle cx="795" cy="180" r="135" fill="#ffffff" opacity=".12"/><text x="790" y="245" font-size="160" text-anchor="middle">{emoji}</text><text x="42" y="138" font-size="43" font-weight="bold" fill="#fff">{escape(name)}</text><text x="44" y="191" font-size="24" fill="#ffd699">{escape(tag)}</text><text x="44" y="260" font-size="18" fill="#fff">CATÁLOGO DEMONSTRATIVO</text>'
    else:return None
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="system-ui, sans-serif"><defs><linearGradient id="g" x2="1" y2="1"><stop stop-color="{color}"/><stop offset="1" stop-color="#171222"/></linearGradient></defs><rect width="{w}" height="{h}" rx="8" fill="url(#g)"/>{body}</svg>'


# Isolated read-only preview; no database, accounts or checkout.
from fastapi import HTTPException
from fastapi.responses import HTMLResponse, Response
from jinja2 import Environment, select_autoescape
PREVIEW_ROOT = "/demo/mini-catalogos"
PREVIEW_TEMPLATE = Environment(autoescape=select_autoescape(default_for_string=True)).from_string("<!doctype html>\n<html lang=\"pt-BR\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><meta name=\"robots\" content=\"noindex,nofollow\"><title>{{draft.name}} | NowUp</title><style>\n*{box-sizing:border-box}body{margin:0;font:15px system-ui,sans-serif;background:#faf9fd;color:#171525}header{display:flex;justify-content:space-between;align-items:center;padding:10px 16px;background:#171522;color:white}header img{max-width:124px;max-height:44px}header a{color:white;text-decoration:none}.cover{display:block;width:100%;height:auto;max-height:360px;object-fit:contain;background:#271735}.hero{background:#271735;color:white;min-height:100px;display:flex;align-items:center;gap:12px;padding:16px 12px}.hero>div{min-width:0;overflow-wrap:anywhere}.logo{width:76px;height:76px;object-fit:cover;border-radius:13px;border:1px solid #cab2f2}.hero h1{margin:0;font-size:clamp(19px,5vw,30px)}.hero p{margin:5px 0;font-size:12px}.status{display:inline-block;border-radius:20px;padding:4px 10px;background:#777;font-weight:bold;font-size:12px}.open{background:#168d43}.info{display:flex;gap:8px;flex-wrap:wrap;font-size:11px;margin-top:8px}.notice{font-size:12px;text-align:center;background:#eee5fa;padding:6px}.cats{display:flex;gap:6px;overflow:auto;padding:10px 12px;background:white;border-radius:18px 18px 0 0}.cats button{white-space:nowrap;background:#f0ecf7;border:0;padding:9px 13px;border-radius:20px;font-weight:bold;color:#241735}.cats button.active{background:#720bc6;color:white}main{padding:8px 10px 116px;max-width:1100px;margin:auto}.group h2{font-size:20px;margin:9px 0;border-bottom:1px solid #ddd;padding-bottom:8px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}.product{border:1px solid #ddd8e6;border-radius:12px;background:white;padding:6px;display:grid;grid-template-columns:43% minmax(0,1fr);gap:7px;min-width:0}.product img,.placeholder{width:100%;height:100%;min-height:105px;object-fit:cover;border-radius:8px;background:#eee8f6}.placeholder{display:grid;place-items:center;color:#766980;font-size:10px}.product h3{margin:0 0 3px;font-size:clamp(11px,2.6vw,17px);overflow-wrap:anywhere}.price{color:#740bc2;font-weight:800;font-size:clamp(12px,2.8vw,19px)}.product p{margin:4px 0;font-size:clamp(10px,2.3vw,14px);overflow-wrap:anywhere}.qty{display:flex;align-items:center;background:#f0eafa;border-radius:7px;justify-content:space-between;margin-top:5px}.qty button{border:0;background:#750bc5;color:white;border-radius:7px;min-width:24px;min-height:28px;font-size:17px}.qty output{font-size:12px;font-weight:bold}.qty input{width:100%;min-width:0;border:0;background:transparent}.obs{display:block;font-weight:bold;margin-top:14px}.obs textarea{display:block;width:100%;border:1px solid #ddd8e6;border-radius:10px;padding:10px;font:inherit;margin-top:6px;min-height:64px}.bar{position:fixed;bottom:0;left:0;right:0;background:#45138d;color:white;display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px;z-index:2}.bar small{display:block}.bar strong{font-size:clamp(14px,4vw,23px)}.bar button{background:#139a43;color:white;border:0;border-radius:12px;padding:10px;font-weight:bold;max-width:45%;font-size:12px}.bar button:disabled{opacity:.6}.search{display:block;width:calc(100% - 24px);margin:8px 12px;padding:8px;border:1px solid #ddd;border-radius:8px}.hidden{display:none!important}@media(max-width:360px){.product{grid-template-columns:1fr}.product img,.placeholder{height:96px}}\n</style></head><body><header><a href=\"/demo/mini-catalogos\" aria-label=\"Voltar\">☰</a><img src=\"/static/nowup-logo185.png\" alt=\"NowUp Brasil\">{% if is_public %}<button id=\"share\" type=\"button\">Compartilhar</button>{% else %}<span>{{'DEMO' if is_demo else 'Prévia'}}</span>{% endif %}</header>{% if brand and brand.cover_b64 %}<img class=\"cover\" src=\"{{image_base}}/identidade/cover\" alt=\"Capa de {{draft.name}}\">{% endif %}<div class=\"hero\">{% if brand and brand.logo_b64 %}<img class=\"logo\" src=\"{{image_base}}/identidade/logo\" alt=\"Logo\">{% endif %}<div><h1>{{draft.name}}</h1><p>{{draft.description}}</p><span class=\"status{% if brand and brand.is_open %} open{% endif %}\">{{'Aberto agora' if brand and brand.is_open else 'Fechado'}}</span><div class=\"info\">{% if is_public %}<a style=\"color:white\" href=\"https://wa.me/{{draft.phone}}\" rel=\"noopener\">Falar no WhatsApp</a>{% else %}<span>{{'Atendimento simulado' if is_demo else 'WhatsApp'}}</span>{% endif %}{% if brand %}<span>📍 {{brand.city}}</span><span>◷ {{brand.hours}}</span>{% endif %}</div></div></div>{% if is_demo %}<div class=\"notice\">Loja fictícia de demonstração — produtos e preços ilustrativos. Nenhum pedido real será enviado.</div>{% elif not is_public %}<div class=\"notice\">Prévia privada — nenhum pedido será enviado.</div>{% endif %}\n{% if draft.display_mode!='profile' %}<input class=\"search\" id=\"search\" type=\"search\" placeholder=\"Buscar produto\" aria-label=\"Buscar produto\"><nav class=\"cats\"><button class=\"active\" data-category=\"\">Todos</button>{% for cat in products|groupby('category') %}<button data-category=\"{{cat.grouper}}\">{{cat.grouper}}</button>{% endfor %}</nav>{% endif %}<main>{% if draft.display_mode!='profile' %}{% for cat in products|groupby('category') %}<section class=\"group\" data-group=\"{{cat.grouper}}\"><h2>{{cat.grouper}}</h2><div class=\"grid\">{% for p in cat.list %}<article class=\"product\" data-name=\"{{p.name}}\" data-price=\"{{p.price_cents}}\" data-unit=\"{{p.unit}}\">{% if p.image_filename=='private-jpeg' %}<img loading=\"lazy\" src=\"{{image_base}}/produto/{{p.id}}/foto\" alt=\"{{p.name}}\">{% else %}<div class=\"placeholder\">Sem foto</div>{% endif %}<div><h3>{{p.name}}</h3><span class=\"price\">R$ {{'%.2f'|format(p.price_cents/100)|replace('.',',')}}{% if p.unit=='kg' %}/kg{% endif %}</span><p>{{p.description}}</p>{% if draft.display_mode=='catalog' %}<div class=\"qty\">{% if p.unit=='kg' %}<input aria-label=\"Peso em kg\" type=\"number\" min=\"0\" max=\"99\" step=\"0.05\" value=\"0\">{% else %}<button data-delta=\"-1\" aria-label=\"Diminuir\">−</button><output>0</output><button data-delta=\"1\" aria-label=\"Aumentar\">+</button>{% endif %}</div>{% endif %}</div></article>{% endfor %}</div></section>{% endfor %}{% endif %}{% if draft.display_mode=='catalog' %}<label class=\"obs\">✎ Observações do pedido<textarea placeholder=\"Digite sua observação, se necessário.\"></textarea></label>{% endif %}</main>{% if draft.display_mode=='catalog' %}<footer class=\"bar\"><div><small id=\"count\">0 itens selecionados</small><small id=\"names\"></small></div><div><small>Total estimado</small><strong id=\"total\">R$ 0,00</strong></div><button id=\"send\" disabled title=\"{{'Selecione produtos' if is_public else 'Envio disponível após publicação'}}\">{{'Pedido simulado' if is_demo else 'Enviar pedido pelo WhatsApp'}}</button></footer>{% endif %}<script>\nconst publicMode={{is_public|tojson}};const phone={{draft.phone|tojson}};const cards=[...document.querySelectorAll('.product')];const money=new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'});let cat='';function filter(){const q=(document.querySelector('#search')?.value||'').toLocaleLowerCase();document.querySelectorAll('.group').forEach(g=>{let n=0;g.querySelectorAll('.product').forEach(p=>{let show=(!cat||g.dataset.group===cat)&&p.textContent.toLocaleLowerCase().includes(q);p.classList.toggle('hidden',!show);if(show)n++});g.classList.toggle('hidden',!n)})}document.querySelectorAll('[data-category]').forEach(b=>b.onclick=()=>{cat=b.dataset.category;document.querySelectorAll('[data-category]').forEach(x=>x.classList.toggle('active',x===b));filter()});document.querySelector('#search')?.addEventListener('input',filter);function total(){let cents=0,n=0,names=[];cards.forEach(p=>{let qty=Number(p.querySelector('output')?.value??p.querySelector('input')?.value??0);qty=Number.isFinite(qty)?Math.min(99,Math.max(0,qty)):0;if(qty>0){n++;names.push(p.dataset.name);cents+=Math.round(qty*Number(p.dataset.price))}});document.querySelector('#total').textContent=money.format(cents/100);document.querySelector('#count').textContent=n+' item(ns) selecionado(s)';document.querySelector('#names').textContent=names.slice(0,2).join(', ')+(n>2?'…':'');document.querySelector('#send').disabled=!publicMode||!n}cards.forEach(p=>{p.querySelectorAll('[data-delta]').forEach(b=>b.onclick=()=>{const o=p.querySelector('output');o.value=Math.min(99,Math.max(0,Number(o.value)+Number(b.dataset.delta)));total()});p.querySelector('input')?.addEventListener('input',total)});\ndocument.querySelector('#share')?.addEventListener('click',async()=>{try{if(navigator.share)await navigator.share({title:document.title,url:location.href});else if(navigator.clipboard)await navigator.clipboard.writeText(location.href);else window.prompt('Copie o link',location.href)}catch(e){}});document.querySelector('#send')?.addEventListener('click',()=>{if(!publicMode||!/^55\\d{10,11}$/.test(phone))return;let lines=['Olá! Gostaria de consultar este pedido:'];let cents=0;for(const p of cards){let q=Number(p.querySelector('output')?.value??p.querySelector('input')?.value??0);q=Number.isFinite(q)?Math.min(99,Math.max(0,q)):0;if(!q)continue;const subtotal=Math.round(q*Number(p.dataset.price));cents+=subtotal;lines.push(q.toLocaleString('pt-BR')+(p.dataset.unit==='kg'?' kg':' x')+' '+p.dataset.name+' — '+money.format(subtotal/100))}if(!cents)return;const notes=document.querySelector('.obs textarea')?.value.trim().slice(0,1000);if(notes)lines.push('Observações: '+notes);lines.push('Total estimado: '+money.format(cents/100),'Confirme disponibilidade, pagamento e entrega.');const url='https://wa.me/'+phone+'?text='+encodeURIComponent(lines.join('\\n'));cards.forEach(p=>{const field=p.querySelector('output,input');if(field)field.value='0'});const noteField=document.querySelector('.obs textarea');if(noteField)noteField.value='';total();location.href=url});\n</script></body></html>")

def register_preview(app):
    @app.get(PREVIEW_ROOT, response_class=HTMLResponse)
    def mini_preview_index():
        cards = ''.join(f'<a href="{PREVIEW_ROOT}/{PREFIX}{escape(k)}"><img src="{PREVIEW_ROOT}/{PREFIX}{escape(k)}/identidade/logo" alt=""><span><strong>{escape(d[0])}</strong><small>{escape(d[2])} · 10 itens</small></span><b>Ver catálogo →</b></a>' for k,d in DEMO.items())
        return HTMLResponse('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>Mini catálogos | NowUp Demo</title><style>*{box-sizing:border-box}body{margin:0;background:#f6f3fb;color:#241735;font:16px system-ui}main{max-width:720px;margin:auto;padding:20px}h1{color:#7135b5}a{display:flex;align-items:center;gap:12px;background:white;border:1px solid #e2d9ec;border-radius:14px;margin:10px 0;padding:12px;text-decoration:none;color:inherit}img{width:68px;height:68px;border-radius:12px}span{flex:1}small{display:block;color:#625971;margin-top:5px}b{color:#7135b5;font-size:12px}</style></head><body><main><h1>NowUp · Mini catálogos</h1><p>Cinco lojas fictícias, 50 produtos ilustrativos. Ambiente de demonstração: sem pedidos reais, pagamentos ou contatos.</p>'+cards+'</main></body></html>')

    @app.get(PREVIEW_ROOT+'/{draft_id}', response_class=HTMLResponse)
    def mini_preview(draft_id: str):
        if not find(draft_id): raise HTTPException(404)
        ctx=context(draft_id)
        ctx['image_base']=PREVIEW_ROOT+'/'+draft_id
        return HTMLResponse(PREVIEW_TEMPLATE.render(**ctx))

    @app.get(PREVIEW_ROOT+'/{draft_id}/identidade/{kind}')
    def mini_preview_brand(draft_id: str, kind: str):
        if kind not in ('logo','cover'): raise HTTPException(404)
        body=svg(draft_id,kind)
        if body is None: raise HTTPException(404)
        return Response(body,media_type='image/svg+xml')

    @app.get(PREVIEW_ROOT+'/{draft_id}/produto/{index}/foto')
    def mini_preview_photo(draft_id: str, index: int):
        body=svg(draft_id,'product',index)
        if body is None: raise HTTPException(404)
        return Response(body,media_type='image/svg+xml')
