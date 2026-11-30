"""Expanded store segments. Registration and public merchandising are independent."""
import json
from nowup_categories230 import normalize

# Original taxonomy, adapted to local retail and food rather than a competitor's layout.
SEGMENTS = (
 ('Restaurantes e culinárias','restaurante','Restaurante','food','prato almoço jantar'),
 ('Restaurantes e culinárias','comida-brasileira','Comida brasileira','food','comida caseira prato feito'),
 ('Restaurantes e culinárias','marmitaria','Marmitaria','food','marmita marmitex quentinha almoço'),
 ('Restaurantes e culinárias','comida-japonesa','Comida japonesa','fish','sushi temaki sashimi combinado'),
 ('Restaurantes e culinárias','comida-arabe','Comida árabe','food','esfiha shawarma quibe homus'),
 ('Restaurantes e culinárias','comida-chinesa','Comida chinesa','food','yakisoba China'),
 ('Restaurantes e culinárias','comida-coreana','Comida coreana','food','Coreia'),
 ('Restaurantes e culinárias','comida-tailandesa','Comida tailandesa','food','tailandês Thai'),
 ('Restaurantes e culinárias','comida-italiana','Comida italiana','food','massas macarrão risoto'),
 ('Restaurantes e culinárias','comida-mexicana','Comida mexicana','food','taco burrito'),
 ('Restaurantes e culinárias','comida-indiana','Comida indiana','food','curry'),
 ('Restaurantes e culinárias','comida-portuguesa','Comida portuguesa','food','bacalhau'),
 ('Restaurantes e culinárias','comida-regional','Comida regional','food','caiçara mineira nordestina baiana gaúcha paraense'),
 ('Restaurantes e culinárias','churrascaria','Churrascaria','meat','churrasco carnes espetinho'),
 ('Restaurantes e culinárias','peixes-e-frutos-do-mar','Peixes e frutos do mar','fish','peixaria camarão marisco'),
 ('Restaurantes e culinárias','comida-saudavel','Comida saudável','leaf','fit salada funcional'),
 ('Restaurantes e culinárias','vegetariana-e-vegana','Vegetariana e vegana','leaf','vegetariano vegano'),
 ('Restaurantes e culinárias','congelados','Refeições congeladas','ice','congelado comida pronta'),
 ('Restaurantes e culinárias','sopas-e-caldos','Sopas e caldos','food','sopa caldo'),
 ('Lanches, doces e bebidas','lanchonete','Lanchonete','burger','lanche sanduíche hot dog cachorro quente'),
 ('Lanches, doces e bebidas','hamburgueria','Hamburgueria','burger','hambúrguer burger'),
 ('Lanches, doces e bebidas','pizzaria','Pizzaria','pizza','pizza'),
 ('Lanches, doces e bebidas','pastelaria','Pastelaria','snack','pastel'),
 ('Lanches, doces e bebidas','salgados','Salgados e porções','snack','coxinha empada porção'),
 ('Lanches, doces e bebidas','crepes-e-tapiocas','Crepes e tapiocas','bread','panqueca crepe tapioca'),
 ('Lanches, doces e bebidas','acai','Açaí','fruit','acai tigela'),
 ('Lanches, doces e bebidas','sorveteria','Sorveteria','icecream','sorvete gelato picolé'),
 ('Lanches, doces e bebidas','confeitaria','Doces e confeitaria','cake','doceria doce bolo brigadeiro'),
 ('Lanches, doces e bebidas','chocolateria','Chocolateria','chocolate','chocolate bombom'),
 ('Lanches, doces e bebidas','padaria','Padaria','bread','pão panificadora'),
 ('Lanches, doces e bebidas','cafeteria','Cafeteria','coffee','café cappuccino'),
 ('Lanches, doces e bebidas','sucos-e-vitaminas','Sucos e vitaminas','fruit','suco vitamina'),
 ('Lanches, doces e bebidas','bebidas-e-distribuidoras','Bebidas e distribuidoras','beer','adega cerveja chopp refrigerante distribuidora'),
 ('Comércio essencial','supermercado','Supermercado','basket','mercado atacarejo minimercado'),
 ('Comércio essencial','mercearia','Mercearia','basket','empório armazém'),
 ('Comércio essencial','acougue','Açougue','meat','carne'),
 ('Comércio essencial','hortifruti','Hortifruti','fruit','frutas verduras legumes'),
 ('Comércio essencial','conveniencia','Loja de conveniência','basket','conveniência'),
 ('Comércio essencial','pet-shop','Pet shop','pet','ração pet cachorro gato'),
 ('Comércio essencial','veterinaria','Veterinária','pet','veterinário clínica animal'),
 ('Comércio essencial','drogaria','Drogaria','medicine','farmácia medicamentos'),
 ('Comércio essencial','higiene-e-limpeza','Higiene e limpeza','clean','limpeza higiene'),
 ('Lojas e variedades','perfumaria','Perfumaria e cosméticos','beauty','perfume beleza maquiagem'),
 ('Lojas e variedades','eletronicos','Eletrônicos','phone','celular fone carregador informática'),
 ('Lojas e variedades','papelaria','Papelaria','paper','escolar caderno escritório'),
 ('Lojas e variedades','presentes-e-flores','Presentes e floricultura','gift','flores presente'),
 ('Lojas e variedades','brinquedos','Brinquedos','gift','brinquedo jogos infantil'),
 ('Lojas e variedades','roupas-e-calcados','Roupas e calçados','shirt','moda vestuário chinelos tênis'),
 ('Lojas e variedades','utilidades-domesticas','Utilidades domésticas','basket','casa utensílios'),
 ('Lojas e variedades','esportes-e-lazer','Esportes e lazer','grid','surf praia esportivo'),
 ('Lojas e variedades','artesanato','Artesanato','gift','artesanal souvenir'),
 ('Lojas e variedades','ferragens-e-construcao','Ferragens e construção','grid','material obra ferramentas'),
 ('Lojas e variedades','autopecas','Autopeças e acessórios','grid','automotivo moto peças'),
)
BY_SLUG={slug:(group,name,icon,aliases) for group,slug,name,icon,aliases in SEGMENTS}
KEY='marketplace_segments532'

def seed(conn):
    """Only add missing entries once; never overwrite the administrator's changes."""
    if conn.execute('SELECT 1 FROM site_settings WHERE key=?',('segments532_seeded',)).fetchone():
        return
    for order,(group,slug,name,icon,aliases) in enumerate(SEGMENTS,100):
        conn.execute('INSERT OR IGNORE INTO categories(name,slug,icon,sort_order,active) VALUES(?,?,?,?,1)',(name,slug,icon,order))
    conn.execute('INSERT OR IGNORE INTO site_settings(key,value) VALUES(?,?)',('segments532_seeded','1'))

def configuration(settings,city):
    try:
        raw=json.loads(settings.get(KEY,'{}'))
        cfg=raw.get(normalize(city),{})
        return {'mode':'auto' if cfg.get('mode')=='auto' else 'manual','slugs':[s for s in cfg.get('slugs',[]) if s in BY_SLUG]}
    except (TypeError,ValueError,AttributeError):
        return {'mode':'manual','slugs':[]}

def updated(settings,city,mode,slugs):
    try:
        raw=json.loads(settings.get(KEY,'{}'))
        if not isinstance(raw,dict):raw={}
    except (TypeError,ValueError):raw={}
    raw[normalize(city)]={'mode':'auto' if mode=='auto' else 'manual','slugs':sorted(set(s for s in slugs if s in BY_SLUG))}
    return json.dumps(raw,ensure_ascii=False)

def eligible(conn,city,settings,scope):
    """Only active segments containing an approved publicly visible store in this city."""
    cfg=configuration(settings,city)
    rows=conn.execute("""SELECT c.* FROM categories c WHERE c.active=1 AND EXISTS (
       SELECT 1 FROM professional_categories pc JOIN professionals p ON p.id=pc.professional_id
       WHERE pc.category_id=c.id AND p.blocked=0 AND p.admission_status='approved'
       AND LOWER(TRIM(p.city))=LOWER(TRIM(?)) AND """+scope+""")
       ORDER BY c.sort_order,c.name""",(city,)).fetchall()
    return [r for r in rows if r['slug'] not in BY_SLUG or cfg['mode']=='auto' or r['slug'] in cfg['slugs']]
