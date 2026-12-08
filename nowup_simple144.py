"""Opt-in simple WhatsApp storefront; existing catalog and order data stay intact."""
from fastapi import Form, HTTPException, Request
from fastapi.responses import RedirectResponse

def storefront(request, conn, pro, templates, shop_status, number):
    try:
        rows=conn.execute("""SELECT pr.* FROM products pr WHERE pr.professional_id=? AND pr.available=1
            AND pr.is_group_header260=0 AND
            (NOT EXISTS(SELECT 1 FROM product_categories pc WHERE pc.professional_id=pr.professional_id AND lower(pc.name)=lower(pr.category))
            OR EXISTS(SELECT 1 FROM product_categories pc WHERE pc.professional_id=pr.professional_id AND lower(pc.name)=lower(pr.category) AND pc.active=1))
            ORDER BY pr.category,pr.sort_order,pr.id""",(pro["id"],)).fetchall()
        photos=conn.execute("SELECT * FROM photos WHERE professional_id=? ORDER BY id DESC",(pro["id"],)).fetchall()
        items=[{"id":r["id"],"name":r["name"],"description":r["description"],"category":r["category"] or "Geral","image":r["image_filename"],"price":r["price_cents"],"max":max(1,min(99,r["max_quantity"] or 99))} for r in rows]
        return templates.TemplateResponse("simple_whatsapp144.html",{"request":request,"pro":pro,"items":items,"photos":photos,"status":shop_status(pro),"phone":number(pro["whatsapp"]) or ""})
    finally: conn.close()

def register(app, db, require_user, number):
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
