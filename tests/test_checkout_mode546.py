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

@pytest.mark.parametrize('mode,number',[('panel',''),('hybrid',''),('hybrid','12999999999'),('whatsapp','12999999999')])
def test_external_checkout_respects_channel_without_early_pix_or_whatsapp(checkout,mode,number):
    m,client,url,data,pid,customer=checkout
    customer.update(name='Cliente de teste',phone='12999999999')
    with m.db() as c:
        c.execute("UPDATE professionals SET plan_active='completo',checkout_mode546=?,whatsapp=?,pix_key='12999999999',pix_key_type='phone',pix_receiver_name='SEDE ZERO',pix_receiver_city='UBATUBA' WHERE id=(SELECT professional_id FROM products WHERE id=?)",(mode,number,pid))
    endpoint=url.replace('/menu/pedido','/menu/whatsapp')
    for _ in range(2):
        response=client.post(endpoint,data={**data,'payment_method':'pix'},follow_redirects=False)
        assert response.status_code==200,response.text
        result=response.json()
        assert 'pix' not in result and 'pix' not in result['receipt']
        assert bool(result.get('whatsapp_url'))==(mode=='whatsapp')
    with m.db() as c:
        assert c.execute('SELECT COUNT(*) FROM orders').fetchone()[0]==1
        o=dict(c.execute('SELECT * FROM orders').fetchone())
    assert o['status']==('whatsapp_finalized' if mode=='whatsapp' else 'new')
    assert 'data-pix-payment' not in client.get(result['redirect']).text
    state=client.get(result['redirect']+'/espera434').json()
    assert not state['eligible']
    assert bool(state.get('whatsapp_url'))==(mode=='whatsapp')
    with m.db() as c:
        c.execute('UPDATE orders SET created_at=? WHERE id=?',((datetime.now(timezone.utc)-timedelta(seconds=61)).isoformat(),o['id']))
    state=client.get(result['redirect']+'/espera434').json()
    assert state['eligible']==(mode=='hybrid' and bool(number))
