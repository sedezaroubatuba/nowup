"""Regression tests for separate merchant checkouts and per-store merchandise minimums."""
import json
from datetime import datetime, timezone
from test_checkout247 import checkout

def test_minimum_and_order_totals_are_independent(checkout):
    m,client,url,data,product,customer=checkout
    stamp=datetime.now(timezone.utc).isoformat()
    with m.db() as c:
        first=c.execute("SELECT professional_id FROM products WHERE id=?",(product,)).fetchone()[0]
        c.execute("UPDATE professionals SET minimum_order_cents=600 WHERE id=?",(first,))
        hours=c.execute("SELECT business_hours FROM professionals WHERE id=?",(first,)).fetchone()[0]
        uid=c.execute("INSERT INTO users(role,name,email,password_hash,created_at) VALUES('professional','Loja B','store534@example.invalid','unused',?)",(stamp,)).lastrowid
        second=c.execute("""INSERT INTO professionals(user_id,slug,display_name,created_at,city,plan_active,is_premium,offer_mode,business_status,business_hours,allows_pickup,minimum_order_cents,admission_status)
            VALUES(?, 'store-b534', 'Loja B', ?, 'Ubatuba','ambos',1,'menu','open',?,1,900,'approved')""",(uid,stamp,hours)).lastrowid
        prod_b=c.execute("INSERT INTO products(professional_id,name,price_cents,extras_mode,created_at,updated_at) VALUES(?,'Item B',450,'none',?,?)",(second,stamp,stamp)).lastrowid
    def attempt(endpoint, prod, qty, key):
        payload={**data,'cart_json':json.dumps([{'id':prod,'quantity':qty}]),'request_key':key}
        return client.post(endpoint,data=payload,follow_redirects=False)
    other='/p/store-b534/menu/pedido'
    assert attempt(url,product,1,'cart534-first-below').status_code==400
    assert attempt(other,prod_b,1,'cart534-second-below').status_code==400
    assert attempt(url,product,2,'cart534-first-valid').status_code==303
    # Paying or placing the first order does not waive the second store minimum.
    assert attempt(other,prod_b,1,'cart534-second-still-below').status_code==400
    assert attempt(other,prod_b,2,'cart534-second-valid').status_code==303
    with m.db() as c:
        orders=c.execute("SELECT professional_id,subtotal_cents FROM orders WHERE customer_id=? ORDER BY id",(customer['id'],)).fetchall()
        assert [(o['professional_id'],o['subtotal_cents']) for o in orders]==[(first,600),(second,900)]
