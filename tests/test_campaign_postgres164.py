"""PostgreSQL bridge smoke test; exclusively on an isolated CI service."""
import os
import unittest
from datetime import datetime, timezone
from nowup_campaigns164 import migrate, save, public_list, duplicate, delete, CampaignForbidden, InvalidCampaign
from nowup_database239 import connect, initialize_postgres_helpers, finalize_postgres_constraints, close_pool

TEST_DSN = 'postgresql://campaign_test:campaign_test@127.0.0.1:5432/campaign_test'
@unittest.skipUnless(os.environ.get('NOWUP_CAMPAIGN_PG_TEST')=='1' and
                     os.environ.get('DATABASE_URL')==TEST_DSN and
                     os.environ.get('NOWUP_DB_ENGINE')=='postgres', 'Dedicated disposable CI PostgreSQL only')
class PostgreSQLCampaignTests(unittest.TestCase):
    def test_round_trip(self):
        initialize_postgres_helpers()
        self.addCleanup(close_pool)
        now = datetime(2026,12,12,12,tzinfo=timezone.utc)
        with connect(None) as c:
            c.executescript("""
            CREATE TABLE users(id INTEGER PRIMARY KEY, role TEXT, is_active INTEGER);
            CREATE TABLE professionals(id INTEGER PRIMARY KEY,user_id INTEGER,slug TEXT,blocked INTEGER,
            admission_status TEXT,is_demo INTEGER,plan_active TEXT,is_premium INTEGER,
            offer_mode TEXT,billing_due_date TEXT,plan_granted INTEGER);
            CREATE TABLE products(id INTEGER PRIMARY KEY,professional_id INTEGER,available INTEGER);
            """)
            c.execute("INSERT INTO users(id,role,is_active) VALUES(1,'admin',1),(2,'professional',1),(3,'professional',1)")
            c.execute("INSERT INTO professionals VALUES(20,2,'owner',0,'approved',0,'ambos',1,'catalog','',0),(30,3,'mini',0,'approved',0,'cardapio',0,'menu','',0)")
            c.execute("INSERT INTO products VALUES(200,20,1)")
            migrate(c)
            migrate(c)
        finalize_postgres_constraints()
        data = dict(title='Produto',label='OFERTA',price='9,90',background='03',motion='zoom',duration='5',status='published',product_id='200')
        with connect(None) as c:
            with self.assertRaises(InvalidCampaign):
                save(c,2,20,dict(data,product_id='9223372036854775808'),photo='example.jpg',now=now)
            key=save(c,2,20,data,photo='example.jpg',now=now)
            duplicate(c,key,2,20,now)
            self.assertEqual(len(public_list(c,20,now)),1)
            self.assertEqual(public_list(c,30,now),[])
            with self.assertRaises(CampaignForbidden): save(c,3,30,data,photo='example.jpg',now=now)
        with connect(None) as c:
            self.assertEqual(public_list(c,20,now)[0]['price_cents'],990)
            self.assertEqual(public_list(c,20,now)[0]['product_store_slug'],'owner')
            delete(c,key,2,20,now)
        with connect(None) as c:
            self.assertEqual(public_list(c,20,now),[])
            c.execute('DELETE FROM products WHERE id=200')
            self.assertEqual(c.execute('SELECT COUNT(*) FROM animated_campaigns164').fetchone()[0],0)
