"""Manual appearance presets. Customer-only styling, independent Sede Zero override."""
from fastapi import Request, Form, HTTPException
from fastapi.responses import RedirectResponse
from urllib.parse import quote
import nowup_marketplace532 as segments532

PRESETS = {'original':'Original','sede':'Sede Zero — Branco, preto e amarelo','natal':'Natal claro','2027':'Réveillon claro — Feliz 2027'}
STORE_PRESETS = {
    'original':'Roxo Essencial — principal',
    'lime':'Roxo + Verde Limão',
    'natal_store':'Natal — Roxo Essencial',
    'reveillon_store':'Réveillon — Roxo Essencial',
}

def store_selected(value):
    # Old inherited or seasonal settings do not change the new default;
    # new store-specific selections are persisted independently.
    return value if value in STORE_PRESETS else 'original'

def normalize(value, default='original'):
    if value == 'black':
        return 'sede'
    return value if value in PRESETS or (value == 'inherit' and default == 'inherit') else default

def selected(settings, path, slug=''):
    settings = settings or {}
    if path != '/' and not path.startswith('/p/'):
        return 'original'
    theme = normalize(settings.get('appearance505','original'))
    if slug == 'adega-sede-zero' and path.startswith('/p/'):
        return store_selected(settings.get('sede_appearance505','original'))
    if theme in ('natal','2027') and path != '/' and slug != 'adega-sede-zero':
        return 'original'
    return theme

def home_season524(settings):
    value = (settings or {}).get('home_season524', 'natal')
    return value if value in ('original', 'natal', '2027') else 'original'

def install(g):
    app, admin = g['app'], g['nowup_admin227']
    g['templates'].env.globals['home_season524'] = home_season524
    def store_owner(request,c):
        u = g['require_user'](request,'professional')
        if not c.execute("SELECT 1 FROM professionals WHERE user_id=? AND slug='adega-sede-zero' AND is_demo=0",(u['id'],)).fetchone():
            raise HTTPException(403,'Disponível exclusivamente para a Sede Zero.')
    def write(c,key,value):
        c.execute("INSERT INTO site_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,value))
    def view(request,merchant=False):
        with admin.connection() as c:
            if merchant:
                store_owner(request,c)
            else:
                actor=admin.auth(request,c)
                if not actor['super']:raise HTTPException(403,'Somente Super ADM.')
            settings=g['get_settings'](c)
            cities=g['active_cities'](settings)
            city532=request.query_params.get('segment_city532','Ubatuba')
            if city532 not in cities:city532=cities[0] if cities else 'Ubatuba'
            cfg532=segments532.configuration(settings,city532)
            registered532={r['slug'] for r in c.execute('SELECT slug FROM categories WHERE active=1')}
        return g['templates'].TemplateResponse('appearance505.html',g['context'](request,presets505=PRESETS,store_presets505=STORE_PRESETS,current505=normalize(settings.get('appearance505','original')),store505=store_selected(settings.get('sede_appearance505','original')),merchant505=merchant,home_season524_current=home_season524(settings),marketplace_categories512=settings.get('marketplace_categories512','0')=='1',marketplace_test513=settings.get('marketplace_show_test_513','0')=='1',segments532=segments532.SEGMENTS,segment_cities532=cities,segment_city532=city532,segment_config532=cfg532,registered532=registered532))
    @app.get('/admin/super/aparencia')
    def admin_view(request: Request):return view(request)
    @app.post('/admin/super/aparencia')
    def admin_save(request: Request, theme: str=Form(...), store_theme: str=Form(...), marketplace_categories: str=Form(''), marketplace_test: str=Form(''), home_season: str=Form('')):
        if theme not in PRESETS or store_theme not in STORE_PRESETS:raise HTTPException(400,'Tema inválido.')
        with admin.connection() as c:
            actor=admin.auth(request,c)
            if not actor['super']:raise HTTPException(403,'Somente Super ADM.')
            write(c,'appearance505',theme)
            write(c,'sede_appearance505',store_theme)
            if home_season in ('original','natal','2027'):
                write(c,'home_season524',home_season)
            if marketplace_categories in ('0','1'):
                write(c,'marketplace_categories512',marketplace_categories)
            if marketplace_test in ('0','1'):
                write(c,'marketplace_show_test_513',marketplace_test)
            admin.audit(c,actor,'Tema visual alterado',theme+' / '+store_theme)
            c.commit()
        return RedirectResponse('/admin/super/aparencia?salvo=1',303)
    @app.post('/admin/super/categorias-vitrine532')
    def admin_segments532(request: Request, city: str=Form(...), mode: str=Form('manual'), segments: list[str]=Form(default=[])):
        if mode not in ('manual','auto'):raise HTTPException(400,'Modo inválido.')
        with admin.connection() as c:
            actor=admin.auth(request,c)
            if not actor['super']:raise HTTPException(403,'Somente Super ADM.')
            settings=g['get_settings'](c)
            if city not in g['active_cities'](settings):raise HTTPException(400,'Cidade inválida.')
            write(c,segments532.KEY,segments532.updated(settings,city,mode,segments))
            admin.audit(c,actor,'Categorias públicas da vitrine',city+' / '+mode)
            c.commit()
        return RedirectResponse('/admin/super/aparencia?segment_city532='+quote(city,safe='')+'&salvo=1',303)
    @app.get('/painel/aparencia')
    def merchant_view(request: Request):return view(request,True)
    @app.post('/painel/aparencia')
    def merchant_save(request: Request, store_theme: str=Form(...)):
        if store_theme not in STORE_PRESETS:raise HTTPException(400,'Tema inválido.')
        with admin.connection() as c:
            store_owner(request,c)
            write(c,'sede_appearance505',store_theme)
            c.commit()
        return RedirectResponse('/painel/aparencia?salvo=1',303)
