"""올리기 전 점검. 쓰는 법: python3 tools/check.py  (화면 점검은 playwright 가 있을 때만)"""
import collections, functools, http.server, json, pathlib, re, subprocess, sys, threading
R = pathlib.Path(__file__).resolve().parent.parent
bad = []
c = json.loads((R / 'app/catalog.json').read_text(encoding='utf-8'))
for k, n in collections.Counter(x.get('id') for x in c).items():
    if not k or n > 1: bad.append(f'id 가 없거나 겹쳐요: {k}')
for x in c:
    if not (x.get('n') and x.get('w')): bad.append(f'이름(n)이나 작품(w)이 비었어요: {x}')
    if x.get('d') and not re.fullmatch(r'\d{4}-\d{2}', x['d']): bad.append(f"발매월(d)은 2027-01 꼴이어야 해요: {x['n']} {x['d']}")
    if x.get('u') and not x['u'].startswith('https://'): bad.append(f"링크(u)는 https 여야 해요: {x['n']}")
subprocess.run([sys.executable, R / 'tools/make_trial.py'], check=True)
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None; print('playwright 가 없어 화면 점검은 건너뛰었어요')
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
if sync_playwright:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for d in ('app', 'trial'):
            sv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(R / d)))
            threading.Thread(target=sv.serve_forever, daemon=True).start()
            g = b.new_context(viewport={'width': 390, 'height': 844}).new_page(); er = []
            g.on('pageerror', lambda e: er.append(str(e)))
            g.goto(f'http://127.0.0.1:{sv.server_port}/'); g.wait_for_timeout(900)
            for t in ('#n1', '#n2', '#find', '#n0'):
                g.click(t); g.wait_for_timeout(250)
                if g.evaluate('document.documentElement.scrollWidth') > 390: er.append(f'{t} 화면이 옆으로 넘쳐요')
            g.click('#n2'); g.wait_for_timeout(700)
            if g.evaluate("document.querySelectorAll('#showcase .sc-card').length") != 7: er.append('3D 진열대 카드가 7개가 아니에요')
            bad_img = g.evaluate("[...document.querySelectorAll('#showcase img')].filter(i=>!i.complete||!i.naturalWidth).map(i=>i.getAttribute('src'))")
            if bad_img: er.append('3D 진열대 그림을 못 불러와요: ' + ', '.join(bad_img))
            g.click('#find'); g.wait_for_timeout(250); g.click('.card >> nth=0'); g.wait_for_timeout(250)
            g.fill('#p_v', '15000'); g.click('#pf button'); g.wait_for_timeout(250)
            if '15,000' not in g.inner_text('#log'): er.append('시세 기록이 안 남아요')
            bad += [f'{d}: {e}' for e in er]; sv.shutdown()
print('\n'.join('문제: ' + x for x in bad) if bad else f'이상 없음 (피규어 {len(c)}종)')
sys.exit(bool(bad))
