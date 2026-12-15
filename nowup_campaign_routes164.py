"""Authenticated HTTP adapter for animated campaigns. No existing checkout writes."""
from contextlib import closing
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool
import nowup_campaigns164 as core

router = APIRouter()
G = {}

def configure(g):
    G.update(g)

def initialize():
    with closing(G['db']()) as conn, conn:
        core.migrate(conn)

def scope(request, conn, admin):
    user = G['require_user'](request, 'admin' if admin else 'professional')
    store = None
    if not admin:
        row = conn.execute('SELECT id FROM professionals WHERE user_id=?', (user['id'],)).fetchone()
        if not row:
            raise HTTPException(404, 'Loja não encontrada')
        store = row['id']
    try:
        core.authorize(conn, user['id'], store)
    except core.CampaignForbidden as exc:
        raise HTTPException(403, str(exc)) from exc
    return user['id'], store

def base(admin):
    return '/admin/campanhas-animadas' if admin else '/painel/campanhas-animadas'

def error(exc):
    return HTTPException(403 if isinstance(exc, core.CampaignForbidden) else 400, str(exc))

def editor(request, admin):
    with closing(G['db']()) as conn:
        uid, store = scope(request, conn, admin)
        rows = [dict(row) for row in core.list_owned(conn, uid, store)]
        key = request.query_params.get('editar', '')
        editing = next((row for row in rows if row['campaign_key'] == key), None)
        if key and not editing:
            raise HTTPException(404, 'Campanha não encontrada')
        query = 'SELECT id,name,price_cents FROM products WHERE available=1'
        if store is not None:
            products = conn.execute(query + ' AND professional_id=? ORDER BY name', (store,)).fetchall()
        else:
            # Global campaigns may reference a real product from any eligible complete store.
            products = []
            eligible = set()
            for row in conn.execute("SELECT id FROM professionals WHERE blocked=0 AND admission_status='approved' AND is_demo=0 AND is_premium=1 AND plan_active IN ('ambos','completo') AND offer_mode IN ('menu','catalog')"):
                try:
                    core._store(conn, row['id'], core._now())
                except core.CampaignForbidden:
                    continue
                eligible.add(row['id'])
            if eligible:
                marks = ','.join('?' for _ in eligible)
                products = conn.execute(
                    f"SELECT pr.id, pr.name || ' — ' || p.display_name AS name, pr.name AS product_name, pr.price_cents FROM products pr JOIN professionals p ON p.id=pr.professional_id WHERE pr.available=1 AND p.id IN ({marks}) ORDER BY p.display_name,pr.name",
                    tuple(sorted(eligible))).fetchall()
        offers = promotion_products169(conn, store)[1] if store is not None else []
    if editing:
        for field in ('starts_at', 'ends_at'):
            if editing[field]:
                editing[field] = core.datetime.fromisoformat(editing[field]).astimezone(core.BR_TZ).strftime('%Y-%m-%dT%H:%M')
    return G['templates'].TemplateResponse('campaigns164.html', G['context'](
        request, campaigns=rows, editing=editing, products=products, offers=offers, campaign_path=base(admin),
        campaign_admin=admin, campaign_backgrounds=sorted(core.BACKGROUNDS),
        campaign_motions=sorted(core.MOTIONS), campaign_durations=sorted(core.DURATIONS)))

@router.get('/admin/campanhas-animadas')
def admin_editor(request: Request):
    return editor(request, True)

@router.get('/painel/campanhas-animadas')
def merchant_editor(request: Request):
    return editor(request, False)

def save_worker(request, form, admin):
    from nowup_hardening308 import retire_photos, save_photo
    created = None
    old_photo = None
    try:
        with closing(G['db']()) as conn, conn:
            uid, store = scope(request, conn, admin)
            key = str(form.get('key', '')) or None
            if key:
                old = core._owned(conn, key, uid, store, core._now())
                old_photo = old['photo']
            values = core.validate(form)
            core._product(conn, values['product_id'], store, core._now())
            upload = form.get('photo')
            if getattr(upload, 'filename', None):
                if form.get('photo_confirmed') != '1':
                    raise core.InvalidCampaign('Confirme a prévia da foto antes de salvar')
                created = save_photo(upload, G['UPLOAD_DIR'], preserve_alpha=True)
            core.save(conn, uid, store, form, photo=created, key=key)
    except (core.CampaignForbidden, core.InvalidCampaign) as exc:
        if created:
            retire_photos(G['db'], G['UPLOAD_DIR'], [created])
        raise error(exc) from exc
    except Exception:
        if created:
            retire_photos(G['db'], G['UPLOAD_DIR'], [created])
        raise
    if created and old_photo:
        retire_photos(G['db'], G['UPLOAD_DIR'], [old_photo])
    return RedirectResponse(base(admin), 303)

@router.post('/admin/campanhas-animadas/salvar')
async def admin_save(request: Request):
    return await run_in_threadpool(save_worker, request, await request.form(), True)

@router.post('/painel/campanhas-animadas/salvar')
async def merchant_save(request: Request):
    return await run_in_threadpool(save_worker, request, await request.form(), False)

def action(request, key, operation, admin):
    from nowup_hardening308 import retire_photos
    photo = None
    try:
        with closing(G['db']()) as conn, conn:
            uid, store = scope(request, conn, admin)
            if operation == 'duplicar':
                core.duplicate(conn, key, uid, store)
            elif operation == 'excluir':
                photo = core._owned(conn, key, uid, store, core._now())['photo']
                core.delete(conn, key, uid, store)
            else:
                raise HTTPException(404, 'Ação inválida')
    except (core.CampaignForbidden, core.InvalidCampaign) as exc:
        raise error(exc) from exc
    if photo:
        retire_photos(G['db'], G['UPLOAD_DIR'], [photo])
    return RedirectResponse(base(admin), 303)

@router.post('/admin/campanhas-animadas/{key}/{operation}')
def admin_action(request: Request, key: str, operation: str):
    return action(request, key, operation, True)

@router.post('/painel/campanhas-animadas/{key}/{operation}')
def merchant_action(request: Request, key: str, operation: str):
    return action(request, key, operation, False)

def public_response(items):
    return JSONResponse({'items': items}, headers={'Cache-Control': 'no-store'})

@router.get('/api/campanhas-animadas')
def public_global():
    with closing(G['db']()) as conn:
        return public_response(core.public_list(conn))

@router.get('/api/loja/{slug}/campanhas-animadas')
def public_store(slug: str):
    with closing(G['db']()) as conn:
        row = conn.execute('SELECT id FROM professionals WHERE slug=?', (slug,)).fetchone()
        return public_response(core.public_list(conn, row['id']) if row else [])

def promotion_products169(conn, store_id):
    from nowup_vitrine473 import shelves
    store=dict(core._store(conn,store_id,core._now()))
    store["shop_status"]=G["shop_status"](store)
    groups,_,_=shelves(conn,store)
    unique={}
    for key in ("promocoes","combos"):
        for item in groups.get(key,("",[]))[1]:
            unique.setdefault(item["id"],item)
    styles = {row['product_id']:dict(row) for row in conn.execute(
        'SELECT s.* FROM promotion_style169 s JOIN products p ON p.id=s.product_id WHERE p.professional_id=?', (store_id,))}
    studio = {row['product_id']:dict(row) for row in conn.execute(
        'SELECT s.* FROM promotion_studio47 s JOIN products p ON p.id=s.product_id WHERE p.professional_id=?', (store_id,))}
    for item in unique.values():
        item['promo_style'] = styles.get(item['id'], {})
        saved = studio.get(item['id'], {})
        item['promo_cover167'] = saved.get('cover', core.studio_cover(item['id']) if item.get('image_filename') and not item.get('sold_by_weight370') else '')
        item['promo_studio_photo'] = saved.get('photo', '')
    return store,list(unique.values())

@router.get('/painel/promocoes-combos')
def merchant_promotions169(request: Request, produto: int = 0, salvo: int = 0):
    with closing(G['db']()) as conn:
        _,store_id=scope(request,conn,False)
        _,offers=promotion_products169(conn,store_id)
        selected=next((item for item in offers if item['id']==produto),None)
        if produto and selected is None:
            raise HTTPException(404,'Promoção ou combo não encontrado')
    return G['templates'].TemplateResponse('promocoes_combos169.html',G['context'](
        request,offers=offers,selected=selected,backgrounds=sorted(core.BACKGROUNDS),saved=bool(salvo)))

@router.post('/painel/promocoes-combos/{product_id}/capa')
async def merchant_promotion_cover169(request: Request, product_id: int):
    form=await request.form()
    return await run_in_threadpool(save_promotion_cover169,request,product_id,str(form.get('cover','')),form)

def promotion_style169(form):
    try:
        motion=str(form.get('motion','slide'))
        duration=int(form.get('duration','5'))
        zoom=int(form.get('zoom','90'))
        offset_x=int(form.get('offset_x','0'))
        offset_y=int(form.get('offset_y','0'))
        remove_white=int(form.get('remove_white','0'))
        polish=int(form.get('polish','1'))
    except (TypeError, ValueError):
        raise HTTPException(400,'Ajustes de apresentação inválidos')
    if (motion not in core.MOTIONS or duration not in core.DURATIONS or
        not 50<=zoom<=150 or not -25<=offset_x<=25 or not -25<=offset_y<=25 or
        remove_white not in (0,1) or polish not in (0,1)):
        raise HTTPException(400,'Ajustes de apresentação inválidos')
    return motion,duration,zoom,offset_x,offset_y,remove_white,polish

def save_promotion_cover169(request,product_id,cover,form=None):
    from nowup_hardening308 import save_photo, retire_photos
    if cover != '' and cover != 'own' and cover not in core.BACKGROUNDS:
        raise HTTPException(400,'Capa inválida')
    form = form or {}
    style=promotion_style169(form) if cover else None
    created = old_photo = None
    try:
        with closing(G['db']()) as conn, conn:
            _,store_id=scope(request,conn,False)
            _,offers=promotion_products169(conn,store_id)
            if not any(item['id']==product_id for item in offers):
                raise HTTPException(404,'Promoção ou combo não encontrado')
            previous=conn.execute('SELECT cover,photo FROM promotion_studio47 WHERE product_id=?',(product_id,)).fetchone()
            old_photo=previous['photo'] if previous else ''
            photo=old_photo if previous and (previous['cover']=='own')==(cover=='own') and cover and form.get('reset_photo')!='1' else ''
            upload=form.get('studio_photo')
            if cover and getattr(upload,'filename',None):
                created=save_photo(upload,G['UPLOAD_DIR'],preserve_alpha=True)
                photo=created
            if cover=='own' and not photo:
                raise HTTPException(400,'Envie e confirme a arte horizontal')
            conn.execute('UPDATE products SET promo_cover167=? WHERE id=? AND professional_id=?',
                         (cover,product_id,store_id))
            conn.execute('INSERT INTO promotion_studio47(product_id,cover,photo) VALUES(?,?,?) ON CONFLICT(product_id) DO UPDATE SET cover=excluded.cover,photo=excluded.photo', (product_id,cover,photo))
            if style:
                conn.execute("""INSERT INTO promotion_style169(product_id,motion,duration,zoom,offset_x,offset_y,remove_white,polish)
                  VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(product_id) DO UPDATE SET
                  motion=excluded.motion,duration=excluded.duration,zoom=excluded.zoom,
                  offset_x=excluded.offset_x,offset_y=excluded.offset_y,remove_white=excluded.remove_white,polish=excluded.polish""",
                  (product_id,*style))
    except Exception:
        if created:
            retire_photos(G['db'],G['UPLOAD_DIR'],[created])
        raise
    if old_photo and old_photo!=photo:
        retire_photos(G['db'],G['UPLOAD_DIR'],[old_photo])
    return RedirectResponse('/painel/campanhas-animadas#ofertas-ativas',303)

def automatic_offers(conn, store_id):
    try:
        store,offers=promotion_products169(conn,store_id)
    except core.CampaignForbidden:
        return []
    result=[]
    for item in offers:
        cover=item.get("promo_cover167")
        studio_photo=item.get("promo_studio_photo") or ''
        if (not item.get("image_filename") and not (cover=="own" and studio_photo)) or item.get("sold_by_weight370"):
            continue
        if cover not in core.BACKGROUNDS and not (cover=="own" and studio_photo):
            continue
        style=item.get("promo_style") or {}
        result.append(dict(campaign_key="auto-"+str(item["id"]),product_id=item["id"],
            product_store_slug=store["slug"],title=item["name"],label=("COMBO" if item.get("is_combo256") else "OFERTA")+" · "+store["display_name"],
            photo=studio_photo or item["image_filename"],price_cents=item["price"],old_cents=item["price_cents"] if item["price_cents"]>item["price"] else None,
            background=cover,motion=style.get("motion","slide"),duration=style.get("duration",5),
            zoom=style.get("zoom",90),offset_x=style.get("offset_x",0),offset_y=style.get("offset_y",0),
            remove_white=not studio_photo and cover!="own" and bool(style.get("remove_white",1)),polish=bool(style.get("polish",1)),automatic=True,kind="banner" if cover=="own" else "product"))
    return result

def store_presentation(conn, store_id):
    auto=automatic_offers(conn,store_id)
    ids={item["product_id"] for item in auto}
    return auto+[c for c in core.public_list(conn,store_id) if c["product_id"] not in ids]

@router.get('/api/loja/{slug}/apresentacao')
def public_store_presentation(slug: str):
    with closing(G['db']()) as conn:
        row=conn.execute('SELECT id FROM professionals WHERE slug=?',(slug,)).fetchone()
        return public_response(store_presentation(conn,row['id']) if row else [])

@router.get('/api/vitrine/campanhas-animadas')
def public_merchant_home(stores: str = ''):
    slugs=list(dict.fromkeys(s for s in stores.split(',') if s and len(s)<=150))[:50]
    items=[]
    with closing(G['db']()) as conn:
        for slug in slugs:
            row=conn.execute('SELECT id FROM professionals WHERE slug=?',(slug,)).fetchone()
            if row:
                items.extend(store_presentation(conn,row['id']))
    return public_response(items[:100])
