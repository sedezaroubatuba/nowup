"""Isolated public NowUp product demonstration. Never import a production database."""
import os, secrets, json, re, base64, io, logging
from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request as URLRequest, urlopen
from urllib.parse import urlsplit, quote
from datetime import datetime, timezone
from threading import Lock
from fastapi import Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, FileResponse
from jinja2 import ChoiceLoader, DictLoader
ROOT=Path(__file__).resolve().parent
DEMO=Path(os.getenv('NOWUP_DEMO_ROOT','/tmp/nowup-demo-real')).resolve()
DEMO.mkdir(parents=True,exist_ok=True)
# Enforced independent storage and no inherited credentials.
for key in list(os.environ):
    if key in ('DATABASE_URL','REDIS_URL','NOWUP_MENU_ORIGIN','NOWUP_BASE_URL','NOWUP_PUBLIC_ORIGIN') or any(x in key.upper() for x in ('BREVO','ASAAS','VAPID','R2_','AWS_','S3_','SMTP','WEBHOOK')):
        os.environ.pop(key,None)
os.environ.update(NOWUP_DB_ENGINE='sqlite',NOWUP_DB=str(DEMO/'demo.db'),NOWUP_UPLOAD_DIR=str(DEMO/'uploads'),NOWUP_ADMIN_EMAIL='internal-demo-admin@example.invalid',NOWUP_ADMIN_PASSWORD=secrets.token_urlsafe(40))
import app as m
import nowup_pix, nowup_marketplace532
from demo_visuals import make_stores
from nowup_categories230 import normalize
app=m.app
SEED=json.loads((ROOT/'demo-real/seed.json').read_text())
GROUPS=SEED['groups']
SEGMENT_TO_GROUP={s['id']:g for g in GROUPS for s in g['segments']}
REMOTE='https://nowupbrasil.com'
PUBLIC_CATALOG=REMOTE+'/p/adega-sede-zero/menu'
PHOTO_RE=re.compile(r'^/uploads/([a-zA-Z0-9_-]+\.(?:jpg|jpeg|png|webp))$',re.I)
photo_lock=Lock()
public_photos=set()
def photo_name(path):
    try:
        u=urlsplit(path or '')
        if u.netloc and (u.scheme!='https' or u.netloc!='nowupbrasil.com'):return ''
        match=PHOTO_RE.fullmatch(u.path)
        if match:
            f=match.group(1);public_photos.add(f);return f
    except ValueError:pass
    return ''
class CatalogParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.items={};self.logo='';self.cat_names={}
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='img' and a.get('alt')=='Perfil de ADEGA SEDE ZERO':self.logo=photo_name(a.get('src'))
        if tag!='article' or 'data-id' not in a or 'data-product' not in a:return
        try:
            itemid=int(a['data-id']);name=a['data-name'].strip();price=int(a['data-price']);regular=int(a.get('data-regular256') or price)
            cat=a.get('data-category','Geral').strip();filename=photo_name(a.get('data-fashion-primary387') or a.get('data-group-photo260'))
            if itemid<=0 or not name or not 0<price<=10000000 or not cat:return
            if 'tabacaria' in normalize(cat):return # No regulated tobacco in the public presentation.
            self.items[itemid]=dict(name=name,cat=cat.capitalize(),price=regular if regular>=price else price,promo=price if price<regular else 0,combo=a.get('data-combo256')=='1' or a.get('data-combo-local303')=='1',cold=a.get('data-cold')=='1',img=filename,weight=a.get('data-weight370')=='1')
        except (KeyError,ValueError,TypeError):pass
def public_catalog():
    # Public read-only catalog only. Do not copy accounts, restricted data or production configuration.
    try:
        with urlopen(URLRequest(PUBLIC_CATALOG,headers={'User-Agent':'NowUp-Demo/1.0 (public catalog snapshot)'}),timeout=22) as res:
            if urlsplit(res.geturl()).hostname!='nowupbrasil.com':raise ValueError('Unexpected host')
            raw=res.read(45*1024*1024)
        parser=CatalogParser();parser.feed(raw.decode('utf-8','replace'))
        if len(parser.items)<20:raise ValueError('Incomplete catalog')
        return list(parser.items.values()),parser.logo,'public_snapshot'
    except Exception as e:
        logging.warning('Sede Zero public snapshot unavailable: %s',type(e).__name__)
        fallback=json.loads((ROOT/'demo-real/sede-zero-public.json').read_text())
        for p in fallback['products']:p['img']=photo_name(p.get('img'))
        return fallback['products'],photo_name(fallback['logo']),'public_sample'
def demo_pix(store,cents,txid='***'):
    import qrcode
    payload=f'NOWUP DEMONSTRACAO | SEM VALOR | {txid} | {cents} centavos'
    qr=qrcode.make(payload);out=io.BytesIO();qr.save(out,format='PNG')
    return {'payload':payload,'qr_image':'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode(),'receiver':'DEMONSTRAÇÃO — NÃO PAGAR','amount':f'R$ {cents/100:.2f}'.replace('.',','),'confirmation':'Pagamento simulado, sem transferência bancária.'}
m.pix_payment=demo_pix;nowup_pix.payment=demo_pix;m.templates.env.globals['pix_payment']=demo_pix
# No background dispatch, backup sync, external email, or push workers.
m.app.router.on_startup[:]=[f for f in m.app.router.on_startup if f.__name__!='start']
m.app.router.on_shutdown[:]=[f for f in m.app.router.on_shutdown if f.__name__=='close_pool']
m.send_email=lambda *a,**k:False;m.send_verification=lambda *a,**k:False
m.nowup_push75.enqueue_on_connection=lambda *a,**k:None
m.nowup_alerts112.enqueue=lambda *a,**k:None
# Native templates, with demo-only navigation added.
base=(ROOT/'templates/base.html').read_text().replace('https://nowupbrasil.com/','https://nowup-demonstracao-real.onrender.com/')
banner='<div style="position:sticky;top:0;z-index:5000;background:#4c1d95;color:#fff;text-align:center;padding:6px;font:700 12px system-ui">DEMONSTRAÇÃO · Pedidos e Pix fictícios · <a style="color:#fff;text-decoration:underline" href="/demo/cliente">Cliente de teste</a> · <a style="color:#fff;text-decoration:underline" href="/demo/lojistas">Painel do lojista</a> · <a style="color:#fff;text-decoration:underline" href="/demo/fretes">Comparar fretes</a></div>'
base=base.replace('{% block content %}{% endblock %}',banner+'{% block content %}{% endblock %}')
home=(ROOT/'templates/home.html').read_text()
group_nav='{% include "demo_groups.html" %}'
pos=home.find('<section class="v50-head">')
if pos!=-1:home=home[:pos]+group_nav+home[pos:]
# The new group menu is in the demo only; native product search and shelves remain intact.
tracking=(ROOT/'templates/order_tracking.html').read_text()
tracking=tracking.replace('O QR Code não confirma o recebimento do Pix. A loja confere o pagamento. Confira o destinatário antes de pagar.','QR Code de teste: não use aplicativo bancário. Nenhuma transferência será realizada.')
tracking=tracking.replace('{% if order.pix_key %}<h3>Pix da loja</h3>','{% if order.pix_key %}<h3>Pix simulado · sem valor real</h3>')
tracking=tracking.replace('{% if pix %}<div data-pix-payment','{% if pix %}<div style="text-align:center;padding:12px;background:#f3e8ff;border-radius:12px"><img alt="QR Code de demonstração, sem valor financeiro" src="{{pix.qr_image}}" style="width:min(230px,100%);height:auto"><p><strong>QR Code fictício — não é Pix bancário</strong></p><code style="overflow-wrap:anywhere">{{pix.payload}}</code></div><div data-pix-payment')
tracking=tracking.replace('<button type="button" class="btn primary" data-open-conversa377>Anexar comprovante na conversa</button>','{% if review_customer %}<form method="post" action="/demo/pagar/{{order.tracking_token}}"><button class="btn primary" type="submit">Simular pagamento</button></form>{% endif %}')
m.templates.env.loader=ChoiceLoader([DictLoader({'base.html':base,'home.html':home,'order_tracking.html':tracking}),m.templates.env.loader])
m.templates.env.globals['demo_groups']=GROUPS
def use_asset(seg,p):
    mapping={'restaurante':0,'comida-brasileira':0,'marmitaria':0,'lanchonete':1,'hamburgueria':1,'pizzaria':2,'comida-japonesa':3,'comida-arabe':4,'comida-chinesa':5,'comida-coreana':6,'comida-italiana':7,'comida-mexicana':8,'acai':9,'sorveteria':10,'confeitaria':11,'chocolateria':11,'padaria':12,'cafeteria':12,'sucos-e-vitaminas':13,'bebidas-e-distribuidoras':14,'supermercado':15,'mercearia':15,'conveniencia':15,'pet-shop':16,'veterinaria':17,'drogaria':18,'perfumaria':18,'higiene-e-limpeza':19,'eletronicos':20,'papelaria':21,'presentes-e-flores':22,'brinquedos':23,'roupas-e-calcados':24,'utilidades-domesticas':25,'esportes-e-lazer':26,'artesanato':27,'ferragens-e-construcao':28,'autopecas':29,'hortifruti':30,'acougue':31}
    cat=normalize(p.get('cat',''));name=normalize(p.get('name',''))
    i=13 if any(k in name for k in ('suco','agua mineral','refrigerante')) else mapping.get(seg,0 if seg.startswith('comida') else 1 if seg in ('pastelaria','salgados','crepes-e-tapiocas') else 0)
    variants={'pizzaria':(('calabresa',32),('margherita',33),('frango',34),('quatro queijos',35)),'comida-japonesa':(('temaki',37),('hot roll',38),('sashimi',39),('sushi',36)),'lanchonete':(('cachorro quente',42),('batata frita',43),('x-salada',40),('sanduiche',40)),'hamburgueria':(('smash',41),('batata frita',43),('cheeseburger',40)),'confeitaria':(('bolo',44),('brownie',45),('torta',46),('brigadeiro',47)),'chocolateria':(('bombom',47),('trufa',47))}
    for word,variant in variants.get(seg,()):
        if word in name:i=variant;break
    return p.get('visual_img') or f'demo-photo-{i}.jpg' 
def seed():
    from PIL import Image,ImageDraw,ImageFont
    import shutil
    assets = [ROOT/'demo-real'/'assets.json', ROOT/'demo-real'/'assets-extra.json'] + sorted((ROOT/'demo-real').glob('assets-visual-*.json'))
    for asset_file in assets:
        for name,encoded in json.loads(asset_file.read_text()).items():
            (m.UPLOAD_DIR/name).write_bytes(base64.b64decode(encoded))
    # Reconstitute the read-only image allowlist on restart.
    if (DEMO/'public-images.json').exists():
        public_photos.update(json.loads((DEMO/'public-images.json').read_text()))
    with m.db() as c:
        previously_seeded=bool(c.execute("SELECT 1 FROM site_settings WHERE key='demo_real_seeded'").fetchone())
        if previously_seeded and c.execute("SELECT 1 FROM site_settings WHERE key='demo_visual_catalog_v2'").fetchone():return
    real,logo,source=public_catalog()
    demo_stores=make_stores(SEED['stores'],real)
    (DEMO/'public-images.json').write_text(json.dumps(sorted(public_photos)))
    hours=json.dumps({d:{'enabled':True,'start':'00:00','end':'23:59'} for d in m.DAYS})
    areas=['Estufa II','Centro','Itaguá','Perequê-Açu']
    now=m.now_iso()
    if previously_seeded:
        # Refresh only the 159 isolated fictitious stores; retain demo orders and the real catalog.
        with m.db() as c:
            for s in demo_stores:
                row=c.execute("SELECT id FROM professionals WHERE slug=? AND slug LIKE 'demo159-%'",(s['id'],)).fetchone()
                if not row:continue
                pid=row[0]
                avatar=s.get('visual_avatar')
                if avatar:c.execute("UPDATE professionals SET avatar_filename=?,cover_filename=? WHERE id=?",(avatar,s.get('visual_cover') or avatar,pid))
                for p in s['products']:
                    f=use_asset(s['seg'],p)
                    c.execute('INSERT OR IGNORE INTO product_categories(professional_id,name,created_at) VALUES(?,?,?)',(pid,p['cat'],now))
                    row=c.execute("SELECT id FROM products WHERE professional_id=? AND name IN (?,?) ORDER BY name=? DESC",(pid,p['name'],p.get('legacy_name',p['name']),p['name'])).fetchone()
                    if row:
                        c.execute("UPDATE products SET name=?,category=?,image_filename=?,promo_price_cents=?,sold_cold=?,updated_at=? WHERE id=?",(p['name'],p['cat'],f,p.get('promo',0),int(p.get('cold',False) or 'cerveja' in normalize(p['name'])),now,row[0]))
                    else:
                        c.execute('''INSERT INTO products(professional_id,name,category,price_cents,promo_price_cents,image_filename,available,max_quantity,is_combo256,sold_cold,sold_by_weight370,created_at,updated_at)
                           VALUES(?,?,?,?,?,?,1,99,?,?,?,?,?)''',(pid,p['name'],p['cat'],p['price'],p.get('promo',0),f,int(p.get('combo',False)),int(p.get('cold',False)),int(p.get('weight',False)),now,now))
            c.execute("INSERT OR REPLACE INTO site_settings(key,value) VALUES('demo_visual_catalog_v2','1')")
            c.commit()
        return
    inaccessible_hash=m.hash_password(secrets.token_urlsafe(48))
    with m.db() as c:
        c.execute("UPDATE professionals SET blocked=1")
        c.execute("INSERT OR REPLACE INTO site_settings(key,value) VALUES('marketplace_categories512','1')")
        c.execute("INSERT OR REPLACE INTO site_settings(key,value) VALUES(?,?)",(nowup_marketplace532.KEY,nowup_marketplace532.updated(m.get_settings(c),'Ubatuba','auto',[])))
        c.execute("INSERT OR REPLACE INTO site_settings(key,value) VALUES('opening260_enabled','1')")
        c.execute("INSERT OR REPLACE INTO site_settings(key,value) VALUES('opening260_frequency','daily')")
        c.execute("INSERT OR REPLACE INTO site_settings(key,value) VALUES('demo_real_catalog_source',?)",(source,))
        for idx,s in enumerate([dict(id='adega-sede-zero',name='ADEGA SEDE ZERO',seg='bebidas-e-distribuidoras',products=real,fees=[400,600,800,500],mins=30,open=True)]+demo_stores):
            category=c.execute('SELECT id FROM categories WHERE slug=?',(s['seg'],)).fetchone()
            if not category:raise RuntimeError('Missing demo segment '+s['seg'])
            uid=c.execute("INSERT INTO users(role,name,email,password_hash,phone,email_verified,is_active,created_at) VALUES('professional',?,?,?,'11900000000',1,1,?)",(s['name'],f'demo-store-{idx}@example.invalid',inaccessible_hash,now)).lastrowid
            avatar=logo if idx==0 else s.get('visual_avatar') or f'demo-logo-{idx}.jpg'
            if idx and not s.get('visual_avatar'):
                color=['#6d28d9','#126f77','#b45309','#254e8d','#9d2257','#257443'][idx%6]
                im=Image.new('RGB',(180,180),color);d=ImageDraw.Draw(im)
                initials=''.join(x[0] for x in s['name'].split()[:2]).upper()
                try:font=ImageFont.truetype('DejaVuSans-Bold.ttf',62)
                except OSError:font=ImageFont.load_default()
                d.text((90,90),initials,fill='white',font=font,anchor='mm');im.save(m.UPLOAD_DIR/avatar)
            food=SEGMENT_TO_GROUP[s['seg']]['name'] in ('Refeições','Lanches','Pizzas','Sabores do mundo','Açaí e sorvetes','Doces','Padarias e cafés')
            pid=c.execute("""INSERT INTO professionals(user_id,slug,display_name,city,neighborhood,description,services,created_at,business_type,plan_active,is_premium,offer_mode,admission_status,is_demo,avatar_filename,business_hours,business_status,featured,verified,allows_delivery,allows_pickup,delivery_fee_cents,minimum_order_cents,prep_minutes,pix_key,pix_key_type,pix_receiver_name,pix_receiver_city,whatsapp)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,1,?,0,?,'DEMO-SEM-VALOR','','DEMONSTRAÇÃO','Ubatuba','')""",(uid,s['id'],s['name'],'Ubatuba',areas[idx%4],'Cópia do catálogo público para demonstração' if idx==0 else 'Loja fictícia para demonstração',s['name'],now,'restaurant' if food else 'store','completo',1,'menu' if food else 'catalog','approved',0,avatar,hours,'open' if s.get('open',True) else 'temporarily_closed',int(idx==0),int(idx==0),s['fees'][0],s['mins'])).lastrowid
            if idx and s.get('visual_cover'):c.execute('UPDATE professionals SET cover_filename=? WHERE id=?',(s['visual_cover'],pid))
            c.execute('INSERT INTO professional_categories(professional_id,category_id) VALUES(?,?)',(pid,category[0]))
            for a,fee in zip(areas,s['fees']):
                c.execute('INSERT OR IGNORE INTO professional_delivery_zones(professional_id,name,name_key,fee_cents,eta_minutes,active) VALUES(?,?,?,?,?,1)',(pid,a,m.zone_key89(a),fee,s['mins']))
            for p in s['products']:
                f=p.get('img','') if idx==0 else use_asset(s['seg'],p)
                c.execute('INSERT OR IGNORE INTO product_categories(professional_id,name,created_at) VALUES(?,?,?)',(pid,p['cat'],now))
                c.execute('''INSERT INTO products(professional_id,name,category,price_cents,promo_price_cents,image_filename,available,max_quantity,is_combo256,sold_cold,sold_by_weight370,created_at,updated_at)
                   VALUES(?,?,?,?,?,?,1,99,?,?,?,?,?)''',(pid,p['name'],p['cat'],p['price'],p.get('promo',0),f,int(p.get('combo',False)),int(p.get('cold',False) or 'cerveja' in normalize(p['name'])),int(p.get('weight',False)),now,now))
        c.execute("INSERT INTO site_settings(key,value) VALUES('demo_real_seeded','1')")
        c.execute("INSERT OR REPLACE INTO site_settings(key,value) VALUES('demo_visual_catalog_v2','1')")
        c.commit()
    logging.getLogger('uvicorn.error').info('NowUp demo: %d fictitious stores, %d products, Sede Zero %s: %d products',len(demo_stores),sum(len(s['products']) for s in demo_stores),source,len(real))
app.router.add_event_handler('startup',seed)

def safe_next(v):
    return v if isinstance(v,str) and v.startswith('/') and not v.startswith('//') and not v.startswith(('/admin','/super','/__')) else '/'
@app.get('/demo/cliente')
def demo_customer(request:Request,next:str='/'):
    user=m.current_user(request)
    if user and user['role']=='customer':return RedirectResponse(safe_next(next),303)
    saved=request.cookies.get('nowup_demo_customer','')
    if saved:
        with m.db() as c:
            from nowup_security import session_user
            old=session_user(c,saved,0)
        if old and old['role']=='customer':
            resp=RedirectResponse(safe_next(next),303);resp.set_cookie('nowup_session',saved,httponly=True,samesite='lax',secure=os.getenv('NOWUP_HTTPS')=='1',path='/');return resp
    with m.db() as c:
        uid=c.execute("INSERT INTO users(role,name,email,phone,password_hash,email_verified,is_active,address,neighborhood,created_at) VALUES('customer','Cliente Demonstração',?,'11900000000',?,1,1,'Rua de teste, 100','Estufa II',?)",(f'{secrets.token_hex(12)}@example.invalid',m.hash_password(secrets.token_urlsafe(24)),m.now_iso())).lastrowid;c.commit()
    resp=m.create_session_response(uid,safe_next(next))
    from http.cookies import SimpleCookie
    cookies=SimpleCookie();cookies.load(resp.headers['set-cookie']);token=cookies['nowup_session'].value
    resp.set_cookie('nowup_demo_customer',token,httponly=True,samesite='lax',secure=os.getenv('NOWUP_HTTPS')=='1',path='/');return resp
@app.get('/demo/lojistas')
def demo_merchants(request:Request):
    with m.db() as c:rows=[dict(r) for r in c.execute("SELECT slug,display_name FROM professionals WHERE blocked=0 AND (slug='adega-sede-zero' OR slug LIKE 'demo159-%') ORDER BY display_name")]
    return m.templates.TemplateResponse('demo_merchants.html',m.context(request,rows=rows))
@app.post('/demo/lojista/{slug}')
def demo_merchant(request:Request,slug:str):
    with m.db() as c:r=c.execute("SELECT user_id FROM professionals WHERE blocked=0 AND slug=? AND (slug='adega-sede-zero' OR slug LIKE 'demo159-%')",(slug,)).fetchone()
    if not r:raise HTTPException(404)
    return m.create_session_response(r[0],'/painel')
@app.get('/demo/grupo/{index}')
def demo_group(request:Request,index:int):
    if not 0<=index<len(GROUPS):raise HTTPException(404)
    g=GROUPS[index]
    with m.db() as c:
        rows=[]
        for s in g['segments']:
            stores=[dict(r) for r in c.execute("SELECT p.slug,p.display_name,p.avatar_filename,p.id,p.business_status FROM professionals p JOIN professional_categories pc ON pc.professional_id=p.id JOIN categories cat ON cat.id=pc.category_id WHERE cat.slug=? AND p.blocked=0 ORDER BY p.featured DESC,p.id",(s['id'],))]
            rows.append((s,stores))
    return m.templates.TemplateResponse('demo_group.html',m.context(request,group=g,rows=rows))
@app.get('/demo/fretes')
def demo_delivery(request:Request,bairro:str='Estufa II',ordenar:str='taxa'):
    areas=['Estufa II','Centro','Itaguá','Perequê-Açu']
    if bairro not in areas:bairro=areas[0]
    with m.db() as c:
        rows=[dict(r) for r in c.execute("SELECT p.slug,p.display_name,p.avatar_filename,p.neighborhood,z.fee_cents,z.eta_minutes FROM professional_delivery_zones z JOIN professionals p ON p.id=z.professional_id WHERE p.blocked=0 AND z.active=1 AND z.name_key=?",(m.zone_key89(bairro),))]
    rows.sort(key=lambda r:(r['eta_minutes'],r['fee_cents']) if ordenar=='tempo' else (r['fee_cents'],r['eta_minutes']))
    return m.templates.TemplateResponse('demo_delivery.html',m.context(request,rows=rows,areas=areas,bairro=bairro,ordenar=ordenar))
@app.get('/demo/status')
def demo_status():
    with m.db() as c:
        return {'mode':'demo','stores':c.execute("SELECT count(*) FROM professionals WHERE blocked=0").fetchone()[0],'fictional_products':c.execute("SELECT count(*) FROM products p JOIN professionals s ON s.id=p.professional_id WHERE s.slug LIKE 'demo159-%'").fetchone()[0],'sede_zero_products':c.execute("SELECT count(*) FROM products p JOIN professionals s ON s.id=p.professional_id WHERE s.slug='adega-sede-zero'").fetchone()[0],'catalog_source':m.get_settings(c).get('demo_real_catalog_source'), 'visual_catalog':m.get_settings(c).get('demo_visual_catalog_v2'), 'fictional_photo_profiles':c.execute("SELECT count(*) FROM professionals WHERE slug LIKE 'demo159-%' AND avatar_filename IS NOT NULL AND avatar_filename NOT LIKE 'demo-logo-%' AND avatar_filename != ''").fetchone()[0], 'fictional_combos':c.execute("SELECT count(*) FROM products p JOIN professionals s ON s.id=p.professional_id WHERE s.slug LIKE 'demo159-%' AND p.is_combo256=1").fetchone()[0], 'fictional_promotions':c.execute("SELECT count(*) FROM products p JOIN professionals s ON s.id=p.professional_id WHERE s.slug LIKE 'demo159-%' AND p.promo_price_cents>0").fetchone()[0]}
@app.post('/demo/pagar/{token}')
def pay_demo(request:Request,token:str):
    u=m.current_user(request)
    with m.db() as c:
        o=c.execute("SELECT * FROM orders WHERE tracking_token=?",(token,)).fetchone()
        if not u or not o or o['customer_id']!=u['id'] or o['payment_method']!='pix' or o['status']!='awaiting_payment':raise HTTPException(403)
        uid=c.execute('SELECT user_id FROM professionals WHERE id=?',(o['professional_id'],)).fetchone()[0]
        c.execute('INSERT INTO order_payment_checks401(order_id,checked_by,amount_cents,checked_at) VALUES(?,?,?,?) ON CONFLICT(order_id) DO UPDATE SET checked_at=excluded.checked_at',(o['id'],uid,o['total_cents'],m.now_iso()))
        c.execute("UPDATE orders SET status='confirmed',updated_at=? WHERE id=?",(m.now_iso(),o['id']));c.execute("INSERT INTO order_status_history(order_id,status,created_at) VALUES(?,?,?)",(o['id'],'confirmed',m.now_iso()));c.commit()
    return RedirectResponse('/pedido/'+token,303)

@app.middleware('http')
async def demo_safety(request:Request,call_next):
    p=request.url.path
    # No Super ADM, production checkout/contact, external push subscriptions or integration endpoints.
    if p.startswith(('/admin','/super','/__','/integracoes','/backup','/recuperar-senha','/redefinir-senha','/verificar-email')) or any(x in p.lower() for x in ('whatsapp','webhook','push/subscribe','pix-combinado')):
        return HTMLResponse('Recurso indisponível neste ambiente de demonstração.',403)
    if p=='/entrar' and request.method=='GET':
        return RedirectResponse('/demo/cliente?next='+quote(safe_next(request.query_params.get('next','/')),safe=''),303)
    if p.startswith('/uploads/') and request.method=='GET':
        f=p.removeprefix('/uploads/')
        if f in public_photos and not (m.UPLOAD_DIR/f).exists():
            # The source is an allowlisted, public catalog image. Redirect only
            # this read-only media request; shopping and orders remain isolated.
            return RedirectResponse(REMOTE+'/uploads/'+f,307,headers={'Cache-Control':'public, max-age=86400','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex, nofollow'})
    response=await call_next(request);response.headers['X-Robots-Tag']='noindex, nofollow';return response


# Mini catalogues are read-only and only available in the demo service.
from demo_mini_catalogs_preview import register_preview
register_preview(app)
