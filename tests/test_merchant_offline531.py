from bs4 import BeautifulSoup
from test_merchant228 import env

def test_offline_draft_section_and_authoritative_save(env):
    m, client, _, store, _ = env
    response = client.get('/painel')
    assert response.status_code == 200
    doc = BeautifulSoup(response.text,'html.parser')
    section = doc.select_one('#rascunhos-offline')
    assert section and section.select_one('[data-draft-form531]')
    assert doc.select_one('a[href="#rascunhos-offline"]')
    assert section.select_one('[data-draft-form531]')['data-draft-form531'] == ''
    draft = 'a' * 32
    result = client.post('/painel/cardapio/produtos?draft531='+draft, data={
        'name':'Produto rascunho 531','category':'Geral','price':'10,00',
        'available':'1','extras_mode':'none'
    }, follow_redirects=False)
    assert result.status_code == 303
    assert 'rascunho531='+draft in result.headers['location']
    with m.db() as conn:
        assert conn.execute('SELECT COUNT(*) FROM products WHERE professional_id=? AND name=?',
                            (store,'Produto rascunho 531')).fetchone()[0] == 1
