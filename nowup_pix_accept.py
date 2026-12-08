"""Server-side Pix release; a static BR Code is not payment confirmation."""
import base64
import binascii
import io
import re
import unicodedata
import qrcode

PAYABLE = frozenset(("confirmed", "preparing", "ready", "out_for_delivery"))

def tlv(tag, value):
    length = len(value.encode("utf-8"))
    if not 0 < length <= 99:
        raise ValueError("invalid BR Code field length")
    return f"{tag}{length:02d}{value}"

def clean_label(value, limit, fallback):
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9 ]", "", value).strip()[:limit].strip() or fallback

def normalize_key(raw):
    key = raw.strip()
    if re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+", key) and len(key) <= 77:
        return key.lower()
    if re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", key):
        return key.lower()
    if re.fullmatch(r"\+[1-9]\d{1,14}", key):
        return key
    if re.fullmatch(r"[0-9.\-/]+", key):
        digits = re.sub(r"\D", "", key)
        if len(digits) in (11, 14):
            return digits
    raise ValueError("invalid or ambiguous Pix key")

def payload_for(order):
    key = normalize_key(order["pix_key"])
    cents = int(order["total_cents"])
    if cents <= 0:
        raise ValueError("invalid amount")
    amount = f"{cents // 100}.{cents % 100:02d}"
    txid = re.sub(r"[^A-Za-z0-9]", "", order["order_code"] or "")[:25] or "***"
    payload = (
        tlv("00", "01")
        + tlv("26", tlv("00", "br.gov.bcb.pix") + tlv("01", key))
        + tlv("52", "0000") + tlv("53", "986") + tlv("54", amount)
        + tlv("58", "BR") + tlv("59", clean_label(order["display_name"], 25, "LOJA"))
        + tlv("60", clean_label(order["merchant_city"], 15, "BRASIL"))
        + tlv("62", tlv("05", txid)) + "6304"
    )
    return payload + f"{binascii.crc_hqx(payload.encode('utf-8'), 0xffff):04X}"

def payment_details(order):
    if order["status"] not in PAYABLE or order["payment_method"] != "pix" or not order["pix_key"]:
        return None
    try:
        payload = payload_for(order)
    except ValueError:
        return {"key": order["pix_key"], "payload": "", "image": ""}
    image = io.BytesIO()
    qrcode.make(payload).save(image, format="PNG")
    return {"key": order["pix_key"], "payload": payload,
            "image": "data:image/png;base64," + base64.b64encode(image.getvalue()).decode("ascii")}
