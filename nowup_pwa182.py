"""Separate customer and merchant entry routes without changing session credentials."""
from fastapi import Request
from fastapi.responses import RedirectResponse

def register(app, current_user):
    @app.get('/app', include_in_schema=False)
    def pwa_entry(request: Request):
        # The installed public NowUp app must always open the shopping homepage.
        # Never select a management panel based on a shared browser session.
        return RedirectResponse('/', status_code=303, headers={'Cache-Control': 'no-store'})

    @app.get('/app/lojista', include_in_schema=False)
    def merchant_pwa_entry(request: Request):
        user = current_user(request)
        destination = '/painel' if user and user['role'] == 'professional' else '/entrar?tipo=profissional'
        return RedirectResponse(destination, status_code=303, headers={'Cache-Control': 'no-store'})
