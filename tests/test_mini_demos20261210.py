import sqlite3
import pytest
from nowup_mini_demos20261210 import DEMO, PREFIX, admin_rows, context, enabled, listing, set_enabled, svg

def db():
    c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE site_settings(key TEXT PRIMARY KEY,value TEXT)")
    c.execute("CREATE TABLE categories(slug TEXT PRIMARY KEY,name TEXT,active INTEGER)")
    for slug in {d[1] for d in DEMO.values()}:
        c.execute("INSERT INTO categories VALUES(?,?,1)",(slug,slug))
    return c

def test_demos_are_isolated_and_removable():
    c=db()
    assert len(listing(c,"Ubatuba"))==5
    assert len(admin_rows(c))==5
    assert not listing(c,"Santos")
    for key,d in DEMO.items():
        draft_id=PREFIX+key
        ctx=context(draft_id)
        assert ctx["is_demo"] and not ctx["is_public"] and ctx["draft"]["phone"]==""
        assert len(ctx["products"])==10
        assert svg(draft_id,"cover") and svg(draft_id,"logo") and svg(draft_id,"product",0)
        assert svg(draft_id,"product",99) is None
        assert len(listing(c,"Ubatuba",category=d[1]))==1
        set_enabled(c,draft_id,False)
        assert not enabled(c,draft_id)
        assert not listing(c,"Ubatuba",category=d[1])
        set_enabled(c,draft_id,True)
    assert context(PREFIX+"estilo-urbano")["draft"]["display_mode"]=="gallery"
    assert len(listing(c,"Ubatuba",q="Double Smash"))==1
    c.execute("UPDATE categories SET active=0 WHERE slug='acai'")
    assert not listing(c,"Ubatuba",category="acai")
    with pytest.raises(ValueError):set_enabled(c,"real",False)

def test_demo_templates_have_no_real_checkout():
    from jinja2 import Environment,FileSystemLoader,select_autoescape
    env=Environment(loader=FileSystemLoader("templates"),autoescape=select_autoescape())
    t=env.get_template("merchant_mini_preview147.html")
    for key in DEMO:
        html=t.render(**context(PREFIX+key))
        assert "Loja fictícia de demonstração" in html
        assert 'href="https://wa.me/' not in html
        if key=="estilo-urbano":
            assert 'class="qty"' not in html and 'id="send"' not in html
        else:
            assert 'id="send" disabled' in html
