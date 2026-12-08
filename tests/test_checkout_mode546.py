import pytest
from datetime import datetime,timedelta,timezone
from test_checkout_security422 import make_order
from test_checkout247 import checkout

@pytest.mark.parametrize('channel',['internal','external'])
@pytest.mark.parametrize('mode',['panel','hybrid','whatsapp'])
def test_new_order_modes(checkout,monkeypatch,channel,mode):
    m,client,url,data,pid,customer=checkout
    with m.db() as c:
        c.execute("UPDATE professionals SET checkout_mode546=?,whatsapp='12999999999' WHERE id=(SELECT professional_id FROM products WHERE id=?)",(mode,pid))
    m,client,o,owner,customer=make_order(checkout,channel=channel)
    assert o['checkout_mode546']==mode
    assert o['status']==('whatsapp_finalized' if mode=='whatsapp' else 'new')
    path=('/p/'+url.split('/')[2] if channel=='external' else '')+'/pedido/'+o['tracking_token']
    assert 'data-pix-payment' not in client.get(path).text
    with m.db() as c:
        c.execute('UPDATE orders SET created_at=? WHERE id=?',((datetime.now(timezone.utc)-timedelta(seconds=61)).isoformat(),o['id']))
    state=client.get(path+'/espera434').json()
    assert state['eligible']==(mode=='hybrid')
    if mode=='whatsapp':
        assert state['whatsapp_url'].startswith('https://wa.me/')
        return
    monkeypatch.setattr(m,'current_user',lambda r:{'id':owner,'role':'professional'})
    endpoint='/painel/pedidos/'+str(o['id'])
    assert client.post(endpoint+'/conferir-pix',headers={'Accept':'application/json'}).status_code==409
    assert client.post(endpoint+'/status',data={'status':'confirmed'},headers={'Accept':'application/json'}).status_code==200
    monkeypatch.setattr(m,'current_user',lambda r:customer)
    assert 'data-pix-payment' in client.get(path).text
