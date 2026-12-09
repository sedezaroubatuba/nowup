"""Private secondary merchant drafts, deliberately isolated from live professionals/orders.
No publication, checkout, billing, claim or ownership transfer in this pilot.
"""
import re
import secrets
from decimal import Decimal
from fastapi import Request, Form, File, UploadFile, HTTPException
from fastapi.responses import RedirectResponse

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
    def editor(request:Request,draft_id:str,preview:int=0):
        owner=uid(request);conn=db()
        try:
            draft=owned(conn,owner,draft_id)
            products=conn.execute("SELECT * FROM merchant_draft_products143 WHERE draft_id=? ORDER BY category,subcategory,created_at",(draft_id,)).fetchall()
            return templates.TemplateResponse("merchant_draft_editor143.html",{"request":request,"draft":draft,"products":products,"preview":bool(preview),"plan_labels":PLAN_LABELS},headers=headers)
        finally:conn.close()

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

    @app.post(base+"/{draft_id}/produto")
    def save(request:Request,draft_id:str,name:str=Form(...),value:str=Form(...),unit:str=Form("unit"),category:str=Form("Geral"),subcategory:str=Form(""),description:str=Form(""),product_id:str=Form(""),photo:UploadFile|None=File(None)):
        owner=uid(request);clean=name.strip()[:140];cents=price(value)
        if not clean or unit not in ("unit","kg"):raise HTTPException(400,"Nome ou unidade inválida.")
        conn=db()
        try:
            draft=owned(conn,owner,draft_id)
            old=product_owned(conn,owner,draft_id,product_id) if product_id else None
            # Draft-only images are not uploaded to the public uploads directory.
            # The photo field is omitted from this pilot until private storage is available.
            if photo and photo.filename:raise HTTPException(400,"Fotos privadas ainda não estão habilitadas.")
            image=old["image_filename"] if old else ""
            args=(clean,cents,unit,category.strip()[:80] or "Geral",subcategory.strip()[:80],description.strip()[:4000],image)
            if old:
                conn.execute("UPDATE merchant_draft_products143 SET name=?,price_cents=?,unit=?,category=?,subcategory=?,description=?,image_filename=? WHERE id=? AND draft_id=?",(*args,product_id,draft_id))
            else:
                conn.execute("INSERT INTO merchant_draft_products143(id,draft_id,name,price_cents,unit,category,subcategory,description,image_filename,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(secrets.token_urlsafe(18),draft_id,*args,g["now_iso"]()))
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
