"""Campaign persistence and policy, independent of HTTP routes.

Callers must pass the authenticated identity, never a user ID from a form.
Transactions are owned by the caller. No checkout or existing promotion writes.
"""
import re
import hashlib
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

TABLE = "animated_campaigns164"
MOTIONS = frozenset(["slide","zoom","float","rise","rotate","cinema","price","light","diagonal","reveal","parallax","impact"])
BACKGROUNDS = frozenset(f"{n:02d}" for n in range(1, 48))
def studio_cover(product_id):
    """Stable pseudo-random initial selection; about one quarter luminous."""
    seed = int(hashlib.sha256(str(product_id).encode()).hexdigest()[:12], 16)
    return f"{36 + (seed // 4) % 12 if seed % 4 == 0 else 1 + (seed // 4) % 35:02d}"

DURATIONS = frozenset((3, 5, 8, 10))
STATUSES = frozenset(("draft", "published", "paused"))
FULL_PLANS = frozenset(("ambos", "completo"))
BR_TZ = ZoneInfo("America/Sao_Paulo")

class InvalidCampaign(ValueError):
    pass

class CampaignForbidden(PermissionError):
    pass

def migrate(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS animated_campaigns164 (
      campaign_key TEXT PRIMARY KEY,
      owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      store_id INTEGER REFERENCES professionals(id) ON DELETE CASCADE,
      product_id INTEGER REFERENCES products(id) ON DELETE CASCADE,
      title TEXT NOT NULL,
      label TEXT NOT NULL,
      photo TEXT NOT NULL,
      price_cents INTEGER NOT NULL CHECK(price_cents > 0),
      old_cents INTEGER CHECK(old_cents > price_cents),
      background TEXT NOT NULL,
      motion TEXT NOT NULL,
      duration INTEGER NOT NULL CHECK(duration IN (3,5,8,10)),
      status TEXT NOT NULL CHECK(status IN ('draft','published','paused')),
      starts_at TEXT,
      ends_at TEXT,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS campaign_details168 (
      campaign_key TEXT PRIMARY KEY REFERENCES animated_campaigns164(campaign_key) ON DELETE CASCADE,
      kind TEXT NOT NULL CHECK(kind IN ('product','banner')),
      target TEXT NOT NULL DEFAULT ''
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS promotion_style169 (
      product_id INTEGER PRIMARY KEY REFERENCES products(id) ON DELETE CASCADE,
      motion TEXT NOT NULL,
      duration INTEGER NOT NULL CHECK(duration IN (3,5,8,10)),
      zoom INTEGER NOT NULL CHECK(zoom BETWEEN 50 AND 150),
      offset_x INTEGER NOT NULL CHECK(offset_x BETWEEN -25 AND 25),
      offset_y INTEGER NOT NULL CHECK(offset_y BETWEEN -25 AND 25),
      remove_white INTEGER NOT NULL CHECK(remove_white IN (0,1)),
      polish INTEGER NOT NULL CHECK(polish IN (0,1))
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS promotion_studio47 (
      product_id INTEGER PRIMARY KEY REFERENCES products(id) ON DELETE CASCADE,
      cover TEXT NOT NULL,
      photo TEXT NOT NULL DEFAULT ''
    )""")
    conn.execute("""CREATE INDEX IF NOT EXISTS idx_campaign164_public
      ON animated_campaigns164(store_id,status,starts_at,ends_at)""")

def _now(now=None):
    if now is None:
        now = datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("timezone required")
    return now.astimezone(timezone.utc)

def _stamp(value):
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")

def _time(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=BR_TZ)
        return _stamp(dt)
    except (ValueError, OverflowError):
        raise InvalidCampaign("Data inválida") from None

def cents(raw, optional=False):
    value = str(raw if raw is not None else "").strip()
    if not value and optional:
        return None
    # Accept Brazilian decimal or a plain dot decimal, never floats,
    # exponents, thousands separators, negative or fractional cents.
    if not re.fullmatch(r"[0-9]{1,7}(?:[,.][0-9]{1,2})?", value):
        raise InvalidCampaign("Preço inválido")
    parts = value.replace(",", ".").split(".")
    result = int(parts[0]) * 100
    if len(parts) == 2:
        result += int(parts[1].ljust(2, "0"))
    if result <= 0:
        raise InvalidCampaign("Preço deve ser positivo")
    return result

def _text(value, limit, name):
    value = str(value or "").strip()
    if not value or len(value) > limit:
        raise InvalidCampaign(f"{name} inválido")
    return value

def validate(data):
    background = str(data.get("background", ""))
    motion = str(data.get("motion", ""))
    status = str(data.get("status", "draft"))
    try:
        duration = int(str(data.get("duration", "")))
        raw_product = data.get("product_id")
        product_id = int(str(raw_product)) if raw_product else None
    except (ValueError, TypeError):
        raise InvalidCampaign("Configuração inválida") from None
    if (background not in BACKGROUNDS and not (background == "own" and data.get("kind") == "banner")) or motion not in MOTIONS or status not in STATUSES or duration not in DURATIONS:
        raise InvalidCampaign("Configuração inválida")
    if product_id is not None and not 1 <= product_id <= 9007199254740991:
        raise InvalidCampaign("Produto inválido")
    kind = str(data.get("kind") or "product")
    if kind not in ("product", "banner"):
        raise InvalidCampaign("Tipo de campanha inválido")
    # Existing storage requires positive price; banner placeholder is never public.
    price = 1 if kind == "banner" else cents(data.get("price"))
    old = None if kind == "banner" else cents(data.get("old"), optional=True)
    if kind == "banner":
        product_id = None
    if old is not None and old <= price:
        raise InvalidCampaign("Preço anterior deve superar o promocional")
    start, end = _time(data.get("starts_at")), _time(data.get("ends_at"))
    if start and end and start >= end:
        raise InvalidCampaign("Fim deve ser posterior ao início")
    return dict(title=_text(data.get("title"), 100, "Título"),
                label=_text(data.get("label"), 60, "Chamada"),
                price_cents=price, old_cents=old, background=background,
                motion=motion, duration=duration, status=status,
                product_id=product_id, starts_at=start, ends_at=end)

def _store(conn, store_id, now):
    row = conn.execute("""SELECT p.* FROM professionals p JOIN users u ON u.id=p.user_id
      WHERE p.id=? AND p.blocked=0 AND p.admission_status='approved'
      AND p.is_demo=0 AND u.is_active=1 AND u.role='professional'""", (store_id,)).fetchone()
    if not row or row["plan_active"] not in FULL_PLANS or not row["is_premium"] or row["offer_mode"] not in ("menu", "catalog"):
        raise CampaignForbidden("Recurso exclusivo de lojas completas ativas")
    due = row["billing_due_date"]
    if due and not row["plan_granted"]:
        try:
            if datetime.strptime(due, "%Y-%m-%d").date() < now.astimezone(BR_TZ).date():
                raise CampaignForbidden("Plano vencido")
        except ValueError:
            raise CampaignForbidden("Validade do plano inválida") from None
    return row

def authorize(conn, user_id, store_id, now=None):
    now = _now(now)
    user = conn.execute("SELECT id,role FROM users WHERE id=? AND is_active=1", (user_id,)).fetchone()
    if not user:
        raise CampaignForbidden("Acesso não autorizado")
    if store_id is None:
        if user["role"] != "admin":
            raise CampaignForbidden("Campanhas globais são exclusivas do Super ADM")
    else:
        if user["role"] != "professional" or _store(conn, store_id, now)["user_id"] != user_id:
            raise CampaignForbidden("Acesso não autorizado")

def _product(conn, product_id, store_id, now):
    if product_id is None:
        return
    row = conn.execute("SELECT professional_id FROM products WHERE id=? AND available=1", (product_id,)).fetchone()
    if not row or (store_id is not None and row["professional_id"] != store_id):
        raise CampaignForbidden("Produto indisponível para esta campanha")
    return _store(conn, row["professional_id"], now)

def _scope(store_id):
    return ("store_id IS NULL", ()) if store_id is None else ("store_id=?", (store_id,))

def _owned(conn, key, user_id, store_id, now):
    authorize(conn, user_id, store_id, now)
    scope, params = _scope(store_id)
    row = conn.execute(f"SELECT * FROM {TABLE} WHERE campaign_key=? AND {scope}", (key, *params)).fetchone()
    if not row:
        raise CampaignForbidden("Campanha não encontrada neste espaço")
    return row

def save(conn, user_id, store_id, data, *, photo=None, key=None, now=None):
    """photo is a trusted server-generated filename, not a client field."""
    now = _now(now)
    authorize(conn, user_id, store_id, now)
    values = validate(data)
    kind = str(data.get("kind") or "product")
    target = campaign_target(conn, str(data.get("target") or ""), store_id, now)
    _product(conn, values["product_id"], store_id, now)
    existing = _owned(conn, key, user_id, store_id, now) if key else None
    photo = photo if photo is not None else existing["photo"] if existing else ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}\.(?:jpg|jpeg|png|webp)", photo):
        raise InvalidCampaign("Foto confirmada obrigatória")
    values["photo"] = photo
    values["updated_at"] = _stamp(now)
    if existing:
        scope, params = _scope(store_id)
        fields = ",".join(f"{name}=?" for name in values)
        conn.execute(f"UPDATE {TABLE} SET {fields} WHERE campaign_key=? AND {scope}",
                     (*values.values(), key, *params))
    else:
        key = uuid.uuid4().hex
        values.update(campaign_key=key, owner_id=user_id, store_id=store_id, created_at=_stamp(now))
        fields = ",".join(values)
        placeholders = ",".join("?" for _ in values)
        conn.execute(f"INSERT INTO {TABLE} ({fields}) VALUES ({placeholders})", tuple(values.values()))
    conn.execute("""INSERT INTO campaign_details168(campaign_key,kind,target) VALUES(?,?,?)
      ON CONFLICT(campaign_key) DO UPDATE SET kind=excluded.kind,target=excluded.target""",(key,kind,target))
    return key

def campaign_target(conn, value, store_id, now):
    from urllib.parse import urlsplit, parse_qsl
    value = value.strip()
    if not value:
        return ""
    if len(value)>500 or any(ord(ch)<32 for ch in value) or "\\" in value:
        raise InvalidCampaign("Link inválido")
    try:
        u = urlsplit(value)
    except ValueError:
        raise InvalidCampaign("Link inválido") from None
    if u.scheme=="https" and u.netloc.lower() in ("nowupbrasil.com","www.nowupbrasil.com"):
        value=u.path or "/"
        if u.query: value+="?"+u.query
        if u.fragment: value+="#"+u.fragment
        u=urlsplit(value)
    if u.scheme or u.netloc or not value.startswith("/") or value.startswith("//") or "%" in u.path:
        raise InvalidCampaign("Use somente um link interno do NowUp")
    match = re.fullmatch(r"/p/([a-zA-Z0-9_-]+)(?:/menu)?/?",u.path)
    if match:
        row=conn.execute("SELECT id FROM professionals WHERE slug=?",(match.group(1),)).fetchone()
        if not row or (store_id is not None and row["id"]!=store_id):
            raise CampaignForbidden("Link deve apontar para sua loja")
        _store(conn,row["id"],now)
    elif u.path not in ("/", "/promocoes", "/lojas"):
        raise InvalidCampaign("Link interno não permitido")
    if any(k not in ("produto","secao","city","category","q","store","store_category") for k,v in parse_qsl(u.query,keep_blank_values=True)):
        raise InvalidCampaign("Parâmetro de link não permitido")
    return value

def list_owned(conn, user_id, store_id, now=None):
    authorize(conn, user_id, store_id, now)
    scope, params = _scope(store_id)
    return conn.execute(f"SELECT a.*,COALESCE(d.kind,'product') kind,COALESCE(d.target,'') target FROM {TABLE} a LEFT JOIN campaign_details168 d ON d.campaign_key=a.campaign_key WHERE {scope} ORDER BY created_at DESC,a.campaign_key", params).fetchall()

def delete(conn, key, user_id, store_id, now=None):
    _owned(conn, key, user_id, store_id, _now(now))
    scope, params = _scope(store_id)
    conn.execute(f"DELETE FROM {TABLE} WHERE campaign_key=? AND {scope}", (key, *params))

def duplicate(conn, key, user_id, store_id, now=None):
    now = _now(now)
    row = _owned(conn, key, user_id, store_id, now)
    _product(conn, row["product_id"], store_id, now)
    new_key = uuid.uuid4().hex
    columns = ("campaign_key","owner_id","store_id","product_id","title","label","photo",
               "price_cents","old_cents","background","motion","duration","status",
               "starts_at","ends_at","created_at","updated_at")
    values = (new_key,user_id,store_id,row["product_id"],row["title"],row["label"],row["photo"],
              row["price_cents"],row["old_cents"],row["background"],row["motion"],row["duration"],
              "draft",None,None,_stamp(now),_stamp(now))
    conn.execute(f"INSERT INTO {TABLE} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", values)
    details=conn.execute("SELECT kind,target FROM campaign_details168 WHERE campaign_key=?",(key,)).fetchone()
    if details:
        conn.execute("INSERT INTO campaign_details168(campaign_key,kind,target) VALUES(?,?,?)",(new_key,details["kind"],details["target"]))
    return new_key

def public_list(conn, store_id=None, now=None):
    now = _now(now)
    if store_id is not None:
        try:
            _store(conn, store_id, now)
        except CampaignForbidden:
            return []
    scope, params = _scope(store_id)
    stamp = _stamp(now)
    rows = conn.execute(f"""SELECT * FROM {TABLE} WHERE {scope} AND status='published'
      AND (starts_at IS NULL OR starts_at<=?) AND (ends_at IS NULL OR ends_at>?)
      ORDER BY created_at DESC,campaign_key LIMIT 100""", (*params, stamp, stamp)).fetchall()
    result = []
    for row in rows:
        try:
            product_store = _product(conn, row["product_id"], store_id, now)
        except CampaignForbidden:
            continue
        # Never return owner information or private campaign metadata.
        item = {name: row[name] for name in ("campaign_key","product_id","title","label",
            "photo","price_cents","old_cents","background","motion","duration")}
        item["product_store_slug"] = product_store["slug"] if product_store else None
        details=conn.execute("SELECT kind,target FROM campaign_details168 WHERE campaign_key=?",(row["campaign_key"],)).fetchone()
        item["kind"]=details["kind"] if details else "product"
        if item["kind"]=="banner":
            item["price_cents"]=None
            item["old_cents"]=None
        if details and details["target"]:
            try:
                item["target"]=campaign_target(conn,details["target"],store_id,now)
            except (InvalidCampaign,CampaignForbidden):
                item["target"]=""
        result.append(item)
    return result
