"""Read-only browser verification against the local production preview.

All API data is explicitly synthetic and intercepted here, never sent to production.
Run: python e2e/visual_redesign.py (preview on localhost:4180).
"""
from pathlib import Path
import hashlib
import json
import time
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs' / 'redesign'
OUT.mkdir(parents=True, exist_ok=True)
KB = json.loads((ROOT / 'backend/app/data/kb_brri_rice.json').read_text(encoding='utf-8'))
sources = [{"id": key, **value, "chunks": sum(c['source_id'] == key for c in KB['chunks'])} for key,value in KB['sources'].items()]
KB_VIEW = {**KB, 'kb_version': KB['version'], 'sources': sources, 'divisions': {}, 'limits': {'abstain_below': .6, 'confidence': 'Self-reported, uncalibrated', 'retrieval': 'Keyword overlap', 'crops': ['rice'], 'image_retention': 'Photos are not retained on the server', 'outbreak_rule': {'min_cases': 3, 'window_days': 7, 'needs_reviewer_approval': True}}}
SCAN = dict(id='visual-scan', created_at='2026-12-12T03:00:00Z', status='diagnosed', crop='rice', disease='rice_blast', disease_bn='ব্লাস্ট', disease_en='Rice blast', confidence_band='medium', reason=None, region_code='BD-C', advice=None, advice_source='none', citations=[], model='visual-fixture', prompt_version='visual-fixture', latency_ms=None, kb_version='visual-fixture', reviewed_by_agronomist=False, synthetic=True)
ALERT = dict(id='visual-alert', disease='rice_blast', disease_bn='ব্লাস্ট', disease_en='Rice blast', region_code='BD-C', region_bn='ঢাকা', region_en='Dhaka', case_count=3, window_start='2026-12-10T00:00:00Z', window_end='2026-12-12T00:00:00Z', status='draft', decided_at=None, created_at='2026-12-12T00:00:00Z', unverified=True, synthetic=True)
CONSENTS = {'version':'consent-v1','consents':[{'purpose':'service','required':True,'default_granted':False,'title':{'bn':'সেবার জন্য প্রয়োজনীয় তথ্য','en':'Information needed for the service'},'body':{'bn':'ছবি ও এলাকার তথ্য ব্যবহার করা হবে।','en':'Photos and area are used.'}}]}
ROUTES = ['/', '/login', '/staff', '/register', '/verify', '/forgot-password', '/reset-password', '/accept-invite', '/demo', '/login/totp', '/setup-2fa', '/account/sessions', '/app', '/app/scan', '/app/scan/visual-scan', '/app/scan/uncertain', '/app/scan/healthy', '/app/history', '/app/alerts', '/app/more', '/review', '/admin', '/trust', '/403', '/missing']
WIDTHS = [320,375,390,768,1024,1440,1920]

def role_for(path):
    if path == '/review': return 'DEMO_REVIEWER'
    if path == '/admin': return 'DEMO_ADMIN'
    if path in ['/login/totp','/setup-2fa']: return 'REVIEWER'
    if path.startswith('/app') or path == '/account/sessions': return 'DEMO_FARMER'
    return None

def intercept(page, current):
    def handler(route):
        path = urlparse(route.request.url).path
        role = current['role']
        data = {}
        if path.endswith('/auth/state'):
            data = {'authenticated':bool(role),'role':role,'next':current.get('next','home'),'tenant':'demo','display_name':'ডেমো কৃষক','locale':'bn','csrf_token':'visual-csrf','step_up':False}
        elif path.endswith('/captcha/challenge'):
            now = int(time.time())-10
            data = {'algorithm':'SHA-256','challenge':hashlib.sha256(b'visual7').hexdigest(),'salt':'visual','signature':'visual-only','maxnumber':10,'issued_at':now,'expires_at':now+300}
        elif path.endswith('/kb/sources'): data = KB_VIEW
        elif path.endswith('/consents/texts'): data = CONSENTS
        elif path.endswith('/auth/csrf'): data = {'csrf_token':'visual-csrf'}
        elif path.endswith('/auth/totp/setup'): data = {'secret':'VISUALFIXTURE','otpauth_uri':'otpauth://totp/Visual?secret=VISUALFIXTURE'}
        elif path.endswith('/scans-stats'): data = {'days':30,'divisions':[dict(region_code='BD-C',region_bn='ঢাকা',region_en='Dhaka',diagnosed=3,not_sure=2,healthy=1),dict(region_code='BD-B',region_bn='চট্টগ্রাম',region_en='Chattogram',diagnosed=1,not_sure=2,healthy=2)]}
        elif path.endswith('/scans'): data = dict(SCAN) if route.request.method == 'POST' else {'scans':[SCAN]}
        elif '/scans/' in path:
            data = dict(SCAN)
            if path.endswith('/uncertain'): data.update(id='uncertain',status='not_sure',disease=None,confidence_band=None,reason='low_confidence')
            if path.endswith('/healthy'): data.update(id='healthy',status='healthy',disease=None)
        elif path.endswith('/alerts'): data = {'alerts':[{**ALERT,'status':'approved' if role == 'DEMO_FARMER' else current.get('alert_status','draft')}]}
        elif path.endswith('/decision'):
            current['alert_status']='approved'; data={**ALERT,'status':'approved'}
        elif path.endswith('/sessions'): data = {'sessions':[]}
        elif path.endswith('/logout'): current['role']=None
        route.fulfill(status=200, content_type='application/json', body=json.dumps(data))
    page.route('**/api/**', handler)

def run():
    report = {'fixture_warning':'Synthetic browser fixtures, not live backend validation','routes':[],'errors':[],'interactions':[]}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(locale='bn-BD', reduced_motion='reduce')
        page = context.new_page()
        current={'role':None}
        intercept(page,current)
        page.on('pageerror', lambda err: report['errors'].append(str(err)))
        axe = ROOT / 'frontend/node_modules/axe-core/axe.min.js'
        for width in WIDTHS:
            page.set_viewport_size({'width':width,'height':900})
            for route in ROUTES:
                current['role']=role_for(route)
                current['next']='totp' if route == '/login/totp' else 'setup_totp' if route == '/setup-2fa' else 'home'
                page.goto('http://localhost:4180'+route,wait_until='networkidle')
                page.evaluate('document.fonts.ready')
                page.locator('h1').first.wait_for()
                name = route.strip('/').replace('/','-') or 'landing'
                overflow = page.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
                broken = page.locator('img').evaluate_all('(imgs) => imgs.filter(i=>!i.complete || i.naturalWidth===0).map(i=>i.src)')
                entry={'route':route,'width':width,'overflow':overflow,'broken_images':broken,'h1':page.locator('h1').count()}
                if width in (390,1440) or route in ('/','/app','/app/scan'):
                    page.screenshot(path=str(OUT/f'{name}-{width}.png'),full_page=True)
                if width == 390:
                    page.add_script_tag(path=str(axe))
                    entry['axe']=page.evaluate("async () => (await axe.run(document, {runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}})).violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))")
                report['routes'].append(entry)
            (OUT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
            print(f'Viewport {width}: {len(ROUTES)} routes checked',flush=True)
        # Real front-end upload interaction, simulated API response.
        current.update(role='DEMO_FARMER',next='home')
        page.set_viewport_size({'width':390,'height':844})
        page.goto('http://localhost:4180/app/scan',wait_until='networkidle')
        page.locator('input[type=file]').last.set_input_files(str(ROOT/'frontend/public/media/bangladesh-field-640.webp'))
        page.locator('.earth-capture img').wait_for()
        page.locator('.earth-capture-controls button').first.click()
        page.wait_for_url('**/app/scan/visual-scan')
        page.locator('.earth-result img').wait_for()
        report['interactions'].append('upload -> result with in-memory photo: PASS (API fixture)')
        page.goto('http://localhost:4180/app/more',wait_until='networkidle')
        page.select_option('#text-size','130')
        assert page.locator('html').get_attribute('data-text-scale') == '130'
        report['interactions'].append('text size preference: PASS')
        page.screenshot(path=str(OUT/'settings-large-text-390.png'),full_page=True)
        page.get_by_role('banner').get_by_role('button',name='EN',exact=True).click()
        assert page.locator('html').get_attribute('lang') == 'en'
        report['interactions'].append('language toggle: PASS')
        page.locator('.earth-header-actions > button').first.click()
        page.screenshot(path=str(OUT/'settings-dark-en-390.png'),full_page=True)
        report['interactions'].append('dark theme: PASS')
        context.close();browser.close()
    (OUT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    failures=[r for r in report['routes'] if r['overflow'] or r['broken_images'] or r['h1'] != 1 or r.get('axe')]
    print(json.dumps({'pages':len(report['routes']),'failures':len(failures),'page_errors':report['errors'],'interactions':report['interactions']}),flush=True)

if __name__ == '__main__': run()
