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
