"""Per-store online checkout choice, snapshotted on each new order."""
from fastapi import HTTPException
import re

MODES={'panel','hybrid','whatsapp'}

def contact(conn,p,external):
    p=dict(p)
    number=p.get('whatsapp','')
    if external:
        row=conn.execute('SELECT whatsapp FROM store_menu257 WHERE professional_id=?',(p['id'],)).fetchone()
        if row and row[0]: number=row[0]
    number=re.sub(r'\D','',number or '')
    if len(number) in (10,11): number='55'+number
    return number if re.fullmatch(r'55\d{10,11}',number) else ''

def mode_for(conn,p,external):
    mode=dict(p).get('checkout_mode546','hybrid')
    if mode not in MODES: mode='hybrid'
    if mode=='whatsapp' and not contact(conn,p,external):
        raise HTTPException(409,'A loja precisa configurar um WhatsApp válido antes de receber pedidos.')
    return mode

def status_for(mode):
    return 'whatsapp_finalized' if mode=='whatsapp' else 'new'
