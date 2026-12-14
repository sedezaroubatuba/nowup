"""Full application browser smoke for PR 164, with isolated DB and upload directory.
Run only as a standalone script in CI, never against production.
"""
import os
import io
import secrets
import socket
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
from playwright.sync_api import sync_playwright, expect
import uvicorn

def observe_restarts(container):
    # Delegate to the stable container: the public rotator may replace its card.
    container.evaluate("""el => {
        window.campaignStarts = [];
        if (!el.dataset.testAnimationListener) {
            el.dataset.testAnimationListener = '1';
            el.addEventListener('animationstart', e => {
                if (e.target.matches('.nu-campaign__image'))
                    window.campaignStarts.push(performance.now());
            });
        }
    }""")

def assert_cycle(page, seconds):
    page.wait_for_function("window.campaignStarts.length >= 2", timeout=(seconds+5)*1000)
    elapsed=page.evaluate("window.campaignStarts[1]-window.campaignStarts[0]")
    assert seconds*1000-250 <= elapsed <= seconds*1000+2000, (seconds,elapsed)

def assert_paused(page, card, seconds):
    expect(card).to_have_attribute('data-running','false')
    # Reset the observation after pause; there must be no new animation start.
    page.evaluate("window.campaignStarts = []")
    page.wait_for_timeout(seconds*1000+250)
    assert page.evaluate("window.campaignStarts.length")==0
    expect(card).to_have_attribute('data-running','false')

def main():
    with tempfile.TemporaryDirectory(prefix='nowup-campaign-browser-') as directory:
        os.environ.update(NOWUP_DB_ENGINE='sqlite', NOWUP_DB=str(Path(directory)/'db.sqlite'),
                          NOWUP_UPLOAD_DIR=str(Path(directory)/'uploads'),
                          NOWUP_ADMIN_EMAIL='campaign164@example.invalid',
                          NOWUP_ADMIN_PASSWORD='campaign164-test-private-password',
                          NOWUP_HTTPS='0', NOWUP_BACKUP_ENABLED='0', BREVO_API_KEY='',
                          NOWUP_EMAIL_FROM='', DATABASE_URL='', NOWUP_PUBLIC_ORIGIN='', NOWUP_BASE_URL='')
        import app
        from nowup_storeaccounts345 import MERCHANT_SESSION_COOKIE
        sock = socket.socket()
        sock.bind(('127.0.0.1',0))
        sock.listen(128)
        base = 'http://127.0.0.1:'+str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(app.app,log_level='warning',lifespan='on'))
        thread = threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(300):
                if server.started: break
                if not thread.is_alive(): raise RuntimeError('Application startup failed')
                time.sleep(.1)
            assert server.started,'Application startup timed out'
            expiry=(datetime.now(timezone.utc)+timedelta(hours=2)).isoformat()
            with app.db() as c:
                owner=c.execute("INSERT INTO users(role,name,email,password_hash,email_verified,created_at) VALUES('professional','Browser merchant','merchant164@example.invalid',?,1,?)",(app.hash_password('merchant164-test-password'),app.now_iso())).lastrowid
                store=c.execute("INSERT INTO professionals(user_id,slug,display_name,city,created_at,plan_active,is_premium,offer_mode,admission_status,blocked,is_demo,plan_granted) VALUES(?,'campaign-browser164','Browser store','Ubatuba',?,'ambos',1,'menu','approved',0,0,1)",(owner,app.now_iso())).lastrowid
                product=c.execute("INSERT INTO products(professional_id,name,category,price_cents,created_at,updated_at) VALUES(?,'Browser product','Geral',1290,?,?)",(store,app.now_iso(),app.now_iso())).lastrowid
                promo_product=c.execute("INSERT INTO products(professional_id,name,category,price_cents,promo_price_cents,image_filename,available,created_at,updated_at) VALUES(?,'Promocao antiga de teste','Geral',1590,1190,'test-offer.png',1,?,?)",(store,app.now_iso(),app.now_iso())).lastrowid
                admin=c.execute("SELECT id FROM users WHERE email='campaign164@example.invalid'").fetchone()[0]
                tokens={}
                for uid in (owner,admin):
                    token=secrets.token_urlsafe(32)
                    c.execute('INSERT INTO sessions(token,user_id,expires_at,absolute_expires_at238) VALUES(?,?,?,?)',(token,uid,expiry,expiry))
                    tokens[uid]=token
            img=io.BytesIO()
            sample=Image.new('RGB',(160,100),'white')
            sample.paste('blue',(30,20,130,80))
            sample.paste('white',(75,45,85,55))
            sample.save(img,'PNG')
            sample.save(Path(directory)/'uploads'/'test-offer.png','PNG')
            transparent=io.BytesIO()
            original=Image.new('RGBA',(160,100),(0,0,0,0))
            original.paste((255,255,255,255),(30,20,130,80))
            original.save(transparent,'PNG')
            with sync_playwright() as playwright:
                for engine,viewport,uid,cookie,editor,feed in [
                    ('chromium',{'width':1280,'height':800},admin,'nowup_session','/admin/campanhas-animadas','/api/campanhas-animadas'),
                    ('webkit',{'width':390,'height':844},owner,MERCHANT_SESSION_COOKIE,'/painel/campanhas-animadas','/api/loja/campaign-browser164/campanhas-animadas')]:
                    browser=getattr(playwright,engine).launch()
                    context=browser.new_context(viewport=viewport)
                    context.add_cookies([{'name':cookie,'value':tokens[uid],'url':base}])
                    page=context.new_page()
                    response=page.goto(base+editor)
                    assert response.status==200,(engine,response.status,page.locator('body').inner_text()[:500])
                    if engine=='webkit':
                        offer_row=page.locator('.nu164-row').filter(has_text='Promocao antiga de teste')
                        expect(offer_row).to_contain_text('11,90')
                        expect(offer_row).to_contain_text('Sem capa automática')
                        presentation=base+'/api/loja/campaign-browser164/apresentacao'
                        assert str(promo_product) not in [str(x.get('product_id')) for x in page.request.get(presentation).json()['items']], 'unselected cover published'
                        offer_row.get_by_text('Editar capa').click()
                        picker=page.locator('[data-cover-picker]')
                        expect(picker.locator('.nu169-choice').first).to_be_hidden()
                        picker.locator('summary').click()
                        expect(picker.locator('input[name=cover]')).to_have_count(35)
                        page.locator('input[name=cover][value="35"]').check()
                        expect(picker.locator('.nu169-choice').first).to_be_hidden()
                        expect(page.locator('[data-cover-preview] .nu-campaign__discount')).to_have_text('Economize 25%')
                        expect(page.locator('[data-cover-preview] .nu-campaign__old')).to_contain_text('15,90')
                        page.locator('select[name=motion]').select_option('rise')
                        page.locator('select[name=duration]').select_option('8')
                        page.locator('input[name=remove_white]').check()
                        expect(page.locator('[data-cover-preview] .nu-campaign')).to_have_attribute('data-bg','35')
                        page.get_by_role('button',name='Salvar e publicar capa').click()
                        expect(page.locator('.nu164-row').filter(has_text='Promocao antiga de teste')).to_contain_text('Capa selecionada')
                        active=page.request.get(presentation).json()['items']
                        assert any(x.get('product_id')==promo_product and x.get('price_cents')==1190 for x in active),active
                        # Verify real rendered product, including background removal, while
                        # keeping the original product photograph unchanged on disk.
                        visitor=browser.new_context(viewport=viewport)
                        try:
                            shop=visitor.new_page()
                            assert shop.goto(base+'/p/campaign-browser164/menu').status==200
                            shop_feed=shop.locator('[data-campaign-feed="campaign-browser164"]')
                            offer_card=shop_feed.locator('.nu-campaign')
                            expect(offer_card).to_contain_text('Promocao antiga de teste')
                            expect(offer_card).to_have_attribute('data-bg','35')
                            expect(offer_card).to_have_attribute('data-motion','rise')
                            assert any(x.get('product_id')==promo_product and x.get('duration')==8 for x in active),active
                            expect(offer_card.locator('.nu-campaign__price')).to_contain_text('11,90')
                            expect(offer_card.locator('.nu-campaign__discount')).to_have_text('Economize 25%')
                            assert offer_card.locator('.nu-campaign__copy').evaluate('(el)=>getComputedStyle(el).backgroundColor')=='rgba(0, 0, 0, 0)'
                            picture=offer_card.locator('img')
                            picture.evaluate("""img => new Promise((resolve,reject) => {
                                const deadline=performance.now()+8000;
                                function check(){
                                    if(img.src.startsWith('data:image/png') && img.complete && img.naturalWidth) return resolve(true);
                                    if(performance.now()>deadline) return reject(new Error('Automatic cutout not rendered'));
                                    requestAnimationFrame(check);
                                }
                                check();
                            })""")
                            assert picture.evaluate("""img => {
                                const c=document.createElement('canvas'); c.width=img.naturalWidth; c.height=img.naturalHeight;
                                const ctx=c.getContext('2d'); ctx.drawImage(img,0,0);
                                return ctx.getImageData(0,0,1,1).data[3]===0 &&
                                       Array.from(ctx.getImageData(80,50,1,1).data).join(',')==='255,255,255,255';
                            }"""), 'White packaging detail was removed'
                            with Image.open(Path(directory)/'uploads'/'test-offer.png') as original_offer:
                                assert original_offer.mode=='RGB' and original_offer.getpixel((0,0))==(255,255,255)
                            assert len([x for x in active if x.get('product_id')==promo_product])==1
                            home=visitor.new_page()
                            assert home.goto(base+'/?city=Ubatuba').status==200
                            # The latest approved scope leaves the marketplace unchanged.
                            # Automatic product covers belong to the shop, not a new home rotor.
                            merchant_feed=home.locator('[data-campaign-scope=merchant-home]')
                            expect(merchant_feed).to_have_count(0)
                            expect(home.locator('[data-campaign-scope=global] .nu-campaign')).to_contain_text('Oferta browser chromium')
                            home.set_viewport_size({'width':1280,'height':800})
                            expect(merchant_feed).to_have_count(0)
                            # The existing catalogue card remains independent of the cover.
                            expect(shop.locator(f'.menu-product[data-id="{promo_product}"]')).to_have_count(1)
                            # Prices and eligibility must be read again, not copied from the cover.
                            with app.db() as c:
                                c.execute('UPDATE products SET promo_price_cents=1090 WHERE id=?',(promo_product,))
                            shop.bring_to_front()
                            shop.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                            expect(offer_card.locator('.nu-campaign__price')).to_contain_text('10,90',timeout=35000)
                            with app.db() as c:
                                c.execute('UPDATE products SET promo_price_cents=0 WHERE id=?',(promo_product,))
                            shop.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                            expect(shop_feed).to_be_hidden(timeout=35000)
                            assert not any(x.get('product_id')==promo_product for x in shop.request.get(presentation).json()['items'])
                        finally:
                            visitor.close()
                            with app.db() as c:
                                c.execute('UPDATE products SET promo_price_cents=1190 WHERE id=?',(promo_product,))
                        page.locator('.nu164-row').filter(has_text='Promocao antiga de teste').get_by_text('Editar capa').click()
                        page.get_by_role('button',name='Retirar capa do topo (manter promoção)').click()
                        expect(page.locator('.nu164-row').filter(has_text='Promocao antiga de teste')).to_contain_text('Sem capa automática')
                        assert not any(x.get('product_id')==promo_product for x in page.request.get(presentation).json()['items'])
                        with app.db() as c:
                            row=c.execute('SELECT promo_cover167,promo_price_cents,price_cents,image_filename FROM products WHERE id=?',(promo_product,)).fetchone()
                            assert tuple(row)==('',1190,1590,'test-offer.png'),tuple(row)
                        # Removing the cover must not delete the lower catalogue offer.
                        lower=page.context.new_page()
                        try:
                            assert lower.goto(base+'/p/campaign-browser164/menu').status==200
                            expect(lower.locator(f'.menu-product[data-id="{promo_product}"]')).to_have_count(1)
                        finally:
                            lower.close()
                    form=page.locator('[data-campaign-editor]')
                    expect(form.locator('[data-gallery] button')).to_have_count(35)
                    expect(form.locator('[name=motion] option')).to_have_count(5)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), 'horizontal overflow'
                    form.locator('[name=product_id]').select_option(str(product))
                    expect(form.locator('[name=title]')).to_have_value('Browser product')
                    expect(form.locator('[name=price]')).to_have_value('12,90')
                    expect(form.locator('[name=starts_at]')).to_have_attribute('type','datetime-local')
                    form.locator('[name=title]').fill('Oferta browser '+engine)
                    form.locator('[name=price]').fill('9,90')
                    form.locator('[name=old]').fill('12,90')
                    expect(form.locator('[data-gallery] button').first).to_be_hidden()
                    form.locator('[data-background-picker] summary').click()
                    form.locator('[data-gallery] button').nth(13).click()
                    expect(form.locator('[data-gallery] button').first).to_be_hidden()
                    form.locator('[name=motion]').select_option('rise')
                    form.locator('[name=status]').select_option('published')
                    form.locator('[name=photo]').set_input_files({'name':'test.png','mimeType':'image/png','buffer':img.getvalue()})
                    expect(form.locator('[data-photo-controls]')).to_be_visible()
                    expect(page.locator('dialog.image-editor[open]')).to_have_count(0)
                    expect(form.locator('[data-remove-white]')).to_be_checked()
                    # A pixel within the original white border (not the canvas padding).
                    assert form.locator('[data-crop]').evaluate('(c) => c.getContext("2d").getImageData(20,400,1,1).data[3]')==0
                    form.locator('[data-remove-white]').uncheck()
                    assert form.locator('[data-crop]').evaluate('(c) => c.getContext("2d").getImageData(20,400,1,1).data[3]')==255
                    form.locator('[name=photo]').set_input_files({'name':'transparent.png','mimeType':'image/png','buffer':transparent.getvalue()})
                    expect(form.locator('[data-remove-white]')).not_to_be_checked()
                    assert form.locator('[data-crop]').evaluate('(c) => c.getContext("2d").getImageData(400,400,1,1).data[3]')==255
                    form.locator('[data-photo-cancel]').click()
                    expect(form.locator('[data-photo-controls]')).to_be_hidden()
                    form.locator('[name=photo]').set_input_files({'name':'test.png','mimeType':'image/png','buffer':img.getvalue()})
                    expect(form.locator('[data-photo-controls]')).to_be_visible()
                    assert form.locator('[data-crop]').evaluate('(c) => c.getContext("2d").getImageData(0,0,1,1).data[3]') == 0
                    form.locator('[data-zoom]').fill('1.5')
                    form.locator('[data-x]').fill('10')
                    form.locator('[name=starts_at]').fill('2020-01-01T12:30')
                    form.locator('[name=ends_at]').fill('2099-01-01T12:30')
                    form.locator('[data-photo-confirm]').click()
                    expect(form.locator('[data-confirmed]')).to_have_value('1')
                    expect(page.locator('dialog.image-editor[open]')).to_have_count(0)
                    assert form.locator('[name=photo]').evaluate('(el)=>el.files[0].type')=='image/png'
                    preview=form.locator('.nu164-preview')
                    preview_card=preview.locator('.nu-campaign')
                    # Verify all selectable delays in desktop and mobile browsers.
                    for seconds in (3,5,8,10):
                        form.locator('[name=duration]').select_option(str(seconds))
                        observe_restarts(preview)
                        form.locator('[data-play]').click()
                        expect(preview_card).to_have_attribute('data-running','true')
                        assert_cycle(page,seconds)
                        form.locator('[data-play]').click()
                        expect(form.locator('[data-play]')).to_have_attribute('aria-pressed','false')
                        if seconds==3:
                            assert_paused(page,preview_card,seconds)
                    form.locator('[name=duration]').select_option('3')
                    with page.expect_navigation() as nav:
                        form.locator('button[type=submit]').click()
                    assert nav.value.status==200,(engine,nav.value.status)
                    expect(page.locator('.nu164-list').filter(has_text='Oferta browser '+engine)).to_have_count(1)
                    public=browser.new_context(viewport=viewport)
                    items=public.request.get(base+feed).json()['items']
                    assert len(items)==1 and items[0]['price_cents']==990 and items[0]['product_store_slug']=='campaign-browser164',items
                    assert items[0]['photo'].endswith('.png'),items
                    with Image.open(Path(directory)/'uploads'/items[0]['photo']) as saved:
                        assert saved.mode=='RGBA' and saved.getpixel((0,0))[3]==0
                        # At zoom 1.5 the horizontal offset is 20 px; interior white survives.
                        assert saved.getpixel((420,400))==(255,255,255,255)
                    with app.db() as c:
                        row=c.execute('SELECT starts_at,ends_at FROM animated_campaigns164 WHERE campaign_key=?',(items[0]['campaign_key'],)).fetchone()
                        assert row['starts_at']=='2020-01-01T15:30:00+00:00' and row['ends_at']=='2099-01-01T15:30:00+00:00'
                    page.goto(base+editor+'?editar='+items[0]['campaign_key'])
                    expect(page.locator('[name=starts_at]')).to_have_value('2020-01-01T12:30')
                    expect(page.locator('[name=ends_at]')).to_have_value('2099-01-01T12:30')
                    expect(page.locator('[name=title]')).to_have_value('Oferta browser '+engine)
                    expect(page.locator('[name=price]')).to_have_value('9.90')
                    client=public.new_page()
                    if uid==owner:
                        response=client.goto(base+'/p/campaign-browser164/menu')
                        assert response.status==200,response.status
                        card=client.locator('[data-campaign-slot] .nu-campaign')
                        expect(card).to_contain_text('Oferta browser '+engine)
                        expect(card.locator('a')).to_have_attribute('href','/p/campaign-browser164/menu?produto='+str(product)+'#produto-'+str(product))
                        store_feed=client.locator('[data-campaign-feed="campaign-browser164"]')
                        # Pause first, then observe two actual animation starts after resume.
                        pause=store_feed.locator('[data-campaign-pause]')
                        pause.click()
                        observe_restarts(store_feed)
                        pause.click()
                        assert_cycle(client,3)
                        pause.click()
                        assert_paused(client,card,3)
                    # Check the actual marketplace, not just the global API.
                    response=client.goto(base+'/?city=Ubatuba')
                    assert response.status==200,(engine,response.status)
                    global_feed=client.locator('[data-campaign-scope=global]')
                    expect(global_feed).to_have_count(1)
                    global_card=global_feed.locator('.nu-campaign')
                    expect(global_card).to_contain_text('Oferta browser chromium')
                    expect(global_card).not_to_contain_text('Oferta browser webkit')
                    expect(global_card.locator('a')).to_have_attribute('href','/p/campaign-browser164/menu?produto='+str(product)+'#produto-'+str(product))
                    # Exercise desktop global campaigns and mobile merchant campaigns
                    # independently, using the same persisted intervals and real rotation.
                    if uid==owner:
                        response=client.goto(base+'/p/campaign-browser164/menu')
                        assert response.status==200,response.status
                        test_feed=client.locator('[data-campaign-feed="campaign-browser164"]')
                        test_store=store
                    else:
                        test_feed=global_feed
                        test_store=None
                    test_card=test_feed.locator('.nu-campaign')
                    test_title='Oferta browser '+engine
                    key=items[0]['campaign_key']
                    expect(test_card).to_contain_text(test_title)
                    for seconds in (3,5,8,10):
                        if seconds!=3:
                            with app.db() as c:
                                c.execute('UPDATE animated_campaigns164 SET duration=? WHERE campaign_key=?',(seconds,key))
                            assert public.request.get(base+feed).json()['items'][0]['duration']==seconds
                            client.reload()
                            expect(test_card).to_contain_text(test_title)
                        pause=test_feed.locator('[data-campaign-pause]')
                        pause.click()
                        observe_restarts(test_feed)
                        pause.click()
                        assert_cycle(client,seconds)
                        pause.click()
                        assert_paused(client,test_card,seconds)
                    with app.db() as c:
                        c.execute('UPDATE animated_campaigns164 SET duration=3 WHERE campaign_key=?',(key,))
                    # Verify automatic A -> B -> A rotation, pause and resume in both scopes.
                    import nowup_campaigns164 as campaigns
                    with app.db() as c:
                        second=campaigns.duplicate(c,key,uid,test_store)
                        c.execute("UPDATE animated_campaigns164 SET title='Segunda oferta browser',status='published',duration=3 WHERE campaign_key=?", (second,))
                    try:
                        ordered=public.request.get(base+feed).json()['items']
                        assert len(ordered)==2,ordered
                        first_title,second_title=[item['title'] for item in ordered]
                        client.reload()
                        heading=test_card.locator('.nu-campaign__title')
                        expect(heading).to_have_text(first_title)
                        expect(heading).to_have_text(second_title,timeout=6000)
                        expect(heading).to_have_text(first_title,timeout=6000)
                        test_feed.locator('[data-campaign-pause]').click()
                        stopped=heading.inner_text()
                        assert_paused(client,test_card,3)
                        expect(heading).to_have_text(stopped)
                        test_feed.locator('[data-campaign-pause]').click()
                        other=second_title if stopped==first_title else first_title
                        expect(heading).to_have_text(other,timeout=6000)
                    finally:
                        with app.db() as c:
                            campaigns.delete(c,second,uid,test_store)
                    client.reload()
                    expect(test_card.locator('.nu-campaign__title')).to_have_text(test_title)
                    if uid==owner:
                        response=client.goto(base+'/?city=Ubatuba')
                        assert response.status==200,response.status
                        expect(global_card).to_contain_text('Oferta browser chromium')
                    expect(client.locator('link[rel=manifest]')).to_have_attribute('href', '/static/nowup.webmanifest?v=196')
                    manifest=public.request.get(base+'/static/nowup.webmanifest').json()
                    assert manifest['display']=='standalone',manifest
                    if engine=='chromium':
                        # Service worker must not prevent a fresh global feed after navigation.
                        client.wait_for_function("async () => { const r = await navigator.serviceWorker.getRegistration(); return !!(r && r.active); }",timeout=20000)
                        client.reload()
                        expect(client.locator('[data-campaign-scope=global] .nu-campaign')).to_contain_text('Oferta browser chromium')
                    if uid==owner:
                        expect(page.locator('link[rel=manifest]')).to_have_attribute('href','/static/nowup-lojista.webmanifest?v=543')
                        manifest=context.request.get(base+'/static/nowup-lojista.webmanifest').json()
                        assert manifest['display']=='standalone' and manifest['id']=='/painel',manifest
                        # Check global and store scopes again on navigation after both exist.
                        response=client.goto(base+'/p/campaign-browser164/menu')
                        assert response.status==200,response.status
                        expect(client.locator('[data-campaign-slot] .nu-campaign')).to_contain_text('Oferta browser webkit')
                        expect(client.locator('[data-campaign-slot] .nu-campaign')).not_to_contain_text('Oferta browser chromium')
                        # A merchant pausing or resuming a promotion must affect an
                        # already-open storefront without a full page reload.
                        with app.db() as c:
                            c.execute("UPDATE animated_campaigns164 SET status='paused' WHERE store_id=?", (store,))
                        store_feed=client.locator('[data-campaign-feed="campaign-browser164"]')
                        client.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                        expect(store_feed).to_be_hidden()
                        with app.db() as c:
                            c.execute("UPDATE animated_campaigns164 SET status='published' WHERE store_id=?", (store,))
                        # The periodic refresh also works without visibility events.
                        expect(store_feed.locator('.nu-campaign')).to_contain_text('Oferta browser webkit',timeout=35000)
                    public.close()
                    context.close()
                    browser.close()
                    print(engine+' editor, crop, persistence, marketplace, PWA manifest and public scope OK',flush=True)
        finally:
            server.should_exit=True
            thread.join(timeout=15)
            sock.close()

if __name__=='__main__':
    main()
