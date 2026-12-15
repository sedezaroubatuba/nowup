import sqlite3
import unittest
from datetime import datetime, timezone
import nowup_campaigns164 as c

NOW = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)

class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
          CREATE TABLE users(id INTEGER PRIMARY KEY,role TEXT,is_active INTEGER);
          CREATE TABLE professionals(id INTEGER PRIMARY KEY,user_id INTEGER,slug TEXT,blocked INTEGER,
          admission_status TEXT,is_demo INTEGER,plan_active TEXT,is_premium INTEGER,
          offer_mode TEXT,billing_due_date TEXT,plan_granted INTEGER);
          CREATE TABLE products(id INTEGER PRIMARY KEY,professional_id INTEGER,available INTEGER);
          INSERT INTO users VALUES(1,'admin',1),(2,'professional',1),(3,'professional',1),(4,'professional',1);
          INSERT INTO professionals VALUES(20,2,'owner',0,'approved',0,'completo',1,'catalog','',1),
          (30,3,'other',0,'approved',0,'ambos',1,'menu','2027-01-01',0),
          (40,4,'mini',0,'approved',0,'cardapio',1,'menu','',1);
          INSERT INTO products VALUES(200,20,1),(300,30,1);
        """)
        c.migrate(self.db)
        c.migrate(self.db)
        self.data = dict(title="Combo",label="OFERTA",background="01",motion="rise",
                         duration="5",price="29,90",old="39.90",status="published",product_id=200)
    def tearDown(self):
        self.db.close()
    def save(self, user=2, store=20, **overrides):
        return c.save(self.db,user,store,dict(self.data,**overrides),photo="abc123.jpg",now=NOW)
    def test_price_and_metadata(self):
        self.assertEqual(c.cents("12,3"),1230)
        for raw in ("NaN","1e2","-1","1.000,99","0","3.141",""):
            with self.subTest(raw=raw),self.assertRaises(c.InvalidCampaign):
                c.cents(raw)
        for change in (dict(old="10"),dict(background="48"),dict(motion="bad"),dict(duration="4"),
                       dict(starts_at="2026-12-20",ends_at="2026-12-19"),dict(product_id="9223372036854775808"),
                       dict(product_id="9007199254740992"),dict(product_id="-1")):
            with self.subTest(change=change),self.assertRaises(c.InvalidCampaign):
                self.save(**change)
    def test_new_backgrounds(self):
        self.assertEqual(len(c.BACKGROUNDS),47)
        for n in range(21,48):
            key=self.save(background=f"{n:02d}")
            self.assertTrue(key)
        self.assertEqual({item["background"] for item in c.public_list(self.db,20,NOW)}, {f"{n:02d}" for n in range(21,48)})
    def test_studio_presets_and_custom_banner(self):
        self.assertEqual(len(c.MOTIONS),12)
        for motion in c.MOTIONS:
            self.assertEqual(c.validate(dict(self.data,motion=motion))['motion'],motion)
        picks=[c.studio_cover(n) for n in range(1,501)]
        self.assertTrue(all(v in c.BACKGROUNDS for v in picks))
        self.assertTrue(any(int(v)>=36 for v in picks))
        self.assertTrue(any(int(v)<=35 for v in picks))
        self.assertEqual(picks,[c.studio_cover(n) for n in range(1,501)])
        with self.assertRaises(c.InvalidCampaign):
            self.save(background='own')
        self.assertTrue(self.save(background='own',kind='banner',product_id=None))
    def test_scope(self):
        key=self.save()
        for user,store in ((3,20),(2,30),(2,None),(1,20),(4,40)):
            with self.subTest(user=user,store=store),self.assertRaises(c.CampaignForbidden):
                self.save(user,store)
        with self.assertRaises(c.CampaignForbidden):
            c.delete(self.db,key,3,30,NOW)
        with self.assertRaises(c.CampaignForbidden):
            self.save(product_id=300)
        self.assertEqual(len(c.public_list(self.db,20,NOW)),1)
        self.assertEqual(c.public_list(self.db,30,NOW),[])
        self.assertEqual(c.public_list(self.db,None,NOW),[])
        self.assertNotIn("owner_id",c.public_list(self.db,20,NOW)[0])
    def test_lifecycle_and_publication(self):
        key=self.save()
        new=c.duplicate(self.db,key,2,20,NOW)
        self.assertNotEqual(key,new)
        self.assertEqual(len(c.public_list(self.db,20,NOW)),1)
        c.save(self.db,2,20,dict(self.data,status="paused"),key=key,now=NOW)
        self.assertEqual(c.public_list(self.db,20,NOW),[])
        c.delete(self.db,key,2,20,NOW)
        self.assertEqual(len(c.list_owned(self.db,2,20,NOW)),1)
    def test_time_and_eligibility(self):
        self.save(starts_at="2026-12-13T00:00")
        self.save(ends_at="2026-12-12T08:00")
        self.save()
        self.assertEqual(len(c.public_list(self.db,20,NOW)),1)
        self.db.execute("UPDATE professionals SET blocked=1 WHERE id=20")
        self.assertEqual(c.public_list(self.db,20,NOW),[])
        self.db.execute("UPDATE professionals SET blocked=0,plan_granted=0,billing_due_date='2026-12-11' WHERE id=20")
        self.assertEqual(c.public_list(self.db,20,NOW),[])
        with self.assertRaises(c.CampaignForbidden):
            self.save()
    def test_global_and_product_removed(self):
        self.save(1,None)
        self.assertEqual(len(c.public_list(self.db,None,NOW)),1)
        self.assertEqual(c.public_list(self.db,None,NOW)[0]["product_store_slug"],"owner")
        self.assertEqual(c.public_list(self.db,20,NOW),[])
        self.db.execute("UPDATE products SET available=0 WHERE id=200")
        self.assertEqual(c.public_list(self.db,None,NOW),[])
    def test_unlinked_campaign(self):
        self.save(product_id=None)
        self.assertIsNone(c.public_list(self.db,20,NOW)[0]["product_store_slug"])
    def test_photo_filename(self):
        with self.assertRaises(c.InvalidCampaign):
            c.save(self.db,2,20,self.data,photo="../abc.jpg",now=NOW)

if __name__ == "__main__":
    unittest.main()
