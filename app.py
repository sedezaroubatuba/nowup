from __future__ import annotations
from fastapi import Depends
from nowup_checkout_security422 import checkout_fields, check_store, initial_status
import nowup_storeapp257
import nowup_storeapp256
import nowup_marketing309
import nowup_neighborhoods267
from nowup_combos303 import attach_prices, current_price, combo_kind
import nowup_categories230
import nowup_subcategories448
import nowup_groups260
import nowup_vitrine473
import nowup_marketplace532
import nowup_ingredients320
import nowup_included195
from nowup_custom192 import parse_config, save_config, charge_options, validate_customization, bind_combo_products
import html
import os, re, io, hmac, hashlib, secrets, sqlite3, unicodedata, json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from typing import Optional
from urllib.parse import quote, urlparse
from urllib.request import Request as URLRequest, urlopen
from urllib.error import HTTPError, URLError

from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from nowup_hardening308 import PublicFiles, save_photo, retire_photos, log_storage, RequestLimit308
from nowup_templates308 import Jinja2Templates
from PIL import Image, ImageOps
from email_validator import validate_email, EmailNotValidError
from admin_customization import router as admin_customization_router
from mailing import send_verification, send_email
from email_verification import router as email_verification_router
from cms import router as cms_router, init_cms_db

BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("NOWUP_DB", BASE / "data" / "nowup.db"))
UPLOAD_DIR = Path(os.getenv("NOWUP_UPLOAD_DIR", BASE / "uploads"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
# Login persistente: até 30 dias sem renovar e limite absoluto de 90 dias.
# Revogação, logout e inativação continuam sendo validados no servidor.
SESSION_DAYS = 30
SESSION_ABSOLUTE_DAYS238 = 90
MAX_PHOTOS = 10
MAX_UPLOAD = 5 * 1024 * 1024
ADMIN_SESSION_MINUTES = 30

from nowup_hardening308 import protect_access_logs348
protect_access_logs348()

app = FastAPI(title="NowUp", version="1.0.0", docs_url=None, redoc_url=None, openapi_url=None)
from nowup_seo447 import install as install_seo447
install_seo447(app)
app.add_middleware(RequestLimit308)
from nowup_feedback270 import install as install_feedback270
install_feedback270(app)
app.include_router(admin_customization_router)
app.include_router(email_verification_router)
app.include_router(cms_router)
app.mount("/static", PublicFiles(directory=BASE / "static"), name="static")
app.mount("/uploads", PublicFiles(directory=UPLOAD_DIR, images_only=True), name="uploads")
from nowup_combo_pack305 import read_pack
templates = Jinja2Templates(directory=str(BASE / "templates"))
templates.env.filters["combo_pack305"]=read_pack
from nowup_pix import payment as pix_payment
templates.env.globals["pix_payment"]=pix_payment
templates.env.globals["current_price348"]=current_price
from nowup_order_layout347 import local_time, note_lines
templates.env.filters["order_datetime347"]=local_time
templates.env.filters["order_notes347"]=note_lines
templates.env.globals["delivery_neighborhoods267"]=nowup_neighborhoods267.names
templates.env.globals["canonical_neighborhood267"]=nowup_neighborhoods267.canonical
templates.env.globals["category_icon230"] = nowup_categories230.icon
templates.env.globals["category_key230"] = nowup_categories230.validate_key

@app.middleware("http")
async def security_headers_and_csrf(request: Request, call_next):
    from nowup_runtime238 import mutation_origin_allowed
    if not mutation_origin_allowed(request):
        return JSONResponse({"detail":"Origem da requisição não confirmada. Atualize a página e tente novamente."},status_code=403)
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers.setdefault("Referrer-Policy","strict-origin-when-cross-origin")
    response.headers["Content-Security-Policy"]="base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'"
    if request.url.scheme=="https" or os.getenv("NOWUP_HTTPS")=="1":response.headers["Strict-Transport-Security"]="max-age=31536000"
    if request.url.path in ("/entrar","/admin/codigo","/redefinir-senha","/recuperar-senha"):
        response.headers["Referrer-Policy"]="same-origin"
    response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=(self)"
    if ('text/html' in response.headers.get('content-type','') or
            request.url.path.startswith(('/api/','/admin','/painel','/cliente','/pedido/'))):
        response.headers['Cache-Control']='private, no-store'
        vary=response.headers.get('Vary','')
        if 'cookie' not in {v.strip().lower() for v in vary.split(',')}:
            response.headers['Vary']=(vary+', Cookie').lstrip(', ')
    return response



# Renova o acesso de clientes e profissionais ao retornarem ao site.
# Reutiliza o token existente e não recria sessões encerradas ou revogadas.
@app.middleware("http")
async def renew_saved_login(request: Request, call_next):
    response = await call_next(request)
    if (request.method != "GET" or response.status_code != 200
            or "text/html" not in response.headers.get("content-type", "")):
        return response
    from nowup_storeaccounts345 import identity
    token,scope345,cookie345,path345=identity(globals(),request)
    if not token or any(item.startswith(cookie345+"=") for item in response.headers.getlist("set-cookie")):
        return response
    from nowup_runtime238 import renew_session
    from starlette.concurrency import run_in_threadpool
    max_age = await run_in_threadpool(renew_session, db, token, SESSION_DAYS, None, scope345)
    if max_age:
        response.set_cookie(cookie345, token, max_age=max_age,
            httponly=True, samesite="lax", path=path345,
            secure=request.url.scheme == "https" or os.getenv("NOWUP_HTTPS", "0") == "1")
    return response


@app.middleware("http")
async def redirect_legacy_domain(request: Request, call_next):
    # Keep existing store links working under the public domain.
    # Mutations stay on their original origin to preserve CSRF and session checks.
    if (request.url.hostname == "nowup-i9n4.onrender.com"
            and request.method in ("GET", "HEAD")
            and request.url.path not in ("/health", "/healthz", "/ready", "/readyz")):
        target = request.url.replace(scheme="https", netloc="nowupbrasil.com")
        return RedirectResponse(str(target), status_code=307,
                                headers={"Cache-Control": "no-store"})
    return await call_next(request)


@app.exception_handler(sqlite3.OperationalError)
async def database_unavailable(request: Request, exc):
    import logging
    logging.exception("NowUp database operation failed", exc_info=exc)
    return JSONResponse({"detail":"O serviço está temporariamente indisponível. Tente novamente em instantes."},status_code=503,headers={"Retry-After":"5","Cache-Control":"no-store"})


def now_iso():
    return datetime.now(timezone.utc).isoformat()

SAO_PAULO_TZ = ZoneInfo("America/Sao_Paulo")
DAYS = ["segunda","terca","quarta","quinta","sexta","sabado","domingo"]
DAY_LABELS = {"segunda":"Segunda", "terca":"Terça", "quarta":"Quarta", "quinta":"Quinta", "sexta":"Sexta", "sabado":"Sábado", "domingo":"Domingo"}

def parse_business_hours(raw: str):
    try:
        data=json.loads(raw or "{}")
        return data if isinstance(data,dict) else {}
    except (ValueError,TypeError):
        return {}

def valid_hour(value):
    return isinstance(value,str) and bool(re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]",value))

def valid_business_hours(schedule):
    return isinstance(schedule,dict) and all(
        isinstance(schedule.get(day,{}),dict) and
        (not schedule.get(day,{}).get("enabled") or
         (valid_hour(schedule[day].get("start")) and valid_hour(schedule[day].get("end")) and
          schedule[day]["start"] != schedule[day]["end"]))
        for day in DAYS) and any(schedule.get(day,{}).get("enabled") for day in DAYS)

def business_hours_lines(pro):
    schedule=parse_business_hours(pro["business_hours"])
    if not valid_business_hours(schedule): return []
    return [f"{DAY_LABELS[day]}: {schedule[day]['start']}–{schedule[day]['end']}"
            for day in DAYS if schedule.get(day,{}).get("enabled")]

def shop_status(pro, now=None):
    manual=pro["business_status"] or "open"
    labels={"paused":"Loja pausada", "temporarily_closed":"Fechada temporariamente", "vacation":"Fechada para férias", "ad_paused":"Anúncio pausado"}
    if manual in labels:
        return {"open":False,"code":manual,"label":labels[manual],"detail":"Fechada manualmente pelo estabelecimento"}
    now=now or datetime.now(SAO_PAULO_TZ)
    schedule=parse_business_hours(pro["business_hours"])
    if not valid_business_hours(schedule):
        return {"open":False,"code":"hours_required","label":"Loja fechada","detail":"Horário de pedidos ainda não configurado"}
    windows=[]
    for offset in range(-1,8):
        day=now.date()+timedelta(days=offset)
        row=schedule.get(DAYS[day.weekday()],{})
        if not row.get("enabled"): continue
        sh,sm=map(int,row["start"].split(":"));eh,em=map(int,row["end"].split(":"))
        start=datetime.combine(day,datetime.min.time(),SAO_PAULO_TZ)+timedelta(hours=sh,minutes=sm)
        end=datetime.combine(day,datetime.min.time(),SAO_PAULO_TZ)+timedelta(hours=eh,minutes=em)
        if end<start:end+=timedelta(days=1)
        windows.append((start,end))
    current=[end for start,end in windows if start<=now<end]
    if current:
        return {"open":True,"code":"open","label":"Loja aberta","detail":"Pedidos até "+max(current).strftime("%H:%M")}
    next_start=min(start for start,end in windows if start>now)
    return {"open":False,"code":"closed","label":"Loja fechada","detail":f"Abre {DAY_LABELS[DAYS[next_start.weekday()]].lower()} às {next_start:%H:%M}"}

def normalize_email(raw: str):
    try:
        result = validate_email((raw or "").strip(), check_deliverability=True)
        return result.normalized.lower()
    except EmailNotValidError:
        return None

def normalize_phone(raw: str):
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("55") and len(digits) in (12, 13):
        digits = digits[2:]
    return digits if len(digits) in (10, 11) else None

def get_settings(conn=None):
    owns = conn is None
    conn = conn or db()
    rows = conn.execute("SELECT key,value FROM site_settings").fetchall()
    data = {r["key"]: r["value"] for r in rows}
    if owns:
        conn.close()
    return data

def active_cities(settings=None):
    settings = settings or get_settings()
    cities = [c.strip() for c in settings.get("active_cities", "Ubatuba").split(",") if c.strip()]
    return cities or ["Ubatuba"]

def email_service_configured():
    return bool(
        os.getenv("BREVO_API_KEY", "").strip()
        and os.getenv("NOWUP_EMAIL_FROM", "").strip()
        and os.getenv("NOWUP_BASE_URL", "").strip()
    )

def verification_token():
    return secrets.token_urlsafe(32), (datetime.now(timezone.utc)+timedelta(hours=24)).isoformat()

def ensure_column(conn, table: str, name: str, definition: str):
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if name not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

def slugify(value: str):
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or secrets.token_hex(4)

def db():
    from nowup_database239 import connect
    return connect(DB_PATH)

def hash_password(password: str, salt: Optional[str]=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 240_000)
    return f"{salt}${digest.hex()}"

def verify_password(password: str, stored: str):
    try:
        salt, digest = stored.split("$", 1)
        calc = hash_password(password, salt).split("$",1)[1]
        return hmac.compare_digest(calc, digest)
    except Exception:
        return False

def mask_doc(doc: str):
    digits = re.sub(r"\D", "", doc or "")
    if len(digits) == 11:
        return f"***.{digits[3:6]}.{digits[6:9]}-**"
    if len(digits) == 14:
        return f"**.{digits[2:5]}.{digits[5:8]}/****-**"
    return "Documento verificado" if digits else ""

def wa_link(phone: str, text: str):
    # Contact data remains stored, but WhatsApp is not a site communication channel.
    return '#'

def clean_link(raw: str):
    value=(raw or "").strip()[:500]
    if value.startswith("/") or value.startswith("https://") or value.startswith("http://"):
        return value
    return ""

def unique_slug(conn, name: str, table="professionals"):
    base = slugify(name); candidate = base; i = 2
    while conn.execute(f"SELECT 1 FROM {table} WHERE slug=?", (candidate,)).fetchone():
        candidate = f"{base}-{i}"; i += 1
    return candidate

def current_user(request: Request):
    if hasattr(request.state, "user238"):
        return request.state.user238
    from nowup_storeaccounts345 import identity, MERCHANT_SESSION_COOKIE
    token,scope345,cookie345,_=identity(globals(),request)
    if not token and not (scope345 and (request.cookies.get(MERCHANT_SESSION_COOKIE) or request.cookies.get('nowup_session'))):
        request.state.user238=None
        return None
    from nowup_security import session_user
    conn = db()
    try:
        row = session_user(conn, token, scope345) if token else None
        # Owners and administrators keep their management preview, never a
        # marketplace customer's login in a standalone storefront.
        if not row and scope345:
            preview=session_user(conn,request.cookies.get(MERCHANT_SESSION_COOKIE))
            if not preview:
                preview=session_user(conn,request.cookies.get('nowup_session'))
            if preview and preview['role'] in ('admin','professional'):row=preview
    finally:conn.close()
    if cookie345 == MERCHANT_SESSION_COOKIE and row and row['role'] != 'professional':
        row = None
    # Public marketplace and customer entry must not inherit a merchant/admin
    # interface simply because the browser has a management session.
    path = request.url.path
    public_customer = (path in ('/', '/app', '/lojas', '/cliente', '/cadastro/cliente')
        or path.startswith('/cliente/')
        or (path == '/entrar' and request.query_params.get('tipo') not in ('profissional', 'admin', 'cms')))
    if public_customer and row and row['role'] != 'customer':
        row = None
    request.state.user238 = dict(row) if row else None
    return request.state.user238

def require_user(request: Request, role: Optional[str]=None):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "Faça login para continuar")
    if role and u["role"] != role:
        raise HTTPException(403, "Acesso não autorizado")
    return u

PUBLIC_CATEGORY_SLUGS = ("restaurantes-e-lanchonetes", "lanches-e-pizzarias", "padarias-e-cafeterias", "doces-e-sorveterias", "mercados-e-mercearias", "conveniencias-e-adegas", "pet-shops-e-veterinarios")

def public_business_scope():
    return "p.is_demo=0 AND (p.slug<>'ezequiel-jairo' OR EXISTS(SELECT 1 FROM site_settings marketplace_test513 WHERE marketplace_test513.key='marketplace_show_test_513' AND marketplace_test513.value='1')) AND p.plan_active IN ('vitrine','ambos','completo') AND EXISTS(SELECT 1 FROM professional_categories scope_pc JOIN categories scope_c ON scope_c.id=scope_pc.category_id WHERE scope_pc.professional_id=p.id AND scope_c.active=1)"

def context(request: Request, **kwargs):
    conn = db()
    cats = conn.execute("SELECT * FROM categories WHERE active=1 ORDER BY sort_order,name").fetchall()
    banners = conn.execute("SELECT * FROM banners WHERE active=1 AND image_filename!='' ORDER BY sort_order,id LIMIT 3").fetchall()
    business_slides = conn.execute("SELECT id,slug,display_name,slide_image_filename FROM professionals WHERE blocked=0 AND admission_status='approved' AND in_slider=1 AND slide_image_filename!='' ORDER BY id DESC LIMIT 10").fetchall()
    settings = get_settings(conn)
    pro230 = kwargs.get('pro')
    icon_choices230 = {}
    if pro230 is not None:
        icon_choices230 = {nowup_categories230.normalize(row['name']): row['icon_key']
                           for row in conn.execute('SELECT name,icon_key FROM product_categories WHERE professional_id=?', (pro230['id'],))}
    conn.close()
    return {
        "request": request,
        "user": current_user(request),
        "categories": cats,
        "banners": banners,
        "business_slides": business_slides,
        "settings": settings,
        "category_catalog230": nowup_categories230.CATALOG,
        "category_choices230": icon_choices230,
        "email_service_ready": email_service_configured(),
        **nowup_storeapp256.page_context(globals(),request,kwargs),
        **kwargs
    }

def init_db():
    conn = db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      role TEXT NOT NULL CHECK(role IN ('customer','professional','admin')),
      name TEXT NOT NULL,
      email TEXT NOT NULL UNIQUE,
      phone TEXT DEFAULT '',
      password_hash TEXT NOT NULL,
      is_active INTEGER NOT NULL DEFAULT 1,
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS sessions(
      token TEXT PRIMARY KEY,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      expires_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS admin_login_codes(
      challenge TEXT PRIMARY KEY,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      code_hash TEXT NOT NULL,
      attempts INTEGER NOT NULL DEFAULT 0,
      expires_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS password_reset_tokens(
      token_hash TEXT PRIMARY KEY,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      expires_at TEXT NOT NULL,
      used INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS categories(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL UNIQUE,
      slug TEXT NOT NULL UNIQUE,
      icon TEXT DEFAULT '🛠️',
      active INTEGER NOT NULL DEFAULT 1,
      sort_order INTEGER NOT NULL DEFAULT 100
    );
    CREATE TABLE IF NOT EXISTS professionals(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
      slug TEXT NOT NULL UNIQUE,
      display_name TEXT NOT NULL,
      doc_type TEXT CHECK(doc_type IN ('CPF','CNPJ')),
      document TEXT DEFAULT '',
      whatsapp TEXT DEFAULT '',
      city TEXT DEFAULT '', neighborhood TEXT DEFAULT '', cep TEXT DEFAULT '',
      description TEXT DEFAULT '',
      services TEXT DEFAULT '',
      verified INTEGER NOT NULL DEFAULT 0,
      featured INTEGER NOT NULL DEFAULT 0,
      blocked INTEGER NOT NULL DEFAULT 0,
      views INTEGER NOT NULL DEFAULT 0,
      whatsapp_clicks INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS professional_categories(
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
      PRIMARY KEY(professional_id,category_id)
    );
    CREATE TABLE IF NOT EXISTS photos(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      filename TEXT NOT NULL,
      caption TEXT DEFAULT '',
      is_cover INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS posts(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      text TEXT NOT NULL,
      photo_filename TEXT DEFAULT '',
      post_type TEXT NOT NULL DEFAULT 'post',
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS reviews(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      customer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      stars INTEGER NOT NULL CHECK(stars BETWEEN 1 AND 5),
      comment TEXT DEFAULT '',
      created_at TEXT NOT NULL,
      UNIQUE(customer_id,professional_id)
    );
    CREATE TABLE IF NOT EXISTS favorites(
      customer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      created_at TEXT NOT NULL,
      PRIMARY KEY(customer_id,professional_id)
    );
    CREATE TABLE IF NOT EXISTS notifications(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      title TEXT NOT NULL,
      message TEXT NOT NULL DEFAULT '',
      link TEXT NOT NULL DEFAULT '',
      read_at TEXT DEFAULT '',
      created_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id,read_at,id);
    CREATE TABLE IF NOT EXISTS reports(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      customer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      reason TEXT NOT NULL,
      details TEXT DEFAULT '',
      status TEXT NOT NULL DEFAULT 'pending',
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS suggestions(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
      name TEXT DEFAULT '', email TEXT DEFAULT '', message TEXT NOT NULL,
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS banners(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      title TEXT NOT NULL,
      subtitle TEXT DEFAULT '',
      link TEXT DEFAULT '',
      image_filename TEXT DEFAULT '',
      sort_order INTEGER NOT NULL DEFAULT 100,
      clicks INTEGER NOT NULL DEFAULT 0,
      active INTEGER NOT NULL DEFAULT 1,
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS site_settings(
      key TEXT PRIMARY KEY,
      value TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS analytics_events(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      event_type TEXT NOT NULL,
      created_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_analytics_professional_date
      ON analytics_events(professional_id,created_at);
    CREATE INDEX IF NOT EXISTS idx_analytics_type
      ON analytics_events(event_type);
    CREATE TABLE IF NOT EXISTS home_store_exposure90(
      visit_date TEXT NOT NULL,
      visitor_key TEXT NOT NULL,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      created_at TEXT NOT NULL,
      PRIMARY KEY(visit_date,visitor_key,professional_id)
    );
    CREATE INDEX IF NOT EXISTS idx_home_exposure90_store_date
      ON home_store_exposure90(professional_id,visit_date);
    CREATE TABLE IF NOT EXISTS daily_home_visits(
      visit_date TEXT NOT NULL,
      visitor_key TEXT NOT NULL,
      created_at TEXT NOT NULL,
      PRIMARY KEY(visit_date,visitor_key)
    );
    CREATE TABLE IF NOT EXISTS orders(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      customer_name TEXT NOT NULL DEFAULT '',
      customer_phone TEXT NOT NULL DEFAULT '',
      fulfillment_type TEXT NOT NULL DEFAULT 'pickup',
      payment_method TEXT NOT NULL DEFAULT 'pix',
      address TEXT NOT NULL DEFAULT '',
      notes TEXT NOT NULL DEFAULT '',
      status TEXT NOT NULL DEFAULT 'new',
      total_cents INTEGER NOT NULL DEFAULT 0,
      whatsapp_opened INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS order_messages(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
      sender_role TEXT NOT NULL,
      body TEXT NOT NULL,
      created_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_order_messages_order ON order_messages(order_id,id);
    CREATE TABLE IF NOT EXISTS order_items(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
      product_id INTEGER,
      product_name TEXT NOT NULL,
      quantity INTEGER NOT NULL DEFAULT 1,
      unit_price_cents INTEGER NOT NULL DEFAULT 0,
      notes TEXT NOT NULL DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS product_options(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
      name TEXT NOT NULL,
      price_cents INTEGER NOT NULL DEFAULT 0,
      available INTEGER NOT NULL DEFAULT 1,
      sort_order INTEGER NOT NULL DEFAULT 100
    );
    CREATE TABLE IF NOT EXISTS product_option_groups(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
      name TEXT NOT NULL,
      min_choices INTEGER NOT NULL DEFAULT 0,
      max_choices INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS professional_delivery_zones(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      name TEXT NOT NULL,
      name_key TEXT NOT NULL,
      fee_cents INTEGER NOT NULL DEFAULT 0,
      eta_minutes INTEGER NOT NULL DEFAULT 40,
      active INTEGER NOT NULL DEFAULT 1,
      UNIQUE(professional_id,name_key)
    );
    CREATE TABLE IF NOT EXISTS order_item_options(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      order_item_id INTEGER NOT NULL REFERENCES order_items(id) ON DELETE CASCADE,
      option_id INTEGER,
      option_name TEXT NOT NULL,
      price_cents INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS order_status_history(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
      status TEXT NOT NULL,
      created_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_orders_professional_date
      ON orders(professional_id,created_at);
    CREATE INDEX IF NOT EXISTS idx_orders_professional_status
      ON orders(professional_id,status);
    CREATE INDEX IF NOT EXISTS idx_home_orders90_status_date
      ON orders(status,created_at,professional_id);
    CREATE INDEX IF NOT EXISTS idx_order_items_order
      ON order_items(order_id);
    CREATE TABLE IF NOT EXISTS products(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      name TEXT NOT NULL,
      description TEXT NOT NULL DEFAULT '',
      category TEXT NOT NULL DEFAULT 'Geral',
      price_cents INTEGER NOT NULL DEFAULT 0,
      image_filename TEXT NOT NULL DEFAULT '',
      available INTEGER NOT NULL DEFAULT 1,
      sort_order INTEGER NOT NULL DEFAULT 100,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS product_categories(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      professional_id INTEGER NOT NULL REFERENCES professionals(id) ON DELETE CASCADE,
      name TEXT NOT NULL,
      sort_order INTEGER NOT NULL DEFAULT 100,
      active INTEGER NOT NULL DEFAULT 1,
      created_at TEXT NOT NULL,
      UNIQUE(professional_id,name)
    );
    CREATE INDEX IF NOT EXISTS idx_products_professional
      ON products(professional_id,available,sort_order,id);
    CREATE INDEX IF NOT EXISTS idx_product_categories_professional
      ON product_categories(professional_id,active,sort_order,id);
    """)
    ensure_column(conn, "sessions", "absolute_expires_at238", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "simple_menu346", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "professionals", "business_segment346", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "sessions", "store_id345", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "users", "customer_store345", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "users", "customer_email345", "TEXT NOT NULL DEFAULT ''")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS store_customer_email345 ON users(customer_store345,customer_email345) WHERE customer_store345>0")
    conn.execute("UPDATE sessions SET absolute_expires_at238=? WHERE absolute_expires_at238=''", ((datetime.now(timezone.utc)+timedelta(days=SESSION_ABSOLUTE_DAYS238)).isoformat(),))
    conn.execute("UPDATE sessions SET expires_at=MIN(expires_at,?) WHERE user_id IN (SELECT id FROM users WHERE role IN ('customer','professional'))", ((datetime.now(timezone.utc)+timedelta(days=SESSION_DAYS)).isoformat(),))
    conn.executescript("""
      CREATE INDEX IF NOT EXISTS idx_reviews_professional238 ON reviews(professional_id,stars);
      CREATE INDEX IF NOT EXISTS idx_photos_professional238 ON photos(professional_id,is_cover DESC,id);
      CREATE INDEX IF NOT EXISTS idx_exposure_date238 ON home_store_exposure90(visit_date,professional_id);
    """)
    ensure_column(conn, "professionals", "carousel_layout235", "TEXT NOT NULL DEFAULT 'compact'")
    if not conn.execute("SELECT 1 FROM site_settings WHERE key='sede_zero_carousel479'").fetchone():
        result = conn.execute("UPDATE professionals SET carousel_layout235='eight' WHERE slug='adega-sede-zero'")
        if result.rowcount:
            conn.execute("INSERT OR IGNORE INTO site_settings(key,value) VALUES('sede_zero_carousel479','1')")
    ensure_column(conn, "product_categories", "icon_key", "TEXT NOT NULL DEFAULT 'auto'")
    ensure_column(conn, "users", "email_verified", "INTEGER NOT NULL DEFAULT 1")
    ensure_column(conn, "users", "verification_token", "TEXT DEFAULT ''")
    ensure_column(conn, "users", "verification_expires_at", "TEXT DEFAULT ''")
    ensure_column(conn, "users", "address", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "users", "city", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "users", "state", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "state", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "users", "address_reference", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "admission_status", "TEXT NOT NULL DEFAULT 'approved'")
    ensure_column(conn, "professionals", "admission_reason", "TEXT NOT NULL DEFAULT ''")
    conn.execute("""CREATE TABLE IF NOT EXISTS admission_mail(
        professional_id INTEGER PRIMARY KEY REFERENCES professionals(id) ON DELETE CASCADE,
        decision TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending', updated_at TEXT NOT NULL
    )""")

    ensure_column(conn, "users", "neighborhood", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "users", "preferred_payment", "TEXT NOT NULL DEFAULT 'pix'")
    ensure_column(conn, "professionals", "business_type", "TEXT NOT NULL DEFAULT 'professional'")
    ensure_column(conn, "professionals", "external_url", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "contact_target", "TEXT NOT NULL DEFAULT 'whatsapp'")
    ensure_column(conn, "professionals", "menu_url", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "menu_clicks", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "professionals", "external_clicks", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "professionals", "avatar_filename", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "cover_filename", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "address", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "hide_address", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "professionals", "service_area", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "opening_hours", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "business_hours", "TEXT NOT NULL DEFAULT '{}'")
    ensure_column(conn, "professionals", "business_status", "TEXT NOT NULL DEFAULT 'open'")
    ensure_column(conn, "professionals", "cart_notice", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "products", "is_dish", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn,"products","extras_mode","TEXT NOT NULL DEFAULT 'legacy'")
    ensure_column(conn,"product_options","shared_extra_id","INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn,"product_options","shared_selected155","INTEGER NOT NULL DEFAULT 1")
    conn.execute("CREATE TABLE IF NOT EXISTS shared_extras155(id INTEGER PRIMARY KEY,professional_id INTEGER NOT NULL,name TEXT NOT NULL,price_cents INTEGER NOT NULL DEFAULT 0,available INTEGER NOT NULL DEFAULT 1)")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_shared_option155 ON product_options(product_id,shared_extra_id) WHERE shared_extra_id>0")
    if not conn.execute("SELECT 1 FROM site_settings WHERE key='shared_extras155_import'").fetchone():
        conn.execute("INSERT INTO shared_extras155(professional_id,name,price_cents,available) SELECT pr.professional_id,po.name,po.price_cents,MAX(po.available) FROM product_options po JOIN products pr ON pr.id=po.product_id WHERE po.shared_extra_id=0 AND lower(po.name) NOT LIKE 'sem %' GROUP BY pr.professional_id,po.name,po.price_cents")
        conn.execute("INSERT INTO site_settings(key,value) VALUES('shared_extras155_import','1')")


    ensure_column(conn, "professionals", "instagram_url", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "facebook_url", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "website_url", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "whatsapp_message", "TEXT DEFAULT 'Olá! Encontrei você pelo NowUp e gostaria de saber mais.'")
    ensure_column(conn, "professionals", "is_demo", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "product_options", "group_id", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "professionals", "is_premium", "INTEGER NOT NULL DEFAULT 0")
    # O acesso gratuito antigo fica suspenso; demonstrações do ADM continuam visíveis.
    ensure_column(conn, "professionals", "plan_active", "TEXT NOT NULL DEFAULT 'legacy'")
    ensure_column(conn, "professionals", "plan_requested", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "plan_requested_offer", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "plan_granted", "INTEGER NOT NULL DEFAULT 0")
    conn.execute("UPDATE professionals SET plan_active=CASE WHEN is_demo=1 THEN 'vitrine' WHEN is_premium=1 THEN 'ambos' ELSE 'none' END WHERE plan_active='legacy'")
    ensure_column(conn, "professionals", "billing_due_date", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "billing_last_paid", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "offer_mode", "TEXT NOT NULL DEFAULT 'services'")
    ensure_column(conn, "professionals", "in_slider", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "professionals", "featured_image_filename", "TEXT DEFAULT ''")
    ensure_column(conn, "professionals", "slide_image_filename", "TEXT DEFAULT ''")
    ensure_column(conn, "banners", "image_filename", "TEXT DEFAULT ''")
    ensure_column(conn, "banners", "sort_order", "INTEGER NOT NULL DEFAULT 100")
    ensure_column(conn, "banners", "clicks", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "banners", "template", "INTEGER NOT NULL DEFAULT 1")
    ensure_column(conn, "banners", "background_color", "TEXT DEFAULT '#075bd8'")
    ensure_column(conn, "banners", "text_color", "TEXT DEFAULT '#ffffff'")
    ensure_column(conn, "banners", "font_family", "TEXT DEFAULT 'Inter'")
    ensure_column(conn, "banners", "brightness", "INTEGER NOT NULL DEFAULT 100")
    ensure_column(conn, "banners", "zoom", "INTEGER NOT NULL DEFAULT 100")
    ensure_column(conn, "banners", "position_x", "INTEGER NOT NULL DEFAULT 50")
    ensure_column(conn, "banners", "position_y", "INTEGER NOT NULL DEFAULT 50")
    ensure_column(conn, "banners", "desktop_height", "INTEGER NOT NULL DEFAULT 360")
    ensure_column(conn, "banners", "mobile_height", "INTEGER NOT NULL DEFAULT 240")
    ensure_column(conn, "orders", "payment_method", "TEXT NOT NULL DEFAULT 'pix'")
    ensure_column(conn, "orders", "order_code", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "orders", "subtotal_cents", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "orders", "delivery_fee_cents", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "orders", "neighborhood", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "orders", "address_reference", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "orders", "change_for_cents", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "products", "sold_cold", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "products", "barcode456", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "order_items", "combo_pack305", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "products", "is_combo256", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "products", "recommend256", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "products", "related256", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "products", "customization192", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "products", "sold_by_weight370", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "order_items", "weight_grams370", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "order_items", "price_per_kg370", "INTEGER NOT NULL DEFAULT 0")
    import nowup_storeapp257
    nowup_storeapp257.initialize(conn)
    from nowup_whatsapp_status421 import initialize as initialize_whatsapp_status421
    initialize_whatsapp_status421(conn)
    from nowup_notinha401 import initialize as initialize_payment_checks422
    initialize_payment_checks422(conn)
    import nowup_auth247
    nowup_auth247.initialize(conn)
    nowup_marketing309.initialize(conn)
    nowup_included195.initialize(conn)
    nowup_ingredients320.initialize(conn)
    ensure_column(conn, "orders", "customer_id", "INTEGER REFERENCES users(id) ON DELETE SET NULL")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_customer238 ON orders(customer_id,id DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_order_rate348 ON orders(customer_id,created_at)")
    ensure_column(conn, "orders", "tracking_token", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "allow_schedule380", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "orders", "scheduled_for380", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "orders", "accept_after380", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "orders", "order_origin", "TEXT NOT NULL DEFAULT 'legacy'")
    ensure_column(conn, "professionals", "checkout_mode546", "TEXT NOT NULL DEFAULT 'hybrid'")
    ensure_column(conn, "orders", "checkout_mode546", "TEXT NOT NULL DEFAULT 'legacy'")
    conn.execute("CREATE TABLE IF NOT EXISTS guest_order_limits (professional_id INTEGER NOT NULL,phone TEXT NOT NULL,created_at TEXT NOT NULL)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_guest_order_limits ON guest_order_limits(professional_id,phone,created_at)")
    ensure_column(conn, "orders", "cancellation_reason", "TEXT NOT NULL DEFAULT ''")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_tracking_token ON orders(tracking_token) WHERE tracking_token!=''")
    ensure_column(conn, "professionals", "delivery_fee_cents", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "professionals", "minimum_order_cents", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "professionals", "prep_minutes", "INTEGER NOT NULL DEFAULT 40")
    ensure_column(conn, "professionals", "allows_delivery", "INTEGER NOT NULL DEFAULT 1")
    ensure_column(conn, "professionals", "allows_pickup", "INTEGER NOT NULL DEFAULT 1")
    ensure_column(conn, "professionals", "pix_key", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "pix_key_type", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "pix_receiver_name", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "professionals", "pix_receiver_city", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "products", "promo_price_cents", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "products", "promo_cover167", "TEXT NOT NULL DEFAULT ''")
    ensure_column(conn, "products", "featured", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(conn, "products", "max_quantity", "INTEGER NOT NULL DEFAULT 99")
    __import__("nowup_subcategories448").migrate(conn, ensure_column)
    __import__("nowup_groups260").migrate(conn, ensure_column)
    __import__("nowup_merchant_drafts143").migrate(conn)
    conn.execute("CREATE TABLE IF NOT EXISTS checkout_requests229(customer_id INTEGER NOT NULL,professional_id INTEGER NOT NULL,request_key TEXT NOT NULL,payload_hash TEXT NOT NULL,order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,created_at TEXT NOT NULL,PRIMARY KEY(customer_id,professional_id,request_key))")
    ensure_column(conn,'products','fashion_photos385',"TEXT NOT NULL DEFAULT '[]'")
    ensure_column(conn,'products','fashion_details387',"TEXT NOT NULL DEFAULT '{}'")
    ensure_column(conn,'products','inventory_version391',"INTEGER NOT NULL DEFAULT 0")
    from nowup_inventory391 import initialize as initialize_inventory391
    initialize_inventory391(conn)
    from nowup_notinha401 import initialize as initialize_notinha401
    initialize_notinha401(conn)
    from nowup_costs413 import initialize as initialize_costs413
    initialize_costs413(conn)
    defaults = {
      "brand_name": "NowUp",
      "primary_color": "#08131F",
      "accent_color": "#08BCEB",
      "theme_name": "noturno",
      "font_family": "Inter",
      "hero_title": "Encontre quem resolve.",
      "hero_subtitle": "Busque profissionais por serviço e localização. Veja trabalhos recentes, avaliações e encontre empresas da sua região.",
      "hero_image_filename": "",
      "hero_brightness": "100",
      "hero_zoom": "100",
      "hero_position_x": "50",
      "hero_position_y": "50",
      "hero_desktop_height": "540",
      "hero_mobile_height": "540",
      "public_email": "",
      "support_whatsapp": ""
      ,"active_cities": "Ubatuba",
      "ticker_text": "",
      "ticker_enabled": "0",
      "ticker_color": "#e30613",
      "ticker_animation": "continuous",
      "slide_interval_seconds": "3"
    }
    for key, value in defaults.items():
        conn.execute("INSERT OR IGNORE INTO site_settings(key,value) VALUES(?,?)", (key,value))
    if not conn.execute("SELECT 1 FROM site_settings WHERE key='sede_zero_online_hours528'").fetchone():
        schedule={day:{"enabled":True,"start":"10:00","end":"22:30"} for day in DAYS}
        conn.execute("UPDATE professionals SET business_hours=?,business_status='open',allow_schedule380=0,opening_hours=? WHERE slug IN ('samuel-dos-santos-silva','adega-sede-zero') AND UPPER(TRIM(display_name))='ADEGA SEDE ZERO'",(json.dumps(schedule),"Pedidos online: 10:00–22:30"))
        conn.execute("INSERT INTO site_settings(key,value) VALUES('sede_zero_online_hours528','1')")
    # V66: o ADM é a fonte das categorias. Não redefinir nomes, ícones,
    # ordem, status ou vínculos já cadastrados ao reiniciar o aplicativo.
    if not conn.execute("SELECT 1 FROM categories LIMIT 1").fetchone():
        initial_categories = [
            ("Restaurantes e lanchonetes", "🍽️"), ("Lanches e pizzarias", "🍔"),
            ("Padarias e cafeterias", "🥖"), ("Doces e sorveterias", "🍨"),
            ("Mercados e mercearias", "🛒"), ("Conveniências e adegas", "🍻"),
            ("Pet shops e veterinários", "🐾"), ("Farmácias", "💊")]
        for order, (name, icon) in enumerate(initial_categories, 1):
            conn.execute("INSERT INTO categories(name,slug,icon,sort_order,active) VALUES(?,?,?,?,1)",
                         (name, slugify(name), icon, order))
    nowup_marketplace532.seed(conn)
    conn.execute("INSERT OR IGNORE INTO site_settings(key,value) VALUES('category_catalog_v2','1')")
    conn.execute("INSERT OR IGNORE INTO site_settings(key,value) VALUES('v52_food_catalog','1')")
    # Preservar perfis fictícios existentes, inclusive bancos sem a antiga marca.
    conn.execute("INSERT OR IGNORE INTO site_settings(key,value) VALUES('v49_demo_profiles_reset',?)", (now_iso(),))
    # V50: preenche a vitrine inicial com perfis demonstrativos editáveis no ADM.
    demo_showcase_key="v50_showcase_profiles"
    if not conn.execute("SELECT 1 FROM site_settings WHERE key=?",(demo_showcase_key,)).fetchone():
        demo_assets=["demo-pizzaria-pro.png","demo-barbearia-pro.png","demo-burger-pro.png","demo-quiosque-pro.png","demo-petshop-pro.png"]
        demo_profiles=[
          ("Aloha Surf Shop","Lojas de vestuário","Artigos esportivos, moda praia e equipamentos para surf.","Praia Grande"),
          ("Clínica Oceano","Saúde e bem-estar","Clínica de saúde e bem-estar em Ubatuba.","Centro"),
          ("Bella Mar","Lojas de vestuário","Moda praia, roupas e acessórios.","Itaguá"),
          ("Ubatuba Auto Center","Automóveis e motos","Serviços automotivos, revisão e manutenção.","Estufa II"),
          ("Espaço Essência","Beleza e estética","Beleza, estética e cuidados pessoais.","Itaguá"),
          ("Casa do Pescador","Comércio em geral","Pesca, náutica e artigos para lazer.","Centro"),
          ("Trilha Ubatuba","Turismo e hospedagem","Turismo, trilhas e passeios locais.","Praia do Félix"),
          ("Ubatuba Pet","Pet shops e veterinários","Pet shop, banho, tosa e cuidados.","Itaguá"),
          ("Solar Decorações","Casa, móveis e decoração","Móveis, decoração e projetos de interiores.","Centro"),
          ("Ilha Tour Ubatuba","Turismo e hospedagem","Passeios de lancha e experiências no mar.","Saco da Ribeira"),
          ("Studio Maré","Beleza e estética","Massagem, estética e bem-estar.","Perequê-Açu"),
          ("Ocean Garage","Automóveis e motos","Oficina, acessórios e serviços automotivos.","Estufa II"),
          ("Horizonte Imóveis","Imobiliárias","Imóveis para venda, locação e temporada.","Centro"),
          ("Ubatuba Tech","Tecnologia e eletrônicos","Informática, celulares e assistência técnica.","Itaguá"),
          ("Clube Ubatuba","Esportes e lazer","Esportes, lazer e atividades para toda a família.","Centro")]
        cat_ids={r["name"]:r["id"] for r in conn.execute("SELECT id,name FROM categories").fetchall()}; fallback=cat_ids.get("Comércio em geral")
        for index,(name,category,services,neighborhood) in enumerate(demo_profiles):
            email=f"v50-demo-{index+1}@nowup.local"; slug=unique_slug(conn,name); asset=demo_assets[index%len(demo_assets)]
            cur=conn.execute("INSERT INTO users(role,name,email,phone,password_hash,is_active,email_verified,created_at) VALUES('professional',?,?,?,?,1,1,?)",(name,email,"12999990000",hash_password(secrets.token_urlsafe(32)),now_iso())); uid=cur.lastrowid
            cur=conn.execute("""INSERT INTO professionals(user_id,slug,display_name,doc_type,document,whatsapp,city,neighborhood,cep,address,description,services,business_type,verified,featured,blocked,avatar_filename,cover_filename,is_demo,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(uid,slug,name,"CNPJ","","12999990000","Ubatuba",neighborhood,"",f"{neighborhood}, Ubatuba - SP",services,services,"professional",1,1 if index<5 else 0,0,asset,asset,1,now_iso()))
            pid=cur.lastrowid; conn.execute("UPDATE professionals SET plan_active='vitrine' WHERE id=?",(pid,)); cid=cat_ids.get(category,fallback)
            if cid: conn.execute("INSERT OR IGNORE INTO professional_categories(professional_id,category_id) VALUES(?,?)",(pid,cid))
        conn.execute("INSERT INTO site_settings(key,value) VALUES(?,?)",(demo_showcase_key,now_iso()))
    admin_email = os.getenv("NOWUP_ADMIN_EMAIL", "admin@nowup.local").strip().lower()
    admin_pass = os.getenv("NOWUP_ADMIN_PASSWORD", "")
    admin = conn.execute("SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
    if admin:
        existing=conn.execute("SELECT role,is_active FROM users WHERE id=?",(admin["id"],)).fetchone()
        if existing["role"]!='admin':
            conn.close()
            raise RuntimeError("NOWUP_ADMIN_EMAIL deve identificar um administrador existente; não é permitido promover outra conta no startup.")
        admin_id=admin["id"]
    else:
        if len(admin_pass)<12 or not os.getenv("NOWUP_ADMIN_EMAIL", "").strip():
            conn.close()
            raise RuntimeError("Configure NOWUP_ADMIN_EMAIL e uma NOWUP_ADMIN_PASSWORD de pelo menos 12 caracteres para criar o administrador inicial.")
        cur=conn.execute("INSERT INTO users(role,name,email,password_hash,email_verified,created_at) VALUES('admin','Administrador NowUp',?,?,1,?)",
                         (admin_email, hash_password(admin_pass), now_iso()))
        admin_id=cur.lastrowid
    # Reinícios e novos deploys encerram qualquer painel administrativo aberto.
    conn.execute("DELETE FROM sessions WHERE user_id=?",(admin_id,))
    if not conn.execute("SELECT 1 FROM banners").fetchone():
        conn.execute("INSERT INTO banners(title,subtitle,created_at) VALUES(?,?,?)",
                     ("Divulgue sua empresa na NowUp","Espaço para publicidade por cidade ou categoria.",now_iso()))
    nowup_communication372.schema(conn)
    conn.commit(); conn.close()

@app.on_event("startup")
def startup():
    from nowup_database239 import initialize_postgres_helpers
    initialize_postgres_helpers()
    init_db()
    init_cms_db()
    from nowup_database239 import is_postgres
    if not is_postgres():
        # Cópia SQLite consistente; o disco persistente deve incluir a pasta data.
        backup_dir=DB_PATH.parent/"backups"; backup_dir.mkdir(parents=True,exist_ok=True)
        destination=backup_dir/f"nowup-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.db"
        source=sqlite3.connect(DB_PATH, timeout=15); target=sqlite3.connect(destination)
        try: source.backup(target)
        finally: target.close(); source.close()
    # Apply the owner-requested retirement after the pre-change database backup.
    from nowup_retire_legacy331 import apply as retire_legacy331
    conn=db()
    try:
        retired331=retire_legacy331(conn);conn.commit()
        import logging
        logging.getLogger('uvicorn.error').info('NowUp legacy retirement331: %s options retired',retired331)
    finally:conn.close()
    if not is_postgres():
        for old in sorted(backup_dir.glob("nowup-*.db"),reverse=True)[7:]: old.unlink(missing_ok=True)

def select_home_stores90(conn, rows, visitor_key, visit_date):
    """Keep existing sections; rank eligible stores by completed orders and fair rotation.

    Exposure is a server selection in a leading slot, not a verified screen view.
    Count each browser/store once per local day in the leading slots.
    """
    today=datetime.strptime(visit_date,"%Y-%m-%d").date()
    cutoff=(today-timedelta(days=6)).isoformat()
    lower,upper=order_day_bounds(today-timedelta(days=6))[0],order_day_bounds(today)[1]
    sales={r["professional_id"]:r["total"] for r in conn.execute(
        "SELECT professional_id,COUNT(*) total FROM orders WHERE status='completed' AND created_at>=? AND created_at<? GROUP BY professional_id",(lower,upper))}
    exposures={r["professional_id"]:(r["total"],r["last_at"]) for r in conn.execute(
        "SELECT professional_id,COUNT(*) total,MAX(created_at) last_at FROM home_store_exposure90 WHERE visit_date>=? GROUP BY professional_id",(cutoff,))}
    rng=secrets.SystemRandom()
    tie={r["id"]:rng.random() for r in rows}
    def discovery_key(row):
        count,last=exposures.get(row["id"],(0,""))
        return (count,sales.get(row["id"],0),last,tie[row["id"]])
    def popular_key(row):
        return (-sales.get(row["id"],0),-float(row.get("rating") or 0),tie[row["id"]])
    ordered=[]
    # Closed stores stay available, after open ones. Existing featured priority remains.
    for opened in (True,False):
        pool=[r for r in rows if bool(r["shop_status"]["open"])==opened]
        featured=sorted([r for r in pool if r["featured"]],key=popular_key)
        others=[r for r in pool if not r["featured"]]
        popular=iter(sorted(others,key=popular_key))
        discovery=iter(sorted(others,key=discovery_key))
        chosen={r["id"] for r in featured}; section=list(featured)
        any_sales=any(sales.get(r["id"],0)>0 for r in others)
        slot=0
        while len(chosen)<len(pool):
            queue=discovery if not any_sales or slot%3==2 else popular
            row=next(r for r in queue if r["id"] not in chosen)
            chosen.add(row["id"]);section.append(row);slot+=1
        ordered.extend(section)
    def rotation(pool):
        return sorted(pool,key=lambda r:(not r["shop_status"]["open"],)+discovery_key(r))[:12]
    rotating=rotation(rows)
    catalogs=rotation([r for r in rows if r["is_premium"] and r["offer_mode"] in ('menu','catalog') and r["product_count"]>0])
    # The templates render five recommended highlights; include only their leading slots.
    recommended=[r for r in ordered if r["business_type"]!='restaurant']
    leading=ordered[:12]+rotating[:3]+catalogs[:3]+(recommended or ordered)[:5]
    selected={r["id"] for r in leading}
    stamp=now_iso()
    recorded={r[0] for r in conn.execute("SELECT professional_id FROM home_store_exposure90 WHERE visit_date=? AND visitor_key=?",(visit_date,visitor_key))}
    missing238=selected-recorded
    if missing238:
        # One bounded insert instead of a database round trip for every visible store.
        values238=[(visit_date,visitor_key,pid,stamp) for pid in sorted(missing238)]
        conn.execute("INSERT OR IGNORE INTO home_store_exposure90(visit_date,visitor_key,professional_id,created_at) VALUES "+','.join('(?,?,?,?)' for _ in values238),
                     tuple(value for row in values238 for value in row))
    # Bounded retention for rotation counts, with no order/customer data in this table.
    if conn.execute("SELECT 1 FROM home_store_exposure90 WHERE visit_date<? LIMIT 1",((today-timedelta(days=30)).isoformat(),)).fetchone():
        conn.execute("DELETE FROM home_store_exposure90 WHERE visit_date<?",((today-timedelta(days=30)).isoformat(),))
    return ordered,rotating,catalogs

@app.get("/", response_class=HTMLResponse)
def home(request: Request, q: str="", city: str="", category: str="", business_type: str="", open_now: str="", store: str="", store_category: str=""):
    user = current_user(request)
    conn = db()
    settings = get_settings(conn)
    cities = active_cities(settings)
    city = city.strip() or cities[0]
    params=[]; where=["p.blocked=0 AND p.admission_status='approved'", public_business_scope()]
    category_filter_enabled = settings.get("marketplace_categories512", "0") == "1"
    public_categories532=nowup_marketplace532.eligible(conn,city,settings,public_business_scope())
    if category_filter_enabled: public_categories532=nowup_merchant_drafts143.showcase_categories(conn,city,settings,public_categories532)
    if not category_filter_enabled: public_categories532=[r for r in public_categories532 if r["slug"] not in nowup_marketplace532.BY_SLUG]
    if not category_filter_enabled or store_category not in {r["slug"] for r in public_categories532}:
        store_category = ""
    if category in nowup_marketplace532.BY_SLUG and (not category_filter_enabled or category not in {r["slug"] for r in public_categories532}):
        category=""
    if store_category:
        where.append("EXISTS(SELECT 1 FROM professional_categories pc512 JOIN categories c512 ON c512.id=pc512.category_id WHERE pc512.professional_id=p.id AND c512.active=1 AND c512.slug=?)")
        params.append(store_category)
    if q:
        where.append("(p.display_name LIKE ? OR p.services LIKE ? OR p.description LIKE ? OR EXISTS(SELECT 1 FROM professional_categories pcq JOIN categories cq ON cq.id=pcq.category_id WHERE pcq.professional_id=p.id AND cq.name LIKE ?) OR EXISTS(SELECT 1 FROM products pr WHERE pr.professional_id=p.id AND pr.available=1 AND (pr.name LIKE ? OR pr.description LIKE ? OR pr.category LIKE ?)))")
        like=f"%{q.strip()}%"; params += [like,like,like,like,like,like,like]
    if city:
        where.append("p.city LIKE ?"); params.append(f"%{city}%")
    if category:
        where.append("EXISTS(SELECT 1 FROM professional_categories pc JOIN categories c ON c.id=pc.category_id WHERE pc.professional_id=p.id AND c.slug=?)")
        params.append(category)
    if business_type in ("professional","restaurant","store","convenience","fashion","other"):
        where.append("p.business_type=?"); params.append(business_type)
    visitor_key=request.cookies.get("nowup_visitor") or secrets.token_urlsafe(18)
    visit_date=datetime.now(SAO_PAULO_TZ).date().isoformat()
    if not conn.execute("SELECT 1 FROM daily_home_visits WHERE visit_date=? AND visitor_key=?",(visit_date,visitor_key)).fetchone():
        conn.execute("INSERT OR IGNORE INTO daily_home_visits(visit_date,visitor_key,created_at) VALUES(?,?,?)",(visit_date,visitor_key,now_iso()))
        conn.commit()
    people_today=conn.execute("SELECT COUNT(*) FROM daily_home_visits WHERE visit_date=?",(visit_date,)).fetchone()[0]
    cutoff238=(datetime.now(SAO_PAULO_TZ).date()-timedelta(days=6)).isoformat()
    rows = conn.execute(f"""
      SELECT p.*, u.name as owner_name,
       COALESCE((SELECT ROUND(AVG(stars),1) FROM reviews r WHERE r.professional_id=p.id),0) rating,
       (SELECT COUNT(*) FROM reviews r WHERE r.professional_id=p.id) review_count,
       (SELECT COUNT(*) FROM products pr WHERE pr.professional_id=p.id AND pr.available=1) product_count,
       COALESCE(
         NULLIF(p.cover_filename,''),
         NULLIF(p.avatar_filename,''),
         CASE WHEN p.featured=1 THEN NULLIF(p.featured_image_filename,'') END,
         (SELECT filename FROM photos ph WHERE ph.professional_id=p.id ORDER BY is_cover DESC,id ASC LIMIT 1)
       ) cover
      FROM professionals p JOIN users u ON u.id=p.user_id
      WHERE {' AND '.join(where)}
      ORDER BY p.featured DESC,
       (SELECT COUNT(*) FROM home_store_exposure90 ex WHERE ex.professional_id=p.id AND ex.visit_date>=?) ASC,
       p.verified DESC,rating DESC,p.id DESC
    """, [*params,cutoff238]).fetchall()
    rows=[dict(r) for r in rows]
    for row in rows: row["shop_status"]=shop_status(row)
    if open_now=="1": rows=[r for r in rows if r["shop_status"]["open"]]
    posts = conn.execute("""
      SELECT po.*,p.display_name,p.slug,p.city,
      COALESCE(NULLIF(p.avatar_filename,''),NULLIF(p.cover_filename,''),(SELECT filename FROM photos ph WHERE ph.professional_id=p.id ORDER BY is_cover DESC,id ASC LIMIT 1)) avatar
      FROM posts po JOIN professionals p ON p.id=po.professional_id
      WHERE p.blocked=0 AND p.admission_status='approved' AND p.plan_active IN ('vitrine','ambos','completo') AND po.post_type!='status' ORDER BY po.id DESC LIMIT 12
    """).fetchall()
    favorite_ids=set()
    if user and user["role"]=="customer":
        favorite_ids={r[0] for r in conn.execute("SELECT professional_id FROM favorites WHERE customer_id=?",(user["id"],)).fetchall()}
    recent_orders=[]
    if user and user["role"]=="customer":
        recent_orders=conn.execute("""SELECT o.id,o.order_code,o.status,o.total_cents,o.created_at,o.tracking_token,p.display_name,p.slug
            FROM orders o JOIN professionals p ON p.id=o.professional_id
            WHERE o.customer_id=? ORDER BY o.id DESC LIMIT 4""",(user["id"],)).fetchall()
    rows,rotating_stores,catalog_stores=select_home_stores90(conn,rows,visitor_key,visit_date)
    conn.commit()
    restaurants=[r for r in rows if r["business_type"]=="restaurant"]
    offers=[r for r in rows if r["featured"]]
    recommended=[r for r in rows if r["business_type"]!="restaurant"]
    marketplace_stores = list(rows)
    menu_stores = [row for row in marketplace_stores if row["plan_active"] in ("ambos", "completo") and row["is_premium"] and row["offer_mode"] in ("menu", "catalog")]
    selected_store = next((row for row in marketplace_stores if row["slug"] == store), None)
    visible_stores = [selected_store] if selected_store else marketplace_stores
    visible_menu_stores = [row for row in menu_stores if not selected_store or row["id"] == selected_store["id"]]
    showcase_store = next(iter(visible_menu_stores or visible_stores), None)
    groups, chocolates, showcase_products = nowup_vitrine473.marketplace_shelves(conn, visible_menu_stores)
    platform_banners498 = nowup_home210.active_banners(conn)
    mini_showcase = nowup_merchant_drafts143.showcase_list(conn,city,q,store_category or category,open_now) if not store and not business_type else []
    mini_filter_stores = mini_showcase if not (store or business_type or q or store_category or category or open_now) else nowup_merchant_drafts143.showcase_list(conn,city)
    conn.close()
    response=templates.TemplateResponse("home.html", context(request, mini_filter_stores=mini_filter_stores, mini_showcase=mini_showcase, platform_banners498=platform_banners498, professionals=rows, marketplace_stores=marketplace_stores, marketplace_categories_enabled=category_filter_enabled, marketplace_categories532=public_categories532, store_category=store_category, visible_stores=visible_stores, menu_stores=menu_stores, selected_store=selected_store, showcase_store=showcase_store, showcase_groups=groups, chocolates=chocolates, showcase_products=showcase_products, rotating_stores=rotating_stores[:12], catalog_stores=catalog_stores[:12], recent_orders=recent_orders, status_labels=ORDER_STATUS_LABELS, open_now=open_now, restaurants=restaurants, offers=offers, recommended=recommended, favorite_ids=favorite_ids, posts=posts, q=q, city=city, category=category, business_type=business_type, active_cities=cities, people_today=people_today, has_home_filter=bool(q or category or business_type)))
    response = attach_food_assets(response)
    # A home deve buscar a identidade atual das lojas em cada acesso.
    response.headers["Cache-Control"] = "private, no-store"
    if not request.cookies.get("nowup_visitor"):
        response.set_cookie("nowup_visitor",visitor_key,max_age=31536000,httponly=True,samesite="lax",secure=request.url.scheme=="https")
    return response

@app.get("/lojas", response_class=HTMLResponse)
def marketplace_stores512(request: Request, city: str="", q: str="", category: str="", open_now: str="", sort: str=""):
    conn=db()
    try:
        settings=get_settings(conn)
        cities=active_cities(settings)
        city=city.strip() or cities[0]
        enabled=settings.get("marketplace_categories512","0")=="1"
        public_categories532=nowup_marketplace532.eligible(conn,city,settings,public_business_scope())
        if enabled: public_categories532=nowup_merchant_drafts143.showcase_categories(conn,city,settings,public_categories532)
        if not enabled or category not in {r["slug"] for r in public_categories532}: category=""
        where=["p.blocked=0 AND p.admission_status='approved'", public_business_scope(), "p.city LIKE ?"]
        params=[f"%{city}%"]
        if q.strip():
            where.append("LOWER(p.display_name) LIKE LOWER(?)")
            params.append(f"%{q.strip()[:120]}%")
        if category:
            where.append("EXISTS(SELECT 1 FROM professional_categories pc JOIN categories c ON c.id=pc.category_id WHERE pc.professional_id=p.id AND c.active=1 AND c.slug=?)")
            params.append(category)
        rows=[dict(row) for row in conn.execute(f"SELECT p.* FROM professionals p WHERE {' AND '.join(where)} ORDER BY p.display_name,p.id",params).fetchall()]
        for row in rows:
            row["shop_status"]=shop_status(row)
            row["has_menu"]=row["plan_active"] in ("ambos","completo") and bool(row["is_premium"]) and row["offer_mode"] in ("menu","catalog")
        if open_now=="1": rows=[r for r in rows if r["shop_status"]["open"]]
        if sort=="recent": rows.sort(key=lambda r:r["id"],reverse=True)
        elif sort!="name": rows.sort(key=lambda r:(not bool(r["shop_status"]["open"]),str(r["display_name"]).casefold()))
        mini_showcase=nowup_merchant_drafts143.showcase_list(conn,city,q,category,open_now)
    finally:
        conn.close()
    return templates.TemplateResponse("marketplace_stores512.html",context(request,mini_showcase=mini_showcase,shops512=rows,city=city,q=q,category=category,open_now=open_now,sort=sort,marketplace_categories_enabled=enabled,marketplace_categories532=public_categories532,active_cities=cities))

@app.get("/profissionais", response_class=HTMLResponse)
def professionals(request: Request, category: str="", city: str="", neighborhood: str="", cep: str="", q: str="", business_type: str="", page: int=1):
    page=max(1,min(page,10000))
    conn=db(); where=["p.blocked=0 AND p.admission_status='approved'", public_business_scope()]; params=[]; cities=active_cities(get_settings(conn)); city=city.strip() or cities[0]
    for field,val in [("p.city",city),("p.neighborhood",neighborhood),("p.cep",cep)]:
        if val: where.append(f"{field} LIKE ?"); params.append(f"%{val}%")
    if q:
        where.append("(p.display_name LIKE ? OR p.services LIKE ? OR p.description LIKE ? OR EXISTS(SELECT 1 FROM professional_categories pcq JOIN categories cq ON cq.id=pcq.category_id WHERE pcq.professional_id=p.id AND cq.name LIKE ?) OR EXISTS(SELECT 1 FROM products pr WHERE pr.professional_id=p.id AND pr.available=1 AND (pr.name LIKE ? OR pr.description LIKE ? OR pr.category LIKE ?)))"); like=f"%{q.strip()}%"; params += [like,like,like,like,like,like,like]
    if category:
        where.append("EXISTS(SELECT 1 FROM professional_categories pc JOIN categories c ON c.id=pc.category_id WHERE pc.professional_id=p.id AND c.slug=?)"); params.append(category)
    if business_type in ("professional","restaurant","store","convenience","fashion","other"):
        where.append("p.business_type=?"); params.append(business_type)
    rows=conn.execute(f"""
      SELECT p.*,
       COALESCE((SELECT ROUND(AVG(stars),1) FROM reviews r WHERE r.professional_id=p.id),0) rating,
       (SELECT COUNT(*) FROM reviews r WHERE r.professional_id=p.id) review_count,
       COALESCE(NULLIF(p.cover_filename,''),NULLIF(p.avatar_filename,''),(SELECT filename FROM photos ph WHERE ph.professional_id=p.id ORDER BY is_cover DESC,id ASC LIMIT 1)) cover
      FROM professionals p WHERE {' AND '.join(where)}
      ORDER BY p.featured DESC,p.verified DESC,rating DESC,p.id DESC LIMIT 25 OFFSET ?
    """,[*params,(page-1)*24]).fetchall(); conn.close()
    has_more238=len(rows)>24; rows=rows[:24]
    return templates.TemplateResponse("professionals.html", context(request, professionals=rows, page238=page, has_more238=has_more238, next_url238=request.url.path+"?"+request.url.include_query_params(page=page+1).query, prev_url238=request.url.path+"?"+request.url.include_query_params(page=page-1).query, active_cities=cities, filters={"category":category,"city":city,"neighborhood":neighborhood,"cep":cep,"q":q,"business_type":business_type}))


def menu_rules89(conn, professional_id):
    groups={}
    for row in conn.execute("SELECT g.* FROM product_option_groups g JOIN products p ON p.id=g.product_id WHERE p.professional_id=? ORDER BY g.id",(professional_id,)):
        groups.setdefault(row["product_id"],[]).append(dict(row))
    zones=[dict(row) for row in conn.execute("SELECT * FROM professional_delivery_zones WHERE professional_id=? ORDER BY name",(professional_id,))]
    return groups,zones

def zone_key89(name):
    return " ".join("".join(c for c in unicodedata.normalize("NFD",name.strip()) if not unicodedata.combining(c)).casefold().split())

def validate_choices89(conn, product_id, chosen):

    mode=conn.execute("SELECT extras_mode FROM products WHERE id=?",(product_id,)).fetchone()
    if mode and mode["extras_mode"]=='none':return
    for group in conn.execute("SELECT * FROM product_option_groups WHERE product_id=?",(product_id,)):
        if mode and mode["extras_mode"] in ('all','selected') and group["name"]!='Adicionais':continue
        count=sum(option["group_id"]==group["id"] for option in chosen)
        if count>group["max_choices"]:raise HTTPException(400,f"{group['name']}: selecione até {group['max_choices']} opções.")
        if count<group["min_choices"]:raise HTTPException(400,f"{group['name']}: selecione pelo menos {group['min_choices']} opções.")

def delivery_quote89(conn, pro, neighborhood):
    zones=conn.execute("SELECT * FROM professional_delivery_zones WHERE professional_id=?",(pro["id"],)).fetchall()
    if not zones: return (pro["delivery_fee_cents"] or 0),neighborhood.strip()[:120]
    zone=next((z for z in zones if z["active"] and (nowup_neighborhoods267.canonical(pro["city"],z["name"]) or z["name_key"])==(nowup_neighborhoods267.canonical(pro["city"],neighborhood) or zone_key89(neighborhood))),None)
    if not zone: raise HTTPException(400,"Selecione um bairro atendido pela loja para entrega.")
    return zone["fee_cents"],zone["name"]

def merchant_overview89(conn, pro):
    lower,upper=order_day_bounds(datetime.now(SAO_PAULO_TZ).date())
    today=conn.execute("SELECT status,total_cents FROM orders WHERE professional_id=? AND created_at>=? AND created_at<?",(pro["id"],lower,upper)).fetchall()
    active=[dict(row) for row in conn.execute("SELECT id,order_code,customer_name,status,created_at,fulfillment_type FROM orders WHERE professional_id=? AND COALESCE(order_origin,'legacy')<>'external' AND status IN ('new','awaiting_payment','reviewing','awaiting_approval','revision_approved','confirmed','preparing','ready','out_for_delivery') ORDER BY id",(pro["id"],))]
    now=datetime.now(timezone.utc)
    for order in active:
        try: age=max(0,int((now-datetime.fromisoformat(order["created_at"])).total_seconds()/60))
        except ValueError: age=0
        order["age_minutes"]=age
        order["late"]=age>5 if order["status"] in ('new','awaiting_payment') else (age>int(pro["prep_minutes"] or 40) and order["status"] in ('confirmed','preparing'))
    return {"today_count":len(today),"completed_cents":sum(r["total_cents"] for r in today if r["status"]=='completed'),"pending":sum(o["status"] in ('new','awaiting_payment') for o in active),"active_count":len(active),"late_count":sum(o["late"] for o in active),"active_orders":active,"shop_status":shop_status(pro)}

@app.get("/painel/resumo89")
def pro_overview89(request: Request):
    u=require_user(request,"professional"); conn=db()
    try:
        p=conn.execute("SELECT * FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
        if not p: raise HTTPException(404)
        return JSONResponse(merchant_overview89(conn,p),headers={"Cache-Control":"no-store"})
    finally: conn.close()

@app.post("/painel/situacao89")
def pro_quick_status89(request: Request, business_status: str=Form(...)):
    u=require_user(request,"professional")
    if business_status not in ('open','paused'): raise HTTPException(400,"Situação inválida")
    conn=db()
    try:
        conn.execute("UPDATE professionals SET business_status=? WHERE user_id=?",(business_status,u["id"])); conn.commit()
    finally: conn.close()
    return RedirectResponse("/painel?ok=situacao#hoje",303)

@app.post("/painel/cardapio/grupos89")
def pro_group_save89(request: Request, product_id: int=Form(...), name: str=Form(...), min_choices: int=Form(0), max_choices: int=Form(1), group_id: int=Form(0)):
    u=require_user(request,"professional"); conn=db()
    try:
        p=require_premium_catalog(conn,u["id"])
        if not conn.execute("SELECT id FROM products WHERE id=? AND professional_id=?",(product_id,p["id"])).fetchone(): raise HTTPException(404)
        if not name.strip() or not 0<=min_choices<=max_choices<=20 or max_choices<1: raise HTTPException(400,"Informe um nome e limites entre 0 e 20; máximo deve ser maior ou igual ao mínimo e pelo menos 1.")
        if group_id:
            if not conn.execute("UPDATE product_option_groups SET name=?,min_choices=?,max_choices=? WHERE id=? AND product_id=?",(name.strip()[:80],min_choices,max_choices,group_id,product_id)).rowcount: raise HTTPException(404)
        else: conn.execute("INSERT INTO product_option_groups(product_id,name,min_choices,max_choices) VALUES(?,?,?,?)",(product_id,name.strip()[:80],min_choices,max_choices))
        conn.commit()
    finally: conn.close()
    return RedirectResponse("/painel?ok=grupo#adicionais",303)

@app.post("/painel/cardapio/grupos89/{group_id}/excluir")
def pro_group_delete89(request: Request, group_id: int):
    u=require_user(request,"professional"); conn=db()
    try:
        p=require_premium_catalog(conn,u["id"])
        group=conn.execute("SELECT g.* FROM product_option_groups g JOIN products p ON p.id=g.product_id WHERE g.id=? AND p.professional_id=?",(group_id,p["id"])).fetchone()
        if not group: raise HTTPException(404)
        conn.execute("UPDATE product_options SET group_id=0 WHERE group_id=? AND product_id=?",(group_id,group["product_id"]))
        conn.execute("DELETE FROM product_option_groups WHERE id=?",(group_id,)); conn.commit()
    finally: conn.close()
    return RedirectResponse("/painel?ok=grupo#adicionais",303)

@app.post("/painel/cardapio/adicionais/{option_id}/grupo89")
def pro_assign_group89(request: Request, option_id: int, group_id: int=Form(0)):
    u=require_user(request,"professional"); conn=db()
    try:
        p=require_premium_catalog(conn,u["id"])
        option=conn.execute("SELECT po.* FROM product_options po JOIN products pr ON pr.id=po.product_id WHERE po.id=? AND pr.professional_id=?",(option_id,p["id"])).fetchone()
        if not option: raise HTTPException(404)
        if group_id and not conn.execute("SELECT id FROM product_option_groups WHERE id=? AND product_id=?",(group_id,option["product_id"])).fetchone(): raise HTTPException(400,"Grupo de outro produto")
        conn.execute("UPDATE product_options SET group_id=? WHERE id=?",(group_id,option_id)); conn.commit()
    finally: conn.close()
    return RedirectResponse("/painel?ok=grupo#adicionais",303)

@app.post("/painel/cardapio/entregas89")
def pro_zone_save89(request: Request, name: str=Form(...), fee: str=Form("0"), eta_minutes: int=Form(40), active: Optional[str]=Form(None), zone_id: int=Form(0), manual: Optional[str]=Form(None)):
    u=require_user(request,"professional"); conn=db()
    try:
        p=require_premium_catalog(conn,u["id"])
        clean=nowup_neighborhoods267.canonical(p['city'],name)
        existing=conn.execute('SELECT * FROM professional_delivery_zones WHERE id=? AND professional_id=?',(zone_id,p['id'])).fetchone() if zone_id else None
        if zone_id and not existing: raise HTTPException(404,'Bairro não encontrado')
        if not clean:
            if existing and name==existing['name']:clean=name
            elif manual == '1':
                clean=' '.join(name.split())
                if not 2<=len(clean)<=120 or any(ord(ch)<32 for ch in clean):
                    raise HTTPException(400,'Informe um nome de bairro entre 2 e 120 caracteres.')
            else:raise HTTPException(400,'Selecione um bairro da lista ou use Adicionar bairro manualmente.')
        for other in conn.execute('SELECT id,name FROM professional_delivery_zones WHERE professional_id=?',(p['id'],)):
            if other['id']!=zone_id and zone_key89(nowup_neighborhoods267.canonical(p['city'],other['name']) or other['name'])==zone_key89(clean):
                raise HTTPException(400,'Este bairro já está cadastrado. Edite a taxa existente.')
        key=zone_key89(clean)
        if not key or not 5<=eta_minutes<=240: raise HTTPException(400,"Informe bairro e prazo entre 5 e 240 minutos")
        cents=price_to_cents(fee)
        try:
            if zone_id:
                if not conn.execute("UPDATE professional_delivery_zones SET name=?,name_key=?,fee_cents=?,eta_minutes=?,active=? WHERE id=? AND professional_id=?",(clean,key,cents,eta_minutes,1 if active else 0,zone_id,p["id"])).rowcount: raise HTTPException(404)
            else: conn.execute("INSERT INTO professional_delivery_zones(professional_id,name,name_key,fee_cents,eta_minutes,active) VALUES(?,?,?,?,?,?)",(p["id"],clean,key,cents,eta_minutes,1 if active else 0))
            conn.commit()
        except sqlite3.IntegrityError: raise HTTPException(400,"Este bairro já está cadastrado")
    finally: conn.close()
    return RedirectResponse("/painel?ok=entrega#bairros-entrega265",303)

@app.post("/painel/cardapio/entregas89/{zone_id}/excluir")
def pro_zone_delete89(request: Request, zone_id: int):
    u=require_user(request,"professional"); conn=db()
    try:
        p=require_premium_catalog(conn,u["id"])
        if not conn.execute("DELETE FROM professional_delivery_zones WHERE id=? AND professional_id=?",(zone_id,p["id"])).rowcount: raise HTTPException(404)
        conn.commit()
    finally: conn.close()
    return RedirectResponse("/painel?ok=entrega#bairros-entrega265",303)

def attach_cart_assets144(response):
    """Carrega o carrinho mesmo com uma base HTML anterior instalada."""
    body=response.body.decode("utf-8")
    if 'data-native-menu' not in body:
        return response
    assets=[]
    if '/static/cart144.css' not in body:
        assets.append('<link rel="stylesheet" href="/static/cart144.css?v=353">')
    if '/static/cart144.js' not in body:
        assets.append('<script src="/static/cart144.js?v=353" defer></script>')
    if '/static/categories142.js' not in body:
        assets.append('<script src="/static/categories142.js?v=145" defer></script>')
    body=re.sub(r'(/static/(?:categories142\.js|menu-swipe\.(?:js|css)))(?:\?v=[^"\s<]*)?',r'\1?v=145',body)
    if '/static/menu-swipe.css' not in body:
        assets.append('<link rel="stylesheet" href="/static/menu-swipe.css?v=145">')
    if '/static/menu-swipe.js' not in body:
        assets.append('<script src="/static/menu-swipe.js?v=145" defer></script>')
    if assets:
        markup=''.join(assets)
        response.body=(body.replace('</body>',markup+'</body>',1) if '</body>' in body else body+markup).encode("utf-8")
        response.headers['content-length']=str(len(response.body))
    if not assets:
        response.body=body.encode('utf-8')
        response.headers['content-length']=str(len(response.body))
    response.headers['Cache-Control']='no-store'
    return response

@app.get("/p/{slug}", response_class=HTMLResponse)
def profile(request: Request, slug: str):
    current=current_user(request)
    conn=db()
    p=conn.execute("""
      SELECT p.*,
       COALESCE((SELECT ROUND(AVG(stars),1) FROM reviews r WHERE r.professional_id=p.id),0) rating,
       (SELECT COUNT(*) FROM reviews r WHERE r.professional_id=p.id) review_count
      FROM professionals p WHERE p.slug=? AND p.blocked=0 AND p.admission_status='approved' AND p.plan_active!='none'
    """,(slug,)).fetchone()
    if not p: conn.close(); raise HTTPException(404,"Profissional não encontrado")
    conn.execute("UPDATE professionals SET views=views+1 WHERE id=?",(p["id"],))
    conn.execute("INSERT INTO analytics_events(professional_id,event_type,created_at) VALUES(?,?,?)",(p["id"],"profile_view",now_iso())); conn.commit()
    photos=conn.execute("SELECT * FROM photos WHERE professional_id=? ORDER BY is_cover DESC,id DESC",(p["id"],)).fetchall()
    posts=conn.execute("SELECT * FROM posts WHERE professional_id=? ORDER BY id DESC",(p["id"],)).fetchall()
    reviews=conn.execute("SELECT r.*,u.name FROM reviews r JOIN users u ON u.id=r.customer_id WHERE r.professional_id=? ORDER BY r.id DESC",(p["id"],)).fetchall()
    cats=conn.execute("SELECT c.* FROM categories c JOIN professional_categories pc ON pc.category_id=c.id WHERE pc.professional_id=?",(p["id"],)).fetchall()
    product_count=conn.execute("SELECT COUNT(*) FROM products WHERE professional_id=? AND available=1",(p["id"],)).fetchone()[0] if p["is_premium"] and p["offer_mode"] in ("menu","catalog") else 0
    products=[]; menu_categories=[]; product_options={}; subcategories261=[]; grouped_products260={}
    if p["is_premium"] and p["offer_mode"] in ("menu","catalog"):
        products=conn.execute("""SELECT pr.* FROM products pr
          WHERE pr.professional_id=?
          AND (lower(pr.category)='combos' OR NOT EXISTS(SELECT 1 FROM product_categories pc WHERE pc.professional_id=pr.professional_id AND lower(pc.name)=lower(pr.category))
            OR EXISTS(SELECT 1 FROM product_categories pc WHERE pc.professional_id=pr.professional_id AND lower(pc.name)=lower(pr.category) AND pc.active=1))
          ORDER BY COALESCE((SELECT pc.sort_order FROM product_categories pc WHERE pc.professional_id=pr.professional_id AND lower(pc.name)=lower(pr.category) LIMIT 1),999999),pr.category,pr.sort_order,pr.id DESC""",(p["id"],)).fetchall()
        products=attach_prices(conn,p["id"],products)
        products, grouped_products260=nowup_groups260.public_catalog(products)
        subcategories261=nowup_subcategories448.public_rows(conn,p["id"])
        menu_categories=[]
        for product in products:
            category=(product["category"] or "Geral").strip() or "Geral"
            if category not in menu_categories: menu_categories.append(category)
        product_options={}
        for row in nowup_ingredients320.option_photos332(conn,p["id"],conn.execute("""SELECT po.* FROM product_options po JOIN products pr ON pr.id=po.product_id
          WHERE pr.professional_id=? AND po.available=1 ORDER BY po.sort_order,po.id""",(p["id"],)).fetchall()):
            product_options.setdefault(row["product_id"],[]).append(row)
    product_groups,delivery_zones=menu_rules89(conn,p["id"])
    can_review=False
    if current and current["role"]=="customer":
        can_review=bool(conn.execute("SELECT 1 FROM orders WHERE customer_id=? AND professional_id=? AND status='completed' LIMIT 1",(current["id"],p["id"])).fetchone())
    conn.close()
    pub=nowup_links352.public_links(p); pub["document_masked"]=mask_doc(pub["document"])
    has_contact=(pub["contact_target"]=="external" and bool(pub["external_url"])) or (pub["contact_target"]!="external" and bool(re.sub(r"\D","",pub["whatsapp"] or "")))
    pub["contact_link"]=""
    status=shop_status(p)
    return attach_cart_assets144(templates.TemplateResponse("profile.html", context(request, pro=pub, products=products, product_options=product_options, product_groups=product_groups, delivery_zones=delivery_zones, menu_categories=menu_categories, grouped_products260=grouped_products260, subcategories261=subcategories261, photos=photos, posts=posts, reviews=reviews, pro_categories=cats, product_count=product_count, shop_status=status, hours_lines=business_hours_lines(p), can_review=can_review)))

@app.get("/p/{slug}/menu", response_class=HTMLResponse)
def native_menu(request: Request, slug: str):
    conn=db(); p=conn.execute("SELECT * FROM professionals WHERE slug=? AND blocked=0 AND admission_status='approved' AND plan_active IN ('cardapio','ambos','completo')",(slug,)).fetchone()
    if not p: conn.close(); raise HTTPException(404,"Empresa não encontrada")
    if not p["is_premium"] or p["offer_mode"] not in ("menu","catalog"):
        conn.close(); return RedirectResponse(f"/p/{slug}?recurso=premium",303)
    products=conn.execute("""SELECT pr.* FROM products pr
      WHERE pr.professional_id=?
      AND (lower(pr.category)='combos' OR NOT EXISTS(SELECT 1 FROM product_categories pc WHERE pc.professional_id=pr.professional_id AND lower(pc.name)=lower(pr.category))
        OR EXISTS(SELECT 1 FROM product_categories pc WHERE pc.professional_id=pr.professional_id AND lower(pc.name)=lower(pr.category) AND pc.active=1))
      ORDER BY COALESCE((SELECT pc.sort_order FROM product_categories pc WHERE pc.professional_id=pr.professional_id AND lower(pc.name)=lower(pr.category) LIMIT 1),999999),pr.category,pr.sort_order,pr.id DESC""",(p["id"],)).fetchall()
    products=attach_prices(conn,p["id"],products)
    products, grouped_products260=nowup_groups260.public_catalog(products)
    subcategories261=nowup_subcategories448.public_rows(conn,p["id"])
    menu_categories=[]
    for product in products:
        category=(product["category"] or "Geral").strip() or "Geral"
        if category not in menu_categories: menu_categories.append(category)
    product_options={}
    for row in nowup_ingredients320.option_photos332(conn,p["id"],conn.execute("""SELECT po.* FROM product_options po JOIN products pr ON pr.id=po.product_id
      WHERE pr.professional_id=? AND po.available=1 ORDER BY po.sort_order,po.id""",(p["id"],)).fetchall()):
        product_options.setdefault(row["product_id"],[]).append(row)
    conn.execute("UPDATE professionals SET menu_clicks=menu_clicks+1 WHERE id=?",(p["id"],))
    conn.execute("INSERT INTO analytics_events(professional_id,event_type,created_at) VALUES(?,?,?)",(p["id"],"menu_click",now_iso())); conn.commit()
    product_groups,delivery_zones=menu_rules89(conn,p["id"]); conn.close()
    status=shop_status(p)
    return attach_cart_assets144(attach_food_assets(templates.TemplateResponse("menu.html", context(request, pro=nowup_links352.public_links(p), products=products, product_options=product_options, product_groups=product_groups, delivery_zones=delivery_zones, menu_categories=menu_categories, grouped_products260=grouped_products260, subcategories261=subcategories261, shop_status=status))))

def options_single158(conn, product_id, raw_options):
    if not isinstance(raw_options,list):raise HTTPException(400,"Adicionais inválidos.")
    ids=[]
    for raw in raw_options:
        if isinstance(raw,dict):
            if raw.get('quantity',1)!=1:raise HTTPException(400,"Agora é permitida uma porção de cada adicional. Atualize o item no carrinho.")
            raw=raw.get('id')
        if type(raw) is not int or raw<1:raise HTTPException(400,"Adicional inválido.")
        oid=raw
        if oid not in ids:ids.append(oid)
    product=conn.execute("SELECT extras_mode,customization192 FROM products WHERE id=?",(product_id,)).fetchone()
    limit=conn.execute("SELECT MAX(max_choices) FROM product_option_groups WHERE product_id=?",(product_id,)).fetchone()[0] or 3
    if len(ids)>limit or (ids and product["extras_mode"]=="none"):raise HTTPException(400,"Confira o limite de adicionais deste produto.")
    chosen=[]
    for oid in ids:
        row=conn.execute("SELECT * FROM product_options WHERE id=? AND product_id=? AND available=1",(oid,product_id)).fetchone()
        if not row:raise HTTPException(400,"Um adicional ficou indisponível. Atualize o item no carrinho.")
        chosen.append(row)
    return charge_options(chosen,parse_config(product['customization192']))

@app.get('/api/cart-completion247')
def cart_completion247(request: Request, request_key: str):
    user=require_user(request,'customer')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,128}',request_key):raise HTTPException(400,'Identificador inválido')
    conn=db()
    try:
        row=conn.execute('SELECT p.slug FROM checkout_requests229 r JOIN orders o ON o.id=r.order_id JOIN professionals p ON p.id=r.professional_id WHERE r.customer_id=? AND r.request_key=? AND o.customer_id=?',(user['id'],request_key,user['id'])).fetchone()
        return JSONResponse({'confirmed':bool(row),'path':'/p/'+row['slug'] if row else None},headers={'Cache-Control':'private, no-store'})
    finally:conn.close()

@app.post("/p/{slug}/menu/pedido", dependencies=[Depends(checkout_fields)])
def native_menu_order(request: Request, slug: str, customer_name: str=Form(...), customer_phone: str=Form(...), fulfillment_type: str=Form("pickup"), payment_method: str=Form("pix"), address: str=Form(""), neighborhood: str=Form(""), address_reference: str=Form(""), change_for: str=Form(""), notes: str=Form(""), cart_json: str=Form(...), save_address: Optional[str]=Form(None), order_channel: str=Form("internal"), request_key: str=Form(""), scheduled_for380: str=Form(""), basket_key391: str=Form("")):
    logged=current_user(request)
    conn=db()
    try:
        p=conn.execute("SELECT * FROM professionals WHERE slug=? AND blocked=0 AND admission_status='approved' AND plan_active IN ('cardapio','ambos','completo') AND EXISTS(SELECT 1 FROM users owner255 WHERE owner255.id=professionals.user_id AND owner255.is_active=1)",(slug,)).fetchone()
        if not p: conn.close(); raise HTTPException(404)
        check_store(request,p["id"])
        if p['is_demo'] and slug in ('nowup-moda-demonstracao','nowup-moda-modelo'):
            conn.close();raise HTTPException(409,'Loja de demonstração: produtos e preços ilustrativos, sem pedidos reais.')
        if logged and logged['id']==p['user_id']:
            conn.close(); raise HTTPException(403,"Você pode visualizar sua loja, mas não fazer pedidos nela.")
        if not logged or logged['role'] != 'customer':
            conn.close()
            return RedirectResponse('/p/'+quote(slug,safe='')+'/menu?conta=1',303)
        customer_name=str(logged.get('name') or customer_name).strip()
        customer_phone=normalize_phone(logged.get('phone') or customer_phone)
        if not customer_name.strip() or len(customer_name.strip())<2 or not normalize_phone(customer_phone):
            conn.close(); raise HTTPException(400,'Informe nome e WhatsApp válidos')
        if not p["is_premium"] or p["offer_mode"] not in ("menu","catalog"):
            conn.close(); raise HTTPException(403,"Ative um plano com cardápio ou catálogo para usar este recurso")
        from nowup_plans339 import require_internal_checkout405
        require_internal_checkout405(p,request,order_channel)
        check_store(request,p["id"])
        from nowup_checkout229 import begin_checkout, completed_response
        existing,checkout_key229,checkout_hash229=begin_checkout(conn,logged['id'],p['id'],request_key,{
            'cart':cart_json,'name':customer_name,'phone':customer_phone,'fulfillment':fulfillment_type,
            'payment':payment_method,'address':address,'neighborhood':neighborhood,
            'reference':address_reference,'change':change_for,'notes':notes,'channel':order_channel,'scheduled_for380':scheduled_for380})
        if existing:
            conn.close()
            return completed_response(slug,existing,request)
        # Re-read inside the transaction; PostgreSQL also locks this store until commit.
        lock255=" FOR UPDATE" if getattr(conn,'dialect','sqlite')=='postgres' else ""
        p=conn.execute("SELECT * FROM professionals WHERE id=? AND blocked=0 AND admission_status='approved' AND plan_active IN ('cardapio','ambos','completo') AND EXISTS(SELECT 1 FROM users owner255 WHERE owner255.id=professionals.user_id AND owner255.is_active=1)"+lock255,(p['id'],)).fetchone()
        if not p:raise HTTPException(409,"Esta loja não está recebendo pedidos. Revise seu carrinho.")
        require_internal_checkout405(p,request,order_channel)
        check_store(request,p["id"])
        clean_items,subtotal,delivery_fee,neighborhood,total,change_for_cents=nowup_storeapp257.validate(globals(),conn,p,cart_json,fulfillment_type,payment_method,address,neighborhood,change_for,scheduled_for380)
        customer_id=logged['id'] if logged else None
        from nowup_checkout_mode546 import mode_for, status_for
        checkout_mode=mode_for(conn,p,False)
        first_status=status_for(checkout_mode)
        created=now_iso(); tracking_token=secrets.token_urlsafe(24)
        cur=conn.execute("""INSERT INTO orders(professional_id,customer_id,customer_name,customer_phone,fulfillment_type,address,notes,status,total_cents,whatsapp_opened,created_at,updated_at,subtotal_cents,delivery_fee_cents,neighborhood,address_reference,change_for_cents,tracking_token)
          VALUES(?,?,?,?,?,?,?,?,?,0,?,?,?,?,?,?,?,?)""",(p["id"],customer_id,customer_name.strip()[:120],customer_phone.strip()[:30],fulfillment_type,address.strip()[:300],notes.strip()[:500],first_status,total,created,created,subtotal,delivery_fee,neighborhood.strip()[:120],address_reference.strip()[:220],change_for_cents,tracking_token))
        if not logged:
            conn.execute('INSERT INTO guest_order_limits(professional_id,phone,created_at) VALUES(?,?,?)',(p['id'],normalize_phone(customer_phone),created))
            conn.execute('DELETE FROM guest_order_limits WHERE created_at<?',((datetime.now(timezone.utc)-timedelta(days=2)).isoformat(),))
        order_id=cur.lastrowid
        from nowup_inventory391 import attach
        attach(conn,dict(p),customer_id,basket_key391,clean_items,order_id)
        nowup_scheduling380.save(conn,order_id,p,scheduled_for380)
        order_code=f"NU-{order_id:06d}"; conn.execute("UPDATE orders SET payment_method=?,order_code=?,order_origin='nowup',checkout_mode546=? WHERE id=?",(payment_method,order_code,checkout_mode,order_id))
        if checkout_mode=='whatsapp':
            conn.execute("UPDATE orders SET whatsapp_opened=1 WHERE id=?",(order_id,))
            __import__('nowup_inventory391').order_status(conn,order_id,'cancelled')
        conn.execute("INSERT INTO order_status_history(order_id,status,created_at) VALUES(?,?,?)",(order_id,first_status,created))
        for product,qty,item_notes,chosen,unit in clean_items:
            item_cur=conn.execute("INSERT INTO order_items(order_id,product_id,product_name,quantity,unit_price_cents,notes,combo_pack305) VALUES(?,?,?,?,?,?,?)",(order_id,product["id"],product["name"],qty,unit,item_notes,product.get("combo_pack305", "")))
            from nowup_inventory391 import snapshot as fashion_snapshot391
            fashion_snapshot391(conn,item_cur.lastrowid,product)
            from nowup_weight370 import snapshot
            snapshot(conn,item_cur.lastrowid,product)
            for option in chosen: conn.execute("INSERT INTO order_item_options(order_item_id,option_id,option_name,price_cents) VALUES(?,?,?,?)",(item_cur.lastrowid,option["id"],option["name"],option["price_cents"]))
        if customer_id and fulfillment_type=="delivery" and save_address:
            conn.execute("UPDATE users SET address=?,neighborhood=?,address_reference=? WHERE id=? AND role='customer'",
                         (address.strip()[:300],neighborhood.strip()[:120],address_reference.strip()[:220],logged["id"]))
        if checkout_mode!='whatsapp':
            conn.execute("INSERT INTO notifications(user_id,title,message,link,created_at) VALUES(?,?,?,?,?)",(p["user_id"],"Novo pedido no NowUp",f"{order_code} — {customer_name.strip()[:120]}",f"/painel#pedido-{order_id}",created))
            nowup_push75.enqueue_on_connection(conn,p["user_id"],order_id)
            # Confirm receipt without claiming the shop has accepted the order.
            received=conn.execute("INSERT INTO notifications(user_id,title,message,link,created_at) VALUES(?,?,?,?,?)",(customer_id,"Pedido enviado à loja",f"{order_code} enviado. Aguardando aceite da loja.",f"/pedido/{tracking_token}",created))
            nowup_alerts112.enqueue(conn,customer_id,received.lastrowid,{'title':'Pedido enviado à loja','body':f'{order_code} enviado. Aguardando aceite da loja.','url':f'/pedido/{tracking_token}','tag':f'nowup-recebido-{order_id}'})
        from nowup_checkout229 import remember_checkout
        remember_checkout(conn,logged['id'],p['id'],checkout_key229,checkout_hash229,order_id,created)
        conn.commit(); conn.close()
        return completed_response(slug,tracking_token,request)
    finally:
        conn.close()

ORDER_STATUS_LABELS={
  "whatsapp_finalized":"Finalizado no cardápio - WhatsApp",
  "awaiting_payment":"Aguardando Confirmação de Pagamento",
  "new":"Aguardando aceite", "confirmed":"Pedido aceito", "preparing":"Em preparo",
  "reviewing":"Em conferência", "awaiting_approval":"Aguardando aprovação do cliente", "revision_approved":"Alteração aprovada",
  "ready":"Pronto", "out_for_delivery":"Saiu para entrega", "completed":"Concluído",
  "cancelled":"Cancelado", "rejected":"Recusado"
}

def tracked_order(conn, token: str):
    return conn.execute("""SELECT o.*,p.display_name,p.slug,p.whatsapp,p.prep_minutes,p.pix_key,p.pix_key_type,p.pix_receiver_name,p.pix_receiver_city,p.business_type AS store_business_type
      FROM orders o JOIN professionals p ON p.id=o.professional_id
      WHERE o.tracking_token=?""",(token,)).fetchone()

def order_whatsapp_message(conn, order):
    payment_labels={"pix":"Pix","cash":"Dinheiro","credit":"Cartão de crédito","debit":"Cartão de débito","on_delivery":"Combinar no atendimento"}
    items=conn.execute("SELECT * FROM order_items WHERE order_id=? ORDER BY id",(order["id"],)).fetchall()
    lines=[f"Olá! Quero falar sobre o pedido {order['order_code']} feito pelo NowUp:",""]
    for item in items:
        lines.append(f"{item['quantity']}x {item['product_name']} — R$ {(item['unit_price_cents']*item['quantity'])/100:.2f}")
        if item["notes"]: lines.append(f"   Obs.: {item['notes']}")
    lines += ["",f"Total: R$ {order['total_cents']/100:.2f}",f"Pagamento: {payment_labels.get(order['payment_method'],'A combinar')}",f"Cliente: {order['customer_name']}"]
    return "\n".join(lines)

@app.get("/pedido/{token}", response_class=HTMLResponse)
def order_tracking(request: Request, token: str):
    conn=db(); order=tracked_order(conn,token)
    if not order: conn.close(); raise HTTPException(404,"Pedido não encontrado")
    viewer=current_user(request)
    owner426=conn.execute('SELECT user_id FROM professionals WHERE id=?',(order['professional_id'],)).fetchone()[0]
    # Customer links must resolve under the store path before reading its cookie.
    # The explicit merchant entry remains available for old WhatsApp messages.
    if order['order_origin']=='external' and request.url.path=='/pedido/'+token and not (viewer and viewer['id']==owner426):
        conn.close()
        return RedirectResponse('/p/'+quote(order['slug'],safe='')+'/pedido/'+token+('?lojista=1' if request.query_params.get('lojista')=='1' else ''),303,headers={'Cache-Control':'private, no-store'})
    private348=bool(viewer and viewer['id'] in (order['customer_id'],owner426))
    if not private348:
        if order['created_at']<(datetime.now(timezone.utc)-timedelta(days=7)).isoformat():
            conn.close();raise HTTPException(404,'Link expirado. Consulte seus pedidos na sua conta.')
        conn.close()
        merchant398=request.query_params.get('lojista')=='1'
        response=templates.TemplateResponse('order_public348.html',context(request,tracking_status348=ORDER_STATUS_LABELS.get(order['status'],'Em andamento'),merchant_login398=merchant398,merchant_store398=order['display_name'] if merchant398 else '',customer_order426=token if order['order_origin']=='external' else ''),headers={'Cache-Control':'private, no-store','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex, nofollow'})
        if merchant398:response.set_cookie('nowup_merchant_order398',token,max_age=1800,httponly=True,secure=os.getenv('NOWUP_HTTPS')=='1' or request.url.scheme=='https',samesite='lax',path='/')
        return response
    items=conn.execute("SELECT * FROM order_items WHERE order_id=? ORDER BY id",(order["id"],)).fetchall(); options={}
    for option in conn.execute("""SELECT oio.* FROM order_item_options oio JOIN order_items oi ON oi.id=oio.order_item_id
      WHERE oi.order_id=? ORDER BY oio.id""",(order["id"],)).fetchall(): options.setdefault(option["order_item_id"],[]).append(option)
    history=conn.execute("SELECT * FROM order_status_history WHERE order_id=? ORDER BY id",(order["id"],)).fetchall()
    products377=conn.execute("SELECT * FROM products WHERE professional_id=? ORDER BY name",(order["professional_id"],)).fetchall() if viewer["role"]=="professional" else []
    conn.close()
    viewer=current_user(request)
    clear_cart200=bool(viewer and viewer['id']==order['customer_id'] and request.cookies.get('nowup_cart_completed_token')==token)
    response=templates.TemplateResponse("order_tracking.html",context(request,order=order,items=items,options=options,history=history,status_labels=ORDER_STATUS_LABELS,clear_cart200=clear_cart200,products=products377,order_items_by_order={order["id"]:items},order_link377=True,management_order_url378=(os.getenv("NOWUP_PUBLIC_ORIGIN") or os.getenv("NOWUP_BASE_URL") or str(request.base_url)).rstrip("/")+"/pedido/"+token))
    if clear_cart200:
        response.delete_cookie('nowup_cart_completed_token')
        response.delete_cookie('nowup_cart_completed')
    response.headers['Cache-Control']='no-store'
    response.headers['Referrer-Policy']='same-origin'
    response.headers['X-Robots-Tag']='noindex, nofollow'
    return response

@app.get("/pedido/{token}/status")
def order_tracking_status(request: Request, token: str):
    conn=db(); order=tracked_order(conn,token)
    paid=bool(order and nowup_notinha401.payment_checked(conn,order))
    conn.close()
    if order and order['created_at']<(datetime.now(timezone.utc)-timedelta(days=7)).isoformat():
        viewer=current_user(request)
        if not viewer or viewer['id']!=order['customer_id']:raise HTTPException(404,'Link expirado')
    if not order: raise HTTPException(404,"Pedido não encontrado")
    return JSONResponse({"payment_confirmed":paid,"status":order["status"],"label":ORDER_STATUS_LABELS.get(order["status"],order["status"]),"updated_at":order["updated_at"]},headers={"Cache-Control":"private, no-store","Referrer-Policy":"no-referrer","X-Robots-Tag":"noindex, nofollow"})

@app.post("/pedido/{token}/whatsapp")
def order_tracking_whatsapp(request: Request, token: str):
    conn=db(); order=tracked_order(conn,token)
    if not order: conn.close(); raise HTTPException(404,"Pedido não encontrado")
    viewer=current_user(request)
    owner=conn.execute("SELECT user_id FROM professionals WHERE id=?",(order["professional_id"],)).fetchone()[0]
    if not viewer or viewer["id"] not in (order["customer_id"],owner):
        conn.close();raise HTTPException(403,"Entre na conta responsável por este pedido")
    message=order_whatsapp_message(conn,order); conn.execute("UPDATE orders SET whatsapp_opened=1 WHERE id=?",(order["id"],)); conn.commit(); conn.close()
    return RedirectResponse("/pedido/"+quote(token,safe=""),303)

@app.get("/p/{slug}/contato")
def public_store_contact(slug: str):
    return RedirectResponse('/p/'+quote(slug,safe=''),303)

@app.post("/p/{slug}/whatsapp")
def whatsapp_click(slug: str):
    return public_store_contact(slug)

@app.get("/p/{slug}/cardapio")
def menu_click(request: Request, slug: str):
    request.state.store_app256=nowup_storeapp256.store(globals(),slug)
    return native_menu(request,slug)

@app.get("/p/{slug}/link")
def external_click(slug: str):
    return nowup_links352.destination(globals(),slug,'site')

@app.get("/p/{slug}/social/{network}")
def social_click(slug: str, network: str):
    return nowup_links352.destination(globals(),slug,network)

@app.get("/cadastro/cliente", response_class=HTMLResponse)
def signup_customer_page(request: Request): return templates.TemplateResponse("signup_customer.html", context(request))

@app.post("/cadastro/cliente")
def signup_customer(name: str=Form(...), email: str=Form(...), phone: str=Form(""), password: str=Form(...), password_confirm: str=Form(...), accept_terms: Optional[str]=Form(None), address: str=Form(""), neighborhood: str=Form(""), city: str=Form(""), state: str=Form(""), marketing_email309: Optional[str]=Form(None), marketing_whatsapp309: Optional[str]=Form(None)):
    if not all(v.strip() for v in (name,address,neighborhood,city)) or state not in nowup_admin205.UFS:
        return RedirectResponse("/cadastro/cliente?erro=endereco",303)
    normalized_email=normalize_email(email)
    admin_email=os.getenv("NOWUP_ADMIN_EMAIL", "admin@nowup.local").strip().lower()
    if not normalized_email:
        return RedirectResponse("/cadastro/cliente?erro=email_invalido",303)
    if normalized_email == admin_email:
        return RedirectResponse("/cadastro/cliente?erro=admin",303)
    if not normalize_phone(phone):
        return RedirectResponse("/cadastro/cliente?erro=telefone",303)
    if not 8<=len(password)<=128:
        return RedirectResponse("/cadastro/cliente?erro=senha",303)
    if password != password_confirm:
        return RedirectResponse("/cadastro/cliente?erro=confirmacao",303)
    if not accept_terms:
        return RedirectResponse("/cadastro/cliente?erro=termos",303)
    if not email_service_configured():
        return RedirectResponse("/cadastro/cliente?erro=email_indisponivel",303)
    token,expires=verification_token()
    conn=db()
    try:
        cur=conn.execute(
            "INSERT INTO users(role,name,email,phone,password_hash,email_verified,verification_token,verification_expires_at,created_at) VALUES('customer',?,?,?,?,?,?,?,?)",
            (name.strip(),normalized_email,phone.strip(),hash_password(password),0,token,expires,now_iso())
        )
        uid=cur.lastrowid
        conn.execute("UPDATE users SET address=?,neighborhood=?,city=?,state=? WHERE id=?",(address.strip()[:300],neighborhood.strip()[:120],city.strip()[:120],state,uid))
        nowup_marketing309.save(conn,uid,marketing_email309=="1",marketing_whatsapp309=="1",source="signup")
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close(); return RedirectResponse("/cadastro/cliente?erro=email",303)
    conn.close()
    if not send_verification(normalized_email,name.strip(),token):
        return RedirectResponse("/cadastro/aguardando?erro=envio_email",303)
    return RedirectResponse("/cadastro/aguardando",303)

@app.get("/cadastro/profissional", response_class=HTMLResponse)
def signup_pro_page(request: Request):
    return templates.TemplateResponse("signup_professional.html", context(request, active_cities=['Ubatuba'], segments532=nowup_marketplace532.BY_SLUG))

@app.post("/cadastro/profissional")
def signup_professional(name: str=Form(...), email: str=Form(...), phone: str=Form(...), password: str=Form(...), password_confirm: str=Form(...), accept_terms: Optional[str]=Form(None), doc_type: str=Form("CNPJ"), document: str=Form(""), business_type: str=Form("professional"), offer_mode: str=Form("services"), plan: str=Form(...), city: str=Form(...), neighborhood: str=Form(""), cep: str=Form(""), description: str=Form(""), services: str=Form(""), category_ids: list[int]=Form(default=[]), address: str=Form(""), state: str=Form(""), legal_name: str=Form(""), owner_name: str=Form(""), owner_cpf: str=Form(""), owner_role: str=Form(""), facade: Optional[UploadFile]=File(None), company: Optional[UploadFile]=File(None), identity: Optional[UploadFile]=File(None), address_proof: Optional[UploadFile]=File(None), category_choice346: str=Form(""), business_segment346: str=Form(""), marketing_email372: str=Form(""), online_start528: str=Form(""), online_end528: str=Form(""), online_days528: list[str]=Form(default=[])):
    initial_hours={day:{"enabled":day in online_days528,"start":online_start528,"end":online_end528} for day in DAYS}
    if not valid_business_hours(initial_hours):
        return RedirectResponse('/cadastro/profissional?erro=horarios',303)
    if not all(v.strip() for v in (name,address,neighborhood,city)) or state not in nowup_admin205.UFS:
        return RedirectResponse("/cadastro/profissional?erro=endereco",303)
    if plan not in ('cardapio','ambos','completo'):
        return RedirectResponse('/cadastro/profissional?erro=plano',303)
    if offer_mode not in ('menu','catalog'):
        return RedirectResponse('/cadastro/profissional?erro=plano',303)
    from nowup_plans339 import showcase_city409
    if plan in ('ambos','completo') and not showcase_city409(city,state):
        return RedirectResponse('/cadastro/profissional?erro=cidade_vitrine',303)
    if plan=='ambos':plan='completo'
    if business_type=='fashion':offer_mode='catalog'
    import nowup_verification257 as verification
    simple346=plan=='cardapio'
    fields257 = dict(legal_name=legal_name,owner_name=owner_name,owner_cpf=owner_cpf,owner_role=owner_role)
    raw_document346=document.strip()
    document = re.sub(r'\D','',document)
    docs257={}
    if not simple346:
        if doc_type != 'CNPJ': raise HTTPException(400,'Para a vitrine, informe o CNPJ da empresa.')
        docs257=verification.evidence(fields257,dict(facade=facade,company=company,identity=identity,address_proof=address_proof),document)
    elif doc_type not in ('CPF','CNPJ') or (raw_document346 and not verification.valid_doc(document,11 if doc_type=='CPF' else 14)):
        return RedirectResponse('/cadastro/profissional?erro=documento',303)
    custom346='Moda e acessórios' if business_type=='fashion' else business_segment346.strip()
    if len(custom346)>100 or ((category_choice346=='other' or business_type=='other') and not custom346):
        return RedirectResponse('/cadastro/profissional?erro=segmento',303)
    normalized_email=normalize_email(email)
    admin_email=os.getenv("NOWUP_ADMIN_EMAIL", "admin@nowup.local").strip().lower()
    if not normalized_email:
        return RedirectResponse("/cadastro/profissional?erro=email_invalido",303)
    if normalized_email == admin_email:
        return RedirectResponse("/cadastro/profissional?erro=admin",303)
    if not normalize_phone(phone):
        return RedirectResponse("/cadastro/profissional?erro=telefone",303)
    if not 8<=len(password)<=128:
        return RedirectResponse("/cadastro/profissional?erro=senha",303)
    if password != password_confirm:
        return RedirectResponse("/cadastro/profissional?erro=confirmacao",303)
    if not accept_terms:
        return RedirectResponse("/cadastro/profissional?erro=termos",303)
    if not email_service_configured():
        return RedirectResponse("/cadastro/profissional?erro=email_indisponivel",303)
    if business_type not in ("professional","restaurant","store","convenience","fashion","other"):
        business_type="other"
    cities=active_cities()
    city=city.strip()[:120]
    if not simple346 and not showcase_city409(city,state):
        return RedirectResponse('/cadastro/profissional?erro=cidade_vitrine',303)
    selected346=category_ids[:1]
    if category_choice346:
        if category_choice346=='other':selected346=[]
        elif category_choice346.isdigit():selected346=[int(category_choice346)]
        else:return RedirectResponse('/cadastro/profissional?erro=categoria',303)
    if not simple346 and not selected346 and not custom346:
        return RedirectResponse('/cadastro/profissional?erro=categoria',303)
    token,expires=verification_token()
    conn=db()
    try:
        cur=conn.execute(
            "INSERT INTO users(role,name,email,phone,password_hash,email_verified,verification_token,verification_expires_at,created_at) VALUES('professional',?,?,?,?,?,?,?,?)",
            (name.strip(),normalized_email,phone.strip(),hash_password(password),0,token,expires,now_iso())
        ); uid=cur.lastrowid
        slug=unique_slug(conn,name)
        offer_mode=offer_mode if offer_mode in ("services","menu","catalog") else "services"
        cur=conn.execute("INSERT INTO professionals(user_id,slug,display_name,doc_type,document,whatsapp,city,neighborhood,cep,description,services,business_type,offer_mode,plan_active,plan_requested,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (uid,slug,name.strip(),doc_type,document.strip(),phone.strip(),city.strip(),neighborhood.strip(),cep.strip(),description.strip(),services.strip(),business_type,offer_mode,'none',plan,now_iso())); pid=cur.lastrowid
        conn.execute('UPDATE professionals SET business_hours=?,opening_hours=? WHERE id=?',(json.dumps(initial_hours),'Horários automáticos configurados',pid))
        if docs257: verification.save(conn,pid,fields257,docs257)
        conn.execute('UPDATE professionals SET simple_menu346=?,business_segment346=? WHERE id=?',(int(simple346),custom346,pid))
        if business_type=='fashion':
            category385=conn.execute("SELECT id FROM categories WHERE slug='moda-e-acessorios'").fetchone()
            selected346=[category385[0]]
            nowup_fashion385.seed(conn,pid,now_iso())
        if selected346:
            valid346=conn.execute('SELECT id FROM categories WHERE id=? AND active=1',(selected346[0],)).fetchone()
            if not valid346:
                conn.rollback();conn.close();return RedirectResponse('/cadastro/profissional?erro=categoria',303)
        else:
            conn.execute("INSERT OR IGNORE INTO categories(name,slug,icon,sort_order,active) VALUES('Outros comércios','outros-comercios','🏪',999,1)")
            selected346=[conn.execute("SELECT id FROM categories WHERE slug='outros-comercios'").fetchone()[0]]
        conn.execute("UPDATE professionals SET address=?,state=? WHERE id=?",(address.strip()[:300],state,pid))
        conn.execute("UPDATE users SET address=?,neighborhood=?,city=?,state=? WHERE id=?",(address.strip()[:300],neighborhood.strip()[:120],city,state,uid))
        for cid in selected346:
            conn.execute("INSERT OR IGNORE INTO professional_categories(professional_id,category_id) VALUES(?,?)",(pid,cid))
        conn.execute("UPDATE professionals SET blocked=1,admission_status='pending' WHERE id=?",(pid,))
        nowup_communication372.signup(conn,pid,now_iso(),marketing_email372=="1")
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback(); conn.close(); return RedirectResponse("/cadastro/profissional?erro=email",303)
    conn.close()
    if not send_verification(normalized_email,name.strip(),token):
        return RedirectResponse("/cadastro/aguardando?erro=envio_email",303)
    return RedirectResponse("/cadastro/aguardando",303)

@app.get("/cadastro/sucesso", response_class=HTMLResponse)
def signup_success(request: Request, tipo: str="cliente"):
    u=current_user(request)
    if not u:
        return RedirectResponse("/entrar",303)
    return templates.TemplateResponse("signup_success.html", context(request, tipo=tipo))

def create_session_response(uid:int, dest:str, is_admin:bool=False):
    lifetime=timedelta(minutes=ADMIN_SESSION_MINUTES) if is_admin else timedelta(days=SESSION_DAYS)
    token=secrets.token_urlsafe(32); expires=(datetime.now(timezone.utc)+lifetime).isoformat()
    conn=db(); conn.execute("INSERT INTO sessions(token,user_id,expires_at,absolute_expires_at238) VALUES(?,?,?,?)",(token,uid,expires,(datetime.now(timezone.utc)+timedelta(days=SESSION_ABSOLUTE_DAYS238)).isoformat())); conn.commit(); conn.close()
    resp=RedirectResponse(dest,303)
    cookie_options={"httponly":True,"samesite":"lax","path":"/","secure":os.getenv("NOWUP_HTTPS","0")=="1"}
    if not is_admin:
        cookie_options["max_age"]=SESSION_DAYS*86400
    resp.set_cookie("nowup_session",token,**cookie_options)
    return resp

@app.get("/lojista/entrar", include_in_schema=False)
def merchant_entry_alias(request: Request):
    from urllib.parse import urlencode
    params = {"tipo": "profissional"}
    if request.query_params.get("erro"):
        params["erro"] = request.query_params["erro"]
    return RedirectResponse("/entrar?" + urlencode(params), status_code=303)

@app.get("/entrar", response_class=HTMLResponse)
def login_page(request: Request):
    if request.query_params.get('tipo') == 'admin':
        from urllib.parse import urlencode
        return RedirectResponse('/admin/super/entrar?' + urlencode({'erro': request.query_params.get('erro', '')}), 303)
    return templates.TemplateResponse("login.html", context(request))

@app.get("/recuperar-senha", response_class=HTMLResponse)
def forgot_password_page(request: Request):
    return templates.TemplateResponse("forgot_password.html", context(request))

@app.post("/recuperar-senha")
def forgot_password(request: Request, email: str=Form(...)):
    from nowup_auth247 import check
    check(db,request,email,kind='reset')
    normalized=normalize_email(email)
    if normalized:
        conn=db(); user=conn.execute("SELECT id,name,email FROM users WHERE email=? AND is_active=1",(normalized,)).fetchone()
        if user:
            raw=secrets.token_urlsafe(40); token_hash=hashlib.sha256(raw.encode()).hexdigest(); expires=(datetime.now(timezone.utc)+timedelta(minutes=30)).isoformat()
            conn.execute("DELETE FROM password_reset_tokens WHERE user_id=?",(user["id"],)); conn.execute("INSERT INTO password_reset_tokens(token_hash,user_id,expires_at) VALUES(?,?,?)",(token_hash,user["id"],expires)); conn.commit()
            base=os.getenv("NOWUP_BASE_URL","").strip().rstrip("/")
            if base:
                link=f"{base}/redefinir-senha?token={quote(raw)}"
                send_email(user["email"],user["name"],"Redefina sua senha da NowUp",f'<div style="font-family:Arial,sans-serif"><h2>Redefinir senha</h2><p>Olá, {user["name"]}.</p><p><a href="{link}" style="background:#075bd8;color:#fff;padding:12px 18px;border-radius:10px;text-decoration:none">Criar nova senha</a></p><p>O link expira em 30 minutos.</p></div>')
        conn.close()
    return RedirectResponse("/recuperar-senha?enviado=1",303)

def valid_reset_token(raw: str):
    if not raw: return None
    conn=db(); row=conn.execute("SELECT * FROM password_reset_tokens WHERE token_hash=? AND used=0 AND expires_at>?",(hashlib.sha256(raw.encode()).hexdigest(),now_iso())).fetchone(); conn.close(); return row

@app.get("/redefinir-senha", response_class=HTMLResponse)
def reset_password_page(request: Request, token: str=""):
    return templates.TemplateResponse("reset_password.html", context(request,token=token,invalid=not bool(valid_reset_token(token))))

@app.post("/redefinir-senha")
def reset_password(token: str=Form(...), password: str=Form(...), password_confirm: str=Form(...)):
    if len(password)>128 or password!=password_confirm:return RedirectResponse("/redefinir-senha?erro=1&token="+quote(token),303)
    conn=db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT t.*,u.role FROM password_reset_tokens t JOIN users u ON u.id=t.user_id WHERE token_hash=? AND used=0 AND expires_at>? AND u.is_active=1",(hashlib.sha256(token.encode()).hexdigest(),now_iso())).fetchone()
        if not row:return RedirectResponse("/redefinir-senha?token="+quote(token),303)
        if len(password)<(12 if row['role']=='admin' else 8):return RedirectResponse("/redefinir-senha?erro=1&token="+quote(token),303)
        conn.execute("UPDATE password_reset_tokens SET used=1 WHERE token_hash=? AND used=0",(row['token_hash'],))
        conn.execute("UPDATE users SET password_hash=? WHERE id=?",(hash_password(password),row['user_id']))
        conn.execute("DELETE FROM sessions WHERE user_id=?",(row['user_id'],))
        conn.execute("DELETE FROM admin_login_codes WHERE user_id=?",(row['user_id'],))
        conn.commit()
    finally:conn.close()
    return RedirectResponse("/entrar?senha_redefinida=1",303)

@app.post("/painel/sair")
@app.post("/sair")
def logout(request: Request):
    from nowup_storeaccounts345 import MERCHANT_SESSION_COOKIE
    merchant = request.url.path == "/painel/sair"
    cookie_name = MERCHANT_SESSION_COOKIE if merchant else "nowup_session"
    cookies = {cookie_name: request.cookies.get(cookie_name)}
    legacy = request.cookies.get("nowup_session")
    if merchant and legacy:
        from nowup_security import session_user
        conn = db()
        try:
            legacy_user = session_user(conn, legacy)
        finally:
            conn.close()
        if legacy_user and legacy_user["role"] == "professional":
            cookies["nowup_session"] = legacy
    destination = "/entrar?tipo=profissional" if merchant else "/"
    resp = RedirectResponse(destination, 303)
    for name, token in cookies.items():
        if token:
            nowup_push75.disable_session(token)
            conn = db()
            try:
                conn.execute("DELETE FROM sessions WHERE token=?", (token,))
                conn.commit()
            finally:
                conn.close()
        resp.delete_cookie(name)
    return resp

def order_day_bounds(day):
    """Limites UTC do dia comercial em São Paulo, incluindo a virada da data."""
    local_start=datetime.combine(day, datetime.min.time(), tzinfo=SAO_PAULO_TZ)
    local_end=local_start+timedelta(days=1)
    return local_start.astimezone(timezone.utc).isoformat(), local_end.astimezone(timezone.utc).isoformat()

def orders_for_day(conn, professional_id, day, status="todos"):
    lower, upper=order_day_bounds(day)
    params=[professional_id,lower,upper]
    where="o.professional_id=? AND COALESCE(o.order_origin,'legacy')<>'external' AND o.created_at>=? AND o.created_at<?"
    if status in ORDER_STATUS_LABELS:
        where+=" AND o.status=?"; params.append(status)
    rows=conn.execute(f"""SELECT o.*,
        COALESCE((SELECT SUM(oi.quantity) FROM order_items oi WHERE oi.order_id=o.id),0) item_count
        FROM orders o WHERE {where} ORDER BY o.id DESC""",params).fetchall()
    result=[]
    for raw in rows:
        row=dict(raw)
        row["created_at"]=datetime.fromisoformat(row["created_at"]).astimezone(SAO_PAULO_TZ).isoformat()
        result.append(row)
    return result

@app.get("/painel", response_class=HTMLResponse)
def pro_panel(request: Request, mes: str="", inicio: str="", fim: str="", pedido_status: str="todos", pedido_dia: str="", abrir_pedido: int=0, conta: int=0):
    u=require_user(request,"professional"); conn=db()
    p=conn.execute("SELECT * FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
    secondary_merchants=__import__("nowup_merchant_drafts143").merchant_list(conn,u["id"])
    ingredient_catalog320=nowup_ingredients320.catalog(conn,p["id"])
    included_catalog195=nowup_included195.catalog(conn,p["id"])
    shared_extras=conn.execute("SELECT * FROM shared_extras155 WHERE professional_id=? ORDER BY name,id",(p["id"],)).fetchall()
    shared_selected={}
    for row in conn.execute("SELECT po.product_id,po.shared_extra_id FROM product_options po JOIN products pr ON pr.id=po.product_id WHERE pr.professional_id=? AND po.shared_extra_id>0 AND po.shared_selected155=1",(p["id"],)):
        shared_selected.setdefault(row["product_id"],[]).append(row["shared_extra_id"])
    photos=conn.execute("SELECT * FROM photos WHERE professional_id=? ORDER BY is_cover DESC,id DESC",(p["id"],)).fetchall()
    posts=conn.execute("SELECT * FROM posts WHERE professional_id=? ORDER BY id DESC LIMIT 20",(p["id"],)).fetchall()
    products=conn.execute("SELECT * FROM products WHERE professional_id=? ORDER BY category,sort_order,id DESC",(p["id"],)).fetchall()
    grouped260,ungrouped260=nowup_groups260.panel_groups(products)
    meal_ids322=set();ingredient_counts365={}
    for row in products:
        try:
            cfg322=parse_config(row['customization192'])
            ingredient_counts365[row['id']]=len(cfg322.get('ingredients',[]))
            if not row['is_combo256'] and (cfg322.get('is_meal317') or cfg322.get('ingredients')):meal_ids322.add(row['id'])
        except HTTPException:
            pass
    combo_catalog298=[{"id":row["id"],"name":row["name"],"available":bool(row["available"]),"image_filename":row["image_filename"],"unit_price_cents":current_price(row),"is_meal365":row["id"] in meal_ids322,"ingredient_count365":ingredient_counts365.get(row["id"],0)} for row in products if not row["is_combo256"] and not row["sold_by_weight370"] and row["category"].casefold()!="combos" and not row["is_group_header260"] and not row["group_parent_id260"]]
    product_options={}
    for row in conn.execute("""SELECT po.* FROM product_options po JOIN products pr ON pr.id=po.product_id
      WHERE pr.professional_id=? ORDER BY po.sort_order,po.id""",(p["id"],)).fetchall():
        product_options.setdefault(row["product_id"],[]).append(row)
    product_categories=conn.execute("SELECT * FROM product_categories WHERE professional_id=? ORDER BY sort_order,id",(p["id"],)).fetchall()
    if not product_categories:
        existing=[]
        for row in products:
            name=(row["category"] or "Geral").strip() or "Geral"
            if name.lower() not in [x.lower() for x in existing]: existing.append(name)
        if not existing: existing=["Geral"]
        for index,name in enumerate(existing,1):
            conn.execute("INSERT OR IGNORE INTO product_categories(professional_id,name,sort_order,active,created_at) VALUES(?,?,?,?,?)",(p["id"],name,index,1,now_iso()))
        conn.commit(); product_categories=conn.execute("SELECT * FROM product_categories WHERE professional_id=? ORDER BY sort_order,id",(p["id"],)).fetchall()
    subcategories261=nowup_subcategories448.rows(conn,p["id"])
    selected={r[0] for r in conn.execute("SELECT category_id FROM professional_categories WHERE professional_id=?",(p["id"],)).fetchall()}
    today=datetime.now(SAO_PAULO_TZ).date()
    try:
        if inicio and fim:
            start=datetime.strptime(inicio,"%Y-%m-%d").date(); end=datetime.strptime(fim,"%Y-%m-%d").date()
        elif mes:
            start=datetime.strptime(mes+"-01","%Y-%m-%d").date()
            next_month=(start.replace(day=28)+timedelta(days=4)).replace(day=1)
            end=next_month-timedelta(days=1)
        else:
            end=today; start=today-timedelta(days=29)
    except ValueError:
        end=today; start=today-timedelta(days=29)
    if start>end: start,end=end,start
    if (end-start).days>366: start=end-timedelta(days=366)
    event_rows=conn.execute("""SELECT event_type,COUNT(*) total FROM analytics_events
      WHERE professional_id=? AND date(created_at) BETWEEN ? AND ? GROUP BY event_type""",
      (p["id"],start.isoformat(),end.isoformat())).fetchall()
    counts={r["event_type"]:r["total"] for r in event_rows}
    daily_rows=conn.execute("""SELECT date(created_at) day,
      SUM(CASE WHEN event_type='profile_view' THEN 1 ELSE 0 END) views,
      SUM(CASE WHEN event_type!='profile_view' THEN 1 ELSE 0 END) clicks
      FROM analytics_events WHERE professional_id=? AND date(created_at) BETWEEN ? AND ?
      GROUP BY date(created_at) ORDER BY day DESC LIMIT 31""",
      (p["id"],start.isoformat(),end.isoformat())).fetchall()
    days=max(1,(end-start).days+1); period_views=counts.get("profile_view",0)
    analytics={"views":period_views,
      "whatsapp":counts.get("whatsapp_click",0),"menu":counts.get("menu_click",0),"external":counts.get("external_click",0),
      "clicks":counts.get("whatsapp_click",0)+counts.get("menu_click",0)+counts.get("external_click",0),
      "daily_avg":round(period_views/days,1),"weekly_avg":round(period_views/max(days/7,1),1),
      "monthly_avg":round(period_views/max(days/30,1),1),"days":days}
    settings=get_settings(conn); support_link=wa_link(settings.get("support_whatsapp",""),"Olá! Sou profissional cadastrado na NowUp e preciso de ajuda com meu painel.")
    profile_fields=[p["display_name"],p["whatsapp"],p["description"],p["services"],p["city"],p["neighborhood"],p["avatar_filename"],p["cover_filename"],p["service_area"],p["opening_hours"]]
    profile_completion=round(sum(bool(str(v or "").strip()) for v in profile_fields)*100/len(profile_fields))
    try:
        order_day=datetime.strptime(pedido_dia,"%Y-%m-%d").date() if pedido_dia else today
    except ValueError:
        order_day=today
    if abrir_pedido:
        focus=conn.execute("SELECT created_at FROM orders WHERE id=? AND professional_id=?", (abrir_pedido,p["id"])).fetchone()
        if focus:
            order_day=datetime.fromisoformat(focus["created_at"]).astimezone(SAO_PAULO_TZ).date()
    if pedido_status not in ORDER_STATUS_LABELS: pedido_status="todos"
    orders=orders_for_day(conn,p["id"],order_day,pedido_status)
    today_orders=orders_for_day(conn,p["id"],today)
    valid_day_totals=[row["total_cents"] for row in orders if row["status"] not in ('cancelled','rejected')]
    day_order_summary={"total":len(orders),"revenue_cents":sum(valid_day_totals),
                       "avg_ticket_cents":round(sum(valid_day_totals)/len(valid_day_totals)) if valid_day_totals else 0,
                       "completed":sum(row["status"]=="completed" for row in orders)}

    if abrir_pedido and not any(row["id"]==abrir_pedido for row in orders):
        # Um alerta pode abrir um pedido fora do filtro de status escolhido.
        focus_orders=orders_for_day(conn,p["id"],order_day)
        orders.extend(row for row in focus_orders if row["id"]==abrir_pedido)
    order_items_by_order={}
    order_item_options={}
    if orders or today_orders:
        order_ids=list(dict.fromkeys(order["id"] for order in orders+today_orders)); placeholders=",".join("?" for _ in order_ids)
        for item in conn.execute(f"SELECT * FROM order_items WHERE order_id IN ({placeholders}) ORDER BY id",order_ids).fetchall():
            order_items_by_order.setdefault(item["order_id"],[]).append(item)
        for option in conn.execute(f"""SELECT oio.* FROM order_item_options oio JOIN order_items oi ON oi.id=oio.order_item_id
          WHERE oi.order_id IN ({placeholders}) ORDER BY oio.id""",order_ids).fetchall():
            order_item_options.setdefault(option["order_item_id"],[]).append(option)
    period_lower258=order_day_bounds(start)[0];period_upper258=order_day_bounds(end)[1]
    order_summary=conn.execute("""SELECT COUNT(*) total,
      COALESCE(SUM(CASE WHEN status NOT IN ('cancelled','rejected') THEN total_cents ELSE 0 END),0) revenue_cents,
      COALESCE(ROUND(AVG(CASE WHEN status NOT IN ('cancelled','rejected') THEN total_cents END)),0) avg_ticket_cents,
      SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) completed,
      SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END) cancelled
      FROM orders WHERE professional_id=? AND created_at>=? AND created_at<?""",
      (p["id"],period_lower258,period_upper258)).fetchone()
    top_products=conn.execute("""SELECT MIN(oi.product_name) AS product_name,
      SUM(oi.quantity) quantity, SUM(oi.quantity*oi.unit_price_cents) revenue_cents,
      COUNT(DISTINCT oi.order_id) order_count
      FROM order_items oi JOIN orders o ON o.id=oi.order_id
      WHERE o.professional_id=? AND o.status NOT IN ('cancelled','rejected') AND o.created_at>=? AND o.created_at<?
      GROUP BY lower(oi.product_name) ORDER BY quantity DESC,revenue_cents DESC LIMIT 15""",
      (p["id"],period_lower258,period_upper258)).fetchall()
    store_notifications=conn.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 30",(u["id"],)).fetchall()
    notice_orders200=notification_orders200(conn,u["id"])
    store_notifications=[dict(n,order200=notice_orders200.get(n['id'])) for n in store_notifications]
    latest_notification_id=store_notifications[0]["id"] if store_notifications else 0
    store_client_orders=conn.execute("SELECT id,customer_id,order_code,status,total_cents,created_at FROM orders WHERE professional_id=? ORDER BY id DESC",(p["id"],)).fetchall()
    store_clients=conn.execute("""SELECT customer_id,MIN(customer_name) AS customer_name,COUNT(*) AS order_count,
      MAX(created_at) AS last_order,
      SUM(CASE WHEN status='completed' THEN total_cents ELSE 0 END) AS completed_cents
      FROM orders WHERE professional_id=? AND customer_id IS NOT NULL
      GROUP BY customer_id ORDER BY last_order DESC""",(p["id"],)).fetchall()
    latest_order_id=conn.execute("SELECT COALESCE(MAX(id),0) FROM orders WHERE professional_id=?",(p["id"],)).fetchone()[0]
    if p["business_type"]=="restaurant" and p["is_premium"] and p["offer_mode"] in ("menu","catalog"):
        ensure_dish_category151(conn,p["id"]);conn.commit()
        product_categories=conn.execute("SELECT * FROM product_categories WHERE professional_id=? ORDER BY sort_order,id",(p["id"],)).fetchall()
    product_groups,delivery_zones=menu_rules89(conn,p["id"])
    merchant_overview=merchant_overview89(conn,p)
    lower228,upper228=order_day_bounds(today)
    kanban=nowup_merchant228.board(conn,p["id"],lower228,upper228,SAO_PAULO_TZ)
    conn.close()
    status=shop_status(p); business_hours=parse_business_hours(p["business_hours"])
    return templates.TemplateResponse("pro_panel.html", context(request, secondary_merchants=secondary_merchants, kanban=kanban, manual=nowup_sales107.panel_data(request,conta), combo_catalog298=combo_catalog298, pair_catalog328=[{"id":row["id"],"name":row["name"]} for row in products if not row["is_group_header260"] and not row["group_parent_id260"]], meal_ids322=meal_ids322, ingredient_catalog320=ingredient_catalog320, included_catalog195=included_catalog195, shared_extras=shared_extras, shared_selected=shared_selected, pro=p, photos=photos, posts=posts, products=products, grouped260=grouped260, ungrouped260=ungrouped260, product_groups=product_groups, delivery_zones=delivery_zones, merchant_overview=merchant_overview, product_options=product_options, product_categories=product_categories, subcategories261=subcategories261, selected=selected, max_photos=MAX_PHOTOS, active_cities=active_cities(), analytics=analytics, daily_rows=daily_rows, filter_start=start.isoformat(), filter_end=end.isoformat(), filter_month=mes, support_link=support_link, profile_completion=profile_completion, orders=orders, today_orders=today_orders, day_order_summary=day_order_summary, order_day=order_day.isoformat(), today_day=today.isoformat(), order_items_by_order=order_items_by_order, order_item_options=order_item_options, order_summary=order_summary, top_products=top_products, order_status=pedido_status, shop_status=status, business_hours=business_hours, days=DAYS, day_labels=DAY_LABELS, latest_order_id=latest_order_id, latest_notification_id=latest_notification_id, store_clients=store_clients, store_client_orders=store_client_orders, store_notifications=store_notifications))

@app.post('/painel/plano')
def request_store_plan(request: Request, plan: str=Form(...), offer_mode: str=Form('services'), category_id: int=Form(0)):
    user=require_user(request,'professional')
    if plan not in ('cardapio','ambos','completo') or offer_mode not in ('menu','catalog'):
        return RedirectResponse('/painel?erro=plano#plano',303)
    conn=db()
    from nowup_plans339 import offers409
    pro409=conn.execute('SELECT * FROM professionals WHERE user_id=?',(user['id'],)).fetchone()
    if plan=='ambos':plan='completo'
    if not pro409 or plan not in offers409(pro409):
        conn.close();raise HTTPException(400,'Fora de Ubatuba, somente o Cardápio por R$ 49,90 está disponível.')
    from nowup_channels408 import request_category
    try: request_category(conn,user['id'],plan,category_id)
    except Exception:
        conn.rollback();conn.close();raise
    conn.execute('UPDATE professionals SET plan_requested=?,plan_requested_offer=? WHERE user_id=?',(plan,offer_mode,user['id']))
    # O conteúdo escolhido só muda quando o ADM aprovar, preservando o plano em operação.
    conn.commit();conn.close()
    return RedirectResponse('/painel?ok=plano#plano',303)

@app.get("/painel/pedidos/novos")
def pro_new_orders(request: Request, after: int=0):
    u=require_user(request,"professional"); conn=db()
    p=conn.execute("SELECT id FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
    nowup_scheduling380.expire(conn);conn.commit()
    lower,upper=order_day_bounds(datetime.now(SAO_PAULO_TZ).date())
    rows=conn.execute("""SELECT id,customer_name,total_cents,created_at FROM orders
      WHERE professional_id=? AND id>? AND created_at>=? AND created_at<? ORDER BY id ASC LIMIT 10""",(p["id"],max(0,after),lower,upper)).fetchall()
    latest=conn.execute("SELECT COALESCE(MAX(id),0) FROM orders WHERE professional_id=?",(p["id"],)).fetchone()[0]
    pending=conn.execute("SELECT COUNT(*) FROM orders WHERE professional_id=? AND status IN ('new','awaiting_payment') AND (accept_after380='' OR accept_after380<=?)",(p["id"],now_iso())).fetchone()[0]
    pending_order=conn.execute("SELECT id,order_code,customer_name,total_cents,subtotal_cents,delivery_fee_cents,payment_method,fulfillment_type,address_reference,notes,updated_at,created_at,status FROM orders WHERE professional_id=? AND status IN ('new','awaiting_payment') AND (accept_after380='' OR accept_after380<=?) ORDER BY id DESC LIMIT 1",(p["id"],now_iso())).fetchone()
    pending_data=dict(pending_order) if pending_order else None
    if pending_data:
        pending_data['items']=[dict(i) for i in conn.execute('SELECT product_name,quantity,unit_price_cents,notes FROM order_items WHERE order_id=? ORDER BY id',(pending_data['id'],))]
    conn.close()
    return JSONResponse({"latest_id":latest,"pending_count":pending,"pending_order":pending_data,"orders":[{"id":r["id"],"customer_name":r["customer_name"] or "Cliente","total_cents":r["total_cents"],"created_at":r["created_at"]} for r in rows]})

def notification_orders200(conn, user_id):
    rows=conn.execute("""SELECT n.id AS notification_id,o.id AS order_id,o.order_code,o.status
      FROM notifications n JOIN professionals p ON p.user_id=n.user_id
      JOIN orders o ON o.professional_id=p.id AND
        (n.link='/painel#pedido-' || o.id OR n.link='/painel?abrir_pedido=' || o.id || '#pedido-' || o.id)
      WHERE n.user_id=? ORDER BY n.id DESC LIMIT 100""",(user_id,)).fetchall()
    return {r['notification_id']:{'order_id':r['order_id'],'order_code':r['order_code'],
        'status':r['status'],'label':ORDER_STATUS_LABELS.get(r['status'],r['status'])} for r in rows}

@app.get("/painel/notificacoes/status200")
def notification_status200(request: Request):
    u=require_user(request,"professional");conn=db()
    try: return JSONResponse({'orders':notification_orders200(conn,u['id'])},headers={'Cache-Control':'no-store'})
    finally: conn.close()

@app.get("/painel/notificacoes/recentes")
def pro_recent_notifications(request: Request, after: int=0):
    u=require_user(request,"professional")
    conn=db()
    rows=conn.execute("""SELECT id,title,message,link,created_at FROM notifications
      WHERE user_id=? AND id>? ORDER BY id ASC LIMIT 30""",(u["id"],max(0,after))).fetchall()
    latest=conn.execute("SELECT COALESCE(MAX(id),0) FROM notifications WHERE user_id=?",(u["id"],)).fetchone()[0]
    conn.close()
    return JSONResponse({"latest_id":latest,"notifications":[dict(r) for r in rows]})

def price_to_cents(raw: str):
    value=(raw or "0").strip().replace("R$","").replace(" ","")
    if "," in value: value=value.replace(".","").replace(",",".")
    try: return max(0,int(round(float(value)*100)))
    except ValueError: raise HTTPException(400,"Preço inválido")

def require_premium_catalog(conn, user_id: int):
    pro=conn.execute("SELECT * FROM professionals WHERE user_id=?",(user_id,)).fetchone()
    if not pro or not pro["is_premium"] or pro["offer_mode"] not in ("menu","catalog"):
        raise HTTPException(403,"Ative um plano com cardápio ou catálogo para usar este recurso")
    return pro

@app.post("/painel/cardapio/categorias")
def pro_menu_category_add(request: Request, name: str=Form(...), icon_key: str=Form("auto")):
    u=require_user(request,"professional"); clean=name.strip()[:80]
    if not clean: return RedirectResponse("/painel?erro=categoria#cardapio",303)
    conn=db(); p=require_premium_catalog(conn,u["id"])
    next_order=conn.execute("SELECT COALESCE(MAX(sort_order),0)+1 FROM product_categories WHERE professional_id=?",(p["id"],)).fetchone()[0]
    try: conn.execute("INSERT INTO product_categories(professional_id,name,sort_order,active,created_at,icon_key) VALUES(?,?,?,?,?,?)",(p["id"],clean,next_order,1,now_iso(),nowup_categories230.validate_key(icon_key))); conn.commit()
    except sqlite3.IntegrityError: pass
    conn.close(); return RedirectResponse("/painel?ok=categoria#cardapio",303)

@app.post("/painel/cardapio/categorias/{category_id}")
def pro_menu_category_edit(request: Request, category_id: int, name: str=Form(...), active: Optional[str]=Form(None), icon_key: Optional[str]=Form(None)):
    u=require_user(request,"professional"); clean=name.strip()[:80]
    conn=db(); p=require_premium_catalog(conn,u["id"]); old=conn.execute("SELECT * FROM product_categories WHERE id=? AND professional_id=?",(category_id,p["id"])).fetchone()
    if old and clean:
        conn.execute("UPDATE product_categories SET name=?,active=?,icon_key=? WHERE id=? AND professional_id=?",(clean,1 if active else 0,nowup_categories230.validate_key(icon_key if icon_key is not None else old["icon_key"]),category_id,p["id"]))
        conn.execute("UPDATE products SET category=?,updated_at=? WHERE professional_id=? AND lower(category)=lower(?)",(clean,now_iso(),p["id"],old["name"])); conn.commit()
    conn.close(); return RedirectResponse("/painel?ok=categoria#cardapio",303)

@app.post("/painel/cardapio/categorias/{category_id}/excluir")
def pro_menu_category_delete(request: Request, category_id: int):
    u=require_user(request,"professional"); conn=db(); p=require_premium_catalog(conn,u["id"]); row=conn.execute("SELECT * FROM product_categories WHERE id=? AND professional_id=?",(category_id,p["id"])).fetchone()
    if row:
        conn.execute("UPDATE products SET category='Geral',updated_at=? WHERE professional_id=? AND lower(category)=lower(?)",(now_iso(),p["id"],row["name"]))
        conn.execute("UPDATE products SET subcategory_id261=0 WHERE professional_id=? AND subcategory_id261 IN (SELECT id FROM product_subcategories261 WHERE category_id=? AND professional_id=?)",(p['id'],category_id,p['id']))
        conn.execute("DELETE FROM product_categories WHERE id=?",(category_id,)); conn.execute("INSERT OR IGNORE INTO product_categories(professional_id,name,sort_order,active,created_at) VALUES(?,?,?,?,?)",(p["id"],"Geral",999,1,now_iso())); conn.commit()
    conn.close(); return RedirectResponse("/painel?ok=categoria-excluida#cardapio",303)

def ensure_dish_category151(conn, professional_id):
    conn.execute("INSERT OR IGNORE INTO product_categories(professional_id,name,sort_order,active,created_at) VALUES(?,?,999,0,?)",(professional_id,"Pratos e lanches",now_iso()))
    return conn.execute("SELECT * FROM product_categories WHERE professional_id=? AND name=?",(professional_id,"Pratos e lanches")).fetchone()

@app.post("/painel/pratos/publicacao")
def pro_dish_publish151(request: Request, publish: Optional[str]=Form(None)):
    u=require_user(request,"professional");conn=db()
    try:
        p=require_premium_catalog(conn,u["id"]);category=ensure_dish_category151(conn,p["id"])
        active=1 if publish else 0
        conn.execute("UPDATE product_categories SET active=? WHERE id=? AND professional_id=?",(active,category["id"],p["id"]))
        conn.execute("UPDATE products SET available=?,updated_at=? WHERE professional_id=? AND is_dish=1 AND category=?",(active,now_iso(),p["id"],category["name"]))
        conn.commit()
    finally:conn.close()
    return RedirectResponse("/painel?ok=pratos-publicacao#pratos",303)

@app.post("/painel/pratos")
def pro_dish_add151(request: Request, name: str=Form(...), description: str=Form(""), price: str=Form(...), max_choices: int=Form(3), photo: Optional[UploadFile]=File(None), cost_price413: str=Form("__keep413")):
    u=require_user(request,"professional")
    clean=name.strip()[:140]
    if not clean:raise HTTPException(400,"Informe o nome do prato.")
    if not 1<=max_choices<=20:raise HTTPException(400,"Escolha de 1 a 20 adicionais.")
    cents=price_to_cents(price);conn=db()
    try:
        p=require_premium_catalog(conn,u["id"])
        fn=save_image(photo) if photo and photo.filename else ""
        cost413=nowup_costs413.prepare(conn,p["id"],cost_price413)
        category=ensure_dish_category151(conn,p["id"])
        created=now_iso()
        cur=conn.execute("INSERT INTO products(professional_id,name,description,category,price_cents,image_filename,available,created_at,updated_at,is_dish) VALUES(?,?,?,?,?,?,?,?,?,1)",(p["id"],clean,description.strip()[:600],category["name"],cents,fn,category["active"],created,created))
        pid=cur.lastrowid
        nowup_costs413.save(conn,p["id"],pid,cost413)
        conn.execute("INSERT INTO product_option_groups(product_id,name,min_choices,max_choices) VALUES(?,'Adicionais',0,?)",(pid,max_choices))
        conn.commit()
    finally:conn.close()
    return RedirectResponse(f"/painel?ok=prato&prato={pid}#pratos",303)

@app.post("/painel/pratos/{product_id}/adicionais")
def pro_dish_extra151(request: Request, product_id: int, option_name: str=Form(...), option_price: str=Form("0")):
    u=require_user(request,"professional");conn=db()
    try:
        p=require_premium_catalog(conn,u["id"])
        if not conn.execute("SELECT id FROM products WHERE id=? AND professional_id=? AND is_dish=1",(product_id,p["id"])).fetchone():raise HTTPException(404)
        clean=option_name.strip()[:100]
        if not clean:raise HTTPException(400,"Informe o adicional.")
        group=conn.execute("SELECT id FROM product_option_groups WHERE product_id=? AND name='Adicionais' ORDER BY id LIMIT 1",(product_id,)).fetchone()
        gid=group["id"] if group else conn.execute("INSERT INTO product_option_groups(product_id,name,min_choices,max_choices) VALUES(?, 'Adicionais',0,3)",(product_id,)).lastrowid
        conn.execute("INSERT INTO product_options(product_id,name,price_cents,available,sort_order,group_id) VALUES(?,?,?,1,100,?)",(product_id,clean,price_to_cents(option_price),gid));conn.commit()
    finally:conn.close()
    return RedirectResponse(f"/painel?ok=adicional&prato={product_id}#pratos",303)

def sync_shared155(conn, professional_id):
    catalog=conn.execute("SELECT * FROM shared_extras155 WHERE professional_id=?",(professional_id,)).fetchall()
    for product in conn.execute("SELECT * FROM products WHERE professional_id=? AND extras_mode IN ('all','selected','none')",(professional_id,)).fetchall():
        pid=product["id"];mode=product["extras_mode"]
        selected={r[0] for r in conn.execute("SELECT shared_extra_id FROM product_options WHERE product_id=? AND shared_extra_id>0 AND shared_selected155=1",(pid,))}
        if mode=='all':selected={r["id"] for r in catalog}
        conn.execute("UPDATE product_options SET available=0 WHERE product_id=?",(pid,))
        if mode=='none':continue
        group=conn.execute("SELECT id FROM product_option_groups WHERE product_id=? AND name='Adicionais' ORDER BY id LIMIT 1",(pid,)).fetchone()
        gid=group["id"] if group else conn.execute("INSERT INTO product_option_groups(product_id,name,min_choices,max_choices) VALUES(?,'Adicionais',0,3)",(pid,)).lastrowid
        for extra in catalog:
            if extra["id"] not in selected:continue
            old=conn.execute("SELECT id FROM product_options WHERE product_id=? AND shared_extra_id=?",(pid,extra["id"])).fetchone()
            if old:conn.execute("UPDATE product_options SET name=?,price_cents=?,available=?,group_id=? WHERE id=?",(extra["name"],extra["price_cents"],extra["available"],gid,old["id"]))
            else:conn.execute("INSERT INTO product_options(product_id,name,price_cents,available,sort_order,group_id,shared_extra_id) VALUES(?,?,?,?,100,?,?)",(pid,extra["name"],extra["price_cents"],extra["available"],gid,extra["id"]))

def configure_shared155(conn, professional_id, product_id, mode, extra_ids, max_choices):
    if mode not in ('none','all','selected'):raise HTTPException(400,"Opção de adicionais inválida.")
    if not 1<=max_choices<=20:raise HTTPException(400,"Escolha de 1 a 20 adicionais.")
    ids=set(extra_ids)
    owned={r[0] for r in conn.execute("SELECT id FROM shared_extras155 WHERE professional_id=?",(professional_id,))}
    if not ids<=owned:raise HTTPException(400,"Adicional de outra loja.")
    configure_personalization153(conn,product_id,mode!='none',max_choices)
    conn.execute("UPDATE products SET extras_mode=? WHERE id=? AND professional_id=?",(mode,product_id,professional_id))
    if mode=='selected':
        conn.execute("UPDATE product_options SET shared_selected155=0 WHERE product_id=? AND shared_extra_id>0",(product_id,))
        for eid in ids:
            extra=conn.execute("SELECT * FROM shared_extras155 WHERE id=?",(eid,)).fetchone()
            existing=conn.execute("SELECT id FROM product_options WHERE product_id=? AND shared_extra_id=?",(product_id,eid)).fetchone()
            if existing:conn.execute("UPDATE product_options SET shared_selected155=1 WHERE id=?",(existing["id"],))
            else:conn.execute("INSERT INTO product_options(product_id,name,price_cents,available,sort_order,shared_extra_id) VALUES(?,?,?,?,100,?)",(product_id,extra["name"],extra["price_cents"],extra["available"],eid))
    sync_shared155(conn,professional_id)

@app.post("/painel/adicionais-loja")
def shared_extra_save155(request: Request, name: str=Form(...), price: str=Form("0"), available: Optional[str]=Form(None), extra_id: int=Form(0)):
    u=require_user(request,"professional");conn=db()
    try:
        p=require_premium_catalog(conn,u["id"]);clean=name.strip()[:100]
        if not clean:raise HTTPException(400,"Informe o nome do adicional.")
        cents=price_to_cents(price)
        if extra_id:
            if not conn.execute("UPDATE shared_extras155 SET name=?,price_cents=?,available=? WHERE id=? AND professional_id=?",(clean,cents,1 if available else 0,extra_id,p["id"])).rowcount:raise HTTPException(404)
        else:conn.execute("INSERT INTO shared_extras155(professional_id,name,price_cents,available) VALUES(?,?,?,?)",(p["id"],clean,cents,1 if available else 0))
        sync_shared155(conn,p["id"]);conn.commit()
    finally:conn.close()
    return RedirectResponse("/painel?ok=adicional-loja#adicionais",303)

def configure_personalization153(conn, product_id, enabled, max_choices):
    conn.execute("UPDATE products SET is_dish=? WHERE id=?",(1 if enabled else 0,product_id))
    if not enabled:return
    group=conn.execute("SELECT id FROM product_option_groups WHERE product_id=? AND name='Adicionais' ORDER BY id LIMIT 1",(product_id,)).fetchone()
    if group:
        gid=group["id"];conn.execute("UPDATE product_option_groups SET max_choices=? WHERE id=?",(max_choices,gid))
    else:
        gid=conn.execute("INSERT INTO product_option_groups(product_id,name,min_choices,max_choices) VALUES(?,'Adicionais',0,?)",(product_id,max_choices)).lastrowid
    conn.execute("UPDATE product_options SET group_id=? WHERE product_id=? AND group_id=0",(gid,product_id))

def catalog_return328(request, fallback):
    target=request.query_params.get('return_to328','')
    allowed={'novo-produto','produtos-loja','lanches-refeicoes322','novo-lanche322','cadastrar-combo','combos-loja','ingredientes320','adicionais','assistente-cadastro535'}
    if target in allowed or re.fullmatch(r'(?:produto|combo)-editor328-[1-9][0-9]*',target):
        fallback=fallback.split('#',1)[0]+'#'+target
    return RedirectResponse(fallback,303)

@app.post("/painel/cardapio/produtos")
def pro_product_add(request: Request, name: str=Form(...), description: str=Form(""), category: str=Form("Geral"), subcategory_id261: int=Form(0), price: str=Form(""), promo_price: str=Form(""), promo_mode: str=Form("legacy"), promo_percent: str=Form(""), promo_enabled: Optional[str]=Form(None), promo_cover167: str=Form(""), max_quantity: int=Form(99), featured: Optional[str]=Form(None), available: Optional[str]=Form(None), photo: Optional[UploadFile]=File(None), personalizable: Optional[str]=Form(None), max_choices: int=Form(3), extras_mode: str=Form("legacy"), extra_ids: list[int]=Form([]), customization192: str=Form(""), sold_cold: Optional[str]=Form(None), is_combo256: Optional[str]=Form(None), recommend256: Optional[str]=Form(None), related256: list[int]=Form([]), combo_editor301: Optional[str]=Form(None), recommend_config310: Optional[str]=Form(None), sold_by_weight370: Optional[str]=Form(None), size_kind385: str=Form("none"), sizes385: str=Form(""), colors385: str=Form(""), extra_photos385: list[UploadFile]=File(default=[]), brand387: str=Form(""), material387: str=Form(""), composition387: str=Form(""), guide387: str=Form("none"), measurements387: str=Form(""), stock_mode389: str=Form("none"), stock_total389: str=Form(""), stock_sizes389: str=Form(""), stock_variants391: str=Form(""), stock_version391: str=Form(""), cost_price413: str=Form("__keep413"), barcode456: str=Form("__keep456"), barcode_present456: Optional[str]=Form(None), cost_present456: Optional[str]=Form(None)):
    # An unpriced item is stored as an unavailable draft, never offered at R$ 0.
    if not price.strip(): price="0"
    if price_to_cents(price)==0: available=None
    from nowup_promotions285 import promotional_cents
    promo_cents285=promotional_cents(price_to_cents(price),promo_price,promo_mode,promo_percent,promo_enabled,price_to_cents)
    is_combo256,category=combo_kind(category,is_combo256)
    custom192=parse_config(customization192) if customization192 or is_combo256 else None
    from nowup_weight370 import configure as configure_weight370
    if sold_by_weight370 == '1':configure_weight370(price_to_cents(price),is_combo256,extras_mode,custom192)
    if custom192 and custom192["free_count"]>max_choices:raise HTTPException(400,"A quantidade grátis não pode superar o máximo de adicionais.")
    u=require_user(request,"professional"); conn=db(); p=require_premium_catalog(conn,u["id"]);
    fn=""
    if nowup_fashion385.is_fashion(p):
        from nowup_inventory391 import lock_store
        lock_store(conn,p['id'])
        if is_combo256 or sold_by_weight370=='1':conn.close();raise HTTPException(400,'Moda usa peças e acessórios, sem combos ou produtos por peso.')
        try:
            custom192=nowup_fashion385.config(size_kind385,sizes385,colors385)
            from nowup_fashion387 import details
            details387=details(brand387,material387,composition387,guide387,measurements387)
            from nowup_fashion_stock389 import stock
            details387["stock"]=stock(stock_mode389,stock_total389,stock_sizes389,sizes385,stock_variants391,colors385)
        except HTTPException:conn.close();raise
        if len([u for u in extra_photos385 if u.filename])>4:conn.close();raise HTTPException(400,'Envie até 4 fotos adicionais, além da principal.')
        extras_mode='none';sold_cold=None
    if custom192 is not None:
        try:
            custom192=nowup_ingredients320.bind(conn,p["id"],custom192)
            custom192=nowup_included195.resolve(conn,p["id"],custom192)
            if is_combo256:custom192=bind_combo_products(conn,p["id"],custom192,None)
        except HTTPException:conn.close();raise
    if photo and photo.filename: fn=save_image(photo)
    if personalizable and not 1<=max_choices<=20:conn.close();raise HTTPException(400,"Escolha de 1 a 20 adicionais.")
    from nowup_pairs256 import validate_pairs
    try: pair_ids256=validate_pairs(conn,p["id"],related256)
    except HTTPException: conn.close(); raise
    try: cost413=nowup_costs413.prepare(conn,p["id"],("" if cost_present456 and cost_price413=="__keep413" else cost_price413))
    except Exception:conn.rollback();conn.close();raise
    chosen_sc261=nowup_subcategories448.valid_selection(conn,p["id"],category,subcategory_id261)
    # Write the complete base product once instead of four additional database round trips.
    created=now_iso(); cur=conn.execute("""INSERT INTO products(
        professional_id,name,description,category,price_cents,image_filename,available,
        created_at,updated_at,promo_price_cents,featured,max_quantity,barcode456,
        sold_by_weight370,sold_cold,subcategory_id261,is_combo256,recommend256,related256)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (p["id"],name.strip()[:140],description.strip()[:600],category.strip()[:80] or "Geral",
        price_to_cents(price),fn,1 if available else 0,created,created,promo_cents285,
        1 if featured else 0,max(1,min(99,max_quantity)),
        "" if barcode456=="__keep456" else barcode456.strip()[:64],
        int(sold_by_weight370=='1'),1 if sold_cold else 0,chosen_sc261,
        bool(is_combo256),bool(recommend256),pair_ids256))
    if promo_cover167 in {f"{n:02d}" for n in range(1,36)}:
        conn.execute("UPDATE products SET promo_cover167=? WHERE id=? AND professional_id=?",(promo_cover167,cur.lastrowid,p["id"]))
    nowup_costs413.save(conn,p['id'],cur.lastrowid,cost413)
    if extras_mode=="legacy":configure_personalization153(conn,cur.lastrowid,bool(personalizable),max_choices)
    else:configure_shared155(conn,p["id"],cur.lastrowid,extras_mode,extra_ids,max_choices)
    if nowup_fashion385.is_fashion(p):
        try:
            nowup_fashion385.save_photos(globals(),conn,cur.lastrowid,extra_photos385)
            conn.execute('UPDATE products SET fashion_details387=? WHERE id=?',(json.dumps(details387,ensure_ascii=False),cur.lastrowid))
            from nowup_inventory391 import configure
            configure(conn,cur.lastrowid,details387['stock'])
        except HTTPException:conn.rollback();conn.close();raise
    if custom192 is not None:save_config(conn,cur.lastrowid,custom192)
    if is_combo256:conn.execute('UPDATE products SET is_dish=1 WHERE id=?',(cur.lastrowid,))
    if sold_by_weight370=='1':
        conn.commit();conn.close();return RedirectResponse('/painel?ok=peso#produtos-peso370',303)
    conn.commit(); conn.close()
    fallback="/painel?ok=combo#combos-loja" if is_combo256 else "/painel?ok=refeicao#lanches-refeicoes322" if custom192 and custom192.get("is_meal317") else "/painel?ok=produto#novo-produto"
    draft531=request.query_params.get("draft531","")
    if re.fullmatch(r"[a-f0-9]{32}",draft531):
        base,anchor=fallback.split("#",1)
        fallback=base+"&rascunho531="+draft531+"#"+anchor
    return catalog_return328(request,fallback)

@app.post("/painel/cardapio/produtos/{product_id}")
def pro_product_edit(request: Request, product_id: int, name: str=Form(...), description: str=Form(""), category: str=Form("Geral"), subcategory_id261: int=Form(0), price: str=Form(""), promo_price: str=Form(""), promo_mode: str=Form("legacy"), promo_percent: str=Form(""), promo_enabled: Optional[str]=Form(None), promo_cover167: str=Form(""), max_quantity: int=Form(99), featured: Optional[str]=Form(None), available: Optional[str]=Form(None), photo: Optional[UploadFile]=File(None), personalizable: Optional[str]=Form(None), max_choices: int=Form(3), extras_mode: str=Form("legacy"), extra_ids: list[int]=Form([]), customization192: str=Form(""), sold_cold: Optional[str]=Form(None), is_combo256: Optional[str]=Form(None), recommend256: Optional[str]=Form(None), related256: list[int]=Form([]), combo_editor301: Optional[str]=Form(None), recommend_config310: Optional[str]=Form(None), sold_by_weight370: Optional[str]=Form(None), size_kind385: str=Form("none"), sizes385: str=Form(""), colors385: str=Form(""), extra_photos385: list[UploadFile]=File(default=[]), brand387: str=Form(""), material387: str=Form(""), composition387: str=Form(""), guide387: str=Form("none"), measurements387: str=Form(""), stock_mode389: str=Form("none"), stock_total389: str=Form(""), stock_sizes389: str=Form(""), stock_variants391: str=Form(""), stock_version391: str=Form(""), cost_price413: str=Form("__keep413"), barcode456: str=Form("__keep456"), barcode_present456: Optional[str]=Form(None), cost_present456: Optional[str]=Form(None)):
    # An unpriced item is stored as an unavailable draft, never offered at R$ 0.
    if not price.strip(): price="0"
    if price_to_cents(price)==0: available=None
    from nowup_promotions285 import promotional_cents
    promo_cents285=promotional_cents(price_to_cents(price),promo_price,promo_mode,promo_percent,promo_enabled,price_to_cents)
    is_combo256,category=combo_kind(category,is_combo256)
    custom192=parse_config(customization192) if customization192 or is_combo256 else None
    from nowup_weight370 import configure as configure_weight370
    if sold_by_weight370 == '1':configure_weight370(price_to_cents(price),is_combo256,extras_mode,custom192)
    if custom192 and custom192["free_count"]>max_choices:raise HTTPException(400,"A quantidade grátis não pode superar o máximo de adicionais.")
    u=require_user(request,"professional"); conn=db(); p=require_premium_catalog(conn,u["id"]);
    product=conn.execute("SELECT * FROM products WHERE id=? AND professional_id=?",(product_id,p["id"])).fetchone()
    if product and product['sold_by_weight370']:
        try:configure_weight370(price_to_cents(price),is_combo256,extras_mode,custom192)
        except HTTPException:conn.close();raise
        sold_by_weight370='1'
    elif sold_by_weight370=='1':
        conn.close();raise HTTPException(400,'Cadastre produtos por peso pelo atalho exclusivo; não converta produtos existentes.')
    if nowup_fashion385.is_fashion(p):
        from nowup_inventory391 import lock_store
        lock_store(conn,p['id'])
        current_version391=conn.execute('SELECT inventory_version391 FROM products WHERE id=? AND professional_id=?',(product_id,p['id'])).fetchone()
        if stock_version391 and (not current_version391 or str(current_version391[0])!=stock_version391):conn.rollback();conn.close();raise HTTPException(409,'O estoque mudou desde que você abriu o formulário. Atualize o painel antes de salvar.')
        if is_combo256 or sold_by_weight370=='1':conn.close();raise HTTPException(400,'Moda usa peças e acessórios, sem combos ou produtos por peso.')
        try:
            custom192=nowup_fashion385.config(size_kind385,sizes385,colors385)
            from nowup_fashion387 import details
            details387=details(brand387,material387,composition387,guide387,measurements387)
            from nowup_fashion_stock389 import stock
            details387["stock"]=stock(stock_mode389,stock_total389,stock_sizes389,sizes385,stock_variants391,colors385)
        except HTTPException:conn.close();raise
        if len([u for u in extra_photos385 if u.filename])>4:conn.close();raise HTTPException(400,'Envie até 4 fotos adicionais, além da principal.')
        extras_mode='none';sold_cold=None
    if custom192 is not None:
        try:
            custom192=nowup_ingredients320.bind(conn,p["id"],custom192)
            custom192=nowup_included195.resolve(conn,p["id"],custom192)
            if is_combo256:custom192=bind_combo_products(conn,p["id"],custom192,product_id)
        except HTTPException:conn.close();raise
    if not product: conn.close(); raise HTTPException(404)
    if personalizable and not 1<=max_choices<=20:conn.close();raise HTTPException(400,"Escolha de 1 a 20 adicionais.")
    from nowup_pairs256 import validate_pairs
    try: pair_ids256=validate_pairs(conn,p["id"],related256,product_id)
    except HTTPException: conn.close(); raise
    if combo_editor301 and is_combo256:
        pair_ids256=product["related256"]
        if recommend_config310!="1":recommend256=bool(product["recommend256"])
    chosen_sc261=nowup_subcategories448.valid_selection(conn,p["id"],category,subcategory_id261)
    fn=product["image_filename"]
    if photo and photo.filename:
        new_fn=save_image(photo)
        fn=new_fn
    try: cost413=nowup_costs413.prepare(conn,p["id"],("" if cost_present456 and cost_price413=="__keep413" else cost_price413))
    except Exception:conn.rollback();conn.close();raise
    conn.execute("UPDATE products SET name=?,description=?,category=?,price_cents=?,image_filename=?,available=?,updated_at=?,promo_price_cents=?,featured=?,max_quantity=? WHERE id=?",(name.strip()[:140],description.strip()[:600],category.strip()[:80] or "Geral",price_to_cents(price),fn,1 if available else 0,now_iso(),promo_cents285,1 if featured else 0,max(1,min(99,max_quantity)),product_id)); configure_personalization153(conn,product_id,bool(personalizable),max_choices) if extras_mode=="legacy" else configure_shared155(conn,p["id"],product_id,extras_mode,extra_ids,max_choices)
    if promo_cover167 in {f"{n:02d}" for n in range(1,36)}:
        conn.execute("UPDATE products SET promo_cover167=? WHERE id=? AND professional_id=?",(promo_cover167,product_id,p["id"]))
    nowup_costs413.save(conn,p['id'],product_id,cost413)
    if barcode456!="__keep456" or barcode_present456:
        clean_barcode="" if barcode456=="__keep456" else barcode456.strip()[:64]
        conn.execute("UPDATE products SET barcode456=? WHERE id=? AND professional_id=?",(clean_barcode,product_id,p["id"]))
    conn.execute("UPDATE products SET sold_cold=?,subcategory_id261=? WHERE id=? AND professional_id=?",(1 if sold_cold else 0,chosen_sc261,product_id,p["id"]))
    if nowup_fashion385.is_fashion(p):
        try:
            nowup_fashion385.save_photos(globals(),conn,product_id,extra_photos385)
            conn.execute('UPDATE products SET fashion_details387=? WHERE id=?',(json.dumps(details387,ensure_ascii=False),product_id))
            from nowup_inventory391 import configure
            configure(conn,product_id,details387['stock'])
            conn.execute('UPDATE products SET inventory_version391=inventory_version391+1 WHERE id=?',(product_id,))
        except HTTPException:conn.rollback();conn.close();raise
    if custom192 is not None:save_config(conn,product_id,custom192)
    if is_combo256:conn.execute('UPDATE products SET is_dish=1 WHERE id=?',(product_id,))
    conn.execute("UPDATE products SET is_combo256=?,recommend256=?,related256=? WHERE id=? AND professional_id=?",(bool(is_combo256),bool(recommend256),pair_ids256,product_id,p["id"]))
    conn.commit(); conn.close()
    if fn!=product["image_filename"]:retire_photos(db,UPLOAD_DIR,[product["image_filename"]])
    return catalog_return328(request,"/painel?ok=combo#combos-loja" if is_combo256 else "/painel?ok=refeicao#lanches-refeicoes322" if custom192 and custom192.get("is_meal317") else f"/painel?ok=produto#produto-editor328-{product_id}")

@app.post("/painel/cardapio/aviso-carrinho")
def pro_cart_notice143(request: Request, cart_notice: str=Form("")):
    u=require_user(request,"professional")
    clean=cart_notice.strip()
    if len(clean)>150:
        raise HTTPException(400,"O aviso deve ter no máximo 150 caracteres.")
    conn=db()
    try:
        p=require_premium_catalog(conn,u["id"])
        conn.execute("UPDATE professionals SET cart_notice=? WHERE id=?",(clean,p["id"]))
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse("/painel?ok=aviso-carrinho#aviso-carrinho",303)

@app.post("/painel/cardapio/exibicao")
def pro_carousel_layout235(request: Request, carousel_layout235: str=Form(...)):
    u=require_user(request,"professional")
    if carousel_layout235 not in ("compact", "pair", "three", "large", "six", "eight"):
        raise HTTPException(422,"Formato de carrossel inválido")
    conn=db()
    try:
        require_premium_catalog(conn,u["id"])
        conn.execute("UPDATE professionals SET carousel_layout235=? WHERE user_id=?",(carousel_layout235,u["id"]))
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse("/painel?ok=exibicao#exibicao-produtos",303)

@app.post("/painel/checkout-modo546")
def set_checkout_mode546(request: Request, mode: str=Form(...)):
    u=require_user(request,"professional")
    from nowup_checkout_mode546 import MODES, contact
    if mode not in MODES: raise HTTPException(400,"Escolha uma modalidade válida")
    with db() as conn:
        p=require_premium_catalog(conn,u['id'])
        if mode=='whatsapp' and not contact(conn,p,False):
            raise HTTPException(400,"Cadastre um WhatsApp válido no perfil da loja.")
        conn.execute("UPDATE professionals SET checkout_mode546=? WHERE id=?",(mode,p['id']))
    return RedirectResponse("/painel?ok=checkout#ajustes-loja",303)

@app.post("/painel/cardapio/configuracoes")
def pro_menu_settings(request: Request, delivery_fee: str=Form("0"), minimum_order: str=Form("0"), prep_minutes: int=Form(40), pix_key: str=Form(""), allows_delivery: Optional[str]=Form(None), allows_pickup: Optional[str]=Form(None), pix_key_type: str=Form(""), pix_receiver_name: str=Form(""), pix_receiver_city: str=Form("")):
    u=require_user(request,"professional")
    from nowup_pix import settings as pix_settings
    try:
        key,kind,receiver,city=pix_settings(pix_key,pix_key_type,pix_receiver_name,pix_receiver_city)
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc
    conn=db()
    try:
        require_premium_catalog(conn,u["id"])
        conn.execute("""UPDATE professionals SET delivery_fee_cents=?,minimum_order_cents=?,prep_minutes=?,pix_key=?,allows_delivery=?,allows_pickup=?,pix_key_type=?,pix_receiver_name=?,pix_receiver_city=? WHERE user_id=?""",
          (price_to_cents(delivery_fee),price_to_cents(minimum_order),max(5,min(240,prep_minutes)),key,1 if allows_delivery else 0,1 if allows_pickup else 0,kind,receiver,city,u["id"]))
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse("/painel?ok=config-cardapio#entrega-pagamento",303)

@app.post("/painel/cardapio/produtos/{product_id}/disponibilidade")
def pro_product_availability(request: Request, product_id: int, available: int=Form(...)):
    u=require_user(request,"professional"); conn=db()
    try:
        p=require_premium_catalog(conn,u["id"])
        changed=conn.execute("UPDATE products SET available=?,updated_at=? WHERE id=? AND professional_id=?",
                            (1 if available==1 else 0,now_iso(),product_id,p["id"])).rowcount
        if not changed: raise HTTPException(404,"Produto não encontrado")
        conn.commit()
    finally: conn.close()
    return catalog_return328(request,f"/painel?ok=disponibilidade#produto-editor328-{product_id}")

@app.post("/painel/cardapio/adicionais")
def pro_option_from_section(request: Request, product_id: int=Form(...), option_name: str=Form(...), option_price: str=Form("0"), option_kind: str=Form("add")):
    pro_product_option_add(request,product_id,option_name,option_price,option_kind)
    return RedirectResponse("/painel?ok=adicional#adicionais",303)

@app.post("/painel/cardapio/adicionais/{option_id}/disponibilidade")
def pro_option_availability(request: Request, option_id: int, available: int=Form(...)):
    u=require_user(request,"professional"); conn=db()
    try:
        p=require_premium_catalog(conn,u["id"])
        changed=conn.execute("UPDATE product_options SET available=? WHERE id=? AND product_id IN (SELECT id FROM products WHERE professional_id=?)",
                            (1 if available==1 else 0,option_id,p["id"])).rowcount
        if not changed: raise HTTPException(404,"Adicional não encontrado")
        conn.commit()
    finally: conn.close()
    return RedirectResponse("/painel?ok=adicional#adicionais",303)

@app.post("/painel/cardapio/produtos/{product_id}/adicionais")
def pro_product_option_add(request: Request, product_id: int, option_name: str=Form(...), option_price: str=Form("0"), option_kind: str=Form("add")):
    u=require_user(request,"professional"); conn=db(); p=require_premium_catalog(conn,u["id"])
    product=conn.execute("SELECT id,is_dish FROM products WHERE id=? AND professional_id=?",(product_id,p["id"])).fetchone()
    if not product: conn.close(); raise HTTPException(404)
    name=option_name.strip()[:100]
    if option_kind=="remove":
        name="Sem " + name.removeprefix("Sem ").removeprefix("sem ")
        option_price="0"
    if name:
        next_order=conn.execute("SELECT COALESCE(MAX(sort_order),0)+1 FROM product_options WHERE product_id=?",(product_id,)).fetchone()[0]
        cur=conn.execute("INSERT INTO product_options(product_id,name,price_cents,available,sort_order) VALUES(?,?,?,?,?)",(product_id,name,price_to_cents(option_price),1,next_order));
        if product["is_dish"]:
            group=conn.execute("SELECT id FROM product_option_groups WHERE product_id=? AND name='Adicionais' ORDER BY id LIMIT 1",(product_id,)).fetchone()
            if group:conn.execute("UPDATE product_options SET group_id=? WHERE id=?",(group["id"],cur.lastrowid))
        conn.commit()
    conn.close(); return RedirectResponse("/painel?ok=adicional#cardapio",303)

@app.post("/painel/cardapio/adicionais/{option_id}/excluir")
def pro_product_option_delete(request: Request, option_id: int):
    u=require_user(request,"professional"); conn=db(); p=require_premium_catalog(conn,u["id"])
    conn.execute("DELETE FROM product_options WHERE id=? AND product_id IN (SELECT id FROM products WHERE professional_id=?)",(option_id,p["id"])); conn.commit(); conn.close()
    return RedirectResponse("/painel?ok=adicional-excluido#adicionais",303)

@app.post("/painel/cardapio/produtos/{product_id}/excluir")
def pro_product_delete(request: Request, product_id: int):
    u=require_user(request,"professional"); conn=db(); p=require_premium_catalog(conn,u["id"]); product=conn.execute("SELECT * FROM products WHERE id=? AND professional_id=?",(product_id,p["id"])).fetchone()
    if product:
        conn.execute("DELETE FROM products WHERE id=?",(product_id,)); conn.commit()
    conn.close()
    if product:retire_photos(db,UPLOAD_DIR,[product["image_filename"]])
    return RedirectResponse("/painel?ok=produto-excluido#cardapio",303)

@app.post("/painel/pedidos/{order_id}/status")
def pro_order_status(request: Request, order_id: int, status: str=Form(...), reason: str=Form(""), return_to: str=Form("")):
    u=require_user(request,"professional")
    allowed={"reviewing","new","confirmed","preparing","ready","out_for_delivery","completed","cancelled","rejected"}
    if status not in allowed: raise HTTPException(400,"Status inválido")
    conn=db(); conn.execute("BEGIN IMMEDIATE"); p=conn.execute("SELECT id FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
    nowup_scheduling380.expire(conn,order_id=order_id);conn.commit();conn.execute("BEGIN IMMEDIATE")
    order=conn.execute("SELECT id,status,customer_id,tracking_token FROM orders WHERE id=? AND professional_id=?"+(" FOR UPDATE" if getattr(conn,"dialect","sqlite")=="postgres" else ""),(order_id,p["id"])).fetchone()
    if not order: conn.close(); raise HTTPException(404,"Pedido não encontrado")
    if order["status"]=='whatsapp_finalized':
        conn.close(); raise HTTPException(409,"Este pedido será finalizado pelo WhatsApp. Aceite bloqueado no NowUp.")
    if order["status"]=='awaiting_approval' and status not in {'cancelled','rejected'}:
        conn.close(); raise HTTPException(409,"Aguarde a aprovação do cliente")
    if status=='reviewing' and order["status"] not in {'new','awaiting_payment','reviewing','revision_approved'}:
        conn.close(); raise HTTPException(409,"Este pedido já foi confirmado")
    if order["status"] in {'new','awaiting_payment','reviewing','revision_approved'} and status not in {'reviewing','confirmed','cancelled','rejected'}:
        conn.close(); raise HTTPException(409,"Confirme o pedido antes de iniciar o preparo")
    if status==order["status"]:
        conn.rollback(); conn.close()
        if "application/json" in request.headers.get("accept", ""):
            return order_status_response407(request,order_id,status)
        return RedirectResponse("/pedido/"+order["tracking_token"] if return_to=="link" else f"/painel?abrir_pedido={order_id}#pedido-{order_id}",303)
    rank={"reviewing":0,"revision_approved":0,"new":0,"awaiting_payment":0,"confirmed":1,"preparing":2,"ready":3,"out_for_delivery":4,"completed":5}
    if order["status"] in {"completed","cancelled","rejected","whatsapp_finalized"} or (status in rank and rank[status]<rank.get(order["status"],0)):
        conn.rollback(); conn.close(); return RedirectResponse(f"/painel?erro=pedido-encerrado&abrir_pedido={order_id}#pedido-{order_id}",303)
    reason=reason.strip()[:300]
    if status in {"cancelled","rejected"} and not reason:
        conn.close(); return RedirectResponse(f"/painel?erro=motivo-obrigatorio&abrir_pedido={order_id}#pedido-{order_id}",303)
    if status=='completed':
        payment=conn.execute('SELECT payment_method FROM orders WHERE id=?',(order_id,)).fetchone()[0]
        if payment not in {'cash','pix','credit','debit'}:
            conn.close();raise HTTPException(409,'Informe a forma de pagamento efetiva antes de concluir o pedido.')
    from nowup_inventory391 import order_status as inventory_status391
    try:inventory_status391(conn,order_id,status)
    except Exception:conn.rollback();conn.close();raise
    conn.execute("UPDATE orders SET status=?,cancellation_reason=?,updated_at=? WHERE id=?",(status,reason if status in {"cancelled","rejected"} else "",now_iso(),order_id))
    conn.execute("INSERT INTO order_status_history(order_id,status,created_at) VALUES(?,?,?)",(order_id,status,now_iso()))
    if order["customer_id"] and status != order["status"]:
        label=ORDER_STATUS_LABELS.get(status,status); message=("A loja está conferindo a disponibilidade dos seus itens. Aguarde a confirmação." if status=="reviewing" else f"Seu pedido foi atualizado para: {label}.")
        if status=="confirmed":message="A loja confirmou seu pedido. Sua notinha está disponível no acompanhamento."
        if reason: message += f" Motivo: {reason}"
        notification=conn.execute("INSERT INTO notifications(user_id,title,message,link,created_at) VALUES(?,?,?,?,?)",(order["customer_id"],"Atualização do pedido",message,f"/pedido/{order['tracking_token']}",now_iso()))
        nowup_alerts112.enqueue(conn,order["customer_id"],notification.lastrowid,{"title":label,"body":message,"url":f"/pedido/{order['tracking_token']}","tag":f"nowup-status-{order_id}"})
    conn.commit(); conn.close()
    if "application/json" in request.headers.get("accept", ""):
        return order_status_response407(request,order_id,status)
    if return_to=="link":return RedirectResponse("/pedido/"+order["tracking_token"],303)
    return RedirectResponse(f"/painel?ok=pedido&abrir_pedido={order_id}#pedido-{order_id}",303)

@app.post("/painel/pedidos/{order_id}/editar")
def pro_order_edit(request: Request, order_id: int, customer_name: str=Form(...), customer_phone: str=Form(...), fulfillment_type: str=Form("pickup"), payment_method: str=Form("pix"), address: str=Form(""), neighborhood: Optional[str]=Form(None), address_reference: Optional[str]=Form(None), notes: str=Form("")):
    u=require_user(request,"professional");conn=db()
    try:
        conn.execute('BEGIN IMMEDIATE')
        p=conn.execute('SELECT * FROM professionals WHERE user_id=? AND blocked=0',(u['id'],)).fetchone()
        if not p:raise HTTPException(403,'Loja indisponível.')
        o=conn.execute('SELECT * FROM orders WHERE id=? AND professional_id=?',(order_id,p['id'])).fetchone()
        if not o:raise HTTPException(404,'Pedido não encontrado.')
        if o['status'] in {'awaiting_approval','completed','cancelled','rejected','whatsapp_finalized'}:raise HTTPException(409,'Pedido aguardando aprovação ou encerrado.')
        if len(customer_name.strip())<2 or not normalize_phone(customer_phone):raise HTTPException(400,'Confira nome e WhatsApp.')
        if payment_method not in {'pix','cash','credit','debit','on_delivery'}:raise HTTPException(400,'Pagamento inválido.')
        if fulfillment_type not in {'delivery','pickup'}:raise HTTPException(400,'Escolha entrega ou retirada.')
        if not p['allows_delivery' if fulfillment_type=='delivery' else 'allows_pickup']:raise HTTPException(400,'Modalidade não disponível.')
        zone=o['neighborhood'] if neighborhood is None else neighborhood.strip()[:120]
        reference=o['address_reference'] if address_reference is None else address_reference.strip()[:220]
        fee=0
        if fulfillment_type=='delivery':
            if not address.strip():raise HTTPException(400,'Informe o endereço.')
            fee,zone=delivery_quote89(conn,p,zone)
        else:address='';zone='';reference=''
        subtotal=conn.execute('SELECT COALESCE(SUM(quantity*unit_price_cents),0) FROM order_items WHERE order_id=?',(order_id,)).fetchone()[0]
        total=subtotal+fee
        if total<=0:raise HTTPException(400,'O total deve ser maior que zero.')
        changes=dict(customer_name=customer_name.strip()[:120],customer_phone=customer_phone.strip()[:30],fulfillment_type=fulfillment_type,payment_method=payment_method,address=address.strip()[:300],neighborhood=zone,address_reference=reference,notes=notes.strip()[:500],delivery_fee_cents=fee)
        changed_delivery=any(changes[k]!=o[k] for k in ('fulfillment_type','address','neighborhood'))
        if not changed_delivery:
            fee=o['delivery_fee_cents'];total=subtotal+fee;changes['delivery_fee_cents']=fee
        if o['change_for_cents'] and payment_method=='cash' and o['change_for_cents']<total:raise HTTPException(400,'Revise o troco antes de aumentar o total.')
        if changed_delivery:
            if o['status'] not in {'new','awaiting_payment','reviewing','revision_approved'}:raise HTTPException(409,'Entrega já em andamento; alteração financeira exige revisão antes do aceite.')
            if not o['customer_id']:raise HTTPException(409,'A alteração exige aprovação do cliente cadastrado.')
            from nowup_review127 import initialize
            initialize(conn)
            items=[dict(i) for i in conn.execute('SELECT * FROM order_items WHERE order_id=?',(order_id,))]
            conn.execute('INSERT INTO order_revisions(order_id,items_json,total_cents,message,created_at,delivery_json424) VALUES(?,?,?,?,?,?)',(order_id,json.dumps(items),total,'Alteração da entrega ou retirada. Confira endereço e novo total.',now_iso(),json.dumps(changes)))
            conn.execute("UPDATE orders SET status='awaiting_approval',updated_at=? WHERE id=?",(now_iso(),order_id))
            conn.execute("INSERT INTO order_status_history(order_id,status,created_at) VALUES(?,'awaiting_approval',?)",(order_id,now_iso()))
            conn.execute('INSERT INTO notifications(user_id,title,message,link,created_at) VALUES(?,?,?,?,?)',(o['customer_id'],'Confira a alteração da entrega','A loja propôs alteração. Abra o pedido para aprovar ou recusar.','/pedido/'+o['tracking_token'],now_iso()))
        else:
            conn.execute('UPDATE orders SET customer_name=?,customer_phone=?,payment_method=?,address_reference=?,notes=?,change_for_cents=?,updated_at=? WHERE id=?',(changes['customer_name'],changes['customer_phone'],payment_method,reference,changes['notes'],o['change_for_cents'] if payment_method=='cash' else 0,now_iso(),order_id))
        conn.commit();return RedirectResponse(f'/painel?ok=pedido-editado&abrir_pedido={order_id}#pedido-{order_id}',303)
    finally:conn.close()

@app.post("/painel/pedidos/{order_id}/itens/{item_id}")
def pro_order_item_edit(request: Request, order_id: int, item_id: int, quantity: int=Form(1), notes: str=Form(""), remove: Optional[str]=Form(None)):
    require_user(request,"professional")
    raise HTTPException(409,"Use Revisar pedido para propor alterações com aprovação do cliente")
@app.post("/painel/horarios")
async def pro_business_hours(request: Request):
    u=require_user(request,"professional"); form=await request.form(); schedule={}
    for day in DAYS:
        start=str(form.get(f"{day}_start","09:00")); end=str(form.get(f"{day}_end","18:00"))
        schedule[day]={"enabled":form.get(f"{day}_enabled")=="1","start":start,"end":end}
    if not valid_business_hours(schedule):
        raise HTTPException(400,"Informe pelo menos um dia de atendimento com horários válidos e diferentes.")
    manual=str(form.get("business_status","open"))
    if manual not in {"open","paused","temporarily_closed","vacation","ad_paused"}: manual="open"
    conn=db(); conn.execute("UPDATE professionals SET business_hours=?,business_status=?,opening_hours=? WHERE user_id=?",(json.dumps(schedule,ensure_ascii=False),manual,"Horários automáticos configurados",u["id"])); conn.commit(); conn.close()
    return RedirectResponse("/painel?ok=horarios#horarios",303)

@app.post("/painel/perfil")
def pro_update(request: Request, display_name: str=Form(...), business_type: str=Form(""), offer_mode: str=Form("services"), city: str=Form(...), neighborhood: str=Form(""), address: str=Form(""), cep: str=Form(""), description: str=Form(""), services: str=Form(""), service_area: str=Form(""), opening_hours: str=Form(""), business_status: str=Form("open"), hide_address: Optional[str]=Form(None), whatsapp_message: str=Form(""), category_ids: list[int]=Form(default=[]), whatsapp: Optional[str]=Form(None)):
    u=require_user(request,"professional")
    new_phone=nowup_storeapp257.phone(whatsapp) if whatsapp is not None else None
    conn=db(); p=conn.execute("SELECT id,plan_active,offer_mode,whatsapp FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
    if not p:
        conn.close();raise HTTPException(403,"Loja não encontrada")
    if business_type not in ("professional","restaurant","store","convenience","fashion","other"):
        business_type=conn.execute("SELECT business_type FROM professionals WHERE id=?",(p["id"],)).fetchone()[0]
    cities=active_cities(get_settings(conn))
    if city not in cities: city=cities[0]
    if business_status not in ("open","paused","temporarily_closed","vacation","ad_paused"): business_status="open"
    default_message="Olá! Encontrei você pelo NowUp e gostaria de saber mais."
    if p['plan_active']=='vitrine': offer_mode='services'
    elif p['plan_active'] in ('cardapio','ambos','completo'):
        offer_mode=offer_mode if offer_mode in ('menu','catalog') else p['offer_mode']
    else: offer_mode=p['offer_mode']
    if business_type=='fashion':
        offer_mode='catalog'
        nowup_fashion385.seed(conn,p['id'],now_iso())
    conn.execute("UPDATE professionals SET display_name=?,business_type=?,offer_mode=?,city=?,neighborhood=?,address=?,cep=?,description=?,services=?,service_area=?,opening_hours=?,business_status=?,hide_address=?,whatsapp_message=? WHERE id=?",(display_name.strip()[:120],business_type,offer_mode,city,neighborhood.strip()[:120],address.strip()[:220],cep.strip()[:20],description.strip()[:1200],services.strip()[:1200],service_area.strip()[:500],opening_hours.strip()[:500],business_status,1 if hide_address else 0,(whatsapp_message.strip() or default_message)[:300],p["id"]))
    if new_phone and normalize_phone(p['whatsapp'])!=new_phone[2:]:
        conn.execute("UPDATE professionals SET whatsapp=? WHERE id=?",(new_phone[2:],p['id']))
        conn.execute("UPDATE store_menu257 SET whatsapp=? WHERE professional_id=?",(new_phone,p['id']))
    conn.execute("DELETE FROM professional_categories WHERE professional_id=?",(p["id"],))
    for cid in category_ids[:1]: conn.execute("INSERT OR IGNORE INTO professional_categories(professional_id,category_id) VALUES(?,?)",(p["id"],cid))
    conn.commit(); conn.close(); return RedirectResponse("/painel?ok=perfil#perfil",303)

def customer_order_summary202(conn, customer_id):
    active=("new","awaiting_payment","reviewing","awaiting_approval","revision_approved","confirmed","preparing","ready","out_for_delivery")
    cutoff=(datetime.now(timezone.utc)-timedelta(hours=24)).isoformat()
    rows=conn.execute("""SELECT o.id,o.order_code,o.status,o.fulfillment_type,o.tracking_token,
      o.updated_at,p.display_name FROM orders o JOIN professionals p ON p.id=o.professional_id
      WHERE o.customer_id=? AND o.tracking_token!='' AND
      (o.status IN ('new','awaiting_payment','reviewing','awaiting_approval','revision_approved','confirmed','preparing','ready','out_for_delivery')
       OR (o.status IN ('completed','cancelled','rejected','whatsapp_finalized') AND o.updated_at>=?))
      ORDER BY CASE WHEN o.status IN ('completed','cancelled','rejected','whatsapp_finalized') THEN 1 ELSE 0 END,o.id DESC""",(customer_id,cutoff)).fetchall()
    result=[]
    for row in rows:
        label=ORDER_STATUS_LABELS.get(row["status"],"Acompanhar pedido")
        if row["status"]=="ready":label="Pronto para retirada" if row["fulfillment_type"]=="pickup" else "Pronto para entrega"
        result.append({"id":row["id"],"code":row["order_code"],"status":row["status"],"label":label,
          "store":row["display_name"],"active":row["status"] in active,"url":"/pedido/"+quote(row["tracking_token"],safe="")})
    return result

@app.get("/cliente/pedidos/resumo202")
def customer_order_status202(request: Request):
    u=require_user(request,"customer");conn=db()
    try:return JSONResponse({"orders":customer_order_summary202(conn,u["id"])},headers={"Cache-Control":"private, no-store","Vary":"Cookie"})
    finally:conn.close()

@app.get("/cliente", response_class=HTMLResponse)
def customer_panel(request: Request):
    u=require_user(request,"customer"); conn=db()
    reviews=conn.execute("""SELECT r.*,p.display_name,p.slug FROM reviews r
      JOIN professionals p ON p.id=r.professional_id WHERE r.customer_id=? ORDER BY r.id DESC""",(u["id"],)).fetchall()
    favorites=conn.execute("""SELECT p.*,
      COALESCE(NULLIF(p.cover_filename,''),NULLIF(p.avatar_filename,''),(SELECT filename FROM photos ph WHERE ph.professional_id=p.id ORDER BY is_cover DESC,id ASC LIMIT 1)) cover
      FROM favorites f JOIN professionals p ON p.id=f.professional_id
      WHERE f.customer_id=? AND p.blocked=0 AND p.admission_status='approved' ORDER BY f.created_at DESC""",(u["id"],)).fetchall()
    orders=conn.execute("""SELECT o.*,p.display_name,p.slug FROM orders o
      JOIN professionals p ON p.id=o.professional_id
      WHERE o.customer_id=?
      ORDER BY o.id DESC LIMIT 30""",(u["id"],)).fetchall()
    notifications=conn.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 30",(u["id"],)).fetchall()
    unread_notifications=conn.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read_at=''",(u["id"],)).fetchone()[0]
    prefs309=nowup_marketing309.preferences(conn,u["id"])
    conn.close()
    return templates.TemplateResponse("customer_panel.html", context(request, prefs309=prefs309, reviews=reviews, favorites=favorites, orders=orders, notifications=notifications, unread_notifications=unread_notifications, status_labels=ORDER_STATUS_LABELS))

@app.post("/cliente/conta")
def customer_account_update(request: Request, name: str=Form(...), phone: str=Form(""), address: str=Form(""), neighborhood: str=Form(""), preferred_payment: str=Form("pix"), address_reference: str=Form("")):
    u=require_user(request,"customer"); clean_name=name.strip()[:120]; clean_phone=phone.strip()[:30]
    if not clean_name or (clean_phone and not normalize_phone(clean_phone)):
        return RedirectResponse("/cliente?erro=conta#conta",303)
    if preferred_payment not in {"pix","cash","credit","debit","on_delivery"}: preferred_payment="pix"
    conn=db(); conn.execute("UPDATE users SET name=?,phone=?,preferred_payment=? WHERE id=?",(clean_name,clean_phone,preferred_payment,u["id"])); conn.commit(); conn.close()
    return RedirectResponse("/cliente?ok=conta#conta",303)

@app.post("/cliente/endereco")
def customer_address_update(request: Request, address: str=Form(...), neighborhood: str=Form(""), address_reference: str=Form("")):
    u=require_user(request,"customer")
    if not address.strip(): return RedirectResponse("/cliente?erro=endereco#conta",303)
    conn=db()
    conn.execute("UPDATE users SET address=?,neighborhood=?,address_reference=? WHERE id=? AND role='customer'",
                 (address.strip()[:300],neighborhood.strip()[:120],address_reference.strip()[:220],u["id"]))
    conn.commit(); conn.close()
    return RedirectResponse("/cliente?ok=endereco#conta",303)

@app.post("/cliente/notificacoes/ler")
def customer_notifications_read(request: Request):
    u=require_user(request,"customer"); conn=db(); conn.execute("UPDATE notifications SET read_at=? WHERE user_id=? AND read_at=''",(now_iso(),u["id"])); conn.commit(); conn.close()
    return RedirectResponse("/cliente#notificacoes",303)

@app.post("/favoritos/{professional_id}")
def toggle_favorite(request: Request, professional_id: int, next: str=Form("/cliente")):
    u=require_user(request,"customer"); conn=db()
    exists=conn.execute("SELECT 1 FROM favorites WHERE customer_id=? AND professional_id=?",(u["id"],professional_id)).fetchone()
    if exists: conn.execute("DELETE FROM favorites WHERE customer_id=? AND professional_id=?",(u["id"],professional_id))
    else:
        valid=conn.execute("SELECT 1 FROM professionals WHERE id=? AND blocked=0 AND admission_status='approved'",(professional_id,)).fetchone()
        if valid: conn.execute("INSERT INTO favorites(customer_id,professional_id,created_at) VALUES(?,?,?)",(u["id"],professional_id,now_iso()))
    conn.commit(); conn.close()
    safe_next=next if next.startswith("/") and not next.startswith("//") else "/cliente"
    return RedirectResponse(safe_next,303)

@app.post("/painel/links")
def pro_links(request: Request, target: str=Form("whatsapp"), external_url: str=Form("")):
    require_user(request,'professional')
    return RedirectResponse('/painel#plano',303)

@app.post("/painel/identidade")
def pro_identity(request: Request, avatar: Optional[UploadFile]=File(None), cover: Optional[UploadFile]=File(None)):
    u=require_user(request,"professional"); conn=db(); p=conn.execute("SELECT * FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
    avatar_fn=p["avatar_filename"] or ""; cover_fn=p["cover_filename"] or ""
    if avatar and avatar.filename:
        new_avatar=save_image(avatar)
        avatar_fn=new_avatar
    if cover and cover.filename:
        new_cover=save_image(cover)
        cover_fn=new_cover
    conn.execute("UPDATE professionals SET avatar_filename=?,cover_filename=? WHERE id=?",(avatar_fn,cover_fn,p["id"])); conn.commit(); conn.close()
    retire_photos(db,UPLOAD_DIR,[p["avatar_filename"],p["cover_filename"]])
    return RedirectResponse("/painel?ok=identidade#identidade",303)

@app.post("/painel/identidade/{image_type}/excluir")
def pro_identity_delete(request: Request, image_type: str):
    u=require_user(request,"professional"); conn=db(); p=conn.execute("SELECT * FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
    column={"perfil":"avatar_filename","capa":"cover_filename"}.get(image_type)
    if column:
        filename=p[column] or ""
        conn.execute(f"UPDATE professionals SET {column}='' WHERE id=?",(p["id"],)); conn.commit()
    conn.close()
    if column:retire_photos(db,UPLOAD_DIR,[filename])
    return RedirectResponse("/painel?ok=imagem-removida#identidade",303)

@app.post("/painel/publicidade")
def pro_ad_images(request: Request, featured_image: Optional[UploadFile]=File(None), slide_image: Optional[UploadFile]=File(None)):
    u=require_user(request,"professional"); conn=db(); p=conn.execute("SELECT * FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
    updates=[]; values=[]
    for upload,column,enabled in ((featured_image,"featured_image_filename",p["featured"]),(slide_image,"slide_image_filename",p["in_slider"])):
        if upload and upload.filename and enabled:
            filename=save_image(upload); old=p[column] or ""
            updates.append(f"{column}=?"); values.append(filename)
    if updates:
        values.append(p["id"]); conn.execute(f"UPDATE professionals SET {','.join(updates)} WHERE id=?",values); conn.commit()
    conn.close(); retire_photos(db,UPLOAD_DIR,[p["featured_image_filename"],p["slide_image_filename"]]); return RedirectResponse("/painel?ok=publicidade#publicidade",303)

def save_image(upload: UploadFile):
    return save_photo(upload, UPLOAD_DIR, MAX_UPLOAD)

@app.post("/painel/fotos")
def upload_photo(request: Request, photo: UploadFile=File(...), caption: str=Form("")):
    u=require_user(request,"professional"); conn=db(); p=conn.execute("SELECT id FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
    count=conn.execute("SELECT COUNT(*) FROM photos WHERE professional_id=?",(p["id"],)).fetchone()[0]
    if count>=MAX_PHOTOS: conn.close(); return RedirectResponse("/painel?erro=limite-fotos",303)
    fn=save_image(photo); is_cover=1 if count==0 else 0
    conn.execute("INSERT INTO photos(professional_id,filename,caption,is_cover,created_at) VALUES(?,?,?,?,?)",(p["id"],fn,caption[:160],is_cover,now_iso())); conn.commit(); conn.close()
    return RedirectResponse("/painel?ok=foto",303)

@app.post("/painel/fotos/{photo_id}/capa")
def set_cover(request: Request, photo_id:int):
    u=require_user(request,"professional"); conn=db(); p=conn.execute("SELECT id FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
    ph=conn.execute("SELECT * FROM photos WHERE id=? AND professional_id=?",(photo_id,p["id"])).fetchone()
    if ph:
        conn.execute("UPDATE photos SET is_cover=0 WHERE professional_id=?",(p["id"],)); conn.execute("UPDATE photos SET is_cover=1 WHERE id=?",(photo_id,)); conn.commit()
    conn.close(); return RedirectResponse("/painel#fotos",303)

@app.post("/painel/fotos/{photo_id}/excluir")
def delete_photo(request: Request, photo_id:int):
    u=require_user(request,"professional"); conn=db(); p=conn.execute("SELECT id FROM professionals WHERE user_id=?",(u["id"],)).fetchone(); ph=conn.execute("SELECT * FROM photos WHERE id=? AND professional_id=?",(photo_id,p["id"])).fetchone()
    if ph:
        conn.execute("DELETE FROM photos WHERE id=?",(photo_id,)); conn.commit()
        if ph["is_cover"]:
            nxt=conn.execute("SELECT id FROM photos WHERE professional_id=? ORDER BY id LIMIT 1",(p["id"],)).fetchone()
            if nxt: conn.execute("UPDATE photos SET is_cover=1 WHERE id=?",(nxt["id"],)); conn.commit()
    conn.close()
    if ph:retire_photos(db,UPLOAD_DIR,[ph["filename"]])
    return RedirectResponse("/painel#fotos",303)

@app.post("/painel/publicar")
def publish_post(request: Request, text: str=Form(...), post_type: str=Form("post"), photo: Optional[UploadFile]=File(None)):
    u=require_user(request,"professional"); conn=db(); p=conn.execute("SELECT id FROM professionals WHERE user_id=?",(u["id"],)).fetchone(); fn=""
    if post_type not in ("post","status","promotion","menu"): post_type="post"
    if photo and photo.filename: fn=save_image(photo)
    conn.execute("INSERT INTO posts(professional_id,text,photo_filename,post_type,created_at) VALUES(?,?,?,?,?)",(p["id"],text[:500],fn,post_type,now_iso())); conn.commit(); conn.close(); return RedirectResponse("/painel?ok=post",303)

@app.post("/p/{slug}/avaliar")
def review(request: Request, slug:str, stars:int=Form(...), comment:str=Form("")):
    u=require_user(request,"customer"); stars=max(1,min(5,stars)); conn=db(); p=conn.execute("SELECT id FROM professionals WHERE slug=? AND blocked=0 AND admission_status='approved'",(slug,)).fetchone()
    if not p: conn.close(); raise HTTPException(404)
    completed=conn.execute("SELECT 1 FROM orders WHERE customer_id=? AND professional_id=? AND status='completed' LIMIT 1",(u["id"],p["id"])).fetchone()
    if not completed: conn.close(); return RedirectResponse(f"/p/{slug}?erro=avaliacao-sem-pedido#avaliacoes",303)
    conn.execute("""INSERT INTO reviews(customer_id,professional_id,stars,comment,created_at) VALUES(?,?,?,?,?)
                  ON CONFLICT(customer_id,professional_id) DO UPDATE SET stars=excluded.stars,comment=excluded.comment,created_at=excluded.created_at""",
                 (u["id"],p["id"],stars,comment[:500],now_iso())); conn.commit(); conn.close(); return RedirectResponse(f"/p/{slug}#avaliacoes",303)

@app.post("/p/{slug}/denunciar")
def report(request: Request, slug:str, reason:str=Form(...), details:str=Form("")):
    u=require_user(request,"customer"); conn=db(); p=conn.execute("SELECT id FROM professionals WHERE slug=?",(slug,)).fetchone()
    if not p: conn.close(); raise HTTPException(404)
    conn.execute("INSERT INTO reports(customer_id,professional_id,reason,details,created_at) VALUES(?,?,?,?,?)",(u["id"],p["id"],reason[:80],details[:1000],now_iso())); conn.commit(); conn.close(); return RedirectResponse(f"/p/{slug}?denuncia=ok",303)

@app.post("/sugestao")
def suggestion(request: Request, name:str=Form(""), email:str=Form(""), message:str=Form(...)):
    u=current_user(request); conn=db(); conn.execute("INSERT INTO suggestions(user_id,name,email,message,created_at) VALUES(?,?,?,?,?)",((u or {}).get("id"),name[:100],email[:150],message[:1000],now_iso())); conn.commit(); conn.close(); return RedirectResponse("/?sugestao=ok",303)

@app.get("/quem-somos", response_class=HTMLResponse)
def about(request: Request): return templates.TemplateResponse("about.html", context(request))
@app.get("/privacidade", response_class=HTMLResponse)
def privacy(request: Request): return templates.TemplateResponse("privacy.html", context(request))
@app.get("/termos", response_class=HTMLResponse)
def terms(request: Request): return templates.TemplateResponse("terms.html", context(request))

@app.get("/admin/legado", response_class=HTMLResponse)
def admin(request: Request, inicio: str="", fim: str=""):
    require_user(request,"admin"); conn=db()
    stats={
      "professionals":conn.execute("SELECT COUNT(*) FROM professionals").fetchone()[0],
      "customers":conn.execute("SELECT COUNT(*) FROM users WHERE role='customer'").fetchone()[0],
      "reports":conn.execute("SELECT COUNT(*) FROM reports WHERE status='pending'").fetchone()[0],
      "wa":conn.execute("SELECT COALESCE(SUM(whatsapp_clicks),0) FROM professionals").fetchone()[0],
      "views":conn.execute("SELECT COALESCE(SUM(views),0) FROM professionals").fetchone()[0],
      "menu":conn.execute("SELECT COALESCE(SUM(menu_clicks),0) FROM professionals").fetchone()[0],
    }
    try:
        report_end=datetime.strptime(fim,"%Y-%m-%d").date() if fim else datetime.now(timezone.utc).date()
        report_start=datetime.strptime(inicio,"%Y-%m-%d").date() if inicio else report_end-timedelta(days=29)
    except ValueError:
        report_end=datetime.now(timezone.utc).date(); report_start=report_end-timedelta(days=29)
    if report_start>report_end: report_start,report_end=report_end,report_start
    if (report_end-report_start).days>366: report_start=report_end-timedelta(days=366)
    report_orders=conn.execute("""SELECT COUNT(*) total,
      SUM(CASE WHEN status IN ('new','awaiting_payment') THEN 1 ELSE 0 END) new_orders,
      SUM(CASE WHEN status IN ('confirmed','preparing','ready','out_for_delivery') THEN 1 ELSE 0 END) accepted,
      SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) completed,
      SUM(CASE WHEN status IN ('cancelled','rejected') THEN 1 ELSE 0 END) cancelled,
      COALESCE(SUM(CASE WHEN status IN ('confirmed','preparing','ready','out_for_delivery','completed') THEN total_cents ELSE 0 END),0) revenue_cents,
      COALESCE(ROUND(AVG(CASE WHEN status IN ('confirmed','preparing','ready','out_for_delivery','completed') THEN total_cents END)),0) avg_ticket_cents
      FROM orders WHERE date(created_at) BETWEEN ? AND ?""",(report_start.isoformat(),report_end.isoformat())).fetchone()
    report_top=conn.execute("""SELECT p.display_name,COUNT(o.id) orders_count,
      COALESCE(SUM(CASE WHEN o.status IN ('confirmed','preparing','ready','out_for_delivery','completed') THEN o.total_cents ELSE 0 END),0) revenue_cents
      FROM professionals p LEFT JOIN orders o ON o.professional_id=p.id AND date(o.created_at) BETWEEN ? AND ?
      GROUP BY p.id ORDER BY orders_count DESC,revenue_cents DESC LIMIT 10""",(report_start.isoformat(),report_end.isoformat())).fetchall()
    pros=conn.execute("""SELECT p.*,u.email,u.email_verified,
      (SELECT category_id FROM professional_categories pc WHERE pc.professional_id=p.id LIMIT 1) category_id
      FROM professionals p JOIN users u ON u.id=p.user_id ORDER BY p.id DESC""").fetchall()
    from nowup_admin72 import enrich_profiles
    pros=enrich_profiles(pros)
    pros=[dict(row) for row in pros]
    for row in pros:
        if row['plan_granted']:
            row['billing_label']='Exceção autorizada pelo ADM'
            row['billing_status']='exempt'
        elif row['plan_active']=='none':
            row['billing_label']='Sem plano ativo'
            row['billing_status']='pending'
        elif row['plan_active']=='vitrine' and not row['is_demo']:
            row['billing_label']='Vencimento: '+row['billing_due_date'] if row['billing_due_date'] else 'Pagamento a registrar'
            row['billing_status']='active' if row['billing_due_date'] else 'pending'
    clients=conn.execute("SELECT id,name,email,phone,is_active,email_verified,created_at FROM users WHERE role='customer' ORDER BY id DESC LIMIT 100").fetchall()
    admission_mail_states={row["professional_id"]:row["state"] for row in conn.execute("SELECT professional_id,state FROM admission_mail").fetchall()}
    admin_categories=conn.execute("SELECT * FROM categories ORDER BY sort_order,name").fetchall()
    reports=conn.execute("SELECT r.*,u.name customer,p.display_name professional FROM reports r JOIN users u ON u.id=r.customer_id JOIN professionals p ON p.id=r.professional_id ORDER BY r.id DESC LIMIT 50").fetchall()
    suggestions=conn.execute("SELECT * FROM suggestions ORDER BY id DESC LIMIT 30").fetchall(); banners=conn.execute("SELECT * FROM banners ORDER BY sort_order,id").fetchall(); conn.close()
    return templates.TemplateResponse("admin.html", context(request, stats=stats, pros=pros, clients=clients, admission_mail_states=admission_mail_states, admin_categories=admin_categories, reports=reports, suggestions=suggestions, admin_banners=banners, report_orders=report_orders, report_top=report_top, report_start=report_start.isoformat(), report_end=report_end.isoformat()))


@app.post("/admin/profissionais/{pid}/financeiro")
def admin_save_billing(request: Request, pid:int, due_date:str=Form(""), last_paid:str=Form("")):
    require_user(request,"admin")
    from urllib.parse import urlsplit
    from nowup_admin72 import valid_billing_dates
    source=request.headers.get("origin") or request.headers.get("referer")
    if not source or urlsplit(source).netloc != request.url.netloc:
        raise HTTPException(403,"Origem inválida")
    try: due_date,last_paid=valid_billing_dates(due_date,last_paid)
    except ValueError: return RedirectResponse("/admin?erro=financeiro#financeiro",303)
    conn=db()
    try:
        pro=conn.execute("SELECT is_demo,plan_active,plan_granted FROM professionals WHERE id=?",(pid,)).fetchone()
        if not pro: raise HTTPException(404)
        if pro["is_demo"] or pro['plan_active']=='none' or pro['plan_granted']:
            return RedirectResponse("/admin?erro=financeiro-plano#financeiro",303)
        conn.execute("UPDATE professionals SET billing_due_date=?,billing_last_paid=? WHERE id=?",(due_date,last_paid,pid))
        conn.commit()
    finally: conn.close()
    return RedirectResponse("/admin?ok=financeiro#financeiro",303)

NOWUP_THEMES = {
    "oceanico": ("#075BD8", "#FF6A00"),
    "royal": ("#243BFF", "#8B5CF6"),
    "turquesa": ("#007F8B", "#20C997"),
    "esmeralda": ("#087F5B", "#F59F00"),
    "floresta": ("#245C3A", "#A3E635"),
    "por-do-sol": ("#C2410C", "#FBBF24"),
    "coral": ("#E84855", "#FF8A5B"),
    "rubi": ("#B42318", "#F04438"),
    "vinho": ("#7F1D3F", "#D946EF"),
    "uva": ("#6D28D9", "#EC4899"),
    "lavanda": ("#7C3AED", "#A78BFA"),
    "noturno": ("#08131F", "#08BCEB"),
    "grafite": ("#263238", "#00B8A9"),
    "preto-dourado": ("#171717", "#D4A017"),
    "cafe": ("#6F4E37", "#D97706"),
    "areia": ("#9A6700", "#F2C14E"),
    "azul-petroleo": ("#164E63", "#06B6D4"),
    "ceu": ("#0284C7", "#22D3EE"),
    "brasil": ("#08783E", "#F7C600"),
    "neon": ("#312E81", "#22C55E"),
}


@app.post("/admin/faixa-e-slides")
def admin_ticker_and_slides(request: Request, ticker_color:str=Form("#e30613"), ticker_text:str=Form(""), ticker_enabled:str=Form("0"), ticker_animation:str=Form("continuous"), slide_interval_seconds:str=Form("3")):
    require_user(request,"admin")
    try: seconds=max(1,min(15,int(slide_interval_seconds)))
    except (TypeError,ValueError): seconds=3
    color=ticker_color.strip()[:20]
    if not re.fullmatch(r"#[0-9a-fA-F]{6}",color): color="#e30613"
    if ticker_animation not in {"continuous","blink","inside-out","outside-in"}: ticker_animation="continuous"
    values={"ticker_color":color,"ticker_text":ticker_text.strip()[:300],"ticker_enabled":"1" if ticker_enabled=="1" else "0","ticker_animation":ticker_animation,"slide_interval_seconds":str(seconds)}
    conn=db()
    for key,value in values.items(): conn.execute("INSERT INTO site_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,value))
    conn.commit(); conn.close()
    return RedirectResponse("/admin?ok=faixa#faixa-slides",303)

@app.post("/admin/categorias")
def admin_add_category(request: Request, name:str=Form(...), icon:str=Form("🍔")):
    require_user(request,"admin")
    clean=name.strip()
    if not clean or len(clean)>120 or not slugify(clean):
        return RedirectResponse("/admin?erro=categoria-nome#categorias",303)
    conn=db()
    try:
        order=conn.execute("SELECT COALESCE(MAX(sort_order),0)+1 FROM categories").fetchone()[0]
        conn.execute("INSERT INTO categories(name,slug,icon,sort_order,active) VALUES(?,?,?,?,1)",
                     (clean,slugify(clean),nowup_categories230.validate_key(icon),order))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        return RedirectResponse("/admin?erro=categoria-existente#categorias",303)
    finally:
        conn.close()
    return RedirectResponse("/admin?ok=categoria#categorias",303)

@app.post("/admin/categorias/{cid}/alternar")
def admin_toggle_category(request: Request, cid:int):
    require_user(request,"admin"); conn=db(); conn.execute("UPDATE categories SET active=CASE active WHEN 1 THEN 0 ELSE 1 END WHERE id=?",(cid,)); conn.commit(); conn.close(); return RedirectResponse("/admin#categorias",303)

@app.post("/admin/categorias/{cid}/editar")
def admin_edit_category(request: Request, cid:int, name:str=Form(...), icon:str=Form("🛠️")):
    require_user(request,"admin"); clean=name.strip()
    if not clean: return RedirectResponse("/admin#categorias",303)
    conn=db()
    try:
        conn.execute("UPDATE categories SET name=?,slug=?,icon=? WHERE id=?",(clean,slugify(clean),nowup_categories230.validate_key(icon),cid)); conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
    conn.close(); return RedirectResponse("/admin#categorias",303)

@app.post("/admin/categorias/{cid}/mover/{direction}")
def admin_move_category(request: Request, cid:int, direction:str):
    require_user(request,"admin")
    if direction not in ("up","down"): raise HTTPException(400)
    conn=db(); current=conn.execute("SELECT id,sort_order FROM categories WHERE id=?",(cid,)).fetchone()
    if current:
        op="<" if direction=="up" else ">"; order="DESC" if direction=="up" else "ASC"
        other=conn.execute(f"SELECT id,sort_order FROM categories WHERE sort_order {op} ? ORDER BY sort_order {order},id {order} LIMIT 1",(current["sort_order"],)).fetchone()
        if other:
            marker=-1000000-current["id"]
            conn.execute("UPDATE categories SET sort_order=? WHERE id=?",(marker,current["id"]))
            conn.execute("UPDATE categories SET sort_order=? WHERE id=?",(current["sort_order"],other["id"]))
            conn.execute("UPDATE categories SET sort_order=? WHERE id=?",(other["sort_order"],current["id"]))
            conn.commit()
    conn.close(); return RedirectResponse("/admin#categorias",303)

@app.post("/admin/clientes/{uid}/alternar")
def admin_toggle_client(request: Request, uid:int):
    require_user(request,"admin"); conn=db(); conn.execute("UPDATE users SET is_active=CASE is_active WHEN 1 THEN 0 ELSE 1 END WHERE id=? AND role='customer'",(uid,)); conn.execute("DELETE FROM sessions WHERE user_id=? AND (SELECT is_active FROM users WHERE id=?)=0",(uid,uid)); conn.commit(); conn.close(); return RedirectResponse("/admin#clientes",303)

@app.post("/admin/clientes/{uid}/editar")
def admin_edit_client(request: Request, uid:int, name:str=Form(...), email:str=Form(...), phone:str=Form("")):
    require_user(request,"admin")
    return RedirectResponse("/admin/central?secao=clientes&conta="+str(uid),303)

@app.post("/admin/clientes/{uid}/excluir")
def admin_delete_client(request: Request, uid:int):
    require_user(request,"admin")
    return RedirectResponse("/admin?erro=exclusao-desativada#clientes",303)

@app.post("/admin/categorias/{cid}/excluir")
def admin_delete_category(request: Request, cid:int):
    require_user(request,"admin"); conn=db(); conn.execute("DELETE FROM categories WHERE id=?",(cid,)); conn.commit(); conn.close(); return RedirectResponse("/admin#categorias",303)

def send_admission_notice(pid):
    # Reservar o envio para evitar duplicações de cliques concorrentes.
    conn=db()
    conn.execute("BEGIN IMMEDIATE")
    pro=conn.execute("""SELECT p.*,u.email,u.name FROM professionals p JOIN users u ON u.id=p.user_id
                         WHERE p.id=?""",(pid,)).fetchone()
    mail=conn.execute("SELECT * FROM admission_mail WHERE professional_id=?",(pid,)).fetchone()
    if not pro or not mail or mail["state"] not in ('pending','failed') or mail["decision"]!=pro["admission_status"]:
        conn.rollback(); conn.close(); return False
    conn.execute("UPDATE admission_mail SET state='sending',updated_at=? WHERE professional_id=?",(now_iso(),pid))
    conn.commit(); conn.close()
    name=html.escape(pro["name"] or pro["display_name"]); business=html.escape(pro["display_name"])
    if mail["decision"]=='approved':
        subject="Bem-vindo ao NowUp! Sua loja foi aprovada"
        body=f"<h2>Bem-vindo ao NowUp Brasil!</h2><p>Olá, {name}!</p><p>O cadastro da loja <b>{business}</b> foi conferido e aprovado. Sua loja já está liberada no NowUp.</p><p>Acesse seu painel para revisar as informações, horários e produtos antes de começar a receber pedidos.</p><p>Desejamos boas vendas e estamos felizes por ter você conosco!</p>"
    else:
        subject="Atualização sobre o cadastro da sua loja no NowUp"
        reason=html.escape(pro["admission_reason"] or '')
        body=f"<h2>Sobre seu cadastro no NowUp</h2><p>Olá, {name}.</p><p>Agradecemos seu interesse em cadastrar <b>{business}</b>. Lamentamos, mas neste momento o cadastro não se enquadra no perfil do NowUp e não foi aprovado.</p>"
        if reason: body+=f"<p>Motivo informado pela equipe: {reason}</p>"
        body+="<p>Se desejar esclarecer alguma informação, entre em contato com nossa equipe. Obrigado pela compreensão.</p>"
    base=os.getenv("NOWUP_BASE_URL","").strip().rstrip('/')
    if base: body+=f'<p><a href="{html.escape(base,quote=True)}/painel">Acessar meu painel</a></p>'
    try: sent=bool(send_email(pro["email"],pro["name"],subject,'<div style="font-family:Arial,sans-serif">'+body+'</div>'))
    except Exception: sent=False
    conn=db()
    conn.execute("UPDATE admission_mail SET state=?,updated_at=? WHERE professional_id=? AND decision=? AND state='sending'",
                 ('sent' if sent else 'failed',now_iso(),pid,mail["decision"]))
    conn.commit(); conn.close()
    return sent

@app.post("/admin/profissionais/{pid}/analise/reenviar-email")
def admin_resend_admission_email(request: Request, pid:int):
    require_user(request,"admin")
    sent=send_admission_notice(pid)
    return RedirectResponse('/admin?ok=analise'+('' if sent else '&aviso=email-falhou')+'#profissionais',303)


@app.post("/admin/profissionais/{pid}/analise/{decision}")
def admin_review_professional(request: Request, pid:int, decision:str, reason:str=Form(""), payment_confirmed: str=Form(''), complimentary: str=Form('')):
    require_user(request,"admin")
    if decision not in ('approved','rejected'): raise HTTPException(400,"Decisão inválida")
    conn=db(); conn.execute("BEGIN IMMEDIATE")
    pro=conn.execute("SELECT p.*,u.email_verified FROM professionals p JOIN users u ON u.id=p.user_id WHERE p.id=?",(pid,)).fetchone()
    if not pro: conn.rollback(); conn.close(); raise HTTPException(404,"Loja não encontrada")
    if pro["is_demo"]: conn.rollback(); conn.close(); return RedirectResponse("/admin?erro=perfil-demo#profissionais",303)
    if decision=='approved':
        from nowup_verification257 import require_review
        try: require_review(conn,pid)
        except Exception: conn.rollback();conn.close();raise
    if decision=='approved' and not valid_business_hours(parse_business_hours(pro['business_hours'])):
        conn.rollback(); conn.close(); raise HTTPException(409,"Configure os horários de pedidos antes de publicar a loja.")
    if decision=='approved' and not pro["email_verified"]:
        conn.rollback(); conn.close(); return RedirectResponse("/admin?erro=email-pendente#profissionais",303)
    if decision=='approved' and pro['plan_requested'] not in ('cardapio','ambos','completo'):
        conn.rollback();conn.close();return RedirectResponse('/admin?erro=plano#profissionais',303)
    if decision=='approved' and not (payment_confirmed=='1' or complimentary=='1'):
        conn.rollback();conn.close();return RedirectResponse('/admin?erro=pagamento#profissionais',303)
    ongoing=conn.execute("SELECT state FROM admission_mail WHERE professional_id=?",(pid,)).fetchone()
    if ongoing and ongoing["state"]=='sending':
        conn.rollback(); conn.close(); return RedirectResponse("/admin?aviso=email-enviando#profissionais",303)
    if pro["admission_status"]==decision:
        conn.rollback(); conn.close(); return RedirectResponse("/admin?ok=analise#profissionais",303)
    conn.execute("UPDATE professionals SET admission_status=?,admission_reason=?,blocked=? WHERE id=?",
                 (decision,reason.strip()[:500] if decision=='rejected' else '',0 if decision=='approved' else 1,pid))
    if decision=='approved':
        nowup_channels408.approve_category(conn,pid)
        conn.execute("UPDATE professionals SET plan_active=plan_requested,is_premium=CASE WHEN plan_requested IN ('cardapio','ambos','completo') THEN 1 ELSE 0 END,offer_mode=CASE WHEN plan_requested='vitrine' THEN 'services' WHEN plan_requested_offer IN ('menu','catalog') THEN plan_requested_offer ELSE offer_mode END,plan_requested='',plan_requested_offer='',plan_granted=? WHERE id=?",(1 if complimentary=='1' else 0,pid))
    if decision=='approved': conn.execute("UPDATE users SET is_active=1 WHERE id=?",(pro["user_id"],))
    conn.execute("INSERT INTO admission_mail(professional_id,decision,state,updated_at) VALUES(?,?,'pending',?) ON CONFLICT(professional_id) DO UPDATE SET decision=excluded.decision,state='pending',updated_at=excluded.updated_at",(pid,decision,now_iso()))
    conn.commit(); conn.close()
    sent=send_admission_notice(pid)
    return RedirectResponse('/admin?ok=analise'+('' if sent else '&aviso=email-falhou')+'#profissionais',303)

@app.post('/admin/profissionais/{pid}/plano')
def admin_approve_store_plan(request: Request,pid:int,payment_confirmed: str=Form(''),complimentary: str=Form('')):
    require_user(request,'admin')
    if not (payment_confirmed=='1' or complimentary=='1'):
        return RedirectResponse('/admin?erro=pagamento#profissionais',303)
    conn=db();conn.execute('BEGIN IMMEDIATE')
    p=conn.execute("SELECT * FROM professionals WHERE id=? AND admission_status='approved' AND blocked=0",(pid,)).fetchone()
    if not p or p['plan_requested'] not in ('cardapio','ambos','completo'):
        conn.rollback();conn.close();return RedirectResponse('/admin?erro=plano#profissionais',303)
    from nowup_verification257 import require_review
    try: require_review(conn,pid,p['plan_requested'])
    except HTTPException:
        conn.rollback();conn.close();raise
    nowup_channels408.approve_category(conn,pid)
    conn.execute("UPDATE professionals SET plan_active=plan_requested,is_premium=CASE WHEN plan_requested IN ('cardapio','ambos','completo') THEN 1 ELSE 0 END,offer_mode=CASE WHEN plan_requested='vitrine' THEN 'services' WHEN plan_requested_offer IN ('menu','catalog') THEN plan_requested_offer ELSE offer_mode END,plan_granted=?,plan_requested='',plan_requested_offer='' WHERE id=?",(1 if complimentary=='1' else 0,pid))
    conn.commit();conn.close();return RedirectResponse('/admin?ok=plano#profissionais',303)

@app.post("/admin/profissionais/{pid}/acao/{action}")
def admin_pro_action(request: Request, pid:int, action:str):
    require_user(request,"admin"); conn=db()
    if action=="verificar": conn.execute("UPDATE professionals SET verified=CASE verified WHEN 1 THEN 0 ELSE 1 END WHERE id=?",(pid,))
    elif action=="destaque": conn.execute("UPDATE professionals SET featured=CASE featured WHEN 1 THEN 0 ELSE 1 END WHERE id=?",(pid,))
    elif action=="premium": conn.close(); raise HTTPException(400,"Use a aprovação do plano")
    elif action=="slide": conn.execute("UPDATE professionals SET in_slider=CASE in_slider WHEN 1 THEN 0 ELSE 1 END WHERE id=?",(pid,))
    elif action=="bloquear":
        pro=conn.execute("SELECT user_id,blocked,admission_status FROM professionals WHERE id=?",(pid,)).fetchone()
        if pro:
            if pro["admission_status"]!='approved':
                conn.close(); return RedirectResponse("/admin?erro=aprovar-cadastro#profissionais",303)
            new_blocked=0 if pro["blocked"] else 1
            conn.execute("UPDATE professionals SET blocked=? WHERE id=?",(new_blocked,pid))
            conn.execute("UPDATE users SET is_active=? WHERE id=?",(0 if new_blocked else 1,pro["user_id"]))
            if new_blocked: conn.execute("DELETE FROM sessions WHERE user_id=?",(pro["user_id"],))
    else: conn.close(); raise HTTPException(400)
    conn.commit(); conn.close(); return RedirectResponse("/admin#profissionais",303)

@app.post("/admin/perfis/demonstracao")
def admin_add_demo_profile(request: Request, display_name:str=Form(...), whatsapp:str=Form("00000000000"), address:str=Form(""), category_id:int=Form(0), city:str=Form(""), neighborhood:str=Form(""), description:str=Form(""), services:str=Form(""), avatar:Optional[UploadFile]=File(None), cover:Optional[UploadFile]=File(None), photo:Optional[UploadFile]=File(None)):
    require_user(request,"admin")
    name=display_name.strip()[:120]; phone=whatsapp.strip()[:30] or "00000000000"
    if not name or not normalize_phone(phone):
        return RedirectResponse("/admin?erro=perfil-demo-dados#cadastro-rapido",303)
    avatar_upload=avatar if avatar and avatar.filename else photo
    cover_upload=cover if cover and cover.filename else None
    if not avatar_upload or not avatar_upload.filename:
        return RedirectResponse("/admin?erro=perfil-demo-foto#cadastro-rapido",303)
    conn=db(); saved=[]
    try:
        available=conn.execute("SELECT id,slug FROM categories WHERE active=1 ORDER BY sort_order,name").fetchall()
        category=next((c for c in available if c["id"]==category_id),None) if category_id else next(iter(available),None)
        if not category: raise ValueError("categoria inválida")
        avatar_filename=save_image(avatar_upload); saved.append(avatar_filename)
        cover_filename=save_image(cover_upload) if cover_upload else avatar_filename
        if cover_filename!=avatar_filename: saved.append(cover_filename)
        slug=unique_slug(conn,name)
        demo_email=f"demo-{secrets.token_hex(8)}@nowup.local"
        cur=conn.execute("INSERT INTO users(role,name,email,phone,password_hash,is_active,email_verified,created_at) VALUES('professional',?,?,?,?,1,1,?)",(name,demo_email,phone,hash_password(secrets.token_urlsafe(32)),now_iso()))
        uid=cur.lastrowid
        business_type="restaurant" if "restaurante" in category["slug"] else ("convenience" if "conveniencia" in category["slug"] else "other")
        demo_city=city.strip()[:100] or active_cities(get_settings(conn))[0]
        cur=conn.execute("""INSERT INTO professionals(user_id,slug,display_name,doc_type,document,whatsapp,city,neighborhood,cep,address,description,services,business_type,verified,featured,blocked,avatar_filename,cover_filename,is_demo,created_at)
                            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(uid,slug,name,"CNPJ","",phone,demo_city,neighborhood.strip()[:120],"",address.strip()[:240],description.strip()[:1200],services.strip()[:1200],business_type,0,0,0,avatar_filename,cover_filename,1,now_iso()))
        pid=cur.lastrowid
        conn.execute("UPDATE professionals SET plan_active='vitrine' WHERE id=?",(pid,))
        conn.execute("INSERT INTO professional_categories(professional_id,category_id) VALUES(?,?)",(pid,category["id"]))
        conn.execute("INSERT INTO photos(professional_id,filename,caption,is_cover,created_at) VALUES(?,?,?,?,?)",(pid,cover_filename,"Capa do perfil",1,now_iso()))
        conn.commit()
    except Exception as exc:
        conn.rollback()
        for filename in saved:
            try: (UPLOAD_DIR/filename).unlink(missing_ok=True)
            except OSError: pass
        error="perfil-demo"
        if isinstance(exc,HTTPException): error="perfil-demo-foto"
        return RedirectResponse(f"/admin?erro={error}#cadastro-rapido",303)
    finally:
        conn.close()
    return RedirectResponse("/admin?ok=perfil-demo#cadastro-rapido",303)

@app.post("/admin/profissionais/{pid}/editar")
def admin_edit_professional(request: Request, pid:int, display_name:str=Form(...), city:str=Form(""), email:str=Form(""), whatsapp:str=Form(""), address:str=Form(""), neighborhood:str=Form(""), description:str=Form(""), services:str=Form(""), category_id:int=Form(0), avatar:Optional[UploadFile]=File(None), cover:Optional[UploadFile]=File(None)):
    require_user(request,"admin"); conn=db(); saved=[]
    pro=conn.execute("SELECT p.*,u.email FROM professionals p JOIN users u ON u.id=p.user_id WHERE p.id=?",(pid,)).fetchone()
    try:
        if not pro or not display_name.strip(): return RedirectResponse("/admin?erro=editar-perfil#profissionais",303)
        normalized=pro["email"] if pro["is_demo"] else normalize_email(email)
        if not pro["is_demo"] and normalized != pro["email"]:
            return RedirectResponse("/admin/central?secao=lojistas&conta="+str(pro["user_id"]),303)
        phone=(whatsapp.strip() or "00000000000") if pro["is_demo"] else whatsapp.strip()
        if not normalized or (pro["is_demo"] and not normalize_phone(phone)): return RedirectResponse("/admin?erro=editar-perfil#profissionais",303)
        if pro["is_demo"] and category_id:
            category=conn.execute("SELECT id FROM categories WHERE id=? AND active=1",(category_id,)).fetchone()
            if not category: return RedirectResponse("/admin?erro=editar-perfil#profissionais",303)
        avatar_filename=pro["avatar_filename"] or ""; cover_filename=pro["cover_filename"] or ""
        if pro["is_demo"] and avatar and avatar.filename:
            avatar_filename=save_image(avatar); saved.append(avatar_filename)
            if not cover_filename or cover_filename==pro["avatar_filename"]: cover_filename=avatar_filename
        if pro["is_demo"] and cover and cover.filename:
            cover_filename=save_image(cover); saved.append(cover_filename)
        conn.execute("UPDATE professionals SET display_name=?,city=?,whatsapp=?,address=?,neighborhood=?,description=?,services=?,avatar_filename=?,cover_filename=? WHERE id=?",(display_name.strip()[:120],city.strip()[:100] or pro["city"],phone[:30],address.strip()[:240],neighborhood.strip()[:120],description.strip()[:1200],services.strip()[:1200],avatar_filename,cover_filename,pid))
        if pro["is_demo"] and category_id:
            conn.execute("DELETE FROM professional_categories WHERE professional_id=?",(pid,))
            conn.execute("INSERT INTO professional_categories(professional_id,category_id) VALUES(?,?)",(pid,category_id))
        conn.execute("UPDATE users SET email=? WHERE id=?",(normalized,pro["user_id"])); conn.commit()
    except Exception:
        conn.rollback()
        for filename in saved:
            try: (UPLOAD_DIR/filename).unlink(missing_ok=True)
            except OSError: pass
        return RedirectResponse("/admin?erro=editar-perfil#profissionais",303)
    finally:
        conn.close()
    return RedirectResponse("/admin?ok=perfil-editado#profissionais",303)

@app.post("/admin/profissionais/{pid}/excluir")
def admin_delete_professional(request: Request, pid:int):
    require_user(request,"admin")
    return RedirectResponse("/admin/central?secao=lojistas&erro=exclusao-desativada",303)

@app.post("/admin/perfis/demonstracao/excluir-todos")
def admin_delete_all_demo_profiles(request: Request):
    require_user(request,"admin")
    return RedirectResponse("/admin/central?secao=lojistas&erro=exclusao-desativada",303)

@app.post("/admin/denuncias/{rid}/{status}")
def admin_report_action(request: Request, rid:int, status:str):
    require_user(request,"admin")
    if status not in ('pending','reviewed','resolved','archived'): raise HTTPException(400)
    conn=db(); conn.execute("UPDATE reports SET status=? WHERE id=?",(status,rid)); conn.commit(); conn.close(); return RedirectResponse("/admin#denuncias",303)

@app.post("/admin/banners")
def admin_banner_add(request: Request, link:str=Form(""), brightness:int=Form(100), zoom:int=Form(100), position_x:int=Form(50), position_y:int=Form(50), desktop_height:int=Form(360), mobile_height:int=Form(240), image:Optional[UploadFile]=File(None)):
    require_user(request,"admin"); fn=""
    if image and image.filename: fn=save_image(image)
    if not fn: return RedirectResponse("/admin?erro=imagem-banner#publicidade",303)
    brightness=max(40,min(160,brightness)); zoom=max(100,min(200,zoom)); position_x=max(0,min(100,position_x)); position_y=max(0,min(100,position_y)); desktop_height=max(240,min(600,desktop_height)); mobile_height=max(180,min(500,mobile_height))
    conn=db(); next_order=conn.execute("SELECT COALESCE(MAX(sort_order),0)+1 FROM banners").fetchone()[0]
    active_count=conn.execute("SELECT COUNT(*) FROM banners WHERE active=1").fetchone()[0]
    conn.execute("INSERT INTO banners(title,subtitle,link,image_filename,sort_order,active,template,background_color,text_color,font_family,brightness,zoom,position_x,position_y,desktop_height,mobile_height,created_at) VALUES('','',?,?,?,?,1,'#000000','#ffffff','Inter',?,?,?,?,?,?,?)",(clean_link(link),fn,next_order,1 if active_count<10 else 0,brightness,zoom,position_x,position_y,desktop_height,mobile_height,now_iso())); conn.commit(); conn.close(); return RedirectResponse("/admin#publicidade",303)

@app.post("/admin/banners/{bid}/editar")
def admin_banner_edit(request: Request, bid:int, link:str=Form(""), brightness:int=Form(100), zoom:int=Form(100), position_x:int=Form(50), position_y:int=Form(50), desktop_height:int=Form(360), mobile_height:int=Form(240), image:Optional[UploadFile]=File(None)):
    require_user(request,"admin"); conn=db(); banner=conn.execute("SELECT * FROM banners WHERE id=?",(bid,)).fetchone()
    if not banner: conn.close(); raise HTTPException(404)
    fn=banner["image_filename"] or ""
    if image and image.filename:
        new_fn=save_image(image)
        fn=new_fn
    brightness=max(40,min(160,brightness)); zoom=max(100,min(200,zoom)); position_x=max(0,min(100,position_x)); position_y=max(0,min(100,position_y)); desktop_height=max(240,min(600,desktop_height)); mobile_height=max(180,min(500,mobile_height))
    conn.execute("UPDATE banners SET title='',subtitle='',link=?,image_filename=?,template=1,background_color='#000000',text_color='#ffffff',font_family='Inter',brightness=?,zoom=?,position_x=?,position_y=?,desktop_height=?,mobile_height=? WHERE id=?",(clean_link(link),fn,brightness,zoom,position_x,position_y,desktop_height,mobile_height,bid)); conn.commit(); conn.close()
    if fn!=banner["image_filename"]:retire_photos(db,UPLOAD_DIR,[banner["image_filename"]])
    return RedirectResponse("/admin#publicidade",303)

@app.post("/admin/banners/{bid}/alternar")
def admin_banner_toggle(request: Request, bid:int):
    require_user(request,"admin"); conn=db(); banner=conn.execute("SELECT active FROM banners WHERE id=?",(bid,)).fetchone()
    if banner and not banner["active"] and conn.execute("SELECT COUNT(*) FROM banners WHERE active=1").fetchone()[0]>=10:
        conn.close(); return RedirectResponse("/admin?erro=limite-slides#publicidade",303)
    conn.execute("UPDATE banners SET active=CASE active WHEN 1 THEN 0 ELSE 1 END WHERE id=?",(bid,)); conn.commit(); conn.close(); return RedirectResponse("/admin#publicidade",303)

@app.post("/admin/capa")
def admin_hero_cover(request: Request, image:Optional[UploadFile]=File(None), brightness:int=Form(100), zoom:int=Form(100), position_x:int=Form(50), position_y:int=Form(50), desktop_height:int=Form(540), mobile_height:int=Form(540)):
    require_user(request,"admin"); conn=db(); old=get_settings(conn).get("hero_image_filename",""); fn=old
    if image and image.filename: fn=save_image(image)
    brightness=max(40,min(160,brightness)); zoom=max(100,min(200,zoom)); position_x=max(0,min(100,position_x)); position_y=max(0,min(100,position_y)); desktop_height=max(420,min(760,desktop_height)); mobile_height=max(480,min(760,mobile_height))
    values=(("hero_image_filename",fn),("hero_brightness",brightness),("hero_zoom",zoom),("hero_position_x",position_x),("hero_position_y",position_y),("hero_desktop_height",desktop_height),("hero_mobile_height",mobile_height))
    for key,value in values: conn.execute("INSERT INTO site_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,str(value)))
    conn.commit(); conn.close()
    if old and fn != old:
        retire_photos(db,UPLOAD_DIR,[old])
    return RedirectResponse("/admin#aparencia",303)

@app.post("/admin/banners/{bid}/mover/{direction}")
def admin_move_banner(request: Request, bid:int, direction:str):
    require_user(request,"admin")
    if direction not in ("up","down"): raise HTTPException(400)
    conn=db(); cur=conn.execute("SELECT id,sort_order FROM banners WHERE id=?",(bid,)).fetchone()
    if cur:
        op="<" if direction=="up" else ">"; order="DESC" if direction=="up" else "ASC"
        other=conn.execute(f"SELECT id,sort_order FROM banners WHERE sort_order {op} ? ORDER BY sort_order {order},id {order} LIMIT 1",(cur["sort_order"],)).fetchone()
        if other:
            conn.execute("UPDATE banners SET sort_order=? WHERE id=?",(-1000000-cur["id"],cur["id"]))
            conn.execute("UPDATE banners SET sort_order=? WHERE id=?",(cur["sort_order"],other["id"]))
            conn.execute("UPDATE banners SET sort_order=? WHERE id=?",(other["sort_order"],cur["id"])); conn.commit()
    conn.close(); return RedirectResponse("/admin#publicidade",303)

@app.post("/admin/banners/{bid}/excluir")
def admin_delete_banner(request: Request, bid:int):
    require_user(request,"admin"); conn=db(); banner=conn.execute("SELECT image_filename FROM banners WHERE id=?",(bid,)).fetchone(); conn.execute("DELETE FROM banners WHERE id=?",(bid,)); conn.commit(); conn.close()
    if banner and banner["image_filename"]:
        retire_photos(db,UPLOAD_DIR,[banner["image_filename"]])
    return RedirectResponse("/admin#publicidade",303)

@app.get("/anuncio/{bid}")
def banner_click(bid:int):
    conn=db(); banner=conn.execute("SELECT link FROM banners WHERE id=? AND active=1",(bid,)).fetchone()
    if not banner: conn.close(); raise HTTPException(404)
    conn.execute("UPDATE banners SET clicks=clicks+1 WHERE id=?",(bid,)); conn.commit(); conn.close()
    return RedirectResponse(banner["link"] or "/",303)

@app.get("/health")
def health():
    import shutil
    conn=None
    try:
        conn=db()
        conn.execute('SELECT 1').fetchone()
        if shutil.disk_usage(UPLOAD_DIR).free<10*1024*1024:raise OSError('capacity')
        return JSONResponse({'ok':True,'service':'NowUp'},headers={'Cache-Control':'no-store'})
    except Exception:
        return JSONResponse({'ok':False,'service':'NowUp'},status_code=503,headers={'Cache-Control':'no-store'})
    finally:
        if conn is not None:conn.close()


# Conversa por pedido: somente o cliente e a loja responsáveis podem acessar.
def authorized_order_chat(request, order_id):
    u=current_user(request)
    if not u: raise HTTPException(401,"Entre para conversar sobre o pedido")
    conn=db()
    order=conn.execute("SELECT o.*,p.user_id AS owner_id,p.whatsapp AS store_whatsapp FROM orders o JOIN professionals p ON p.id=o.professional_id WHERE o.id=?",(order_id,)).fetchone()
    if not order or not ((u["role"]=="customer" and order["customer_id"]==u["id"]) or (u["role"]=="professional" and order["owner_id"]==u["id"])):
        conn.close(); raise HTTPException(403,"Pedido não disponível para esta conta")
    return conn,u,order

# Contact is available only while a confirmed order is active.
def order_chat_whatsapp_url(order, role):
    if order["status"] not in {"confirmed","preparing","ready","out_for_delivery"}:
        return ""
    if role not in {"customer","professional"}:
        return ""
    number=normalize_phone(order["store_whatsapp"] if role=="customer" else order["customer_phone"])
    if not number:
        return ""
    message=f"Olá! Gostaria de conversar sobre o pedido {order['order_code']} do NowUp."
    return "https://wa.me/55"+number+"?text="+quote(message,safe="")

@app.get("/pedidos/{order_id}/conversa/whatsapp")
def order_chat_whatsapp(request: Request, order_id: int):
    conn,u,order=authorized_order_chat(request,order_id)
    try:
        url=order_chat_whatsapp_url(order,u["role"])
        if not url:
            raise HTTPException(409,"O WhatsApp só está disponível após o aceite de um pedido ativo.")
        return RedirectResponse(url,303,headers={"Cache-Control":"private, no-store"})
    finally:
        conn.close()


@app.get("/pedidos/{order_id}/conversa")
def order_chat_read(request: Request, order_id: int, after: int=0):
    conn,u,order=authorized_order_chat(request,order_id)
    try:
        rows=conn.execute("""SELECT m.id,m.sender_role,m.body,m.created_at,
          r.id receipt_id,r.filename,r.content_type,r.size_bytes FROM order_messages m
          LEFT JOIN order_receipts206 r ON r.message_id=m.id AND r.order_id=m.order_id
          WHERE m.order_id=? AND m.id>? ORDER BY m.id LIMIT 100""",(order_id,max(0,after))).fetchall()
        messages=[]
        for row in rows:
            item=dict(row);rid=item.pop('receipt_id')
            filename=item.pop('filename');mime=item.pop('content_type');size=item.pop('size_bytes')
            if rid:item['attachment']={'id':rid,'filename':filename,'content_type':mime,'size_bytes':size}
            messages.append(item)
        return JSONResponse({'messages':messages,'role':u['role'],'status':order['status'],'closed':order['status'] in {'completed','cancelled','rejected','whatsapp_finalized'},'whatsapp_available':bool(order_chat_whatsapp_url(order,u['role']))},headers={'Cache-Control':'private, no-store'})
    finally:conn.close()

@app.post("/pedidos/{order_id}/conversa")
def order_chat_send(request: Request, order_id: int, message: str=Form(...)):
    conn,u,order=authorized_order_chat(request,order_id)
    body=message.strip()
    if not body or len(body)>1500:
        conn.close(); raise HTTPException(400,"Escreva uma mensagem de até 1500 caracteres")
    if order["status"] in {"completed","cancelled","rejected"}:
        conn.close(); raise HTTPException(400,"Este pedido foi encerrado")
    try:
        conn.execute('BEGIN IMMEDIATE')
        lock=' FOR UPDATE' if getattr(conn,'dialect','sqlite')=='postgres' else ''
        live=conn.execute('SELECT status FROM orders WHERE id=?'+lock,(order_id,)).fetchone()
        if not live or live['status']=='whatsapp_finalized':raise HTTPException(409,'Atendimento pelo WhatsApp. Conversa disponível apenas para consulta no NowUp.')
        if live['status'] in {'completed','cancelled','rejected'}:raise HTTPException(409,'Este pedido foi encerrado')
        cutoff=(datetime.now(timezone.utc)-timedelta(minutes=1)).isoformat()
        count=conn.execute('SELECT COUNT(*) FROM order_messages WHERE order_id=? AND sender_role=? AND created_at>=?',(order_id,u['role'],cutoff)).fetchone()[0]
        if count>=20:raise HTTPException(429,'Aguarde um minuto antes de enviar mais mensagens.',headers={'Retry-After':'60'})
        conn.execute("INSERT INTO order_messages(order_id,sender_role,body,created_at) VALUES(?,?,?,?)",(order_id,u["role"],body,now_iso()))
        recipient=order["owner_id"] if u["role"]=="customer" else order["customer_id"]
        link=f"/painel#pedido-{order_id}" if u["role"]=="customer" else f"/pedido/{order['tracking_token']}"
        if recipient:
            notification=conn.execute("INSERT INTO notifications(user_id,title,message,link,created_at) VALUES(?,?,?,?,?)",(recipient,"Nova mensagem no pedido",body[:180],link,now_iso()))
            nowup_alerts112.enqueue(conn,recipient,notification.lastrowid,{'title':'Nova mensagem no pedido','body':body[:180],'url':link,'tag':f'nowup-chat-{order_id}'})
        conn.commit(); conn.close(); return JSONResponse({"ok":True})
    finally:conn.close()

# V71: isolated backup routes and automatic off-site worker.
import nowup_backup
nowup_backup.configure(require_user, DB_PATH, UPLOAD_DIR)
app.include_router(nowup_backup.router)
app.router.add_event_handler("startup", nowup_backup.start)
app.router.add_event_handler("shutdown", nowup_backup.stop)

import nowup_reports74
nowup_reports74.configure(db, require_user, templates, context)
app.include_router(nowup_reports74.router)

import nowup_push75
nowup_push75.configure(db, require_user)
app.include_router(nowup_push75.router)
app.router.add_event_handler("startup", nowup_push75.start)
app.router.add_event_handler("shutdown", nowup_push75.stop)


# V91: vitrine de refeições, sem alterar o rodízio V90 das lojas.
from nowup_food91 import attach_food_assets, register_food_feed
register_food_feed(app, db, get_settings, active_cities, shop_status, public_business_scope)


# V97: central administrativa, sem alterar telas de cliente e lojista.
import nowup_admin97
nowup_admin97.configure(db, require_user, templates, context)
app.include_router(nowup_admin97.router)
app.router.add_event_handler("startup", nowup_admin97.init_support)

# V107: optional private merchant ledger and split payment records.
import nowup_sales107
nowup_sales107.configure(db, require_user, templates, context)
app.include_router(nowup_sales107.router)
app.router.add_event_handler("startup", nowup_sales107.initialize)

# V112: customer status alerts and durable push updates.
import nowup_alerts112
nowup_alerts112.configure(db, require_user)
app.include_router(nowup_alerts112.router)
app.router.add_event_handler("startup", nowup_alerts112.start)
app.router.add_event_handler("shutdown", nowup_alerts112.stop)


# V127: revisão explícita, sem modificar o pedido antes da aprovação.
import nowup_review127
nowup_review127.install(globals())


# V141: ordenar categorias somente da loja autenticada.
@app.post("/painel/cardapio/categorias/{category_id}/mover")
def pro_category_move141(request: Request, category_id: int, direction: str=Form(...)):
    u=require_user(request,"professional")
    if direction not in {"up","down"}: raise HTTPException(400,"Direção inválida")
    conn=db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        p=require_premium_catalog(conn,u["id"])
        rows=conn.execute("SELECT id FROM product_categories WHERE professional_id=? ORDER BY sort_order,id",(p["id"],)).fetchall()
        ids=[r["id"] for r in rows]
        if category_id not in ids: raise HTTPException(404,"Categoria não encontrada")
        index=ids.index(category_id); target=index+(-1 if direction=="up" else 1)
        if 0<=target<len(ids): ids[index],ids[target]=ids[target],ids[index]
        for position,cid in enumerate(ids): conn.execute("UPDATE product_categories SET sort_order=? WHERE id=? AND professional_id=?",(position,cid,p["id"]))
        conn.commit()
    finally: conn.close()
    return RedirectResponse("/painel?ok=categoria-ordenada#categorias-loja",303)


# V142: uma transação para todas as posições da loja autenticada.
@app.post("/painel/cardapio/ordem-categorias")
def pro_category_order142(request: Request, order_json: str=Form(...)):
    u=require_user(request,"professional")
    try: ids=json.loads(order_json)
    except (ValueError,TypeError): raise HTTPException(400,"Ordem inválida")
    if not isinstance(ids,list) or any(type(cid) is not int for cid in ids) or len(ids)!=len(set(ids)):
        raise HTTPException(400,"Ordem inválida")
    conn=db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        p=require_premium_catalog(conn,u["id"])
        current=[r["id"] for r in conn.execute("SELECT id FROM product_categories WHERE professional_id=?",(p["id"],)).fetchall()]
        if set(ids)!=set(current): raise HTTPException(409,"As categorias mudaram. Atualize o painel e tente novamente.")
        for position,cid in enumerate(ids):
            conn.execute("UPDATE product_categories SET sort_order=? WHERE id=? AND professional_id=?",(position,cid,p["id"]))
        conn.commit()
    finally: conn.close()
    return JSONResponse({"ok":True,"ids":ids})

# V177: public product/store search, no schema changes.
from nowup_search177 import register as register_search177
register_search177(app, db, public_business_scope, shop_status)

# V182: installable NowUp, sharing the current site and authentication.
from nowup_pwa182 import register as register_pwa182
register_pwa182(app, current_user)

nowup_included195.register(app, db, require_user, require_premium_catalog)
nowup_ingredients320.install(globals())


# V203: authenticated notification feed for foreground message/delivery sounds.
@app.get("/avisos203")
def alerts203(request: Request, after: int = 0):
    u=current_user(request)
    if not u or u["role"] not in ("customer","professional"):
        raise HTTPException(401,"Entre para receber avisos")
    conn=db()
    try:
        latest=conn.execute("SELECT COALESCE(MAX(id),0) FROM notifications WHERE user_id=?",(u["id"],)).fetchone()[0]
        rows=[] if after<0 else conn.execute("SELECT id,title,message,link FROM notifications WHERE user_id=? AND id>? ORDER BY id LIMIT 100",(u["id"],max(0,after))).fetchall()
        notices=[]
        for row in rows:
            n=dict(row)
            n['kind']='chat' if n['title'] in ('Nova mensagem no pedido','Mensagem da equipe NowUp') else ('delivery' if u['role']=='customer' and 'saiu para entrega' in n['message'].lower() else ('order_status' if u['role']=='customer' and n['title']=='Atualização do pedido' else 'other'))
            notices.append(n)
        return JSONResponse({'latest_id':latest,'notifications':notices},headers={'Cache-Control':'no-store'})
    finally:
        conn.close()


# V205: compact administrative center; existing ordering modules remain intact.
import nowup_admin205
nowup_admin205.configure(globals())
app.include_router(nowup_admin205.router)
app.router.add_event_handler("startup", nowup_admin205.initialize)


# V206: comprovantes privados no chat; sem confirmação automática de pagamento.
import nowup_receipts206
nowup_receipts206.configure(globals())
app.include_router(nowup_receipts206.router)
app.router.add_event_handler("startup",nowup_receipts206.initialize)

# V207: banners opcionais configuráveis no painel do lojista.
import nowup_banners207
nowup_banners207.configure(globals())
app.include_router(nowup_banners207.router)
app.router.add_event_handler('startup',nowup_banners207.initialize)

# Animated campaigns: isolated migration, routes and authorization.
import nowup_campaign_routes164
nowup_campaign_routes164.configure(globals())
app.include_router(nowup_campaign_routes164.router)
app.router.add_event_handler('startup',nowup_campaign_routes164.initialize)

# V211: banners da página inicial, com gestão no ADM.
import nowup_home210
nowup_home210.configure(globals())
app.include_router(nowup_home210.router)

# V227: novo ADM conectado; usa o banco e a sessão atuais.
import nowup_admin227
nowup_admin227.configure(globals())
app.include_router(nowup_admin227.router)
app.router.add_event_handler('startup', nowup_admin227.initialize)


# Merchant Kanban: authenticated board refresh using the current store only.
import nowup_merchant228

@app.get("/painel/kanban228", response_class=HTMLResponse)
def pro_kanban228(request: Request):
    u=require_user(request,"professional")
    conn=db()
    try:
        p=conn.execute("SELECT id FROM professionals WHERE user_id=?",(u["id"],)).fetchone()
        if not p:
            raise HTTPException(404,"Loja não encontrada")
        lower,upper=order_day_bounds(datetime.now(SAO_PAULO_TZ).date())
        kanban=nowup_merchant228.board(conn,p["id"],lower,upper,SAO_PAULO_TZ)
        return templates.TemplateResponse("merchant_kanban228.html",{"request":request,"kanban":kanban,"status_labels":ORDER_STATUS_LABELS},headers={"Cache-Control":"private, no-store"})
    finally:
        conn.close()

# Store-specific cardápio links, branding and install identity.
nowup_storeapp256.install(globals())

nowup_storeapp257.install(globals())

import nowup_opening260
templates.env.globals["opening_config260"]=nowup_opening260.config
nowup_opening260.install(globals())
import nowup_themes505
templates.env.globals["appearance505"]=nowup_themes505.selected
nowup_themes505.install(globals())

import nowup_verification257
nowup_verification257.register(globals())






@app.on_event("startup")
def storage_audit308():
    log_storage(db, UPLOAD_DIR)

@app.post("/cliente/comunicacoes")
def customer_marketing309(request: Request, marketing_email309: Optional[str]=Form(None), marketing_whatsapp309: Optional[str]=Form(None)):
    user=require_user(request,"customer");conn=db()
    try:
        nowup_marketing309.save(conn,user['id'],marketing_email309=="1",marketing_whatsapp309=="1")
        conn.commit()
    finally:conn.close()
    return RedirectResponse('/cliente?ok=comunicacoes#comunicacoes',303)

from nowup_database239 import finalize_postgres_constraints, close_pool
app.router.add_event_handler("startup", finalize_postgres_constraints)
app.router.add_event_handler("shutdown", close_pool)

# Isolated administrator playground.
import nowup_test333
nowup_test333.install(globals())

import nowup_storeaccounts345
nowup_storeaccounts345.install(globals())

import nowup_links352
nowup_links352.install(globals())
import nowup_upgrade352
nowup_upgrade352.install(globals())

# Dedicated catalogue origin can be connected after domain/DNS setup.
import nowup_menu_origin355
nowup_menu_origin355.install(globals())

# Shared ingredient-photo library; every import remains scoped to the merchant.
import nowup_gallery357
nowup_gallery357.install(globals())

# Merchant communication and durable automatic notices.
import nowup_communication372
nowup_communication372.install(globals())

import nowup_scheduling380
nowup_scheduling380.install(globals())

import nowup_fashion385
nowup_fashion385.install(globals())

from nowup_inventory391 import install as install_inventory391
install_inventory391(globals())

# Shared, authenticated receipt and explicit merchant Pix reconciliation.
import nowup_notinha401
nowup_notinha401.install(globals())

import nowup_cover403
nowup_cover403.install(globals())

# Live merchant notice: acceptance returns its authenticated order fragment.
import nowup_order_popup407
nowup_order_popup407.install(globals())

import nowup_channels408
nowup_channels408.install(globals())

import nowup_checkout411
nowup_checkout411.install(globals())

import nowup_costs413
nowup_costs413.install(globals())

import nowup_onboarding416
nowup_onboarding416.install(globals())

import nowup_sessions420
nowup_sessions420.install(globals())

# Per-store manual WhatsApp status links (Cardapio only).
import nowup_whatsapp_status421
nowup_whatsapp_status421.install(globals())

# Cash sessions preserve the current POS, inventory and manual Pix flows.
import nowup_cash424
nowup_cash424.install(globals())

# Customer-selected WhatsApp fallback after a server-timed minute.
import nowup_wait434
nowup_wait434.install(globals())

# V448: optional subcategories on the existing production code path.
nowup_subcategories448.register(app, db, require_user, require_premium_catalog, now_iso)

# V451: isolated group/variant forms on the live cardapio.
nowup_groups260.register(app,db,require_user,require_premium_catalog,save_image,price_to_cents,now_iso)

# V455: independent all-products manager; existing registration forms are unchanged.
import nowup_allproducts455
nowup_allproducts455.install(globals())

# V460: ten-at-a-time bulk editing, isolated from the original catalogue handlers.
import nowup_bulk460
nowup_bulk460.install(globals())


# Private secondary-store drafts: no changes to the primary store or marketplace.
import nowup_merchant_drafts143
nowup_merchant_drafts143.install(globals())
