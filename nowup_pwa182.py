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

    @app.get('/pwa/lojista-icon-{size}.png', include_in_schema=False)
    def merchant_icon(size: int):
        from pathlib import Path
        from io import BytesIO
        from PIL import Image, ImageDraw
        from fastapi import HTTPException
        from fastapi.responses import Response
        if size not in (192, 512):
            raise HTTPException(404)
        # Preserve the official NowUp artwork and add a distinctive green storefront badge.
        canvas = Image.new('RGBA', (size, size), '#103e36')
        logo = Image.open(Path(__file__).resolve().parent / 'static' / 'nowup-pwa-512.png').convert('RGBA')
        logo.thumbnail((int(size*.65), int(size*.65)), Image.Resampling.LANCZOS)
        canvas.alpha_composite(logo, ((size-logo.width)//2, int(size*.08)))
        d = ImageDraw.Draw(canvas)
        def pt(v): return round(v*size/100)
        def box(*coords): return tuple(pt(v) for v in coords)
        d.rounded_rectangle(box(33,60,67,94),radius=pt(9),fill='#b7f54a',outline='#ffffff',width=pt(1))
        d.rectangle(box(42,74,58,86),outline='#103e36',width=pt(2))
        d.polygon([ (pt(x),pt(y)) for x,y in [(39,74),(43,67),(57,67),(61,74)] ],fill='#103e36')
        d.rectangle(box(48,78,52,86),fill='#103e36')
        out=BytesIO()
        canvas.convert('RGB').save(out,format='PNG')
        return Response(out.getvalue(),media_type='image/png',headers={'Cache-Control':'public, max-age=86400'})
