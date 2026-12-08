import os, re, sqlite3, hmac, hashlib, secrets
from datetime import datetime, timezone, timedelta
from pathlib import Path
from fastapi import APIRouter, Request, Form, HTTPException
from fastapi.responses import RedirectResponse
from nowup_templates308 import Jinja2Templates
from mailing import send_email, configured as email_configured

BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("NOWUP_DB", BASE / "data" / "nowup.db"))
router = APIRouter()
templates = Jinja2Templates(directory=str(BASE / "templates"))

def db():
    from nowup_database239 import connect
    return connect(DB_PATH)

def require_admin(request: Request):
    token=request.cookies.get("nowup_session")
    if not token:
        raise HTTPException(401,"Faça login novamente")
    conn=db()
    from nowup_security import session_user
    row=session_user(conn,token)
    conn.close()
    if not row or row["role"]!="admin":
        raise HTTPException(403,"Acesso administrativo necessário")
    return row

@router.post("/admin/aparencia")
def save_appearance(
    request: Request,
    brand_name: str=Form("NowUp"),
    primary_color: str=Form("#2457e6"),
    accent_color: str=Form("#ff8a32"),
    theme_name: str=Form("personalizado"),
    font_family: str=Form("Inter"),
    hero_title: str=Form("Encontre quem resolve."),
    hero_subtitle: str=Form(""),
    public_email: str=Form(""),
    support_whatsapp: str=Form("")
):
    require_admin(request)
    themes={
      "oceanico":("#075BD8","#FF6A00"),"royal":("#243BFF","#8B5CF6"),"turquesa":("#007F8B","#20C997"),"esmeralda":("#087F5B","#F59F00"),"floresta":("#245C3A","#A3E635"),
      "por-do-sol":("#C2410C","#FBBF24"),"coral":("#E84855","#FF8A5B"),"rubi":("#B42318","#F04438"),"vinho":("#7F1D3F","#D946EF"),"uva":("#6D28D9","#EC4899"),
      "lavanda":("#7C3AED","#A78BFA"),"noturno":("#08131F","#08BCEB"),"grafite":("#263238","#00B8A9"),"preto-dourado":("#171717","#D4A017"),"cafe":("#6F4E37","#D97706"),
      "areia":("#9A6700","#F2C14E"),"azul-petroleo":("#164E63","#06B6D4"),"ceu":("#0284C7","#22D3EE"),"brasil":("#08783E","#F7C600"),"neon":("#312E81","#22C55E")}
    if theme_name in themes:
        primary_color,accent_color=themes[theme_name]
    else:
        theme_name="personalizado"
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}",primary_color):
        primary_color="#2457e6"
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}",accent_color):
        accent_color="#ff8a32"
    allowed_fonts={"Inter","Arial","Georgia","Trebuchet MS","Verdana"}
    if font_family not in allowed_fonts:
        font_family="Inter"
    data={
      "brand_name":brand_name.strip()[:40] or "NowUp",
      "primary_color":primary_color,
      "accent_color":accent_color,
      "theme_name":theme_name,
      "font_family":font_family,
      "hero_title":hero_title.strip()[:120] or "Encontre quem resolve.",
      "hero_subtitle":hero_subtitle.strip()[:320],
      "public_email":public_email.strip()[:160],
      "support_whatsapp":support_whatsapp.strip()[:30]
    }
    conn=db()
    for key,value in data.items():
        conn.execute("INSERT INTO site_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,value))
    conn.commit(); conn.close()
    return RedirectResponse("/admin#aparencia",303)

@router.post("/admin/perfil")
def save_admin_profile(request: Request, name: str=Form(...)):
    admin=require_admin(request)
    clean=name.strip()[:100]
    if not clean:
        return RedirectResponse("/admin#perfil",303)
    conn=db(); conn.execute("UPDATE users SET name=? WHERE id=?",(clean,admin["id"])); conn.commit(); conn.close()
    return RedirectResponse("/admin#perfil",303)


def verify_password(password: str, stored: str):
    try:
        salt,digest=stored.split("$",1)
        calc=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),240_000).hex()
        return hmac.compare_digest(calc,digest)
    except Exception:
        return False

def create_secure_session(uid: int, dest: str, admin: bool=False, remember: bool=True, cookie_name: str='nowup_session'):
    token=secrets.token_urlsafe(32)
    ttl=timedelta(minutes=30) if admin else (timedelta(days=30) if remember else timedelta(hours=12))
    expires=(datetime.now(timezone.utc)+ttl).isoformat()
    conn=db()
    if admin:
        conn.execute("INSERT INTO sessions(token,user_id,expires_at) VALUES(?,?,?)",(token,uid,expires))
    else:
        absolute=(datetime.now(timezone.utc)+timedelta(days=90)).isoformat() if remember else expires
        conn.execute("INSERT INTO sessions(token,user_id,expires_at,absolute_expires_at238) VALUES(?,?,?,?)",(token,uid,expires,absolute))
    conn.commit(); conn.close()
    resp=RedirectResponse(dest,303)
    kwargs={"httponly":True,"samesite":"lax","secure":os.getenv("NOWUP_HTTPS","0")=="1"}
    if not admin and remember:
        kwargs["max_age"]=int(ttl.total_seconds())
    resp.set_cookie(cookie_name,token,**kwargs)
    return resp

@router.post("/entrar")
def secure_login(request: Request, email: str=Form(...),password: str=Form(...),tipo: str=Form(""),remember_access: str=Form(""),remember_choice: str=Form("")):
    from nowup_app_origins import app_role
    role = app_role(request)
    if role == 'professional' and tipo != 'profissional':
        return RedirectResponse('/entrar?tipo=profissional&erro=perfil',303)
    if role == 'customer' and tipo not in ('', 'cliente'):
        return RedirectResponse('/entrar?tipo=cliente&erro=perfil',303)
    remember = remember_access == "1" or remember_choice != "1"
    # The generic public login is customer-only; management must be explicit.
    if not tipo:
        tipo = "cliente"
    if tipo not in ("cliente", "profissional", "admin", "cms"):
        return RedirectResponse("/entrar?tipo=cliente&erro=perfil",303)
    from nowup_auth247 import check as limit247
    limit247(db,request,email)
    if len(password)>128:return RedirectResponse("/entrar?erro=1",303)
    normalized=email.strip().lower()
    conn=db(); u=conn.execute("SELECT * FROM users WHERE email=? AND is_active=1",(normalized,)).fetchone(); conn.close()
    if u and 'customer_store345' in u.keys() and u['customer_store345']:
        u=None
    suffix=f"&tipo={tipo}" if tipo in ("cliente","profissional","admin") else ""
    from nowup_auth247 import password_matches404
    if not password_matches404(password,u["password_hash"] if u else None,verify_password):
        return RedirectResponse(f"/entrar?erro=1{suffix}",303)
    if u["role"]!="admin" and "email_verified" in u.keys() and not u["email_verified"]:
        return RedirectResponse(f"/entrar?erro=verificacao{suffix}",303)
    expected={"admin":"admin","profissional":"professional","cliente":"customer","cms":"cms"}[tipo]
    if expected and u["role"]!=expected:
        return RedirectResponse(f"/entrar?tipo={tipo}&erro=perfil",303)
    if u["role"]=="admin":
        # O código enviado por e-mail é obrigatório em todo acesso ADM.
        if not email_configured():
            return RedirectResponse("/entrar?tipo=admin&erro=2fa",303)
        challenge=secrets.token_urlsafe(32); code=f"{secrets.randbelow(1_000_000):06d}"; expires=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()
        conn=db(); conn.execute("CREATE TABLE IF NOT EXISTS admin_login_codes(challenge TEXT PRIMARY KEY,user_id INTEGER NOT NULL,code_hash TEXT NOT NULL,expires_at TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0)")
        code_hash=hashlib.sha256(code.encode()).hexdigest(); conn.execute("DELETE FROM admin_login_codes WHERE user_id=? OR expires_at<=?",(u["id"],datetime.now(timezone.utc).isoformat())); conn.execute("INSERT INTO admin_login_codes(challenge,user_id,code_hash,expires_at) VALUES(?,?,?,?)",(challenge,u["id"],code_hash,expires)); conn.commit(); conn.close()
        html=f"<div style='font-family:Arial,sans-serif'><h2>Código de acesso administrativo NowUp</h2><p>Seu código é:</p><p style='font-size:32px;font-weight:bold;letter-spacing:8px'>{code}</p><p>Ele expira em 10 minutos. Se não foi você, altere sua senha.</p></div>"
        if not send_email(u["email"],u["name"],"Código de acesso administrativo NowUp",html):
            conn=db(); conn.execute("DELETE FROM admin_login_codes WHERE challenge=?",(challenge,)); conn.commit(); conn.close(); return RedirectResponse("/entrar?tipo=admin&erro=2fa",303)
        resp=RedirectResponse("/admin/codigo",303); resp.set_cookie("nowup_admin_challenge",challenge,max_age=600,httponly=True,samesite="lax",secure=os.getenv("NOWUP_HTTPS","0")=="1"); return resp
    if u["role"]=="professional":
        # The WhatsApp token only identifies the destination. Ownership is
        # checked after password authentication; possession never grants login.
        order_token=request.cookies.get('nowup_merchant_order398','')
        dest='/painel'
        if order_token and len(order_token)<=120:
            conn=db()
            try:
                owned=conn.execute('SELECT o.id FROM orders o JOIN professionals p ON p.id=o.professional_id WHERE o.tracking_token=? AND p.user_id=?',(order_token,u['id'])).fetchone()
                if owned:dest='/pedido/'+order_token+'?lojista=1'
            finally:conn.close()
        from nowup_storeaccounts345 import MERCHANT_SESSION_COOKIE
        response=create_secure_session(u["id"],dest,remember=remember,cookie_name=MERCHANT_SESSION_COOKIE)
        response.delete_cookie('nowup_merchant_order398',path='/')
        return response
    return create_secure_session(u["id"],"/",remember=remember)

@router.get("/admin/codigo")
def admin_code_page(request: Request):
    if not request.cookies.get("nowup_admin_challenge"):
        return RedirectResponse("/entrar?tipo=admin",303)
    return templates.TemplateResponse("admin_code.html",{"request":request})

@router.post("/admin/codigo")
def admin_code_verify(request: Request, code:str=Form(...)):
    challenge=request.cookies.get("nowup_admin_challenge")
    if not challenge: return RedirectResponse("/entrar?tipo=admin",303)
    conn=db(); conn.execute("BEGIN IMMEDIATE"); row=conn.execute("SELECT c.* FROM admin_login_codes c JOIN users u ON u.id=c.user_id WHERE c.challenge=? AND u.role='admin' AND u.is_active=1",(challenge,)).fetchone()
    if not row or row["expires_at"]<=datetime.now(timezone.utc).isoformat() or row["attempts"]>=5:
        if row: conn.execute("DELETE FROM admin_login_codes WHERE challenge=?",(challenge,)); conn.commit()
        conn.close(); resp=RedirectResponse("/entrar?tipo=admin&erro=2fa_expirado",303); resp.delete_cookie("nowup_admin_challenge"); return resp
    valid=hmac.compare_digest(hashlib.sha256(code.strip().encode()).hexdigest(),row["code_hash"])
    if not valid:
        conn.execute("UPDATE admin_login_codes SET attempts=attempts+1 WHERE challenge=?",(challenge,)); conn.commit(); conn.close(); return RedirectResponse("/admin/codigo?erro=1",303)
    uid=row["user_id"]
    editorial=conn.execute("SELECT cms_role FROM cms_permissions WHERE user_id=?",(uid,)).fetchone()
    destination="/admin/cms" if editorial and editorial["cms_role"]!="admin" else "/admin"
    conn.execute("DELETE FROM admin_login_codes WHERE challenge=?",(challenge,)); conn.commit(); conn.close(); resp=create_secure_session(uid,destination,admin=True); resp.delete_cookie("nowup_admin_challenge"); return resp

@router.get("/admin/entrar")
def force_admin_login(request: Request):
    # A link/prefetch must never revoke a live login. Explicit logout is POST /sair.
    return RedirectResponse("/entrar?tipo=admin",303)

