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
        # Map newer demo segments to the existing legacy marketplace categories.
        aliases={"lanchonete":"restaurantes-e-lanchonetes","hamburgueria":"lanches-e-pizzarias","pizzaria":"lanches-e-pizzarias","roupas-e-calcados":"lojas-de-vestuario","acai":"doces-e-sorveterias"}
        slug=d[1]
        cat=conn.execute("SELECT slug,name,active FROM categories WHERE slug=?",(slug,)).fetchone()
        if not cat and slug in aliases:
            cat=conn.execute("SELECT slug,name,active FROM categories WHERE slug=?",(aliases[slug],)).fetchone()
        if not cat:continue
        slug=cat["slug"]
        # Inactive clothing is a labelled demo in the unfiltered directory only.
        # Never activate or expose the inactive category as a selectable filter.
        if not cat["active"]:
            if k!="estilo-urbano" or category:continue
            slug=""
        if category and category!=slug:continue
        if q and normalize(q) not in normalize(" ".join([d[0],d[2],cat["name"]]+[p[1] for p in d[6]])):continue
        if not enabled(conn,draft_id):continue
        result.append(dict(id=draft_id,name=d[0]+" · DEMO",description=d[2],city="Ubatuba",is_open=True,has_logo=True,category_slug=slug,category_name=cat["name"],owner_city="Ubatuba",is_demo=True))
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
