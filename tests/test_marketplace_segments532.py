from test_merchant228 import env
from bs4 import BeautifulSoup
import nowup_marketplace532 as segments

def test_new_segments_appear_in_registration_but_not_public_until_released(env):
    m,client,_,store,_=env
    from fastapi.testclient import TestClient
    public=TestClient(m.app)
    signup=public.get('/cadastro/profissional')
    assert signup.status_code==200
    assert 'Comida japonesa' in signup.text and 'Marmitaria' in signup.text and 'Eletrônicos' in signup.text
    with m.db() as c:
        cid=c.execute("SELECT id FROM categories WHERE slug='comida-japonesa'").fetchone()[0]
        c.execute('DELETE FROM professional_categories WHERE professional_id=?',(store,))
        c.execute('INSERT INTO professional_categories(professional_id,category_id) VALUES(?,?)',(store,cid))
        c.execute("UPDATE professionals SET city='Ubatuba',display_name='Nori da Praia',description='',services='',is_demo=0,blocked=0,admission_status='approved',plan_active='completo' WHERE id=?",(store,))
        c.execute("INSERT OR REPLACE INTO site_settings(key,value) VALUES('marketplace_categories512','1')")
        c.commit()
        cfg=m.get_settings(c)
        assert 'comida-japonesa' not in {r['slug'] for r in segments.eligible(c,'Ubatuba',cfg,m.public_business_scope())}
        c.execute('INSERT OR REPLACE INTO site_settings(key,value) VALUES(?,?)',(segments.KEY,segments.updated(cfg,'Ubatuba','manual',['comida-japonesa','comida-arabe'])))
        c.commit()
        eligible={r['slug'] for r in segments.eligible(c,'Ubatuba',m.get_settings(c),m.public_business_scope())}
        assert 'comida-japonesa' in eligible and 'comida-arabe' not in eligible
        assert not segments.eligible(c,'Outra cidade',m.get_settings(c),m.public_business_scope())
    home=BeautifulSoup(public.get('/?city=Ubatuba').text,'html.parser')
    assert home.select_one('a[href*="store_category=comida-japonesa"]')
    assert not home.select_one('a[href*="store_category=comida-arabe"]')
    found=public.get('/api/busca177?q=sushi&city=Ubatuba').json()
    assert any(row['name']=='Nori da Praia' for row in found['stores'])
    with m.db() as c:
        old=m.get_settings(c)
        c.execute('INSERT OR REPLACE INTO site_settings(key,value) VALUES(?,?)',(segments.KEY,segments.updated(old,'Ubatuba','auto',[])))
        c.commit()
        assert 'comida-japonesa' in {r['slug'] for r in segments.eligible(c,'Ubatuba',m.get_settings(c),m.public_business_scope())}
        c.execute("UPDATE professionals SET admission_status='pending' WHERE id=?",(store,));c.commit()
        assert 'comida-japonesa' not in {r['slug'] for r in segments.eligible(c,'Ubatuba',m.get_settings(c),m.public_business_scope())}
    public.close()

def test_registration_records_selected_segment_with_valid_hours(env,monkeypatch):
    import secrets
    m,*_=env
    from fastapi.testclient import TestClient
    monkeypatch.setattr(m,'normalize_email',lambda value:value)
    monkeypatch.setattr(m,'email_service_configured',lambda:True)
    monkeypatch.setattr(m,'send_verification',lambda *args:True)
    with m.db() as c:cid=c.execute("SELECT id FROM categories WHERE slug='marmitaria'").fetchone()[0]
    email='marmitaria-'+secrets.token_hex(6)+'@example.invalid'
    c=TestClient(m.app,headers={'Origin':'http://testserver'})
    response=c.post('/cadastro/profissional',data={'name':'Marmitaria Teste','email':email,
        'phone':'12999998888','password':'senha-teste532','password_confirm':'senha-teste532',
        'accept_terms':'1','business_type':'restaurant','plan':'cardapio','offer_mode':'menu',
        'city':'São Sebastião','state':'SP','neighborhood':'Centro','address':'Rua Teste, 1',
        'category_choice346':str(cid),'online_start528':'10:00','online_end528':'22:00','online_days528':['segunda','terca']},follow_redirects=False)
    assert response.status_code==303 and response.headers['location']=='/cadastro/aguardando'
    with m.db() as db:
        row=db.execute('SELECT p.admission_status,cat.slug FROM professionals p JOIN users u ON u.id=p.user_id JOIN professional_categories pc ON pc.professional_id=p.id JOIN categories cat ON cat.id=pc.category_id WHERE u.email=?',(email,)).fetchone()
        assert row['admission_status']=='pending' and row['slug']=='marmitaria'
    c.close()

def test_super_admin_controls_individual_or_automatic_release(env):
    from datetime import datetime,timedelta,timezone
    from fastapi.testclient import TestClient
    m,*_=env
    with m.db() as c:
        admin=c.execute("SELECT id FROM users WHERE role='admin'").fetchone()[0]
        c.execute('INSERT INTO sessions(token,user_id,expires_at) VALUES(?,?,?)',('segments-admin532',admin,(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat()));c.commit()
    client=TestClient(m.app,headers={'Origin':'http://testserver'},follow_redirects=False)
    assert client.post('/admin/super/categorias-vitrine532',data={'city':'Ubatuba','mode':'auto'}).status_code in (401,403)
    client.cookies.set('nowup_session','segments-admin532')
    page=client.get('/admin/super/aparencia')
    assert page.status_code==200 and 'Categorias da vitrine por cidade' in page.text
    r=client.post('/admin/super/categorias-vitrine532',data={'city':'Ubatuba','mode':'manual','segments':['comida-japonesa','acai']})
    assert r.status_code==303
    with m.db() as c:
        cfg=segments.configuration(m.get_settings(c),'Ubatuba')
        assert cfg=={'mode':'manual','slugs':['acai','comida-japonesa']}
    client.close()
