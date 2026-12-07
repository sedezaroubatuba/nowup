"""Focused regressions for the isolated 2026-12-07 audit."""
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from starlette.requests import Request
from nowup_review127 import initialize
from nowup_storeaccounts345 import identity, MERCHANT_SESSION_COOKIE
from test_merchant_signup346 import registration, registered, send
from test_storeapp256 import shop
from test_checkout247 import checkout
from test_merchant228 import env


def request(path, query=b'', cookies=b''):
    return Request({'type':'http','method':'GET','path':path,'query_string':query,
                    'headers':[(b'cookie',cookies)]})


def test_merchant_order_chat_uses_own_cookie_not_customer():
    cookies=b'nowup_session=buyer; nowup_merchant_session=owner'
    for path in ('/pedido/token','/pedidos/1/conversa','/pedidos/1/comprovantes206/2',
                 '/p/loja/pedidos/1/conversa'):
        assert identity({},request(path,b'lojista=1',cookies))[:3]==('owner',0,MERCHANT_SESSION_COOKIE)
    assert identity({},request('/cliente',cookies=cookies))[0]=='buyer'
    assert identity({},request('/painel',cookies=cookies))[0]=='owner'


def test_revision_schema_concurrent_legacy_upgrade(tmp_path):
    db=tmp_path/'legacy.sqlite'
    with sqlite3.connect(db) as c:
        c.execute("""CREATE TABLE order_revisions(id INTEGER PRIMARY KEY AUTOINCREMENT,
          order_id INTEGER NOT NULL,items_json TEXT NOT NULL,total_cents INTEGER NOT NULL,
          state TEXT NOT NULL DEFAULT 'pending',message TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL)""")
        c.execute("INSERT INTO order_revisions(order_id,items_json,total_cents,created_at) VALUES(1,'[]',200,'test')")
        c.execute('CREATE INDEX idx_revision_order ON order_revisions(order_id,id)')
    barrier=Barrier(2)
    class RacingConnection:
        def __init__(self,c): self.c=c;self.first=True
        def execute(self,sql,*args):
            result=self.c.execute(sql,*args)
            if sql.startswith('PRAGMA table_info') and self.first:
                self.first=False
                rows=result.fetchall()
                barrier.wait(timeout=10)
                return rows
            return result
    def run(_):
        with sqlite3.connect(db,timeout=15) as c:
            c.row_factory=sqlite3.Row
            initialize(RacingConnection(c))
            c.commit()
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run,range(2)))
    with sqlite3.connect(db) as c:
        assert [r[1] for r in c.execute('PRAGMA table_info(order_revisions)')].count('delivery_json424')==1
        assert c.execute('SELECT total_cents,delivery_json424 FROM order_revisions').fetchone()==(200,'{}')


def test_signup_still_rejects_missing_hours(registration):
    m,client,payload,_=registration
    data=payload()
    for key in ('online_start528','online_end528','online_days528'):
        data.pop(key)
    assert 'erro=horarios' in send(client,data).headers['location']
    assert registered(m,data['email']) is None


def test_committed_checkout_survives_removed_whatsapp(shop):
    m,client,slug,store_id,_,data,_=shop
    url='/p/'+slug+'/menu/whatsapp'
    headers={'Accept':'application/json','X-Nowup-Store-App':'256'}
    first=client.post(url,data=data,headers=headers)
    assert first.status_code==200,first.text
    with m.db() as c:
        c.execute("UPDATE professionals SET whatsapp='' WHERE id=?",(store_id,))
        c.execute("DELETE FROM store_menu257 WHERE professional_id=?",(store_id,))
    retry=client.post(url,data=data,headers=headers)
    assert retry.status_code==200,retry.text
    assert retry.json()['redirect']==first.json()['redirect']
    new=client.post(url,data={**data,'request_key':'audit-20261207-new-order'},headers=headers)
    assert new.status_code==409,new.text
    with m.db() as c:
        assert c.execute('SELECT count(*) FROM orders WHERE professional_id=?',(store_id,)).fetchone()[0]==1
