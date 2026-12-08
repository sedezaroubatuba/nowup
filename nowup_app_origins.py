"""Opt-in dedicated PWA origins; preserve legacy URLs and one shared database."""
import os
from urllib.parse import urlsplit
from fastapi.responses import RedirectResponse, JSONResponse

ORIGINS = {
    'lojista.nowupbrasil.com': 'professional',
    'cliente.nowupbrasil.com': 'customer',
}

def app_role(request):
    if os.getenv('NOWUP_SPLIT_PWA_ORIGINS') != '1':
        return None
    return ORIGINS.get(request.url.hostname or '')

def app_origin(request):
    role = app_role(request)
    return ('https://' + request.url.hostname) if role else None

def install(app):
    @app.middleware('http')
    async def split_pwa_entry(request, call_next):
        role = app_role(request)
        path = request.url.path
        if role and request.method in ('GET', 'HEAD'):
            tipo = request.query_params.get('tipo')
            destination = None
            if role == 'professional':
                if path in ('/', '/app', '/cliente'):
                    destination = '/app/lojista'
                elif path == '/entrar' and tipo != 'profissional':
                    destination = '/entrar?tipo=profissional'
            else:
                if path in ('/app/lojista', '/lojista/entrar', '/painel') or path.startswith('/painel/'):
                    destination = '/app'
                elif path == '/entrar' and tipo not in (None, 'cliente'):
                    destination = '/entrar?tipo=cliente'
            if destination:
                return RedirectResponse(destination, status_code=303,
                                        headers={'Cache-Control':'private, no-store'})
        if role == 'customer' and request.method not in ('GET', 'HEAD', 'OPTIONS'):
            if path == '/painel' or path.startswith('/painel/'):
                return JSONResponse({'detail':'Use o NowUp Lojista'}, status_code=403)
        return await call_next(request)
