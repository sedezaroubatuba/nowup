"""HTTP smoke tests with disposable SQLite, real uploads and origin checks."""
import io
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from PIL import Image
from nowup_hardening308 import save_photo
from nowup_runtime238 import mutation_origin_allowed
import nowup_campaign_routes164 as routes

class RouteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.uploads = root/'uploads'
        self.uploads.mkdir()
        def db():
            conn = sqlite3.connect(root/'test.db')
            conn.row_factory = sqlite3.Row
            conn.execute('PRAGMA foreign_keys=ON')
            return conn
        with db() as c:
            c.executescript("""
            CREATE TABLE users(id INTEGER PRIMARY KEY, role TEXT, is_active INTEGER);
            CREATE TABLE professionals(id INTEGER PRIMARY KEY,user_id INTEGER,slug TEXT,blocked INTEGER,
            admission_status TEXT,is_demo INTEGER,plan_active TEXT,is_premium INTEGER,
            offer_mode TEXT,billing_due_date TEXT,plan_granted INTEGER);
            CREATE TABLE products(id INTEGER PRIMARY KEY,professional_id INTEGER,available INTEGER,name TEXT);
            INSERT INTO users VALUES(1,'admin',1),(2,'professional',1),(3,'professional',1),(4,'customer',1),(5,'professional',1);
            INSERT INTO professionals VALUES(20,2,'owner',0,'approved',0,'ambos',1,'catalog','',0),
            (30,3,'other',0,'approved',0,'completo',1,'menu','',1),
            (50,5,'mini',0,'approved',0,'cardapio',0,'menu','',1);
            INSERT INTO products VALUES(200,20,1,'Produto'),(300,30,1,'Outro');
            """)
        c.close()
        def require_user(request, role):
            # Test-only identities. The application uses its actual opaque sessions.
            uid = int(request.headers.get('x-test-identity','0'))
            with db() as c:
                row = c.execute('SELECT * FROM users WHERE id=? AND role=? AND is_active=1',(uid,role)).fetchone()
            c.close()
            if not row: raise HTTPException(403,'Acesso não autorizado')
            return row
        previous = routes.G.copy()
        self.addCleanup(lambda: (routes.G.clear(),routes.G.update(previous)))
        routes.configure(dict(db=db,require_user=require_user,save_image=lambda upload: save_photo(upload,self.uploads),UPLOAD_DIR=self.uploads))
        routes.initialize()
        self.db = db
        app = FastAPI()
        @app.middleware('http')
        async def origin(request:Request,call_next):
            if not mutation_origin_allowed(request): return JSONResponse({'detail':'origin'},403)
            return await call_next(request)
        app.include_router(routes.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.data = dict(title='Produto',label='OFERTA',price='9,90',old='12',background='04',motion='rise',duration='5',status='published',product_id='200',photo_confirmed='1')
        self.path = '/painel/campanhas-animadas'
    def headers(self, uid):
        return {'x-test-identity':str(uid),'origin':'http://testserver','sec-fetch-site':'same-origin'}
    def image(self):
        stream=io.BytesIO()
        Image.new('RGB',(20,20),'blue').save(stream,'JPEG')
        return {'photo':('test.jpg',stream.getvalue(),'image/jpeg')}
    def save(self, uid=2, data=None, path=None, headers=None):
        return self.client.post((path or self.path)+'/salvar',data=data or self.data,files=self.image(),headers=headers or self.headers(uid),follow_redirects=False)
    def feed(self, slug='owner'):
        return self.client.get('/api/loja/'+slug+'/campanhas-animadas').json()['items']
    def test_save_public_scope_duplicate_delete(self):
        self.assertEqual(self.save().status_code,303)
        items=self.feed()
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]['price_cents'],990)
        self.assertEqual(items[0]['product_store_slug'],'owner')
        key=items[0]['campaign_key']
        photo=items[0]['photo']
        self.assertTrue((self.uploads/photo).is_file())
        self.assertEqual(self.feed('other'),[])
        self.assertEqual(self.client.get('/api/campanhas-animadas').json()['items'],[])
        for uid in (3,4,5):
            self.assertEqual(self.client.post(self.path+'/'+key+'/excluir',headers=self.headers(uid),follow_redirects=False).status_code,403)
        self.assertEqual(self.client.post(self.path+'/'+key+'/duplicar',headers=self.headers(2),follow_redirects=False).status_code,303)
        self.assertEqual(len(self.feed()),1)
        self.assertEqual(self.client.post(self.path+'/'+key+'/excluir',headers=self.headers(2),follow_redirects=False).status_code,303)
        self.assertEqual(self.feed(),[])
        self.assertTrue((self.uploads/photo).is_file(),'duplicate still references the photo')
    def test_alpha_upload_is_preserved(self):
        stream=io.BytesIO()
        im=Image.new('RGBA',(20,20),(0,0,0,0))
        im.putpixel((10,10),(255,0,0,255))
        exif = Image.Exif()
        exif[315] = 'private test author'
        im.save(stream,'PNG',exif=exif,icc_profile=b'private test metadata')
        response=self.client.post(self.path+'/salvar',data=self.data,files={'photo':('test.png',stream.getvalue(),'image/png')},headers=self.headers(2),follow_redirects=False)
        self.assertEqual(response.status_code,303)
        photo=self.feed()[0]['photo']
        self.assertTrue(photo.endswith('.png'))
        with Image.open(self.uploads/photo) as saved:
            self.assertEqual(saved.mode,'RGBA')
            self.assertEqual(saved.getpixel((0,0))[3],0)
            self.assertEqual(saved.getpixel((10,10)),(255,0,0,255))
            self.assertFalse(saved.getexif())
            self.assertNotIn('icc_profile', saved.info)

    def test_banner_without_price_and_internal_link(self):
        data=dict(self.data,kind='banner',price='',old='',product_id='',target='/p/owner/menu?secao=promocoes',title='Dia da feira')
        self.assertEqual(self.save(data=data).status_code,303)
        item=self.feed()[0]
        self.assertEqual(item['kind'],'banner')
        self.assertIsNone(item['price_cents'])
        self.assertEqual(item['target'],data['target'])
        self.assertEqual(self.save(data=dict(data,target='https://evil.invalid')).status_code,400)
        self.assertEqual(self.save(data=dict(data,target='//evil.invalid')).status_code,400)
        self.assertEqual(self.save(data=dict(data,target='/p/other/menu')).status_code,403)
        self.assertEqual(self.save(data=dict(data,target='/admin/super')).status_code,400)
        self.assertEqual(self.feed('other'),[])
    def test_automatic_offers_require_explicit_cover(self):
        store = dict(slug='owner',display_name='Loja')
        offer = dict(id=200,name='Produto',image_filename='product.png',price=900,price_cents=1200)
        with patch.object(routes,'promotion_products169',return_value=(store,[dict(offer,promo_cover167=''),dict(offer,id=201,promo_cover167='02'),dict(offer,id=202,promo_cover167='99')])):
            items=routes.automatic_offers(None,20)
            self.assertEqual([item['product_id'] for item in items],[201])
            self.assertEqual(items[0]['price_cents'],900)
            self.assertEqual(items[0]['background'],'02')

    def test_studio_custom_cover_public_payload(self):
        store = dict(slug='owner',display_name='Loja')
        offer = dict(id=200,name='Produto',image_filename='test.png',price=900,price_cents=1200,promo_cover167='own',promo_studio_photo='own.png',promo_style={})
        with patch.object(routes,'promotion_products169',return_value=(store,[offer])):
            item=routes.automatic_offers(None,20)[0]
            self.assertEqual((item['kind'],item['background'],item['photo']),('banner','own','own.png'))
            self.assertFalse(item['remove_white'])
    def test_promotion_cover_is_scoped_and_only_updates_cover(self):
        with self.db() as conn:
            conn.execute("ALTER TABLE products ADD COLUMN promo_cover167 TEXT DEFAULT ''")
            conn.execute("ALTER TABLE products ADD COLUMN price_cents INTEGER DEFAULT 1200")
        path='/painel/promocoes-combos/200/capa'
        def offers(conn, store_id):
            return {},[dict(id=200 if store_id==20 else 300)]
        with patch.object(routes,'promotion_products169',side_effect=offers):
            self.assertEqual(self.client.post(path,data={'cover':'35','motion':'rise','duration':'8','zoom':'85','offset_x':'5','offset_y':'-5','remove_white':'1','polish':'0'},headers=self.headers(2),follow_redirects=False).status_code,303)
            self.assertEqual(self.client.post(path,data={'cover':'09'},headers=self.headers(3),follow_redirects=False).status_code,404)
            self.assertEqual(self.client.post(path,data={'cover':'09'},headers=self.headers(5),follow_redirects=False).status_code,403)
            self.assertEqual(self.client.post(path,data={'cover':'35','zoom':'999'},headers=self.headers(2),follow_redirects=False).status_code,400)
            self.assertEqual(self.client.post(path,data={'cover':'99'},headers=self.headers(2),follow_redirects=False).status_code,400)
            self.assertEqual(self.client.post(path,data={'cover':'08'},headers={'x-test-identity':'2','origin':'https://evil.invalid','sec-fetch-site':'cross-site'},follow_redirects=False).status_code,403)
        with self.db() as conn:
            self.assertEqual(tuple(conn.execute("SELECT promo_cover167,price_cents,name FROM products WHERE id=200").fetchone()),('35',1200,'Produto'))
            self.assertEqual(conn.execute("SELECT promo_cover167 FROM products WHERE id=300").fetchone()[0],'')
            self.assertEqual(tuple(conn.execute('SELECT motion,duration,zoom,offset_x,offset_y,remove_white,polish FROM promotion_style169 WHERE product_id=200').fetchone()),('rise',8,85,5,-5,1,0))
        with patch.object(routes,'promotion_products169',side_effect=offers):
            self.assertEqual(self.client.post(path,data={'cover':''},headers=self.headers(2),follow_redirects=False).status_code,303)
        with self.db() as conn:
            self.assertEqual(tuple(conn.execute("SELECT promo_cover167,price_cents,name FROM products WHERE id=200").fetchone()),('',1200,'Produto'))
            self.assertEqual(conn.execute('SELECT cover FROM promotion_studio47 WHERE product_id=200').fetchone()[0],'')

    def test_csrf_plan_crop_product(self):
        for uid in (1,4,5):
            self.assertEqual(self.save(uid).status_code,403)
        self.assertEqual(self.save(headers={'x-test-identity':'2','origin':'https://evil.invalid','sec-fetch-site':'cross-site'}).status_code,403)
        self.assertEqual(self.save(data=dict(self.data,photo_confirmed='0')).status_code,400)
        self.assertEqual(self.save(data=dict(self.data,product_id='300')).status_code,403)
        self.assertEqual(self.save(data=dict(self.data,product_id='9223372036854775808')).status_code,400)
        self.assertEqual(list(self.uploads.iterdir()),[])
        self.assertEqual(self.save(2,path='/admin/campanhas-animadas').status_code,403)
        self.assertEqual(self.save(1,path='/admin/campanhas-animadas').status_code,303)
        self.assertEqual(len(self.client.get('/api/campanhas-animadas').json()['items']),1)
        self.assertEqual(self.feed(),[])

if __name__ == '__main__':
    unittest.main()
