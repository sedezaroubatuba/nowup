"""Opt-in simple WhatsApp storefront; existing catalog and order data stay intact."""
import re
from decimal import Decimal
from fastapi import Form, File, UploadFile, HTTPException, Request
import nowup_subcategories261
from fastapi.responses import RedirectResponse

def storefront(request, conn, pro, templates, shop_status, number):
    try:
        rows=conn.execute("""SELECT pr.* FROM products pr WHERE pr.professional_id=? AND pr.available=1
            AND pr.is_group_header260=0 AND
            (NOT EXISTS(SELECT 1 FROM product_categories pc WHERE pc.professional_id=pr.professional_id AND lower(pc.name)=lower(pr.category))
            OR EXISTS(SELECT 1 FROM product_categories pc WHERE pc.professional_id=pr.professional_id AND lower(pc.name)=lower(pr.category) AND pc.active=1))
            ORDER BY pr.category,pr.sort_order,pr.id""",(pro["id"],)).fetchall()
        photos=conn.execute("SELECT * FROM photos WHERE professional_id=? ORDER BY id DESC LIMIT 15",(pro["id"],)).fetchall()
        subcats={r["id"]:r["name"] for r in nowup_subcategories261.public_rows(conn,pro["id"])}
        items=[{"id":r["id"],"name":r["name"],"description":r["description"],"category":r["category"] or "Geral","image":r["image_filename"],"price":r["price_cents"],"unit":r["simple_unit144"],"subcategory":subcats.get(r["subcategory_id261"],""),"max":max(1,min(99,r["max_quantity"] or 99))} for r in rows]
        return templates.TemplateResponse("simple_whatsapp144.html",{"request":request,"pro":pro,"items":items,"photos":photos,"status":shop_status(pro),"phone":number(pro["whatsapp"]) or ""})
    finally: conn.close()

def merchant_panel(request,conn,pro,templates):
    try:
        products=conn.execute("SELECT * FROM products WHERE professional_id=? AND is_group_header260=0 ORDER BY category,id DESC",(pro["id"],)).fetchall()
        categories=conn.execute("SELECT * FROM product_categories WHERE professional_id=? AND active=1 ORDER BY sort_order,id",(pro["id"],)).fetchall()
        subcategories=nowup_subcategories261.public_rows(conn,pro["id"])
        photos=conn.execute("SELECT * FROM photos WHERE professional_id=? ORDER BY id DESC LIMIT 15",(pro["id"],)).fetchall()
        return templates.TemplateResponse("simple_panel144.html",{"request":request,"pro":pro,"products":products,"categories":categories,"subcategories":subcategories,"photos":photos})
    finally: conn.close()

def register(app, db, require_user, number, save_image, now_iso):
    def owner(request,conn):
        user=require_user(request,"professional")
        pro=conn.execute("SELECT * FROM professionals WHERE user_id=?",(user["id"],)).fetchone()
        if not pro or not pro["simple_whatsapp144"] or not pro["is_premium"] or pro["plan_active"] not in ("cardapio","ambos"):
            raise HTTPException(403,"Catálogo simples necessário.")
        return pro

    @app.post("/painel/catalogo-simples/exibicao")
    def display(request:Request, display_mode:str=Form(...)):
        if display_mode not in ("profile","gallery","catalog"):raise HTTPException(400,"Modo inválido.")
        conn=db()
        try:
            p=owner(request,conn)
            conn.execute("UPDATE professionals SET simple_display144=? WHERE id=?",(display_mode,p["id"]))
            conn.commit()
        finally:conn.close()
        return RedirectResponse("/painel",303)

    @app.post("/painel/catalogo-simples/produto")
    def save(request:Request, product_id:int=Form(0), name:str=Form(...), price:str=Form(...), description:str=Form(""), category:str=Form("Geral"), subcategory_id261:int=Form(0), unit:str=Form("unit"), photo:UploadFile|None=File(None)):
        clean=name.strip()[:140]
        raw=price.strip().replace(",",".")
        if not clean or not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,2})?",raw) or unit not in ("unit","kg"):
            raise HTTPException(400,"Confira nome, preço e unidade.")
        cents=int(Decimal(raw)*100)
        if cents<=0:raise HTTPException(400,"Preço deve ser maior que zero.")
        conn=db()
        try:
            p=owner(request,conn); pid=p["id"]
            cat=category.strip()[:80] or "Geral"
            if cat!="Geral" and not conn.execute("SELECT 1 FROM product_categories WHERE professional_id=? AND name=? AND active=1",(pid,cat)).fetchone():
                raise HTTPException(400,"Categoria inválida.")
            sub=nowup_subcategories261.valid_selection(conn,pid,cat,subcategory_id261)
            old=None
            if product_id:
                old=conn.execute("SELECT * FROM products WHERE id=? AND professional_id=? AND is_group_header260=0",(product_id,pid)).fetchone()
                if not old:raise HTTPException(404)
            image=save_image(photo) if photo and photo.filename else (old["image_filename"] if old else "")
            stamp=now_iso()
            if old:
                conn.execute("UPDATE products SET name=?,description=?,category=?,price_cents=?,simple_unit144=?,subcategory_id261=?,image_filename=?,updated_at=? WHERE id=? AND professional_id=?",(clean,description.strip()[:4000],cat,cents,unit,sub,image,stamp,product_id,pid))
            else:
                conn.execute("INSERT INTO products(professional_id,name,description,category,price_cents,simple_unit144,subcategory_id261,image_filename,available,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,1,?,?)",(pid,clean,description.strip()[:4000],cat,cents,unit,sub,image,stamp,stamp))
            conn.commit()
        finally:conn.close()
        return RedirectResponse("/painel",303)

    @app.post("/painel/catalogo-simples/modo")
    def mode(request:Request, enabled:int=Form(...)):
        if enabled not in (0,1): raise HTTPException(400)
        user=require_user(request,"professional")
        conn=db()
        try:
            pro=conn.execute("SELECT * FROM professionals WHERE user_id=?",(user["id"],)).fetchone()
            if not pro or not pro["is_premium"] or pro["plan_active"] not in ("cardapio","ambos") or pro["offer_mode"] not in ("menu","catalog"):
                raise HTTPException(403,"Plano de catálogo necessário.")
            if enabled and not number(pro["whatsapp"]):
                raise HTTPException(400,"Configure um WhatsApp válido antes de ativar.")
            conn.execute("UPDATE professionals SET simple_whatsapp144=? WHERE id=? AND user_id=?",(enabled,pro["id"],user["id"]))
            conn.commit()
        finally: conn.close()
        return RedirectResponse("/painel",303)
