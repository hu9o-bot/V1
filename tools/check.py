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
            # 오늘: 히어로 + 발매 일정 + 시세 추이, 어두운 3D 진열대는 없어야 함
            if not g.locator('.hero, .hero-empty').count(): er.append('오늘 첫 화면에 히어로 카드가 없어요')
            if not g.locator('.dd').count(): er.append('발매 일정 D-day 줄이 없어요')
            if not g.locator('.chart').count(): er.append('시세 추이 차트가 없어요')
            if g.locator('#showcase').count(): er.append('V4에는 어두운 3D 진열대가 없어야 해요')
            for t in ('#n1', '#n2', '#find', '#n0'):
                g.click(t); g.wait_for_timeout(250)
                if g.evaluate('document.documentElement.scrollWidth') > 390: er.append(f'{t} 화면이 옆으로 넘쳐요')
            # 진열장: 4열 선반 + 빈자리 +
            g.click('#n2'); g.wait_for_timeout(350)
            if g.locator('.shrow').count() < 1: er.append('진열장 선반 줄이 없어요')
            if g.locator('.shrow').first.locator('.slot').count() != 4: er.append('진열장이 4칸 선반이 아니에요')
            if not g.locator('.slot.plus').count(): er.append('진열장 빈자리(+)가 없어요')
            # 찾기 → 첫 카드 → 거래 시세 시트 → 가격 기록 → 목표가 슬라이더 → 위시
            g.click('#find'); g.wait_for_timeout(250); g.click('.card .cbtn >> nth=0'); g.wait_for_timeout(300)
            if not g.locator('#dlg[open]').count(): er.append('상세 화면이 열리지 않아요')
            g.click('#dlg [data-sheet="price"] >> nth=0'); g.wait_for_timeout(300)
            g.fill('#p_v', '15000'); g.click('#pf button'); g.wait_for_timeout(300)
            if '15,000' not in g.inner_text('#log'): er.append('시세 기록이 안 남아요')
            g.click('#sheet [data-sheetclose]'); g.wait_for_timeout(200)
            if '1.5만' not in g.inner_text('#dcur'): er.append('상세 거래가 표시가 안 바뀌어요')
            if not g.locator('#dlg .calcrow').count(): er.append('가격을 기록하면 살까, 뽑을까 줄이 나와야 해요')
            g.eval_on_selector('#go', "el => { el.value = 20000; el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true})); }"); g.wait_for_timeout(300)
            if '2.0만' not in g.inner_text('#dtt'): er.append('목표가 슬라이더 값이 표시되지 않아요')
            if g.locator('#dok[hidden]').count(): er.append('목표가 이하 배지가 보이지 않아요')
            g.click('#dlg [data-w]'); g.wait_for_timeout(300)
            g.click('#dlg [data-dclose]'); g.wait_for_timeout(200)
            g.click('#n1'); g.wait_for_timeout(250)
            if g.locator('#view .card').count() < 1: er.append('위시에 넣은 피규어가 위시 탭에 안 보여요')
            g.click('#n0'); g.wait_for_timeout(300)
            if not g.locator('.hero .ok').count(): er.append('위시를 넣으면 오늘 히어로가 떠야 해요')
            stored = g.evaluate("JSON.parse(localStorage.getItem('case-local')||'{}')")
            if not any('px' in v for v in stored.values()): er.append('case-local 에 시세 기록이 저장되지 않아요')
            bad += [f'{d}: {e}' for e in er]; sv.shutdown()
print('\n'.join('문제: ' + x for x in bad) if bad else f'이상 없음 (피규어 {len(c)}종)')
sys.exit(bool(bad))
