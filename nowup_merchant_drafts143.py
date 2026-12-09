"""Private secondary merchant drafts, deliberately isolated from live professionals/orders.
No publication, checkout, billing, claim or ownership transfer in this pilot.
"""
import re
import secrets
import base64
from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError
from decimal import Decimal
from datetime import date, datetime
from zoneinfo import ZoneInfo
from fastapi import Request, Form, File, UploadFile, HTTPException
from fastapi.responses import RedirectResponse, Response

PLAN_TYPES = ('simple', 'showcase', 'complete')
PLAN_LABELS = {'simple':'Cardápio Simples Lojista', 'showcase':'Cardápio Simples + Vitrine', 'complete':'NowUp Completo'}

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
    conn.execute("CREATE INDEX IF NOT EXISTS idx_merchant_draft_sales143_day ON merchant_draft_sales143(draft_id,sale_day)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_merchant_drafts143_owner ON merchant_drafts143(owner_user_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_merchant_draft_products143_draft ON merchant_draft_products143(draft_id)")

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

def sales_month(raw):
    try:
        if not re.fullmatch(r"\d{4}-\d{2}", raw):raise ValueError()
        date.fromisoformat(raw+"-01")
        return raw
    except ValueError:raise HTTPException(400,"Mês inválido.")

def daily_sales(conn, draft_id, month):
    month=sales_month(month)
    return conn.execute("SELECT sale_day,COUNT(*) AS count,SUM(amount_cents) AS total FROM merchant_draft_sales143 WHERE draft_id=? AND sale_day>=? AND sale_day<=? GROUP BY sale_day ORDER BY sale_day DESC",(draft_id,month+"-01",month+"-31")).fetchall()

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
            rows=conn.execute("SELECT * FROM merchant_drafts143 WHERE owner_user_id=? ORDER BY created_at DESC",(owner,)).fetchall()
            return templates.TemplateResponse("merchant_drafts143.html",{"request":request,"primary":principal,"drafts":rows,"plan_labels":PLAN_LABELS},headers=headers)
        finally:conn.close()

    @app.post(base)
    def create(request:Request,name:str=Form(...),phone:str=Form(...),display_mode:str=Form("catalog"),plan_kind:str=Form("simple")):
        plan_kind=validate_plan(plan_kind)
        owner=uid(request); clean=name.strip()[:120]; number=g["normalize_phone"](phone)
        if not clean or not number or display_mode not in ("profile","gallery","catalog"):raise HTTPException(400,"Informe nome, WhatsApp e modo válidos.")
        conn=db()
        try:
            if not conn.execute("SELECT 1 FROM professionals WHERE user_id=?",(owner,)).fetchone():raise HTTPException(403)
            draft_id=secrets.token_urlsafe(18)
            conn.execute("INSERT INTO merchant_drafts143(id,owner_user_id,name,phone,display_mode,plan_kind,created_at) VALUES(?,?,?,?,?,?,?)",(draft_id,owner,clean,"55"+number,display_mode,plan_kind,g["now_iso"]()))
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
            ctx={"request":request,"draft":draft,"products":products,"brand":brand,"preview":bool(preview),"plan_labels":PLAN_LABELS,"month":selected,"today":today_br().isoformat(),"report":report,"total":sum(r["total"] for r in report),"count":sum(r["count"] for r in report)}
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

    @app.post(base+"/{draft_id}/perfil")
    def profile(request:Request,draft_id:str,name:str=Form(...),phone:str=Form(...),display_mode:str=Form(...),description:str=Form(""),plan_kind:str=Form("simple")):
        plan_kind=validate_plan(plan_kind)
        owner=uid(request); number=g["normalize_phone"](phone); clean=name.strip()[:120]
        if not number or not clean or display_mode not in ("profile","gallery","catalog"):raise HTTPException(400,"Dados inválidos.")
        conn=db()
        try:
            owned(conn,owner,draft_id)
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
