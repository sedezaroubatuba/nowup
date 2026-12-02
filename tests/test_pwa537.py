import json
from pathlib import Path
from io import BytesIO
from PIL import Image
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nowup_pwa182 import register

def test_independent_installation_ids():
    base=Path(__file__).resolve().parents[1]/'static'
    customer=json.loads((base/'nowup.webmanifest').read_text())
    merchant=json.loads((base/'nowup-parceiros.webmanifest').read_text())
    assert customer['id']=='/app'
    assert merchant['id']=='/app-lojista'
    assert customer['id']!=merchant['id']
    assert customer['start_url']=='/app'
    assert merchant['start_url']=='/app/lojista'
    assert customer['icons'][0]['src']!=merchant['icons'][0]['src']

def test_customer_never_opens_merchant_panel():
    app=FastAPI()
    register(app,lambda request: {'role':'professional'})
    with TestClient(app) as client:
        assert client.get('/app',follow_redirects=False).headers['location']=='/'
        assert client.get('/app/lojista',follow_redirects=False).headers['location']=='/painel'
        for size in (192,512):
            response=client.get(f'/pwa/lojista-icon-{size}.png')
            assert response.status_code==200
            assert response.headers['content-type']=='image/png'
            assert Image.open(BytesIO(response.content)).size==(size,size)

def test_customer_cannot_enter_merchant_panel_with_customer_session():
    app=FastAPI()
    register(app,lambda request: {'role':'customer'})
    with TestClient(app) as client:
        assert client.get('/app/lojista',follow_redirects=False).headers['location']=='/entrar?tipo=profissional'
