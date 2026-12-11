"""Private secondary merchant drafts, deliberately isolated from live professionals/orders.
No publication, checkout, billing, claim or ownership transfer in this pilot.
"""
import re
import secrets
import base64
from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError
from decimal import Decimal
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi import Request, Form, File, UploadFile, HTTPException
from fastapi.responses import RedirectResponse, Response
import nowup_mini_demos20261210 as mini_demos

PLAN_TYPES = ('simple', 'showcase', 'complete')
PLAN_LABELS = {'simple':'Cardápio Simples Lojista', 'showcase':'Catálogo Simples + Vitrine', 'complete':'NowUp Completo'}

def validate_plan(plan_kind):
    if plan_kind not in PLAN_TYPES:raise HTTPException(400,'Tipo de loja inválido.')
    return plan_kind

def migrate(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS merchant_drafts143 (
      id TEXT PRIMARY KEY, owner_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      name TEXT NOT NULL, phone TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
      display_mode TEXT NOT NULL DEFAULT 'catalog', plan_kind TEXT NOT NULL DEFAULT 'simple', created_at TEXT NOT NULL)""")
    if "plan_kind" not in {r["name"] for r in conn.execute("PRAGMA table_info(merchant_drafts143)").fetchall()}:
        conn.execute("ALTER TABLE merchant_drafts143 ADD COLUMN plan_kind TEXT NOT NULL DEFAULT 'simple'")
    conn.execute("""CREATE TABLE IF NOT EXISTS merchant_draft_products143 (
      id TEXT PRIMARY KEY, draft_id TEXT NOT NULL REFERENCES merchant_drafts143(id) ON DELETE CASCADE,
      name TEXT NOT NULL, price_cents INTEGER NOT NULL, unit TEXT NOT NULL DEFAULT 'unit',
      category TEXT NOT NULL DEFAULT 'Geral', subcategory TEXT NOT NULL DEFAULT '',
      description TEXT NOT NULL DEFAULT '', image_filename TEXT NOT NULL DEFAULT '',
      created_at TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS merchant_draft_photos143 (
      product_id TEXT PRIMARY KEY REFERENCES merchant_draft_products143(id) ON DELETE CASCADE,
      jpeg_b64 TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS merchant_draft_brand143 (
      draft_id TEXT PRIMARY KEY REFERENCES merchant_drafts143(id) ON DELETE CASCADE,
      logo_b64 TEXT NOT NULL DEFAULT '', cover_b64 TEXT NOT NULL DEFAULT '',
      city TEXT NOT NULL DEFAULT '', hours TEXT NOT NULL DEFAULT '', is_open INTEGER NOT NULL DEFAULT 0,
      subscription_request TEXT NOT NULL DEFAULT '')""")
    conn.execute("""CREATE TABLE IF NOT EXISTS merchant_draft_sales143 (
      id TEXT PRIMARY KEY, draft_id TEXT NOT NULL REFERENCES merchant_drafts143(id) ON DELETE CASCADE,
      sale_day TEXT NOT NULL, amount_cents INTEGER NOT NULL, created_at TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS merchant_draft_public147 (
      draft_id TEXT PRIMARY KEY REFERENCES merchant_drafts143(id) ON DELETE CASCADE,
      state TEXT NOT NULL DEFAULT 'pending', valid_until TEXT NOT NULL DEFAULT '')""")
    conn.execute("""CREATE TABLE IF NOT EXISTS merchant_draft_showcase151 (
      draft_id TEXT PRIMARY KEY REFERENCES merchant_drafts143(id) ON DELETE CASCADE,
      category_slug TEXT NOT NULL)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_merchant_draft_sales143_day ON merchant_draft_sales143(draft_id,sale_day)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_merchant_drafts143_owner ON merchant_drafts143(owner_user_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_merchant_draft_products143_draft ON merchant_draft_products143(draft_id)")

def merchant_list(conn, uid):
    return conn.execute("""SELECT d.id,d.name,d.plan_kind,d.created_at,
        COALESCE(p.state,'draft') AS publication_state,
        COALESCE(p.valid_until,'') AS valid_until
        FROM merchant_drafts143 d LEFT JOIN merchant_draft_public147 p ON p.draft_id=d.id
        WHERE d.owner_user_id=? ORDER BY d.created_at,d.id""",(uid,)).fetchall()

def approval_queue(conn):
    return conn.execute("""SELECT d.id,d.name,d.plan_kind,
        COALESCE(p.state,'draft') AS state,COALESCE(p.valid_until,'') AS valid_until,
        COALESCE(b.subscription_request,'') AS subscription_request,
        pro.display_name AS principal_name, COALESCE(sc.category_slug,'') AS category_slug
        FROM merchant_drafts143 d
        LEFT JOIN merchant_draft_public147 p ON p.draft_id=d.id
        LEFT JOIN merchant_draft_brand143 b ON b.draft_id=d.id
        LEFT JOIN merchant_draft_showcase151 sc ON sc.draft_id=d.id
        LEFT JOIN professionals pro ON pro.user_id=d.owner_user_id
        ORDER BY d.created_at DESC,d.id""").fetchall()

def owned(conn, uid, draft_id):
    row=conn.execute("SELECT * FROM merchant_drafts143 WHERE id=? AND owner_user_id=?",(draft_id,uid)).fetchone()
    if not row:raise HTTPException(404,"Comércio não encontrado.")
    return row

def product_owned(conn, uid, draft_id, product_id):
    owned(conn,uid,draft_id)
    p=conn.execute("SELECT * FROM merchant_draft_products143 WHERE id=? AND draft_id=?",(product_id,draft_id)).fetchone()
    if not p:raise HTTPException(404,"Produto não encontrado.")
    return p

def price(raw):
    clean=raw.strip().replace(",",".")
    if not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,2})?",clean):raise HTTPException(400,"Preço inválido.")
    cents=int(Decimal(clean)*100)
    if cents<=0:raise HTTPException(400,"Preço deve ser maior que zero.")
    return cents

MAX_PHOTO_BYTES = 8 * 1024 * 1024

def encode_photo(raw):
    if not raw or len(raw) > MAX_PHOTO_BYTES:
        raise HTTPException(400, "Envie uma foto de até 8 MB.")
    try:
        with Image.open(BytesIO(raw)) as source:
            if source.format not in ("JPEG", "PNG", "WEBP") or source.width * source.height > 24000000:
                raise ValueError("unsupported image")
            image = ImageOps.exif_transpose(source)
            image.thumbnail((800, 800))
            image = image.convert("RGB")
            output = BytesIO()
            image.save(output, format="JPEG", quality=82, optimize=True)
        return base64.b64encode(output.getvalue()).decode("ascii")
    except (OSError, ValueError, Image.DecompressionBombError, UnidentifiedImageError):
        raise HTTPException(400, "Foto inválida. Use JPG, PNG ou WebP.")

def today_br():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()

def annual_validity(day):
    """Calendar year after confirmed annual payment, including leap days."""
    try:
        return day.replace(year=day.year+1)
    except ValueError:
        return day.replace(year=day.year+1, day=28)

def sales_month(raw):
    try:
        if not re.fullmatch(r"\d{4}-\d{2}", raw):raise ValueError()
        date.fromisoformat(raw+"-01")
        return raw
    except ValueError:raise HTTPException(400,"Mês inválido.")

def daily_sales(conn, draft_id, month):
    month=sales_month(month)
    return conn.execute("SELECT sale_day,COUNT(*) AS count,SUM(amount_cents) AS total FROM merchant_draft_sales143 WHERE draft_id=? AND sale_day>=? AND sale_day<=? GROUP BY sale_day ORDER BY sale_day DESC",(draft_id,month+"-01",month+"-31")).fetchall()

def public_shop(conn,draft_id):
    row=conn.execute("""SELECT d.* FROM merchant_drafts143 d
      JOIN merchant_draft_public147 pub ON pub.draft_id=d.id
      JOIN merchant_draft_brand143 b ON b.draft_id=d.id
      JOIN professionals pro ON pro.user_id=d.owner_user_id
      JOIN users u ON u.id=d.owner_user_id
      WHERE d.id=? AND d.plan_kind IN ('simple','showcase') AND b.subscription_request=d.plan_kind
      AND pub.state='active' AND pub.valid_until>=? AND pro.blocked=0
      AND pro.admission_status='approved' AND u.is_active=1""",(draft_id,today_br().isoformat())).fetchone()
    if not row:raise HTTPException(404,"Cardápio indisponível.")
    return row

def showcase_list(conn,city,q="",category="",open_now=""):
    from nowup_categories230 import normalize
    city_key=normalize(city)
    query=normalize(q)
    rows=conn.execute("""SELECT DISTINCT d.id,d.name,d.description,b.city,b.is_open,
      CASE WHEN b.logo_b64<>'' THEN 1 ELSE 0 END AS has_logo,
      c.slug AS category_slug,c.name AS category_name,pro.city AS owner_city
      FROM merchant_drafts143 d JOIN merchant_draft_public147 pub ON pub.draft_id=d.id
      JOIN merchant_draft_brand143 b ON b.draft_id=d.id
      JOIN merchant_draft_showcase151 sc ON sc.draft_id=d.id
      JOIN categories c ON c.slug=sc.category_slug AND c.active=1
      JOIN professionals pro ON pro.user_id=d.owner_user_id
      JOIN users u ON u.id=d.owner_user_id
      WHERE d.plan_kind='showcase' AND b.subscription_request='showcase'
      AND pub.state='active' AND pub.valid_until>=? AND pro.blocked=0
      AND pro.admission_status='approved' AND u.is_active=1 AND pro.is_demo=0
      ORDER BY d.name,d.id""",(today_br().isoformat(),)).fetchall()
    out=[]
    for row in rows:
        item=dict(row)
        location=normalize(item["city"] or item["owner_city"])
        if location not in (city_key,city_key+" sp",city_key+" sao paulo") or (category and item["category_slug"]!=category) or (open_now=="1" and not item["is_open"]):
            continue
        if query:
            terms=normalize(" ".join([item["name"],item["description"],item["category_name"]]))
            if query not in terms:
                products=conn.execute("SELECT name,category,subcategory FROM merchant_draft_products143 WHERE draft_id=?",(item["id"],)).fetchall()
                if not any(query in normalize(" ".join(p[k] for k in ("name","category","subcategory"))) for p in products):continue
        out.append(item)
    return out+mini_demos.listing(conn,city,q,category,open_now)

def showcase_categories(conn,city,settings,existing):
    from nowup_marketplace532 import configuration,BY_SLUG
    cfg=configuration(settings,city)
    slugs={r["category_slug"] for r in showcase_list(conn,city)}
    existing_slugs={r["slug"] for r in existing}
    extra=[r for r in conn.execute("SELECT * FROM categories WHERE active=1 ORDER BY sort_order,name").fetchall()
           if r["slug"] in slugs and r["slug"] not in existing_slugs and (r["slug"] not in BY_SLUG or cfg["mode"]=="auto" or r["slug"] in cfg["slugs"])]
    return list(existing)+extra

def install(g):
    app=g["app"];db=g["db"];require_user=g["require_user"];templates=g["templates"]
    headers={"Cache-Control":"private, no-store","X-Robots-Tag":"noindex, nofollow"}
    base="/painel/meus-comercios143"
    def uid(request):
        return require_user(request,"professional")["id"]

    @app.get(base)
    def index(request:Request):
        owner=uid(request);conn=db()
        try:
            principal=conn.execute("SELECT display_name,slug FROM professionals WHERE user_id=?",(owner,)).fetchone()
            rows=merchant_list(conn,owner)
            return templates.TemplateResponse("merchant_drafts143.html",{"request":request,"primary":principal,"drafts":rows,"plan_labels":PLAN_LABELS},headers=headers)
        finally:conn.close()

    @app.post(base)
    def create(request:Request,name:str=Form(...),phone:str=Form(...),display_mode:str=Form("catalog"),plan_kind:str=Form("simple"),consent:int=Form(0)):
        plan_kind=validate_plan(plan_kind)
        owner=uid(request); clean=name.strip()[:120]; number=g["normalize_phone"](phone)
        if not clean or not number or display_mode not in ("profile","gallery","catalog"):raise HTTPException(400,"Informe nome, WhatsApp e modo válidos.")
        conn=db()
        try:
            if not conn.execute("SELECT 1 FROM professionals WHERE user_id=?",(owner,)).fetchone():raise HTTPException(403)
            draft_id=secrets.token_urlsafe(18)
            conn.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,display_mode,plan_kind,created_at) VALUES(?,?,?,?,?,?,?)",(draft_id,owner,clean,"55"+number,display_mode,plan_kind,g["now_iso"]()))
            if consent==1:
                conn.execute("INSERT INTO merchant_draft_brand143(draft_id,subscription_request) VALUES(?,?)",(draft_id,plan_kind))
                conn.execute("INSERT INTO merchant_draft_public147(draft_id,state) VALUES(?,'pending')",(draft_id,))
            conn.commit()
        finally:conn.close()
        return RedirectResponse(base+"/"+draft_id,303,headers=headers)

    @app.get(base+"/{draft_id}")
    def editor(request:Request,draft_id:str,preview:int=0,month:str=''):
        owner=uid(request);conn=db()
        try:
            draft=owned(conn,owner,draft_id)
            products=conn.execute("SELECT * FROM merchant_draft_products143 WHERE draft_id=? ORDER BY category,subcategory,created_at",(draft_id,)).fetchall()
            brand=conn.execute("SELECT * FROM merchant_draft_brand143 WHERE draft_id=?",(draft_id,)).fetchone()
            selected=sales_month(month or today_br().strftime("%Y-%m"))
            report=daily_sales(conn,draft_id,selected) if not preview else []
            publication=conn.execute("SELECT * FROM merchant_draft_public147 WHERE draft_id=?",(draft_id,)).fetchone()
            try:public_shop(conn,draft_id);public_active=True
            except HTTPException:public_active=False
            ctx={"publication":publication,"public_active":public_active,"is_public":False,"image_base":base+"/"+draft_id,"request":request,"draft":draft,"products":products,"brand":brand,"preview":bool(preview),"plan_labels":PLAN_LABELS,"month":selected,"today":today_br().isoformat(),"report":report,"total":sum(r["total"] for r in report),"count":sum(r["count"] for r in report)}
            return templates.TemplateResponse("merchant_mini_preview147.html" if preview else "merchant_draft_editor143.html",ctx,headers=headers)
        finally:conn.close()

    @app.post(base+"/{draft_id}/identidade")
    def identity(request:Request,draft_id:str,city:str=Form(""),hours:str=Form(""),is_open:int=Form(0),logo:UploadFile|None=File(None),cover:UploadFile|None=File(None)):
        owner=uid(request);conn=db()
        try:
            owned(conn,owner,draft_id)
            old=conn.execute("SELECT * FROM merchant_draft_brand143 WHERE draft_id=?",(draft_id,)).fetchone()
            logo64=encode_photo(logo.file.read(MAX_PHOTO_BYTES+1)) if logo and logo.filename else (old["logo_b64"] if old else "")
            cover64=encode_photo(cover.file.read(MAX_PHOTO_BYTES+1)) if cover and cover.filename else (old["cover_b64"] if old else "")
            if old:
                conn.execute("UPDATE merchant_draft_brand143 SET logo_b64=?,cover_b64=?,city=?,hours=?,is_open=? WHERE draft_id=?",(logo64,cover64,city.strip()[:100],hours.strip()[:100],int(bool(is_open)),draft_id))
            else:
                conn.execute("INSERT INTO merchant_draft_brand143(draft_id,logo_b64,cover_b64,city,hours,is_open) VALUES(?,?,?,?,?,?)",(draft_id,logo64,cover64,city.strip()[:100],hours.strip()[:100],int(bool(is_open))))
            conn.commit()
        finally:conn.close()
        return RedirectResponse(base+"/"+draft_id,303,headers=headers)

    @app.get(base+"/{draft_id}/identidade/{kind}")
    def brand_photo(request:Request,draft_id:str,kind:str):
        owner=uid(request);conn=db()
        try:
            owned(conn,owner,draft_id)
            if kind not in ("logo","cover"):raise HTTPException(404)
            row=conn.execute("SELECT * FROM merchant_draft_brand143 WHERE draft_id=?",(draft_id,)).fetchone()
            value=row[kind+"_b64"] if row else ""
            if not value:raise HTTPException(404)
            return Response(base64.b64decode(value),media_type="image/jpeg",headers={**headers,"X-Content-Type-Options":"nosniff"})
        finally:conn.close()

    @app.post(base+"/{draft_id}/vendas")
    def add_sale(request:Request,draft_id:str,sale_day:str=Form(...),amount:str=Form(...)):
        owner=uid(request);cents=price(amount)
        try:
            day=date.fromisoformat(sale_day)
            if day>today_br() or day.isoformat()!=sale_day:raise ValueError()
        except ValueError:raise HTTPException(400,"Data de venda inválida.")
        conn=db()
        try:
            owned(conn,owner,draft_id)
            conn.execute("INSERT INTO merchant_draft_sales143(id,draft_id,sale_day,amount_cents,created_at) VALUES(?,?,?,?,?)",(secrets.token_urlsafe(18),draft_id,sale_day,cents,g["now_iso"]()))
            conn.commit()
        finally:conn.close()
        return RedirectResponse(base+"/"+draft_id+"?month="+sale_day[:7]+"#vendas",303,headers=headers)

    @app.post(base+"/{draft_id}/assinatura")
    def subscription(request:Request,draft_id:str):
        owner=uid(request);conn=db()
        try:
            draft=owned(conn,owner,draft_id)
            old=conn.execute("SELECT 1 FROM merchant_draft_brand143 WHERE draft_id=?",(draft_id,)).fetchone()
            if old:conn.execute("UPDATE merchant_draft_brand143 SET subscription_request=? WHERE draft_id=?",(draft["plan_kind"],draft_id))
            else:conn.execute("INSERT INTO merchant_draft_brand143(draft_id,subscription_request) VALUES(?,?)",(draft_id,draft["plan_kind"]))
            conn.commit()
        finally:conn.close()
        return RedirectResponse(base+"/"+draft_id+"#assinatura",303,headers=headers)

    @app.post(base+"/{draft_id}/publicacao")
    def request_publication(request:Request,draft_id:str,action:str=Form(...),consent:int=Form(0)):
        owner=uid(request);conn=db()
        try:
            draft=owned(conn,owner,draft_id)
            if action=="pause":
                conn.execute("UPDATE merchant_draft_public147 SET state='paused' WHERE draft_id=?",(draft_id,))
            elif action=="request" and consent==1 and draft["plan_kind"] in ("simple","showcase"):
                plan=draft["plan_kind"]
                brand=conn.execute("SELECT subscription_request FROM merchant_draft_brand143 WHERE draft_id=?",(draft_id,)).fetchone()
                if not brand:
                    conn.execute("INSERT INTO merchant_draft_brand143(draft_id,subscription_request) VALUES(?,?)",(draft_id,plan))
                elif brand["subscription_request"]!=plan:
                    conn.execute("UPDATE merchant_draft_brand143 SET subscription_request=? WHERE draft_id=?",(plan,draft_id))
                row=conn.execute("SELECT state,valid_until FROM merchant_draft_public147 WHERE draft_id=?",(draft_id,)).fetchone()
                if row:
                    if row["state"]!="active" or row["valid_until"]<today_br().isoformat():
                        conn.execute("UPDATE merchant_draft_public147 SET state='pending',valid_until='' WHERE draft_id=?",(draft_id,))
                else:conn.execute("INSERT INTO merchant_draft_public147(draft_id,state) VALUES(?,'pending')",(draft_id,))
            else:raise HTTPException(400,"Solicitação inválida.")
            conn.commit()
        finally:conn.close()
        return RedirectResponse(base+"/"+draft_id+"#assinatura",303,headers=headers)

    @app.get("/admin/mini-cardapios147")
    def admin_mini(request:Request):
        require_user(request,"admin");conn=db()
        try:
            rows=approval_queue(conn)
            return templates.TemplateResponse("merchant_mini_admin147.html",{"request":request,"rows":rows,"demo_rows":mini_demos.admin_rows(conn),"today":today_br().isoformat(),"annual_until":annual_validity(today_br()).isoformat(),"monthly_until":(today_br()+timedelta(days=30)).isoformat(),"showcase_categories":conn.execute("SELECT slug,name FROM categories WHERE active=1 ORDER BY name").fetchall()},headers=headers)
        finally:conn.close()

    @app.post("/admin/mini-cardapios147/{draft_id}")
    def admin_decision(request:Request,draft_id:str,action:str=Form(...),valid_until:str=Form(""),category_slug:str=Form("")):
        require_user(request,"admin");conn=db()
        try:
            if action in ("approve","approve_annual"):
                today=today_br()
                if action=="approve_annual":
                    # Explicit administrator confirmation; not a payment gateway event.
                    valid_until=annual_validity(today).isoformat()
                try:
                    day=date.fromisoformat(valid_until)
                    if day<today or day.isoformat()!=valid_until:raise ValueError()
                except ValueError:raise HTTPException(400,"Validade inválida.")
                row=conn.execute("SELECT d.id,d.plan_kind,p.valid_until FROM merchant_drafts143 d JOIN merchant_draft_public147 p ON p.draft_id=d.id JOIN merchant_draft_brand143 b ON b.draft_id=d.id JOIN professionals pro ON pro.user_id=d.owner_user_id JOIN users u ON u.id=d.owner_user_id WHERE d.id=? AND d.plan_kind IN ('simple','showcase') AND b.subscription_request=d.plan_kind AND p.state IN ('pending','active') AND pro.blocked=0 AND pro.admission_status='approved' AND u.is_active=1",(draft_id,)).fetchone()
                if not row:raise HTTPException(400,"Comércio não elegível.")
                if action=="approve_annual" and row["valid_until"]>valid_until:
                    valid_until=row["valid_until"]
                if row["plan_kind"]=="showcase":
                    if not conn.execute("SELECT 1 FROM categories WHERE active=1 AND slug=?",(category_slug,)).fetchone():raise HTTPException(400,"Selecione uma categoria ativa da vitrine.")
                    conn.execute("DELETE FROM merchant_draft_showcase151 WHERE draft_id=?",(draft_id,))
                    conn.execute("INSERT INTO merchant_draft_showcase151(draft_id,category_slug) VALUES(?,?)",(draft_id,category_slug))
                conn.execute("UPDATE merchant_draft_public147 SET state='active',valid_until=? WHERE draft_id=?",(valid_until,draft_id))
            elif action=="pause":conn.execute("UPDATE merchant_draft_public147 SET state='paused' WHERE draft_id=?",(draft_id,))
            else:raise HTTPException(400,"Ação inválida.")
            conn.commit()
        finally:conn.close()
        return RedirectResponse("/admin/mini-cardapios147",303,headers=headers)

    @app.post("/admin/mini-demonstracoes20261210/{draft_id}")
    def toggle_demo(request:Request,draft_id:str,action:str=Form(...)):
        require_user(request,"admin")
        if not mini_demos.find(draft_id) or action not in ("enable","disable"):raise HTTPException(400,"Demonstração inválida.")
        conn=db()
        try:
            mini_demos.set_enabled(conn,draft_id,action=="enable");conn.commit()
        finally:conn.close()
        return RedirectResponse("/admin/mini-cardapios147",303,headers=headers)

    @app.get("/mini/{draft_id}")
    def public_menu(request:Request,draft_id:str):
        conn=db()
        try:
            if mini_demos.find(draft_id):
                if not mini_demos.enabled(conn,draft_id):raise HTTPException(404,"Demonstração indisponível.")
                return templates.TemplateResponse("merchant_mini_preview147.html",{"request":request,**mini_demos.context(draft_id)},headers=headers)
            draft=public_shop(conn,draft_id)
            brand=conn.execute("SELECT * FROM merchant_draft_brand143 WHERE draft_id=?",(draft_id,)).fetchone()
            products=conn.execute("SELECT * FROM merchant_draft_products143 WHERE draft_id=? ORDER BY category,subcategory,created_at",(draft_id,)).fetchall()
            return templates.TemplateResponse("merchant_mini_preview147.html",{"request":request,"draft":draft,"brand":brand,"products":products,"is_public":True,"image_base":"/mini/"+draft_id},headers=headers)
        finally:conn.close()

    @app.get("/mini/{draft_id}/produto/{product_id}/foto")
    def public_product_photo(request:Request,draft_id:str,product_id:str):
        conn=db()
        try:
            if mini_demos.find(draft_id):
                if not mini_demos.enabled(conn,draft_id) or not re.fullmatch(r"[0-9]{1,2}",product_id):raise HTTPException(404)
                photo=mini_demos.svg(draft_id,"product",int(product_id))
                if not photo:raise HTTPException(404)
                return Response(photo,media_type="image/svg+xml",headers={**headers,"X-Content-Type-Options":"nosniff","Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'"})
            public_shop(conn,draft_id)
            row=conn.execute("SELECT f.jpeg_b64 FROM merchant_draft_photos143 f JOIN merchant_draft_products143 p ON p.id=f.product_id WHERE p.id=? AND p.draft_id=?",(product_id,draft_id)).fetchone()
            if not row:raise HTTPException(404)
            return Response(base64.b64decode(row["jpeg_b64"]),media_type="image/jpeg",headers=headers)
        finally:conn.close()

    @app.get("/mini/{draft_id}/identidade/{kind}")
    def public_brand_photo(request:Request,draft_id:str,kind:str):
        if kind not in ("logo","cover"):raise HTTPException(404)
        conn=db()
        try:
            if mini_demos.find(draft_id):
                if not mini_demos.enabled(conn,draft_id):raise HTTPException(404)
                return Response(mini_demos.svg(draft_id,kind),media_type="image/svg+xml",headers={**headers,"X-Content-Type-Options":"nosniff","Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'"})
            public_shop(conn,draft_id)
            row=conn.execute("SELECT * FROM merchant_draft_brand143 WHERE draft_id=?",(draft_id,)).fetchone()
            value=row[kind+"_b64"] if row else ""
            if not value:raise HTTPException(404)
            return Response(base64.b64decode(value),media_type="image/jpeg",headers=headers)
        finally:conn.close()

    @app.post(base+"/{draft_id}/perfil")
    def profile(request:Request,draft_id:str,name:str=Form(...),phone:str=Form(...),display_mode:str=Form(...),description:str=Form(""),plan_kind:str=Form("simple")):
        plan_kind=validate_plan(plan_kind)
        owner=uid(request); number=g["normalize_phone"](phone); clean=name.strip()[:120]
        if not number or not clean or display_mode not in ("profile","gallery","catalog"):raise HTTPException(400,"Dados inválidos.")
        conn=db()
        try:
            previous=owned(conn,owner,draft_id)
            if previous["plan_kind"]!=plan_kind:
                conn.execute("DELETE FROM merchant_draft_showcase151 WHERE draft_id=?",(draft_id,))
                conn.execute("UPDATE merchant_draft_public147 SET state='paused',valid_until='' WHERE draft_id=?",(draft_id,))
                conn.execute("UPDATE merchant_draft_brand143 SET subscription_request='' WHERE draft_id=?",(draft_id,))
            conn.execute("UPDATE merchant_drafts143 SET name=?,phone=?,display_mode=?,description=?,plan_kind=? WHERE id=? AND owner_user_id=?",(clean,"55"+number,display_mode,description.strip()[:1200],plan_kind,draft_id,owner));conn.commit()
        finally:conn.close()
        return RedirectResponse(base+"/"+draft_id,303,headers=headers)

    @app.get(base+"/{draft_id}/produto/{product_id}/foto")
    def get_photo(request:Request,draft_id:str,product_id:str):
        owner=uid(request);conn=db()
        try:
            product_owned(conn,owner,draft_id,product_id)
            row=conn.execute("SELECT jpeg_b64 FROM merchant_draft_photos143 WHERE product_id=?",(product_id,)).fetchone()
            if not row:raise HTTPException(404,"Foto não encontrada.")
            return Response(base64.b64decode(row["jpeg_b64"]),media_type="image/jpeg",headers={**headers,"X-Content-Type-Options":"nosniff"})
        finally:conn.close()

    @app.post(base+"/{draft_id}/produto")
    def save(request:Request,draft_id:str,name:str=Form(...),value:str=Form(...),unit:str=Form("unit"),category:str=Form("Geral"),subcategory:str=Form(""),description:str=Form(""),product_id:str=Form(""),photo:UploadFile|None=File(None),remove_photo:int=Form(0)):
        owner=uid(request);clean=name.strip()[:140];cents=price(value)
        if not clean or unit not in ("unit","kg"):raise HTTPException(400,"Nome ou unidade inválida.")
        conn=db()
        try:
            draft=owned(conn,owner,draft_id)
            old=product_owned(conn,owner,draft_id,product_id) if product_id else None
            encoded=encode_photo(photo.file.read(MAX_PHOTO_BYTES+1)) if photo and photo.filename else None
            image="private-jpeg" if encoded else ("" if remove_photo else (old["image_filename"] if old else ""))
            product_id=product_id if old else secrets.token_urlsafe(18)
            args=(clean,cents,unit,category.strip()[:80] or "Geral",subcategory.strip()[:80],description.strip()[:4000],image)
            if old:
                conn.execute("UPDATE merchant_draft_products143 SET name=?,price_cents=?,unit=?,category=?,subcategory=?,description=?,image_filename=? WHERE id=? AND draft_id=?",(*args,product_id,draft_id))
            else:
                conn.execute("INSERT INTO merchant_draft_products143(id,draft_id,name,price_cents,unit,category,subcategory,description,image_filename,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(product_id,draft_id,*args,g["now_iso"]()))
            if encoded:
                conn.execute("DELETE FROM merchant_draft_photos143 WHERE product_id=?",(product_id,))
                conn.execute("INSERT INTO merchant_draft_photos143(product_id,jpeg_b64) VALUES(?,?)",(product_id,encoded))
            elif remove_photo:
                conn.execute("DELETE FROM merchant_draft_photos143 WHERE product_id=?",(product_id,))
            conn.commit()
        finally:conn.close()
        return RedirectResponse(base+"/"+draft_id,303,headers=headers)

    @app.post(base+"/{draft_id}/produto/{product_id}/excluir")
    def remove(request:Request,draft_id:str,product_id:str):
        owner=uid(request);conn=db()
        try:
            product_owned(conn,owner,draft_id,product_id)
            conn.execute("DELETE FROM merchant_draft_products143 WHERE id=? AND draft_id=?",(product_id,draft_id));conn.commit()
        finally:conn.close()
        return RedirectResponse(base+"/"+draft_id,303,headers=headers)
