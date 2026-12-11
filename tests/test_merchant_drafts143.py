import sqlite3
import pytest
from fastapi import HTTPException
from nowup_merchant_drafts143 import migrate,owned,product_owned,price,validate_plan

def test_migration_and_tenant_boundaries():
    c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row;c.execute("PRAGMA foreign_keys=ON")
    c.execute("CREATE TABLE users(id INTEGER PRIMARY KEY)");c.executemany("INSERT INTO users VALUES(?)",[(1,),(2,)])
    migrate(c);migrate(c)
    c.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,created_at) VALUES('a',1,'Loja A','5512999999999','today')")
    c.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,created_at) VALUES('b',2,'Loja B','5512999999998','today')")
    c.execute("INSERT INTO merchant_draft_products143(id,draft_id,name,price_cents,created_at) VALUES('p','a','Produto',2990,'today')")
    assert owned(c,1,'a')['name']=='Loja A'
    assert product_owned(c,1,'a','p')['price_cents']==2990
    for args in [(2,'a','p'),(1,'b','p'),(1,'a','other')]:
        with pytest.raises(HTTPException) as e:product_owned(c,*args)
        assert e.value.status_code==404
    assert not c.execute("SELECT name FROM sqlite_master WHERE name IN ('professionals','orders')").fetchall()

def test_price_validation():
    assert price('29,90')==2990
    for invalid in ('','0','-1','NaN','1.001','1e3'):
        with pytest.raises(HTTPException):price(invalid)


def test_plan_choices_and_existing_drafts():
    c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE users(id INTEGER PRIMARY KEY)")
    c.execute("INSERT INTO users VALUES(1)")
    c.execute("CREATE TABLE merchant_drafts143(id TEXT PRIMARY KEY,owner_user_id INTEGER,name TEXT,phone TEXT,description TEXT DEFAULT '',display_mode TEXT DEFAULT 'catalog',created_at TEXT)")
    c.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,created_at) VALUES('old',1,'Antiga','5512999999999','today')")
    migrate(c);migrate(c)
    assert owned(c,1,'old')['plan_kind']=='simple'
    for kind in ('simple','showcase','complete'):
        assert validate_plan(kind)==kind
        c.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,plan_kind,created_at) VALUES(?,1,'Nova','5512999999999',?,'today')",(kind,kind))
        assert owned(c,1,kind)['plan_kind']==kind
    with pytest.raises(HTTPException):validate_plan('unknown')


def test_photo_validation_and_private_storage():
    import base64
    from io import BytesIO
    from PIL import Image
    from nowup_merchant_drafts143 import encode_photo, MAX_PHOTO_BYTES
    buf=BytesIO();Image.new("RGB",(1200,900),"red").save(buf,"PNG")
    output=base64.b64decode(encode_photo(buf.getvalue()))
    with Image.open(BytesIO(output)) as im:
        assert im.format=="JPEG"
        assert im.size==(800,600)
    for invalid in (b"",b"not an image",b"x"*(MAX_PHOTO_BYTES+1)):
        with pytest.raises(HTTPException):encode_photo(invalid)
    c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row;c.execute("PRAGMA foreign_keys=ON")
    c.execute("CREATE TABLE users(id INTEGER PRIMARY KEY)");c.execute("INSERT INTO users VALUES(1)")
    migrate(c);migrate(c)
    c.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,created_at) VALUES('a',1,'Loja','5512999999999','today')")
    c.execute("INSERT INTO merchant_draft_products143(id,draft_id,name,price_cents,created_at) VALUES('p','a','Produto',2990,'today')")
    c.execute("INSERT INTO merchant_draft_photos143 VALUES(?,?)",("p",encode_photo(buf.getvalue())))
    with pytest.raises(HTTPException):product_owned(c,2,"a","p")
    c.execute("DELETE FROM merchant_draft_products143 WHERE id='p'")
    assert not c.execute("SELECT * FROM merchant_draft_photos143").fetchall()


def test_daily_report_isolated_and_filtered():
    from nowup_merchant_drafts143 import daily_sales
    c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE users(id INTEGER PRIMARY KEY)");c.execute("INSERT INTO users VALUES(1)")
    migrate(c);migrate(c)
    for d in ("a","b"):
        c.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,created_at) VALUES(?,1,'Loja','5512999999999','today')",(d,))
    c.executemany("INSERT INTO merchant_draft_sales143 VALUES(?,?,?,?,?)",[("1","a","2026-12-01",1000,"now"),("2","a","2026-12-01",2500,"now"),("3","b","2026-12-01",5000,"now"),("4","a","2026-11-30",9000,"now")])
    rows=daily_sales(c,"a","2026-12")
    assert len(rows)==1 and rows[0]["count"]==2 and rows[0]["total"]==3500
    with pytest.raises(HTTPException):daily_sales(c,"a","2026-13")


def test_public_menu_requires_approval_and_correct_plan():
    from nowup_merchant_drafts143 import public_shop,today_br
    c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE users(id INTEGER PRIMARY KEY,is_active INTEGER)");c.execute("INSERT INTO users VALUES(1,1)")
    c.execute("CREATE TABLE professionals(user_id INTEGER,blocked INTEGER,admission_status TEXT)");c.execute("INSERT INTO professionals VALUES(1,0,'approved')")
    migrate(c)
    c.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,created_at) VALUES('a',1,'Loja','5512999999999','today')")
    c.execute("INSERT INTO merchant_draft_brand143(draft_id,subscription_request) VALUES('a','simple')")
    with pytest.raises(HTTPException):public_shop(c,'a')
    c.execute("INSERT INTO merchant_draft_public147 VALUES('a','active',?)",(today_br().isoformat(),))
    assert public_shop(c,'a')['name']=='Loja'
    c.execute("UPDATE professionals SET blocked=1")
    with pytest.raises(HTTPException):public_shop(c,'a')
    c.execute("UPDATE professionals SET blocked=0");c.execute("UPDATE merchant_draft_public147 SET valid_until='2000-01-01'")
    with pytest.raises(HTTPException):public_shop(c,'a')


def test_merchant_switch_and_admin_queue_keep_existing_drafts():
    from nowup_merchant_drafts143 import merchant_list, approval_queue, public_shop, today_br
    c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE users(id INTEGER PRIMARY KEY,is_active INTEGER)")
    c.executemany("INSERT INTO users VALUES(?,1)",[(1,),(2,)])
    c.execute("CREATE TABLE professionals(user_id INTEGER,display_name TEXT,blocked INTEGER,admission_status TEXT)")
    c.executemany("INSERT INTO professionals VALUES(?,?,0,'approved')",[(1,'Principal A'),(2,'Principal B')])
    migrate(c)
    c.executemany("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,plan_kind,created_at) VALUES(?,?,?,?,?,'today')",[
        ('a',1,'Antiga','5512999999999','simple'),('b',1,'Nova','5512999999999','simple'),('c',2,'Outra','5512999999999','complete')])
    c.execute("INSERT INTO merchant_draft_brand143(draft_id,subscription_request) VALUES('b','simple')")
    c.execute("INSERT INTO merchant_draft_public147(draft_id,state) VALUES('b','pending')")
    assert [(r['id'],r['publication_state']) for r in merchant_list(c,1)]==[('a','draft'),('b','pending')]
    assert [r['id'] for r in merchant_list(c,2)]==['c']
    queue={r['id']:r for r in approval_queue(c)}
    assert queue['a']['state']=='draft' and queue['b']['state']=='pending'
    assert queue['c']['plan_kind']=='complete' and queue['c']['principal_name']=='Principal B'
    with pytest.raises(HTTPException):public_shop(c,'b')
    c.execute("UPDATE merchant_draft_public147 SET state='active',valid_until=? WHERE draft_id='b'",(today_br().isoformat(),))
    assert public_shop(c,'b')['name']=='Nova'
    with pytest.raises(HTTPException):public_shop(c,'a')


def test_create_sends_authorized_request_without_auto_publication(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from nowup_merchant_drafts143 import install, approval_queue, public_shop
    filename=tmp_path/'mini.db'
    def db():
        conn=sqlite3.connect(filename);conn.row_factory=sqlite3.Row
        return conn
    with db() as c:
        c.execute("CREATE TABLE users(id INTEGER PRIMARY KEY,is_active INTEGER)")
        c.execute("INSERT INTO users VALUES(1,1)")
        c.execute("CREATE TABLE professionals(user_id INTEGER,display_name TEXT,slug TEXT,blocked INTEGER,admission_status TEXT)")
        c.execute("INSERT INTO professionals VALUES(1,'Principal','principal',0,'approved')")
        migrate(c)
    app=FastAPI()
    def require_user(request,role):
        if request.headers.get('x-test-role')!=role:raise HTTPException(403)
        return {'id':1}
    install({'app':app,'db':db,'require_user':require_user,'templates':None,'normalize_phone':lambda phone:phone,'now_iso':lambda:'2026-12-09'})
    with TestClient(app) as client:
        res=client.post('/painel/meus-comercios143',data={'name':'Loja 2','phone':'12999999999','consent':1},headers={'x-test-role':'professional'},follow_redirects=False)
        assert res.status_code==303
        draft_id=res.headers['location'].rsplit('/',1)[-1]
        with db() as c:
            row=approval_queue(c)[0]
            assert row['id']==draft_id and row['state']=='pending' and row['subscription_request']=='simple'
            with pytest.raises(HTTPException):public_shop(c,draft_id)
        res=client.post('/admin/mini-cardapios147/'+draft_id,data={'action':'approve','valid_until':'2099-12-31'},headers={'x-test-role':'professional'},follow_redirects=False)
        assert res.status_code==403
        res=client.post('/admin/mini-cardapios147/'+draft_id,data={'action':'approve','valid_until':'2099-12-31'},headers={'x-test-role':'admin'},follow_redirects=False)
        assert res.status_code==303
        with db() as c:assert public_shop(c,draft_id)['name']=='Loja 2'
        from nowup_merchant_drafts143 import annual_validity,today_br
        # Annual confirmation remains admin-only and ignores an accidental manual date.
        res=client.post('/admin/mini-cardapios147/'+draft_id,data={'action':'approve_annual'},headers={'x-test-role':'professional'},follow_redirects=False)
        assert res.status_code==403
        with db() as c:
            c.execute("UPDATE merchant_draft_public147 SET valid_until='2000-01-01' WHERE draft_id=?",(draft_id,))
        res=client.post('/admin/mini-cardapios147/'+draft_id,data={'action':'approve_annual','valid_until':'2000-01-01'},headers={'x-test-role':'admin'},follow_redirects=False)
        assert res.status_code==303
        with db() as c:
            assert public_shop(c,draft_id)['name']=='Loja 2'
            assert approval_queue(c)[0]['valid_until']==annual_validity(today_br()).isoformat()



def test_showcase_requires_approval_category_and_matching_city():
    from nowup_merchant_drafts143 import showcase_list, public_shop, today_br
    c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE users(id INTEGER PRIMARY KEY,is_active INTEGER)")
    c.execute("INSERT INTO users VALUES(1,1)")
    c.execute("CREATE TABLE professionals(user_id INTEGER,blocked INTEGER,admission_status TEXT,city TEXT,is_demo INTEGER)")
    c.execute("INSERT INTO professionals VALUES(1,0,'approved','Ubatuba',0)")
    c.execute("CREATE TABLE categories(slug TEXT,name TEXT,active INTEGER)")
    c.execute("INSERT INTO categories VALUES('mercearia','Mercearia',1)")
    migrate(c);migrate(c)
    for draft,plan in [('s','simple'),('v','showcase')]:
        c.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,plan_kind,created_at) VALUES(?,1,?,'5512999999999',?,'today')",(draft,'Loja '+draft,plan))
        c.execute("INSERT INTO merchant_draft_brand143(draft_id,subscription_request,city,is_open) VALUES(?,?,'Ubatuba/SP',1)",(draft,plan))
        c.execute("INSERT INTO merchant_draft_public147 VALUES(?,'pending',?)",(draft,today_br().isoformat()))
        c.execute("INSERT INTO merchant_draft_showcase151 VALUES(?,'mercearia')",(draft,))
    assert showcase_list(c,'Ubatuba')==[]
    c.execute("UPDATE merchant_draft_public147 SET state='active'")
    assert public_shop(c,'s')['id']=='s'
    assert public_shop(c,'v')['id']=='v'
    assert [r['id'] for r in showcase_list(c,'Ubatuba',category='mercearia',open_now='1')]==['v']
    assert showcase_list(c,'Santos')==[]
    assert showcase_list(c,'Ubatuba',q='inexistente')==[]
    c.execute("INSERT INTO merchant_draft_products143(id,draft_id,name,price_cents,created_at) VALUES('p','v','Café',1000,'today')")
    assert [r['id'] for r in showcase_list(c,'Ubatuba',q='cafe')]==['v']
    c.execute("UPDATE categories SET active=0")
    assert showcase_list(c,'Ubatuba')==[]
    c.execute("UPDATE categories SET active=1")
    c.execute("UPDATE merchant_draft_public147 SET state='paused' WHERE draft_id='v'")
    assert showcase_list(c,'Ubatuba')==[]
    with pytest.raises(HTTPException):public_shop(c,'v')

def test_home_store_cards_share_layout_and_keep_individual_destinations():
    from pathlib import Path
    from jinja2 import Environment
    source=Path("templates/vitrine473.html").read_text(encoding="utf-8")
    home=Path("templates/home.html").read_text(encoding="utf-8")
    env=Environment(autoescape=True)
    env.parse(source);env.parse(home)
    start=source.index('<div class="nu154-store-row"')
    stop=source.index('<a class="nu512-more-stores"',start)
    template=env.from_string(source[start:stop])
    rendered=template.render(
        marketplace_stores=[dict(slug="sede-zero",display_name="Sede Zero",avatar_filename="logo.jpg",shop_status={"open":False,"label":"Loja fechada"})],
        menu_stores=[dict(slug="sede-zero")],
        mini_showcase=[dict(id="bela-brisa",name="Bela Brisa",has_logo=True,is_open=True)])
    assert rendered.count('<article class="nu154-store">')==2
    assert rendered.count('class="nu154-store-head"')==2
    assert '/p/sede-zero/menu' in rendered and '/mini/bela-brisa' in rendered
    assert 'Loja fechada' in rendered and 'Aberto' in rendered
    assert '{% if mini_showcase and not showcase_store %}' in home

def test_home_search_uses_filtered_results_and_includes_approved_mini_stores():
    from pathlib import Path
    from jinja2 import Environment
    base=Path("templates/base.html").read_text(encoding="utf-8")
    Environment().parse(base)
    assert "head.after(panel)" in base
    assert ".v50-home>:not(.v50-head):not(.nu177-results)" in base
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from nowup_search177 import register
    from nowup_merchant_drafts143 import today_br
    import sqlite3
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as td:
        filename=Path(td)/"search.db"
        def db():
            c=sqlite3.connect(filename);c.row_factory=sqlite3.Row
            return c
        with db() as c:
            c.executescript("""
              CREATE TABLE users(id INTEGER PRIMARY KEY,is_active INTEGER);
              CREATE TABLE professionals(id INTEGER PRIMARY KEY,user_id INTEGER,slug TEXT,display_name TEXT,description TEXT,services TEXT,city TEXT,neighborhood TEXT,business_hours TEXT,business_status TEXT,business_type TEXT,blocked INTEGER,admission_status TEXT,plan_active TEXT,is_premium INTEGER,offer_mode TEXT,is_demo INTEGER,cover_filename TEXT,avatar_filename TEXT);
              CREATE TABLE categories(id INTEGER PRIMARY KEY,slug TEXT,name TEXT,active INTEGER);
              CREATE TABLE professional_categories(professional_id INTEGER,category_id INTEGER);
              CREATE TABLE products(id INTEGER PRIMARY KEY,professional_id INTEGER,available INTEGER,is_group_header260 INTEGER,group_parent_id260 INTEGER,subcategory_id261 INTEGER,category TEXT);
              CREATE TABLE product_categories(professional_id INTEGER,name TEXT,active INTEGER);
              CREATE TABLE product_subcategories261(id INTEGER,professional_id INTEGER,name TEXT,active INTEGER);
              INSERT INTO users VALUES(1,1);
              INSERT INTO professionals VALUES(1,1,'principal','Principal','','','Ubatuba','','','','store',0,'approved','completo',1,'menu',0,'','');
              INSERT INTO categories VALUES(1,'mercearia','Mercearia',1);
            """)
            migrate(c)
            c.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,plan_kind,created_at) VALUES('mini-a',1,'Loja Bela','5512999999999','showcase','today')")
            c.execute("INSERT INTO merchant_draft_brand143(draft_id,subscription_request,city,is_open) VALUES('mini-a','showcase','Ubatuba',1)")
            c.execute("INSERT INTO merchant_draft_public147 VALUES('mini-a','active',?)",(today_br().isoformat(),))
            c.execute("INSERT INTO merchant_draft_showcase151 VALUES('mini-a','mercearia')")
            c.execute("INSERT INTO merchant_draft_products143(id,draft_id,name,price_cents,created_at) VALUES('p','mini-a','Café',1000,'today')")
        app=FastAPI()
        register(app,db,lambda:"1=1",lambda row:{"open":True})
        with TestClient(app) as client:
            response=client.get('/api/busca177',params={'q':'cafe','city':'Ubatuba'})
            assert response.status_code==200
            assert response.json()['stores'][0]['url']=='/mini/mini-a'
            assert client.get('/api/busca177',params={'q':'Bela','city':'Ubatuba','store':'principal'}).json()['stores']==[]
            assert client.get('/api/busca177',params={'q':'Bela','city':'Santos'}).json()['stores']==[]
            with db() as c:c.execute("UPDATE merchant_draft_public147 SET state='paused'")
            assert client.get('/api/busca177',params={'q':'Bela','city':'Ubatuba'}).json()['stores']==[]


def test_annual_validity_and_admin_expired_ui():
    from datetime import date
    from pathlib import Path
    from jinja2 import Environment
    from nowup_merchant_drafts143 import annual_validity
    assert annual_validity(date(2026,12,11))==date(2027,12,11)
    assert annual_validity(date(2028,2,29))==date(2029,2,28)
    template=Environment(autoescape=True).from_string(Path("templates/merchant_mini_admin147.html").read_text(encoding="utf-8"))
    html=template.render(today="2026-12-11",annual_until="2027-12-11",monthly_until="2027-01-10",demo_rows=[],showcase_categories=[dict(slug="mercearia",name="Mercearia")],rows=[dict(id="store",name="Teste",principal_name="Titular",plan_kind="showcase",subscription_request="showcase",state="active",valid_until="2026-12-10",category_slug="mercearia")])
    assert "Vencida" in html and "11/12/2027" in html
    assert 'value="approve_annual"' in html
    assert 'value="mercearia" selected' in html
    assert 'value="2027-01-10"' in html
