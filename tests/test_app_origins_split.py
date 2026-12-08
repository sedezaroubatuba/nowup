from test_storeaccounts345 import setup345
from test_merchant228 import env
from starlette.requests import Request
from nowup_app_origins import app_role
from nowup_runtime238 import mutation_origin_allowed
from nowup_storeaccounts345 import identity, MERCHANT_SESSION_COOKIE

def req(host, path='/', method='GET', origin=None, cookie=None):
    headers=[(b'host',host.encode())]
    if origin: headers.append((b'origin',origin.encode()))
    if cookie: headers.append((b'cookie',cookie.encode()))
    return Request({'type':'http','scheme':'https','method':method,'path':path,
                    'root_path':'','query_string':b'','headers':headers,
                    'server':(host,443)})

def test_opt_in_only(monkeypatch):
    monkeypatch.delenv('NOWUP_SPLIT_PWA_ORIGINS',raising=False)
    assert app_role(req('lojista.nowupbrasil.com')) is None

def test_dedicated_origin_csrf(monkeypatch):
    monkeypatch.setenv('NOWUP_SPLIT_PWA_ORIGINS','1')
    monkeypatch.setenv('NOWUP_PUBLIC_ORIGIN','https://nowupbrasil.com')
    for host in ('lojista.nowupbrasil.com','cliente.nowupbrasil.com'):
        assert mutation_origin_allowed(req(host,'/entrar','POST','https://'+host))
        assert not mutation_origin_allowed(req(host,'/entrar','POST','https://nowupbrasil.com'))
        other = 'cliente.nowupbrasil.com' if host.startswith('lojista') else 'lojista.nowupbrasil.com'
        assert not mutation_origin_allowed(req(host,'/entrar','POST','https://'+other))

def test_merchant_never_falls_back_to_customer_cookie(monkeypatch):
    monkeypatch.setenv('NOWUP_SPLIT_PWA_ORIGINS','1')
    assert identity({},req('lojista.nowupbrasil.com','/api/example',cookie='nowup_session=customer')) == (None,0,MERCHANT_SESSION_COOKIE,'/')
    assert identity({},req('lojista.nowupbrasil.com','/api/example',cookie='nowup_merchant_session=merchant; nowup_session=customer')) == ('merchant',0,MERCHANT_SESSION_COOKIE,'/')

def test_explicit_merchant_order_api_uses_merchant_cookie(monkeypatch):
    monkeypatch.delenv('NOWUP_SPLIT_PWA_ORIGINS',raising=False)
    request=req('nowupbrasil.com','/pedidos/12/conversa',cookie='nowup_session=customer; nowup_merchant_session=merchant')
    request.scope['query_string']=b'lojista=1'
    assert identity({},request)==('merchant',0,MERCHANT_SESSION_COOKIE,'/')
    assert identity({},req('nowupbrasil.com','/pedidos/12/conversa',cookie='nowup_session=customer; nowup_merchant_session=merchant'))==('customer',0,'nowup_session','/')

def test_two_live_logins_and_independent_logout(setup345):
    from fastapi.testclient import TestClient
    main,(a,b),_=setup345
    with main.db() as c:
        owner=c.execute('SELECT email FROM users WHERE id=?',(a['user_id'],)).fetchone()[0]
        c.execute('UPDATE users SET password_hash=?,email_verified=1 WHERE id=?',(main.hash_password('split-pwa-password'),a['user_id']))
    browser=TestClient(main.app,headers={'Origin':'http://testserver'},follow_redirects=False)
    assert browser.post('/entrar',data={'email':'shared345@example.com','password':'market-password345','tipo':'cliente','remember_access':'1'}).status_code==303
    buyer=browser.cookies.get('nowup_session')
    assert buyer
    assert browser.post('/entrar',data={'email':owner,'password':'split-pwa-password','tipo':'profissional','remember_access':'1'}).status_code==303
    merchant=browser.cookies.get('nowup_merchant_session')
    assert merchant and merchant!=buyer and browser.cookies.get('nowup_session')==buyer
    for _ in range(3):
        assert browser.get('/app/lojista').headers['location']=='/painel'
        assert browser.get('/app').headers['location']=='/'
        assert browser.get('/sessao420').json()['role']=='customer'
        assert browser.get('/sessao420?tipo=profissional').json()['role']=='professional'
    assert browser.post('/painel/sair').status_code==303
    assert browser.cookies.get('nowup_session')==buyer
    assert browser.get('/sessao420').json()['authenticated']
    assert not browser.get('/sessao420?tipo=profissional').json()['role']=='professional'
    assert browser.post('/entrar',data={'email':owner,'password':'split-pwa-password','tipo':'profissional'}).status_code==303
    assert browser.post('/sair').status_code==303
    assert browser.get('/sessao420?tipo=profissional').json()['role']=='professional'
    assert not browser.get('/sessao420').json()['authenticated']

def test_real_dedicated_hosts_share_database_not_cookies(setup345,monkeypatch):
    from fastapi.testclient import TestClient
    main,(a,b),_=setup345
    monkeypatch.setenv('NOWUP_SPLIT_PWA_ORIGINS','1')
    monkeypatch.setenv('NOWUP_HTTPS','1')
    monkeypatch.setenv('NOWUP_PUBLIC_ORIGIN','https://nowupbrasil.com')
    buyer_host='https://cliente.nowupbrasil.com'
    owner_host='https://lojista.nowupbrasil.com'
    with main.db() as c:
        owner=c.execute('SELECT email FROM users WHERE id=?',(a['user_id'],)).fetchone()[0]
        c.execute('UPDATE users SET password_hash=?,email_verified=1 WHERE id=?',(main.hash_password('split-host-password'),a['user_id']))
    browser=TestClient(main.app,base_url=buyer_host,follow_redirects=False)
    try:
        assert browser.get(owner_host+'/').headers['location']=='/app/lojista'
        assert browser.get(owner_host+'/app/lojista').headers['location']=='/entrar?tipo=profissional'
        assert browser.get(buyer_host+'/entrar').headers['location']=='/entrar?tipo=cliente'
        assert 'nowup-lojista.webmanifest' in browser.get(owner_host+'/entrar?tipo=profissional').text
        assert 'nowup.webmanifest' in browser.get(buyer_host+'/entrar?tipo=cliente').text
        assert browser.post(buyer_host+'/entrar',headers={'Origin':buyer_host},data={'email':'shared345@example.com','password':'market-password345','tipo':'cliente'}).status_code==303
        assert browser.post(owner_host+'/entrar',headers={'Origin':owner_host},data={'email':owner,'password':'split-host-password','tipo':'profissional'}).status_code==303
        for _ in range(3):
            assert browser.get(buyer_host+'/sessao420').json()['role']=='customer'
            assert browser.get(owner_host+'/sessao420').json()['role']=='professional'
            assert browser.get(owner_host+'/app/lojista').headers['location']=='/painel'
            assert browser.get(buyer_host+'/app').headers['location']=='/'
        assert browser.post(owner_host+'/painel/sair',headers={'Origin':buyer_host}).status_code==403
        assert browser.post(owner_host+'/painel/sair',headers={'Origin':owner_host}).status_code==303
        assert browser.get(buyer_host+'/sessao420').json()['role']=='customer'
        assert not browser.get(owner_host+'/sessao420').json()['authenticated']
        assert browser.post(owner_host+'/entrar',headers={'Origin':owner_host},data={'email':owner,'password':'split-host-password','tipo':'profissional'}).status_code==303
        assert browser.post(buyer_host+'/sair',headers={'Origin':buyer_host}).status_code==303
        assert not browser.get(buyer_host+'/sessao420').json()['authenticated']
        assert browser.get(owner_host+'/sessao420').json()['role']=='professional'

    finally:
        browser.close()
