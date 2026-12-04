"""Separate customer and merchant entry routes without changing session credentials."""
from fastapi import Request
from fastapi.responses import RedirectResponse, Response
from functools import lru_cache
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageOps, ImageDraw

@lru_cache(maxsize=2)
def merchant_icon(size):
    # Keep the official N and give partners a distinct dark frame and badge.
    with Image.open(Path(__file__).parent / 'static' / 'nowup-pwa-512.png') as source:
        logo = ImageOps.contain(source.convert('RGBA'), (int(size*.77), int(size*.77)), Image.Resampling.LANCZOS)
    canvas = Image.new('RGBA', (size, size), '#192136')
    canvas.alpha_composite(logo, ((size-logo.width)//2, (size-logo.height)//2))
    draw = ImageDraw.Draw(canvas)
    # A small shop-shaped badge distinguishes the merchant icon.
    x, y = int(size*.66), int(size*.66)
    d = size-x-int(size*.04)
    draw.rounded_rectangle((x,y,x+d,y+d), radius=max(3,d//5), fill='#192136', outline='white', width=max(2,size//64))
    left, top, right, bottom = x+d//5,y+d//3,x+d*4//5,y+d*4//5
    draw.rectangle((left,top,right,bottom),outline='white',width=max(2,size//64))
    draw.line((left,top,right,top),fill='white',width=max(3,size//48))
    draw.rectangle((x+d*2//5,y+d*3//5,x+d*3//5,bottom),fill='white')
    output = BytesIO()
    canvas.convert('RGB').save(output, format='PNG')
    return output.getvalue()

def register(app, current_user):
    @app.get('/app/lojista/icon/{size}.png', include_in_schema=False)
    def merchant_pwa_icon(size: int):
        if size not in (192, 512):
            return Response(status_code=404)
        return Response(merchant_icon(size), media_type='image/png', headers={'Cache-Control':'public, max-age=86400'})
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
