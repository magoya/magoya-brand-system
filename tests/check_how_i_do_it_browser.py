"""Browser smoke for both guides. Run with Python Playwright and Chromium installed.

Set CHROMIUM_EXECUTABLE to use a local Chromium binary instead of Playwright's.
The test serves the exact checkout locally and does not follow Drive/Claude links.
"""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse
import os
import re
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
GUIDES = [('/como-lo-hago/','es','Descargar skill'),('/en/how-i-do-it/','en','Download skill')]
SIZES = [(1440,900),(768,1024),(390,844),(320,568),(844,390)]

class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

def check():
    server = ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT)))
    Thread(target=server.serve_forever,daemon=True).start()
    origin = f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as p:
            options = {'headless': True, 'args': ['--no-sandbox','--disable-dev-shm-usage']}
            if os.environ.get('CHROMIUM_EXECUTABLE'):
                options['executable_path'] = os.environ['CHROMIUM_EXECUTABLE']
            browser = p.chromium.launch(**options)
            print('Chromium:', browser.version)
            for path,lang,label in GUIDES:
                for width,height in SIZES:
                    page = browser.new_page(viewport={'width':width,'height':height},reduced_motion='reduce')
                    errors=[]
                    page.on('pageerror',lambda e:errors.append(str(e)))
                    page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
                    status=page.goto(origin+path,wait_until='networkidle').status
                    assert status==200,(path,status)
                    page.evaluate('document.fonts.ready')
                    assert page.locator('html').get_attribute('lang')==lang
                    assert page.locator('main .skill-resource').count()==3
                    assert page.locator('main .task-card').count()==5
                    assert page.locator('main .skill-resource').first.bounding_box()['y']<page.locator('main .task-card').first.bounding_box()['y']
                    assert page.locator('link[href="/como-lo-hago.css"]').count()==1
                    assert page.evaluate('getComputedStyle(document.querySelector(".head .k")).color')=='rgb(19, 56, 37)'
                    assert page.get_by_role('link',name=re.compile('^'+label+': ')).count()==3
                    assert page.evaluate('document.documentElement.scrollWidth === innerWidth'),(path,width,'overflow')
                    assert page.evaluate('Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)'),(path,width,'image load')
                    # Navigate using the actual details/summary keyboard widget.
                    menu=page.locator('.nav-group summary')
                    menu.focus();page.keyboard.press('Enter')
                    assert page.locator('details.nav-group').evaluate('(e)=>e.open')
                    assert page.locator('[data-brand-playbook]').count()==1
                    assert page.locator('[data-brand-playbook]').is_visible()
                    box=page.locator('.nav-group > div').bounding_box()
                    assert box['x']>=0 and box['x']+box['width']<=width+1,(path,width,'menu overflow',box)
                    page.keyboard.press('Escape')
                    assert not page.locator('details.nav-group').evaluate('(e)=>e.open')
                    assert menu.evaluate('(e)=>document.activeElement===e')
                    # Tab from language switch into all 8 actionable cards; no hidden or skipped control.
                    page.locator('.mg-topbar a.lang').focus()
                    matched=[]
                    for _ in range(8):
                        page.keyboard.press('Tab')
                        info=page.evaluate('''() => { const e=document.activeElement, r=e.getBoundingClientRect(); return {kind:e.closest('.skill-resource')?'skill':e.matches('.task-card')?'card':'other',focus:getComputedStyle(e).outlineStyle,box:[r.left,r.right,r.top,r.bottom]}; }''')
                        matched.append(info['kind'])
                        assert info['focus']!='none',(path,width,info)
                        assert info['box'][0]>=0 and info['box'][1]<=width+1,(path,width,info)
                        assert info['box'][3] > page.locator('.mg-topbar').bounding_box()['height'] and info['box'][2] < height,(path,width,'focus occluded',info)
                    assert matched==['skill']*3+['card']*5,(path,width,matched)
                    assert not errors,(path,width,errors)
                    # Local language switch preserves the matching edition.
                    page.locator('.mg-topbar a.lang').click()
                    page.wait_for_load_state('networkidle')
                    assert urlparse(page.url).path==('/en/how-i-do-it/' if lang=='es' else '/como-lo-hago/')
                    print(f'PASS {lang} {width}x{height}: 3 skills, 5 cards, keyboard, menu, locale, layout')
                    page.close()
            browser.close()
    finally:
        server.shutdown()

if __name__=='__main__': check()
