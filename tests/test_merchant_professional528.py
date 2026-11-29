"""Light merchant dashboard keeps native form destinations and shortcut targets."""
from test_merchant228 import env
from bs4 import BeautifulSoup

def test_merchant_professional_structure(env):
    _, client, *_ = env
    response = client.get('/painel')
    assert response.status_code == 200
    doc = BeautifulSoup(response.text, 'html.parser')
    menu = doc.select_one('#pro-edit-menu')
    assert [h.get_text(strip=True) for h in menu.select('h2')] == ['Operação','Montar minha loja','Ajuda']
    for href in ('#cardapio','#ajustes-loja','#personalizacao-loja','#perfil'):
        assert menu.select_one(f'a[href="{href}"]')
    for hub in ['cardapio','ajustes-loja','personalizacao-loja']:
        assert doc.select_one(f'#{hub} .nu528-grid')
        for a in doc.select(f'#{hub} .nu528-card[href^="#"]'):
            assert doc.select_one(a['href']), a['href']
    for action in ['/painel/perfil','/painel/horarios','/painel/cardapio/configuracoes',
                   '/painel/cardapio/produtos','/painel/identidade']:
        assert doc.select_one(f'form[action="{action}"]'), action
    assert len(doc.select('nav.nu457-merchant-bottom')) == 1
    assert 'merchant-professional528.css' in response.text
