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
