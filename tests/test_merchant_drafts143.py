import sqlite3
import pytest
from fastapi import HTTPException
from nowup_merchant_drafts143 import migrate,owned,product_owned,price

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
