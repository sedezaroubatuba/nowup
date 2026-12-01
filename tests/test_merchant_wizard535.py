"""Tests for the guided merchant registration with the existing data model."""
import json
from bs4 import BeautifulSoup
from test_checkout247 import checkout

def test_wizard_uses_existing_catalog_and_saves_both_modes(checkout,monkeypatch):
    m,client,_,_,product,_=checkout
    m.nowup_home210.configure(vars(m))
    for callback in m.app.router.on_startup:
        if callback.__name__ not in ('start','startup'):callback()
    with m.db() as c:
        store=c.execute("SELECT p.* FROM professionals p JOIN products pr ON pr.professional_id=p.id WHERE pr.id=?",(product,)).fetchone()
        merchant=dict(c.execute("SELECT * FROM users WHERE id=?",(store['user_id'],)).fetchone())
        c.execute("UPDATE professionals SET business_type='restaurant' WHERE id=?",(store['id'],))
    monkeypatch.setattr(m,'current_user',lambda req:merchant)
    page=client.get('/painel',follow_redirects=False)
    assert page.status_code==200,page.text
    html=BeautifulSoup(page.text,'html.parser')
    wizard=html.select_one('#assistente-cadastro535')
    assert wizard and wizard.select_one('[data-nu535-form]')
    assert {n['data-nu535-step'] for n in wizard.select('[data-nu535-step]')}=={'info','ingredients','extras','rules','preview'}
    extra=client.post('/painel/cardapio/ingredientes320',data={'name':'Bacon extra','price':'5,00','inline_paid442':'1'})
    assert extra.status_code==200,extra.text
    with m.db() as c:
        ingredient=c.execute("SELECT id FROM ingredients320 WHERE professional_id=? AND name='Bacon extra'",(store['id'],)).fetchone()[0]
    endpoint='/painel/cardapio/produtos?return_to328=assistente-cadastro535'
    base={'category':'Lanches e refeições','price':'29,90','available':'1','is_combo256':'0','max_choices':'3'}
    quick={**base,'name':'Lanche rápido','description':'Pão, tomate','extras_mode':'none','customization192':json.dumps({'is_meal317':True,'ingredients':[],'groups':[],'notes':True,'utensils':False})}
    res=client.post(endpoint,data=quick,follow_redirects=False)
    assert res.status_code==303 and res.headers['location'].endswith('#assistente-cadastro535'),res.text
    full={**base,'name':'Lanche completo','extras_mode':'selected','extra_ids':str(extra.json()['id']),'customization192':json.dumps({'is_meal317':True,'ingredients':[{'name':'Bacon extra','ingredient_id320':ingredient,'removable':True},{'name':'Pão','removable':False}],'groups':[],'notes':True,'utensils':False})}
    res=client.post(endpoint,data=full,follow_redirects=False)
    assert res.status_code==303,res.text
    with m.db() as c:
        for name,mode in [('Lanche rápido','none'),('Lanche completo','selected')]:
            row=c.execute("SELECT * FROM products WHERE professional_id=? AND name=?",(store['id'],name)).fetchone()
            assert row['price_cents']==2990 and row['extras_mode']==mode
            conf=json.loads(row['customization192'])
            assert conf['is_meal317'] and conf['notes']
            if mode=='selected':
                assert len(conf['ingredients'])==2 and not conf['ingredients'][1]['removable']
                assert c.execute("SELECT price_cents FROM product_options WHERE product_id=? AND shared_selected155=1",(row['id'],)).fetchone()[0]==500
