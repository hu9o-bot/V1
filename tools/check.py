"""올리기 전 점검. 쓰는 법: python3 tools/check.py  (화면 점검은 playwright 가 있을 때만)"""
import collections, functools, http.server, json, math, pathlib, re, subprocess, sys, threading
R = pathlib.Path(__file__).resolve().parent.parent
bad = []
c = json.loads((R / 'app/catalog.json').read_text(encoding='utf-8'))
for k, n in collections.Counter(x.get('id') for x in c).items():
    if not k or n > 1: bad.append(f'id 가 없거나 겹쳐요: {k}')
for x in c:
    if not (x.get('n') and x.get('w')): bad.append(f'이름(n)이나 작품(w)이 비었어요: {x}')
    if x.get('d') and not re.fullmatch(r'\d{4}-\d{2}', x['d']): bad.append(f"발매월(d)은 2027-01 꼴이어야 해요: {x['n']} {x['d']}")
    if x.get('u') and not x['u'].startswith('https://'): bad.append(f"링크(u)는 https 여야 해요: {x['n']}")
# V9: 예전 who 0(프리렌)·who 1(치이카와) 보유 기록 두 개가 한 진열장에 합쳐져 보이는지 확인용
own_sched_id = next(x['id'] for x in c if x.get('n') == 'UPM 레제/봄 1/4 (프라임1)')
seed = {next(x['id'] for x in c if x['w'] == 'f'): {'s': 'o'}, next(x['id'] for x in c if x['w'] == 'z'): {'s': 'o'}, own_sched_id: {'s': 'o'}}
cdp = R / 'app/cards.json'
cd = json.loads(cdp.read_text(encoding='utf-8')) if cdp.is_file() else None
subprocess.run([sys.executable, R / 'tools/make_trial.py'], check=True)
# PR 4: market.json — 8종 3곳 가격 비교 데이터 (prices.json 은 그대로)
jsround = lambda x: math.floor(x + 0.5)
mk = None
mkp = R / 'app/market.json'; mtp = R / 'trial/market.json'
if not mkp.is_file():
    bad.append('app/market.json 이 없어요')
else:
    try:
        mk = json.loads(mkp.read_text(encoding='utf-8'))
    except Exception:
        bad.append('app/market.json 을 읽지 못해요')
def mkHasPrice(o):
    return bool(o) and (o.get('krw_lo', o.get('krw')) is not None or o.get('krw_hi', o.get('krw')) is not None)
if mk:
    mki = mk.get('items') if isinstance(mk.get('items'), dict) else {}
    want_mk = {'shu2', 'shu248', 'shu583', 'shu590', 'shu712', 'shu717', 'shu720', 'shu724'}
    miss_mk = want_mk - set(mki)
    if miss_mk: bad.append('market.json 에 8종이 빠졌어요: ' + ', '.join(sorted(miss_mk)))
    # PR 54: 위시 23종 (박스 1 + 피규어 22) — 시트에 전부 들어 있고, 빈 값 대신 거래 없음+조사 날짜를 명시
    wish23 = ['shu723', 'h02b9167', 'h5a12737', 'he60d9d0', 'shu161', 'shu163', 'shu164', 'shu165', 'shu17', 'shu20', 'shu21', 'shu22', 'shu185', 'shu186', 'shu187', 'shu193', 'shu207', 'shu92', 'shu99', 'shu438', 'shu439', 'shu463', 'shu474']
    miss_w23 = [k for k in wish23 if k not in mki]
    if miss_w23: bad.append('market.json 에 위시 23종이 빠졌어요: ' + ', '.join(miss_w23))
    cids = {x['id'] for x in c}
    mfx = mk.get('fx_jpy_100') or 0
    # PR 50: 달러 환율·면세 기준액 (미화 150달러 = 199,920원, 2026-12-30 SMBS 1,332.80원)
    mfxu = mk.get('fx_usd') or 0
    if not (isinstance(mk.get('fx_usd'), (int, float)) and mk['fx_usd'] > 0): bad.append('market.json 에 fx_usd(달러 환율)가 없어요')
    if not mk.get('fx_usd_date'): bad.append('market.json 에 fx_usd_date(달러 환율 기준일)가 없어요')
    if mk.get('fx_usd_date') and mk.get('fx_date') and mk['fx_usd_date'] != mk['fx_date']: bad.append('market.json fx_usd_date 가 fx_date 와 달라요')
    if mfxu and jsround(150 * mfxu) != 199920: bad.append(f'market.json fx_usd 로 계산한 150달러 면세 기준액이 199,920원이 아니에요: {jsround(150 * mfxu)}')
    for k, v in mki.items():
        if k not in cids: bad.append(f'market.json 항목이 catalog.json 에 없어요: {k}')
        if not isinstance(v, dict): bad.append(f'market.json {k} 형식이 이상해요'); continue
        for plat in ('mercari', 'kream', 'bunjang'):
            if plat not in v: bad.append(f'market.json {k}: {plat} 칸이 없어요')
        mc = v.get('mercari')
        if mc:
            if mc.get('kind') == 'none':
                if not mc.get('note'): bad.append(f'market.json {k} 메루카리 none 사유가 없어요')
            else:
                if not (isinstance(mc.get('jpy'), int) and mc['jpy'] > 0): bad.append(f'market.json {k} 메루카리 jpy 가 없어요')
                elif mfx and mc.get('krw') != jsround(mc['jpy'] * mfx / 100): bad.append(f'market.json {k} 메루카리 원화 환산이 달라요')
                if mc.get('ask_jpy'):
                    if mfx and mc.get('ask_krw') != jsround(mc['ask_jpy'] * mfx / 100): bad.append(f'market.json {k} 메루카리 판매중 최저 원화 환산이 달라요')
                if not str(mc.get('url') or '').startswith('https://jp.mercari.com/item/'): bad.append(f'market.json {k} 메루카리 링크가 없어요')
                for uu in (mc.get('urls') or []):
                    if not str(uu).startswith('https://jp.mercari.com/item/'): bad.append(f'market.json {k} urls 링크가 메루카리 상품이 아니에요: {uu}')
                sj = mc.get('sold_jpy') or []
                if sj:
                    if len(sj) != len(mc.get('urls') or []): bad.append(f'market.json {k} sold_jpy 와 urls 수가 달라요')
                    else:
                        ss = sorted(sj); nn = len(ss)
                        med = ss[nn // 2] if nn % 2 else (ss[nn // 2 - 1] + ss[nn // 2]) / 2
                        if jsround(med) != mc.get('jpy'): bad.append(f'market.json {k} jpy 가 판매완료 중앙값과 달라요: {med} vs {mc.get("jpy")}')
                        if '중앙값' not in str(mc.get('note') or ''): bad.append(f'market.json {k} note 에 중앙값 근거가 없어요')
                if k == 'shu590':
                    if mc.get('jpy') == 8222: bad.append('market.json shu590 에 오래된 ¥8,222 가 남아 있어요')
                    if '중앙값' not in str(mc.get('note') or ''): bad.append('market.json shu590 note 에 중앙값 산출 근거가 없어요')
                    if len(mc.get('urls') or []) < 3: bad.append('market.json shu590 에 판매완료 출처 URL 이 3건 미만이에요')
        for plat in ('kream', 'bunjang'):
            o = v.get(plat)
            if o:
                if o.get('kind') == 'none' and not o.get('note'): bad.append(f'market.json {k} {plat} 거래 없음 사유가 없어요')
                if o.get('krw_lo', o.get('krw')) is None and o.get('krw_hi', o.get('krw')) is None and not (plat == 'kream' and o.get('note')) and not (o.get('kind') == 'none' and o.get('note')): bad.append(f'market.json {k} {plat} 가격이 없어요')
                if o.get('url') is not None and not str(o.get('url')).startswith('https://'): bad.append(f'market.json {k} {plat} 링크가 https 가 아니에요')
                for uu in (o.get('urls') or []):
                    if not str(uu).startswith('https://'): bad.append(f'market.json {k} {plat} urls 링크가 https 가 아니에요: {uu}')
    # PR 54: 위시 23종 — 거래 없음은 '거래 없음' 문구 + 조사 날짜(2026-12-30) 명시, 실측 값은 원본 링크 필수
    for k in wish23:
        v = mki.get(k)
        if not isinstance(v, dict): continue
        for plat in ('mercari', 'kream', 'bunjang'):
            o = v.get(plat)
            if o is None:
                bad.append(f'market.json {k} {plat} 칸이 null 이에요 (거래 없음 + 조사 날짜 명시 필요)'); continue
            if o.get('kind') == 'none':
                if '거래 없음' not in str(o.get('note') or ''): bad.append(f'market.json {k} {plat} note 에 거래 없음 문구가 없어요')
                if o.get('date') != '2026-12-30': bad.append(f'market.json {k} {plat} 조사 날짜가 없어요')
            else:
                if not o.get('url'): bad.append(f'market.json {k} {plat} 원본 링크가 없어요')
                if o.get('date') != '2026-12-30': bad.append(f'market.json {k} {plat} 조사 날짜가 없어요')
    # PR 51: 위시 박스 4종 (shu580·shu585·shu595·shu755) — 메루카리 판매완료 중앙값 · KREAM · 국내/번개장터
    for k in ('shu580', 'shu585', 'shu595', 'shu755'):
        if k not in mki:
            bad.append(f'market.json 에 위시 박스 {k} 가 없어요'); continue
        v = mki[k]; mc = v.get('mercari') or {}
        sj = mc.get('sold_jpy') or []
        if len(sj) < 3: bad.append(f'market.json {k} 판매완료 표본이 3건 미만이에요')
        elif len(sj) != len(mc.get('urls') or []): bad.append(f'market.json {k} sold_jpy 와 urls 수가 달라요')
        else:
            ss = sorted(sj); nn = len(ss)
            med = ss[nn // 2] if nn % 2 else (ss[nn // 2 - 1] + ss[nn // 2]) / 2
            if jsround(med) != mc.get('jpy'): bad.append(f'market.json {k} jpy 가 판매완료 중앙값과 달라요: {med} vs {mc.get("jpy")}')
        if '중앙값' not in str(mc.get('note') or ''): bad.append(f'market.json {k} note 에 중앙값 근거가 없어요')
        kr = v.get('kream')
        if kr and kr.get('note') and mkHasPrice(kr) is False:
            if not str(kr.get('url') or '').startswith('https://kream.co.kr/products/'): bad.append(f'market.json {k} KREAM 상품 링크가 없어요')
        krc = v.get('kr')
        if krc:
            if not (isinstance(krc.get('krw'), int) and krc['krw'] > 0): bad.append(f'market.json {k} 국내샵 krw 가 없어요')
            if not str(krc.get('url') or '').startswith('https://'): bad.append(f'market.json {k} 국내샵 링크가 없어요')
if mtp.is_file() and mkp.is_file() and mtp.read_bytes() != mkp.read_bytes():
    bad.append('trial/market.json 이 app/market.json 과 바이트가 달라요')
# PR 52: history.json — 매일 10:00·16:00 실제로 모은 값만 (없는 날·보간·추정 없음). prices.json·catalog.json·market.json 은 그대로
hsp = R / 'app/history.json'; htp = R / 'trial/history.json'
HZ = None
if not hsp.is_file():
    bad.append('app/history.json 이 없어요')
else:
    try:
        HZ = json.loads(hsp.read_text(encoding='utf-8'))
    except Exception:
        bad.append('app/history.json 을 읽지 못해요')
if htp.is_file() and hsp.is_file() and htp.read_bytes() != hsp.read_bytes():
    bad.append('trial/history.json 이 app/history.json 과 바이트가 달라요')
h_over2, h_under2 = [], []
if isinstance(HZ, dict):
    hzi = HZ.get('items') if isinstance(HZ.get('items'), dict) else {}
    cids_h = {x['id'] for x in c}
    if not hzi: bad.append('history.json items 가 비었어요')
    hpt = 0
    for k, v in hzi.items():
        if k not in cids_h: bad.append(f'history.json 항목이 catalog.json 에 없어요: {k}')
        if not isinstance(v, list): bad.append(f'history.json {k} 형식이 이상해요'); continue
        seen_h = set(); hsold = 0
        for p in v:
            if not isinstance(p, dict): bad.append(f'history.json {k} 포인트 형식이 이상해요'); continue
            hpt += 1
            for fld in ('date', 'time', 'src', 'kind', 'krw'):
                if fld not in p: bad.append(f'history.json {k} 포인트에 {fld} 가 없어요: {p}')
            if p.get('kind') not in ('sold', 'ask'): bad.append(f'history.json {k} kind 가 sold/ask 가 아니에요: {p.get("kind")}')
            if p.get('src') not in ('메루카리', 'KREAM'): bad.append(f'history.json {k} src 가 이상해요: {p.get("src")}')
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(p.get('date'))): bad.append(f'history.json {k} date 형식이 이상해요: {p.get("date")}')
            if p.get('time') not in ('10:00', '16:00'): bad.append(f'history.json {k} time 이 수집 회차(10:00/16:00)가 아니에요: {p.get("time")}')
            if not (isinstance(p.get('krw'), int) and p['krw'] > 0): bad.append(f'history.json {k} krw 가 0 이하예요: {p}')
            if p.get('src') == '메루카리' and not (isinstance(p.get('jpy'), int) and p['jpy'] > 0): bad.append(f'history.json {k} 메루카리 포인트에 jpy 가 없어요: {p}')
            if p.get('kind') == 'sold': hsold += 1
            pk = (p.get('date'), p.get('time'), p.get('src'), p.get('kind'))
            if pk in seen_h: bad.append(f'history.json {k} 같은 시각 포인트가 겹쳐요: {pk}')
            seen_h.add(pk)
        if hsold < 2: h_under2.append(k)
        else: h_over2.append(k)
    if hpt < 100: bad.append(f'history.json 전체 포인트가 너무 적어요: {hpt}')
    if not h_over2: bad.append('history.json 에 수집 포인트 2개 이상 항목이 없어요')
    if not h_under2: bad.append('history.json 에 수집 포인트 2개 미만 항목이 없어요')
    # 실제 기록 대조 (scheduled-actions 원자료 보고·기록값: 2026-12-29 16:00 회차 notes.md, 2026-12-30 10:00 회차 notes.md)
    def hpoint(k, date, tm, src, kind):
        return next((p for p in (hzi.get(k) or []) if p.get('date') == date and p.get('time') == tm and p.get('src') == src and p.get('kind') == kind), None)
    for k, date, tm, src, kind, krw, jpy in (
        ('shu720', '2026-12-29', '16:00', '메루카리', 'sold', 61628, 7500),
        ('shu720', '2026-12-29', '16:00', '메루카리', 'ask', 59573, 7250),
        ('shu720', '2026-12-30', '10:00', '메루카리', 'sold', 59793, 7300),
        ('shu583', '2026-12-30', '10:00', '메루카리', 'sold', 352196, 42999),
        ('shu718', '2026-12-30', '10:00', '메루카리', 'sold', 147434, 18000),
        ('shu2', '2026-12-29', '16:00', '메루카리', 'sold', 387842, 47200),
        ('shu2', '2026-12-30', '10:00', '메루카리', 'ask', 418640, 51111),
        ('shu717', '2026-12-29', '16:00', 'KREAM', 'sold', 50000, None),
    ):
        hp1 = hpoint(k, date, tm, src, kind)
        if not hp1: bad.append(f'history.json 실제 기록 대조 포인트가 없어요: {k} {date} {tm} {src} {kind}')
        elif hp1.get('krw') != krw or (jpy is not None and hp1.get('jpy') != jpy): bad.append(f'history.json 실제 기록값과 달라요: {k} {date} {tm} {src} {kind} {hp1}')
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None; print('playwright 가 없어 화면 점검은 건너뛰었어요')
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
MOCK_FB = {
    'firebase-app.js': "export const initializeApp = () => ({});",
    'firebase-auth.js': """
export const getAuth = () => ({});
export class GoogleAuthProvider {}
export const onAuthStateChanged = (auth, cb) => { setTimeout(() => cb({ uid: 'mock-uid' }), 0); return () => {}; };
export const signInWithPopup = async () => {};
export const signOut = async () => {};
""",
    'firebase-firestore.js': """
const store = { docs: new Map(), listeners: new Set(), writes: [] };
const clone = v => JSON.parse(JSON.stringify(v));
const mksnap = () => ({ metadata: { fromCache: false }, forEach(fn) { for (const [id, v] of store.docs) fn({ id, metadata: { hasPendingWrites: false }, data: () => clone(v) }); } });
const emit = () => { const s = mksnap(); for (const cb of [...store.listeners]) cb(s); };
const save = (id, data) => { store.writes.push({ id, data: clone(data) }); if (data && data.s === null) store.docs.delete(id); else store.docs.set(id, { ...clone(data), u: typeof data.u === 'number' ? data.u : Date.now() }); };
store.hero = (id, u) => { save('__hero', { id, u }); emit(); };
window.__mockFb = store;
export const getFirestore = () => ({});
export const collection = (db, name) => ({ name });
export const doc = (db, col, id) => ({ col: typeof col === 'string' ? col : col.name, id });
export const serverTimestamp = () => Date.now();
export const setDoc = async (ref, data) => { save(ref.id, data); emit(); };
export const writeBatch = () => { const ops = []; return { set(ref, data) { ops.push([ref, data]); }, async commit() { for (const [ref, data] of ops) save(ref.id, data); emit(); } }; };
export const onSnapshot = (col, cb) => { store.listeners.add(cb); setTimeout(() => cb(mksnap()), 5); return () => store.listeners.delete(cb); };
"""
}
if sync_playwright:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for d in ('app', 'trial'):
            sv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(R / d)))
            threading.Thread(target=sv.serve_forever, daemon=True).start()
            g = b.new_context(viewport={'width': 390, 'height': 844}).new_page(); er = []
            g.on('pageerror', lambda e: er.append(str(e)))
            card_req = []
            g.on('request', lambda r: card_req.append(r.url) if 'cards.json' in r.url else None)
            g.add_init_script("(()=>{if(!localStorage.getItem('case-local'))localStorage.setItem('case-local', JSON.stringify(%s));})()" % json.dumps(seed))
            g.goto(f'http://127.0.0.1:{sv.server_port}/'); g.wait_for_timeout(1000)
            # V9: 이름 棚, 첫 화면은 위시 시세(피규어 위시 + 카드 위시 분리, 1번 장/2번 장 없음)
            if '棚' not in g.inner_text('.brand'): er.append('헤더 이름이 棚가 아니에요')
            if '棚' not in g.title() or '타나' in g.title(): er.append('<title> 이 棚가 아니에요')
            if g.locator('#who, .seg').count() or '1번 장' in g.inner_text('.appbar') or '2번 장' in g.inner_text('.appbar'): er.append('상단 1번 장/2번 장 토글이 남아 있어요')
            vt = g.inner_text('#view')
            if '피규어 위시' not in vt: er.append('첫 화면에 피규어 위시 섹션이 없어요')
            if not g.locator('.home-empty').count(): er.append('피규어 위시가 비었을 때 안내가 없어요')
            if '아직 위시한 피규어가 없어요' not in vt or '피규어에서 하트를 눌러 담아 보세요' not in vt: er.append('피규어 위시 빈 안내 문구가 달라요')
            if not g.locator('.home-empty [data-go="3"]').count(): er.append('피규어 위시 빈 화면에 피규어 버튼이 없어요')
            if g.locator('.wrow').count(): er.append('위시가 없는데 홈 목록 줄이 있어요')
            # V18: 카드 위시는 종류별 탭에서 카드 탭을 눌러야 보인다
            g.click('#view [data-htab="card"]'); g.wait_for_timeout(300)
            if '카드 위시' not in g.inner_text('#view'): er.append('카드 탭에 카드 위시 섹션이 없어요')
            if not g.locator('.card-empty').count(): er.append('카드 위시가 비었을 때 안내가 없어요')
            g.click('#view [data-htab="fig"]'); g.wait_for_timeout(300)
            if any('cards.json' in u for u in card_req): er.append('카드 위시가 없는데 홈 첫 진입에 cards.json 을 불러왔어요')
            if g.locator('#showcase').count(): er.append('어두운 3D 진열대는 없어야 해요')
            if g.locator('#view .chips [data-cg]').count(): er.append('홈에 카드 게임 탭이 보여요')
            # 첫 화면 도구: 발매 일정 · 직구 계산기
            if g.locator('.qtool').count() != 2: er.append('첫 화면에 발매 일정·직구 계산기 버튼이 없어요')
            g.click('#view [data-sched]'); g.wait_for_timeout(300)
            if not g.locator('#sched[open] .sc-item').count(): er.append('발매 일정 창이 열리지 않아요')
            # V9: 같은 URL 을 쓰는 일정은 '쿠지/시리즈 전체 페이지' 라벨, 전용 URL 은 기존 그대로
            if g.locator('#sched .sc-link', has_text='쿠지/시리즈 전체 페이지').count() < 1: er.append('같은 URL 을 쓰는 일정에 쿠지/시리즈 전체 페이지 표기가 없어요')
            if g.locator('#sched .sc-link').count() >= g.locator('#sched .sc-item').count(): er.append('전용 링크 일정까지 전체 페이지 라벨이 붙었어요')
            sh = g.locator('#sched .sc-item', has_text='쿠지/시리즈 전체 페이지').first
            if not sh.count() or sh.get_attribute('href') != 'https://mediadogs.jp/2026/12/19/kagurabachi-figure-figuarts-zero/': er.append('공유 URL 일정 링크가 달라요')
            # V17: 일정 줄을 누르면 외부로 바로 나가지 않고 사진 먼저 보이는 미리보기 시트가 열린다
            if sh.get_attribute('target') is not None: er.append('일정 줄 링크에 target=_blank 가 남아 있어요')
            nophoto = g.locator('#sched .sc-item', has_text='S.H.Figuarts 치히로').first
            nophoto.scroll_into_view_if_needed(); g.wait_for_timeout(200)
            top_before = g.evaluate("document.getElementById('sched').scrollTop")
            nophoto.click(); g.wait_for_timeout(350)
            if not g.locator('#schprev[open]').count(): er.append('일정 줄을 눌러도 미리보기 시트가 열리지 않아요')
            if g.evaluate('location.href') != f'http://127.0.0.1:{sv.server_port}/': er.append('일정 줄을 누르면 외부로 나가요')
            if not g.locator('#schprev .schhero.miss .schph', has_text='등록된 사진이 없어요').count(): er.append('사진 없는 일정 미리보기에 등록된 사진이 없어요 안내가 없어요')
            if g.locator('#schprev .schhero img').count(): er.append('사진 없는 일정 미리보기에 깨진 이미지가 남아 있어요')
            g.locator('#schprev .line.wide[data-schpclose]').click(); g.wait_for_timeout(250)
            if g.locator('#schprev[open]').count(): er.append('미리보기 닫기 버튼이 시트를 닫지 않아요')
            if not g.locator('#sched[open]').count(): er.append('미리보기를 닫으면 일정 목록까지 닫혀요')
            if abs(g.evaluate("document.getElementById('sched').scrollTop") - top_before) > 2: er.append('미리보기를 닫으면 일정 스크롤 위치가 달라져요')
            photorow = g.locator('#sched .sc-item', has_text='회상록 이타도리 유지').first
            photorow.scroll_into_view_if_needed(); g.wait_for_timeout(200)
            photorow.click(); g.wait_for_timeout(350)
            if not g.locator('#schprev[open] .schhero img').count(): er.append('사진 있는 일정 미리보기에 큰 사진이 없어요')
            if not g.evaluate("(()=>{const i=document.querySelector('#schprev .schhero img');return !!(i&&i.naturalWidth)})") : er.append('미리보기 큰 사진이 불러와지지 않았어요')
            if 'assets/sched' in (g.locator('#schprev .schhero img').first.get_attribute('src') or ''): er.append('정확 매칭 일정 미리보기 사진이 img 칸으로 바뀌었어요')
            al = g.locator('#schprev a.lrow', has_text='공식 사이트 열기')
            if not al.count(): er.append('미리보기에 공식 사이트 열기 버튼이 없어요')
            else:
                ah = al.first.get_attribute('href') or ''; ar = al.first.get_attribute('rel') or ''; at = al.first.get_attribute('target') or ''
                if not ah.startswith('https://') or at != '_blank' or 'noopener' not in ar or 'noreferrer' not in ar: er.append('미리보기 공식 사이트 링크 설정이 달라요')
            wb = g.locator('#schprev [data-schpw]')
            if not wb.count(): er.append('도감에 이어지는 일정 미리보기에 위시 버튼이 없어요')
            else:
                wid = wb.get_attribute('data-schpw')
                wb.click(); g.wait_for_timeout(350)
                st = g.evaluate("JSON.parse(localStorage.getItem('case-local')||'{}')")
                if st.get(wid, {}).get('s') != 'w': er.append('미리보기 위시 버튼이 위시로 저장되지 않아요')
                if wb.get_attribute('aria-pressed') != 'true': er.append('미리보기 위시 버튼 상태가 안 바뀌어요')
                g.locator('#schprev [data-schpr]').click(); g.wait_for_timeout(350)
                st = g.evaluate("JSON.parse(localStorage.getItem('case-local')||'{}')")
                if st.get(wid, {}).get('s') != 'r': er.append('미리보기 예약 버튼이 예약으로 저장되지 않아요')
                g.locator('#schprev [data-schpr]').click(); g.wait_for_timeout(350)
                st = g.evaluate("JSON.parse(localStorage.getItem('case-local')||'{}')")
                if st.get(wid, {}).get('s') not in ('', None): er.append('미리보기 예약 버튼이 해제되지 않아요')
            g.evaluate("(()=>{const t=document.getElementById('toast');if(t&&t.matches(':popover-open'))t.hidePopover()})()")
            g.keyboard.press('Escape'); g.wait_for_timeout(250)
            if g.locator('#schprev[open]').count() or not g.locator('#sched[open]').count(): er.append('Escape 로 미리보기만 닫히지 않아요')
            # V17 피드백: 정확 매칭도 img 칸도 없는 일정은 사진 없음 안내(엉뚱한 상품 사진 방지)
            wrong = g.locator('#sched .sc-item', has_text='F:NEX 키타가와 마린 니트ver. 1/6').first
            if not wrong.count(): er.append('정확 매칭 점검용 일정(F:NEX 키타가와 마린 니트ver. 1/6)을 찾을 수 없어요')
            else:
                wrong.scroll_into_view_if_needed(); g.wait_for_timeout(200)
                wrong.click(); g.wait_for_timeout(350)
                if not g.locator('#schprev[open] .schhero.miss .schph', has_text='등록된 사진이 없어요').count(): er.append('정확 매칭도 img 칸도 없는 일정 미리보기에 사진 없음 안내가 없어요')
                if g.locator('#schprev[open] .schhero img').count(): er.append('정확 매칭도 img 칸도 없는 일정 미리보기에 다른 상품 사진이 떠요')
                if g.locator('#schprev [data-schpw], #schprev [data-schpr]').count(): er.append('정확 매칭이 아닌 일정 미리보기에 위시·예약 버튼이 있어요')
                g.keyboard.press('Escape'); g.wait_for_timeout(200)
            # PR 2: schedule.json img 칸(공식 사진)이 정확 매칭보다 먼저 쓰이고, 정확 매칭이 없으면 위시·예약 버튼은 만들지 않는다
            imgrow = g.locator('#sched .sc-item', has_text='S.H.Figuarts 미도리야 이즈쿠 -변속-').first
            if not imgrow.count(): er.append('img 칸 점검용 일정(S.H.Figuarts 미도리야 이즈쿠 -변속-)을 찾을 수 없어요')
            else:
                imgrow.scroll_into_view_if_needed(); g.wait_for_timeout(250)
                th = imgrow.locator('.sc-thumb img')
                if not th.count(): er.append('img 칸이 있는 일정 목록에 썸네일 사진이 없어요')
                elif 'assets/sched/sched-109.webp' not in (th.first.get_attribute('src') or ''): er.append('일정 목록 썸네일이 schedule.json img 칸을 쓰지 않아요')
                elif not g.evaluate("(()=>{const i=document.querySelector('#sched .sc-item .sc-thumb img[src*=\"sched-109.webp\"]');return !!(i&&i.complete&&i.naturalWidth)})"): er.append('일정 목록 img 칸 썸네일이 불러와지지 않았어요')
                imgrow.click(); g.wait_for_timeout(350)
                if not g.locator('#schprev[open] .schhero img').count(): er.append('img 칸이 있는 일정 미리보기에 큰 사진이 없어요')
                elif 'sched-109.webp' not in (g.locator('#schprev .schhero img').first.get_attribute('src') or ''): er.append('미리보기 큰 사진이 schedule.json img 칸을 쓰지 않아요')
                elif not g.evaluate("(()=>{const i=document.querySelector('#schprev .schhero img');return !!(i&&i.naturalWidth)})"): er.append('img 칸 미리보기 큰 사진이 불러와지지 않았어요')
                if g.locator('#schprev [data-schpw], #schprev [data-schpr]').count(): er.append('정확 매칭이 아닌 img 칸 일정에 위시·예약 버튼이 생겼어요')
                g.keyboard.press('Escape'); g.wait_for_timeout(200)
            # V17 피드백: 보유 중(s:'o')이면 이미 보유 중 표시만 하고 위시·예약 버튼을 숨기며 상태를 덮어쓰지 않는다
            ownrow = g.locator('#sched .sc-item', has_text='UPM 레제/봄 1/4 (프라임1)').first
            if not ownrow.count(): er.append('보유 중 일정 점검용 일정(UPM 레제/봄 1/4 (프라임1))을 찾을 수 없어요')
            else:
                ownrow.scroll_into_view_if_needed(); g.wait_for_timeout(200)
                ownrow.click(); g.wait_for_timeout(350)
                if not g.locator('#schprev[open] .schsub .own-badge', has_text='이미 보유 중').count(): er.append('보유 중 일정 미리보기에 이미 보유 중 표시가 없어요')
                if g.locator('#schprev [data-schpw], #schprev [data-schpr]').count(): er.append('보유 중 일정 미리보기에 위시·예약 버튼이 남아 있어요')
                op = json.dumps(own_sched_id)
                g.evaluate("(()=>{const b=document.querySelector('#schprev .shbody');const x=document.createElement('button');x.type='button';x.id='schPWNope';x.textContent='x';x.dataset.schpw=" + op + ";b.appendChild(x);const y=document.createElement('button');y.type='button';y.id='schPRNope';y.textContent='y';y.dataset.schpr=" + op + ";b.appendChild(y)})()")
                g.click('#schPWNope'); g.wait_for_timeout(250)
                if g.evaluate("(JSON.parse(localStorage.getItem('case-local')||'{}')[" + op + "]||{}).s") != 'o': er.append('보유 중 일정 미리보기에서 위시 버튼이 보유 상태를 덮어써요')
                g.click('#schPRNope'); g.wait_for_timeout(250)
                if g.evaluate("(JSON.parse(localStorage.getItem('case-local')||'{}')[" + op + "]||{}).s") != 'o': er.append('보유 중 일정 미리보기에서 예약 버튼이 보유 상태를 덮어써요')
                g.evaluate("(()=>{const t=document.getElementById('toast');if(t&&t.matches(':popover-open'))t.hidePopover()})()")
                g.keyboard.press('Escape'); g.wait_for_timeout(200)
                if g.locator('#schprev[open]').count(): er.append('보유 중 일정 미리보기가 Escape 로 닫히지 않아요')
            g.click('#sched [data-schclose]'); g.wait_for_timeout(200)
            g.click('#view [data-imp]'); g.wait_for_timeout(200)
            g.fill('#i_jpy', '10000'); g.wait_for_timeout(200)
            # PR 50: ¥10,000×9.3=93,000원 ≤ 199,920원(미화 150달러) → 면세 118,000원
            if '118,000' not in g.inner_text('#o_total'): er.append('직구 계산기 면세 결과가 달라요: ' + g.inner_text('#o_total'))
            if g.locator('#o_df').is_hidden() or '150달러 이하 면세' not in g.inner_text('#o_df'): er.append('직구 계산기 면세 안내 한 줄이 없어요')
            g.fill('#i_jpy', '30000'); g.wait_for_timeout(200)
            if '361,152' not in g.inner_text('#o_total'): er.append('직구 계산기 과세 결과가 달라요: ' + g.inner_text('#o_total'))
            if not g.locator('#o_df').is_hidden(): er.append('직구 계산기 과세 금액인데 면세 안내가 보여요')
            g.click('#imp [data-impclose]'); g.wait_for_timeout(200)
            for t in ('#n1', '#n3', '#find', '#n0'):
                g.click(t); g.wait_for_timeout(250)
                if g.evaluate('document.documentElement.scrollWidth') > 390: er.append(f'{t} 화면이 옆으로 넘쳐요')
            # 홈: 맨 위 대표 360° 턴테이블 + 4개 하단 탭(진열장 숨김) + 내 기록
            g.click('#n0'); g.wait_for_timeout(700)
            vis = g.evaluate("[...document.querySelectorAll('nav button')].filter(b=>b.offsetParent!==null).map(b=>b.id)")
            if vis != ['n0', 'n1', 'n3', 'n4']: er.append(f'하단 탭이 홈·위시·피규어·카드 4개가 아니에요: {vis}')
            if g.locator('#n2').is_visible(): er.append('진열장 탭이 하단 메뉴에 보여요')
            first = g.evaluate("document.querySelector('#view').firstElementChild?.className||''")
            if 'tt' not in first.split(): er.append('홈 맨 위에 턴테이블이 없어요')
            if not g.locator('#ttStage[data-tt="360"]').count(): er.append('홈 위에 360° 턴테이블이 없어요')
            if not g.locator('#ttFig.tt-spr').count(): er.append('레제 360° 스프라이트가 없어요')
            bg0 = g.evaluate("getComputedStyle(document.getElementById('ttFig')).backgroundPositionX")
            g.focus('#ttStage'); g.press('#ttStage', 'ArrowRight'); g.wait_for_timeout(200)
            bg1 = g.evaluate("getComputedStyle(document.getElementById('ttFig')).backgroundPositionX")
            if bg0 == bg1: er.append('턴테이블이 돌지 않아요')
            g.click('#view [data-bk]'); g.wait_for_timeout(300)
            if '내 기록 내보내기' not in g.inner_text('#bk'): er.append('홈에서 내 기록 관리를 열 수 없어요')
            if '장 이름 바꾸기' in g.inner_text('#bk'): er.append('내 기록 관리에 장 이름 바꾸기가 남아 있어요')
            g.click('#bkclose'); g.wait_for_timeout(200)
            # 진열장은 하단 탭에서 숨기고, 턴테이블 자세히 → 진열장 이동으로만 들어간다(선반·기록 유지)
            g.click('#view .tt-detail'); g.wait_for_timeout(400)
            if not g.locator('#dlg[open]').count(): er.append('홈 턴테이블의 자세히가 열리지 않아요')
            g.click('#dlg #ao'); g.wait_for_timeout(800)
            if g.locator('#view h1').inner_text() != '내 진열장': er.append('숨긴 진열장 화면으로 들어가지지 않아요')
            if g.locator('#view .chips [data-sw=""]').count(): g.click('#view .chips [data-sw=""]'); g.wait_for_timeout(350)
            if not g.locator('#ttStage[data-tt="360"]').count(): er.append('진열장 위에 360° 턴테이블이 없어요')
            if g.locator('.shrow').count() < 1: er.append('진열장 선반 줄이 없어요')
            if g.locator('.shrow').first.locator('.slot').count() != 4: er.append('진열장이 4칸 선반이 아니에요')
            if not g.locator('.slot.plus').count(): er.append('진열장 빈자리(+)가 없어요')
            # V9: 예전 who 0 + who 1 보유 항목이 who 구분 없이 한 진열장에 모두 보인다
            for sid in seed:
                if not g.locator(f'.slot[data-f="{sid}"]').count(): er.append('진열장에 예전 장 구분 보유 항목이 합쳐져 보이지 않아요')
            if '1번 장' in g.inner_text('#view') or '2번 장' in g.inner_text('#view'): er.append('진열장 화면에 1번 장/2번 장 글자가 남아 있어요')
            g.click('#n0'); g.wait_for_timeout(500)
            # 피규어(구 찾기): 작품 탭 10개 → 시리즈 아코디언 → 펼침(사진·이름·시세·하트)
            g.click('#find'); g.wait_for_timeout(400)
            if g.locator('#view h1').inner_text() != '피규어': er.append('피규어 화면 제목이 안 보여요')
            if g.locator('#view .chips [data-k]').count() != 10: er.append('작품 탭이 10개가 아니에요')
            if g.locator('.wpick').count() != 10: er.append('작품 고르기 목록이 없어요')
            g.click('#view .chips [data-k="k"]'); g.wait_for_timeout(350)
            if g.locator('.ser').count() < 5: er.append('작품을 고르면 시리즈 목록이 나와야 해요')
            if g.locator('.serb').count(): er.append('시리즈는 기본 접힘이어야 해요')
            g.locator('.serh', has_text='이치방쿠지 카구라바치').click(); g.wait_for_timeout(350)
            if g.locator('.ser.open .frow').count() < 1: er.append('시리즈를 펼쳐도 상품 줄이 없어요')
            if '만원' not in g.inner_text('.ser.open'): er.append('찾기 상품 줄에 시세가 안 보여요')
            if not g.locator('.ser.open .frow .hrt').count(): er.append('찾기 상품 줄에 하트가 없어요')
            # 하트 토글 → 위시 → 홈 반영 → 새로고침 유지
            hid = g.locator('.ser.open .frow .hrt').first.get_attribute('data-w')
            g.locator('.ser.open .frow .hrt').first.click(); g.wait_for_timeout(400)
            stored = g.evaluate("JSON.parse(localStorage.getItem('case-local')||'{}')")
            if stored.get(hid, {}).get('s') != 'w': er.append('목록 하트로 위시에 담기지 않아요')
            g.click('#n0'); g.wait_for_timeout(400)
            if g.locator('.wrow').count() < 1: er.append('위시가 홈 목록에 안 보여요')
            if not g.locator('.wrow .wpr').count(): er.append('홈 위시 줄에 시세가 없어요')
            if not g.locator('.wrow .wdate').count(): er.append('홈 위시 줄에 시세 날짜가 없어요')
            g.reload(); g.wait_for_timeout(1100)
            if g.locator('.wrow').count() < 1: er.append('새로고침 뒤 위시가 사라졌어요')
            if any('cards.json' in u for u in card_req): er.append('카드 위시가 없는데 새로고침 뒤 홈에서 cards.json 을 불러왔어요')
            stored = g.evaluate("JSON.parse(localStorage.getItem('case-local')||'{}')")
            if hid not in stored: er.append('새로고침 뒤 case-local 이 사라졌어요')
            # 홈 줄 → 상세 → 거래 시세 시트(PR #24 메루카리 시세 표시)
            g.click('.wrow .wbtn >> nth=0'); g.wait_for_timeout(400)
            if not g.locator('#dlg[open]').count(): er.append('상세 화면이 열리지 않아요')
            g.click('#dlg [data-sheet="price"] >> nth=0'); g.wait_for_timeout(300)
            if '메루카리' not in g.inner_text('#why') or '아직 없음' in g.inner_text('#pp'): er.append('상세 거래 시세 시트에 메루카리 시세가 없어요')
            # V13: 시트 상단 메루카리 범위·날짜 강조, 상태 탭과 상관없이 참고 범위 표시
            if '메루카리 시세' not in g.inner_text('#mpbox') or '12/' not in g.inner_text('#mpbox') or '~' not in g.inner_text('#mpbox'): er.append('거래 시세 시트 상단에 메루카리 범위·기준 날짜가 없어요')
            g.click('#sheet [data-s="1"]'); g.wait_for_timeout(300)
            if '참고 시세' not in g.inner_text('#mpbox') or '미개봉 기준' not in g.inner_text('#mpbox') or '~' not in g.inner_text('#mpbox'): er.append('개봉 탭에 미개봉 기준 메루카리 참고 시세가 없어요')
            if '아직 없음' in g.inner_text('#sheet'): er.append('개봉 탭에 아직 없음이 남아 있어요')
            g.click('#sheet [data-s="2"]'); g.wait_for_timeout(300)
            if '참고 시세' not in g.inner_text('#mpbox') or '~' not in g.inner_text('#mpbox'): er.append('박스없음 탭에 메루카리 참고 시세가 없어요')
            g.click('#sheet [data-s="0"]'); g.wait_for_timeout(200)
            g.click('#sheet [data-sheetclose]'); g.wait_for_timeout(150)
            g.click('#dlg [data-dclose]'); g.wait_for_timeout(200)
            # 시세 없는 상품 → 거래가 기록 → 목표가 → 목표 도달 강조 (홈)
            g.click('#find'); g.wait_for_timeout(300)
            g.click('#view .chips [data-k="k"]'); g.wait_for_timeout(300)
            g.locator('.serh', has_text='ちょこのせ').click(); g.wait_for_timeout(300)
            g.locator('.ser.open .fbtn').first.click(); g.wait_for_timeout(400)
            if '시세 없음' not in g.inner_text('.ser.open'): er.append('시세 없는 상품이 시세 없음으로 안 나와요')
            g.click('#dlg [data-sheet="price"] >> nth=0'); g.wait_for_timeout(300)
            # V13: 시세 없는 상품 — 시세 없음 표시 + 메루카리 검색 바로가기
            if '시세 없음' not in g.inner_text('#mpbox'): er.append('시세 없는 상품 거래 시세 시트에 시세 없음이 없어요')
            mlf = g.locator('#mpbox a.mpsearch')
            if not mlf.count(): er.append('시세 없는 상품 거래 시세 시트에 메루카리 검색 버튼이 없어요')
            else:
                mh = mlf.first.get_attribute('href') or ''; mr = mlf.first.get_attribute('rel') or ''; mt = mlf.first.get_attribute('target') or ''
                if not mh.startswith('https://jp.mercari.com/search?keyword=') or 'noopener' not in mr or 'noreferrer' not in mr or mt != '_blank': er.append('거래 시세 시트 메루카리 검색 버튼 링크가 달라요: ' + mh)
            g.fill('#p_v', '15000'); g.click('#pf button'); g.wait_for_timeout(300)
            if '15,000' not in g.inner_text('#log'): er.append('시세 기록이 안 남아요')
            g.click('#sheet [data-sheetclose]'); g.wait_for_timeout(200)
            if '1.5만' not in g.inner_text('#dcur'): er.append('상세 거래가 표시가 안 바뀌어요')
            # PR 52: 살까, 뽑을까 제거 — 상세·거래 시세 시트 어디에도 남지 않는다
            if '살까, 뽑을까' in g.inner_text('#dlg'): er.append('상세 화면에 살까, 뽑을까가 남아 있어요')
            if not g.locator('#dlg #pchartOpen').count(): er.append('상세 화면에 시세 그래프 자리(#pchartOpen)가 없어요')
            if '시세를 모으는 중' not in g.inner_text('#pchartOpen'): er.append('시세 기록이 2개 미만인데 시세를 모으는 중 안내가 없어요')
            if g.locator('#pchartOpen svg').count(): er.append('시세 기록이 2개 미만인데 빈 그래프가 그려졌어요')
            if not g.locator('#dlg #tgtbox[hidden] #go').count(): er.append('목표가 슬라이더가 접힌 상태로 남아 있지 않아요')
            g.click('#dlg #pchartOpen'); g.wait_for_timeout(250)
            if not g.locator('#dlg #tgtbox:not([hidden]) #go').count(): er.append('시세 그래프를 눌러도 목표가 바꾸기 슬라이더가 열리지 않아요')
            if g.get_attribute('#dlg #pchartOpen', 'aria-expanded') != 'true': er.append('시세 그래프를 누르면 aria-expanded 가 true 가 되어야 해요')
            g.eval_on_selector('#go', "el => { el.value = 20000; el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true})); }"); g.wait_for_timeout(300)
            if '2.0만' not in g.inner_text('#dtt'): er.append('목표가 슬라이더 값이 표시되지 않아요')
            if g.locator('#dok[hidden]').count(): er.append('목표가 이하 배지가 보이지 않아요')
            g.click('#dlg [data-w]'); g.wait_for_timeout(300)
            g.click('#dlg [data-dclose]'); g.wait_for_timeout(200)
            g.click('#n0'); g.wait_for_timeout(350)
            if not g.locator('.wrow.hit').count() or not g.locator('.wrow .ok').count(): er.append('목표가에 닿은 위시가 홈에서 강조되지 않아요')
            if g.locator('.wrow').count() < 2: er.append('위시 두 개가 홈에 다 안 보여요')
            stored = g.evaluate("JSON.parse(localStorage.getItem('case-local')||'{}')")
            # 검색: 결과가 시리즈별로 묶임
            g.click('#find'); g.wait_for_timeout(300)
            g.fill('#q', '탄지로'); g.wait_for_timeout(350)
            if g.locator('#res .ser').count() < 2: er.append('검색 결과가 시리즈별로 묶이지 않아요')
            if not g.locator('#res .serl small').count(): er.append('검색 결과 시리즈에 작품 이름이 없어요')
            g.locator('#res .serh').first.click(); g.wait_for_timeout(300)
            if not g.locator('#res .frow').count(): er.append('검색 결과 시리즈를 펼쳐도 상품이 없어요')
            g.fill('#q', ''); g.wait_for_timeout(250)
            # 위시 탭 카드 + PR #24 시세 표시
            g.click('#n1'); g.wait_for_timeout(350)
            if g.locator('#view .card').count() < 1: er.append('위시에 넣은 피규어가 위시 탭에 안 보여요')
            if '만원' not in g.inner_text('#view .grid'): er.append('위시 카드에 시세가 안 보여요')
            if g.evaluate('document.documentElement.scrollWidth') > 390: er.append('위시 카드가 옆으로 넘쳐요')
            if not any('px' in v for v in stored.values()): er.append('case-local 에 시세 기록이 저장되지 않아요')
            # ==== V9: 카드 탭 — 지연 로드 · 게임 탭 · 세트 아코디언 · 펼침 ====
            if not cd:
                er.append('app/cards.json 이 없어요')
            else:
                games = []
                for st in cd['sets']:
                    if st['g'] not in games: games.append(st['g'])
                ng = len(games); dbsets = sum(1 for st in cd['sets'] if st['g'] == '드래곤볼퓨전월드')
                g.click('#n4'); g.wait_for_timeout(1500)
                if not any('cards.json' in u for u in card_req): er.append('카드 탭 첫 진입에 cards.json 을 불러오지 않았어요')
                if g.locator('#view .chips [data-cg]').count() != ng: er.append('카드 게임 탭 수가 cards.json 과 달라요')
                if not g.locator('.cset').count(): er.append('카드 세트 아코디언이 없어요')
                if g.locator('.cset.open').count(): er.append('카드 세트는 처음엔 접혀 있어야 해요')
                if g.evaluate('document.documentElement.scrollWidth') > 390: er.append('카드 화면이 옆으로 넘쳐요')
                # 게임 탭 → 세트 아코디언
                g.locator('[data-cg]', has_text='드래곤볼퓨전월드').click(); g.wait_for_timeout(400)
                if g.locator('.cset').count() != dbsets: er.append('게임을 고르면 그 게임 세트만 보여야 해요')
                g.locator('.cset-h', has_text='FB01').first.click(); g.wait_for_timeout(450)
                if not g.locator('.cset.open .cdrow').count(): er.append('카드 세트를 펼쳐도 카드 줄이 없어요')
                if not g.locator('.cset.open .cdrow .hrt').count(): er.append('카드 줄에 하트가 없어요')
                if not g.locator('.cset.open .cdrow .cdr').count(): er.append('카드 줄에 레어도가 없어요')
                t = g.inner_text('.cset.open')
                if '카드샵' not in t or '12/21' not in t: er.append('카드 줄에 출처·날짜(카드샵 · 12/21)가 없어요')
                if '원' not in t: er.append('카드 줄에 원화 환산 가격이 없어요')
                if '가격 없음' not in t: er.append('y=0 카드가 가격 없음으로 안 나와요')
                # 치이카와: out 카드 → 품절
                g.locator('[data-cg]', has_text='바이스 블라우').click(); g.wait_for_timeout(350)
                g.locator('.cset-h', has_text='치이카와 Vol.1').click(); g.wait_for_timeout(350)
                if '품절' not in g.inner_text('.cset.open'): er.append('out 카드가 품절로 안 나와요')
                # 검색: 번호 · 한글 · 일본어, 세트별 묶음
                g.fill('#cq', 'KGR-1-060'); g.wait_for_timeout(400)
                if g.locator('#cres .cset').count() != 1: er.append('번호 검색 결과가 세트별로 묶이지 않아요')
                if g.locator('#cres .cdrow').count() != 5: er.append('번호 검색 결과 수가 달라요')
                if 'KGR-1-060' not in g.inner_text('#cres'): er.append('번호 검색이 안 돼요')
                g.fill('#cq', '六平'); g.wait_for_timeout(400)
                if g.locator('#cres .cdrow').count() < 1: er.append('일본어 이름 검색이 안 돼요')
                g.fill('#cq', '로쿠히라'); g.wait_for_timeout(400)
                if g.locator('#cres .cdrow').count() < 1: er.append('한글 이름 검색이 안 돼요')
                # 줄 클릭 → 카드 시트 → 메루카리 검색 버튼(q)
                g.fill('#cq', 'KGR-1-060'); g.wait_for_timeout(400)
                g.locator('#cres .cdrow .cdbtn').first.click(); g.wait_for_timeout(350)
                if not g.locator('#sheet[open]').count(): er.append('카드 줄을 눌러도 카드 시트가 열리지 않아요')
                ml = g.locator('#sheet a.lrow', has_text='메루카리')
                if not ml.count(): er.append('카드 시트에 메루카리 검색 버튼이 없어요')
                else:
                    href = ml.first.get_attribute('href') or ''; rel = ml.first.get_attribute('rel') or ''; tgt = ml.first.get_attribute('target') or ''
                    if not href.startswith('https://jp.mercari.com/search?keyword=') or 'KGR-1-060' not in href: er.append('메루카리 검색 URL 이 달라요: ' + href)
                    if 'noopener' not in rel or 'noreferrer' not in rel or tgt != '_blank': er.append('메루카리 버튼 새 탭/rel 설정이 빠졌어요')
                # 하트 토글 → case-local(cd- id, {s:'w'}) → 홈 카드 위시 → 새로고침 유지
                g.click('#sheet [data-cw]'); g.wait_for_timeout(450)
                stored = g.evaluate("JSON.parse(localStorage.getItem('case-local')||'{}')")
                if not [k for k, v in stored.items() if k.startswith('cd-') and v.get('s') == 'w']: er.append('카드 하트가 case-local 에 cd-… {s:"w"} 로 저장되지 않아요')
                if '카드 위시에서 빼기' not in g.inner_text('#sheet'): er.append('카드 시트 위시 버튼 상태가 안 바뀌어요')
                g.click('#sheet [data-sheetclose]'); g.wait_for_timeout(200)
                g.fill('#cq', ''); g.wait_for_timeout(200)
                g.click('#n0'); g.wait_for_timeout(700)
                # V18: 종류별 탭이라 피규어 탭과 카드 탭을 각각 눌러 확인한다
                g.click('#view [data-htab="fig"]'); g.wait_for_timeout(300)
                vt = g.inner_text('#view')
                if '피규어 위시' not in vt: er.append('홈 피규어 탭에 피규어 위시 섹션이 없어요')
                fig_rows = g.locator('.wrow').count()
                g.click('#view [data-htab="card"]'); g.wait_for_timeout(450)
                if '카드 위시' not in g.inner_text('#view'): er.append('홈 카드 탭에 카드 위시 섹션이 없어요')
                if g.locator('.cwbtn').count() != 1: er.append('홈 카드 위시 줄이 안 보여요')
                if fig_rows + g.locator('.wrow').count() < 3: er.append('피규어 위시와 카드 위시가 홈 탭에 다 안 보여요')
                # 카드 탭 선택이 case-nav 에 남아 새로고침 뒤에도 카드 위시가 바로 보인다
                g.reload(); g.wait_for_timeout(1600)
                if not g.locator('.cwbtn').count(): er.append('새로고침 뒤 카드 위시가 사라졌어요')
                stored = g.evaluate("JSON.parse(localStorage.getItem('case-local')||'{}')")
                if not any(k.startswith('cd-') and v.get('s') == 'w' for k, v in stored.items()): er.append('새로고침 뒤 카드 위시 기록이 사라졌어요')
                nreq = len(card_req)
                g.click('#n4'); g.wait_for_timeout(600)
                if len(card_req) != nreq: er.append('카드 탭을 다시 열 때 cards.json 을 또 불러왔어요')
                if g.evaluate('document.documentElement.scrollWidth') > 390: er.append('카드 화면이 옆으로 넘쳐요')
            bad += [f'{d}: {e}' for e in er]; sv.shutdown()
        # V17: 대표 캐릭터(case-hero) 동기화 모의 점검 — Firebase 모듈을 가짜로 바꿔 끼워 실제 onSnapshot 경로를 확인
        hsv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(R / 'app')))
        threading.Thread(target=hsv.serve_forever, daemon=True).start()
        hctx = b.new_context(viewport={'width': 390, 'height': 844})
        hg = hctx.new_page(); her = []
        hg.on('pageerror', lambda e: her.append('pageerror: ' + str(e)))
        hg.route('https://www.gstatic.com/firebasejs/**', lambda route: route.fulfill(status=200, headers={'Content-Type': 'application/javascript', 'Access-Control-Allow-Origin': '*'}, body=MOCK_FB.get(route.request.url.rsplit('/', 1)[-1], 'export {};')))
        hg.add_init_script("localStorage.setItem('case-local', JSON.stringify({'shu2':{s:'w',u:1}})); localStorage.setItem('case-hero','shu225');")
        hg.goto(f'http://127.0.0.1:{hsv.server_port}/'); hg.wait_for_timeout(1500)
        try:
            hg.wait_for_function("window.__mockFb && window.__mockFb.writes.some(w=>w.id==='__hero')", timeout=5000)
        except Exception:
            her.append('__hero 문서를 Firestore 로 올리지 않아요')
        her += hg.evaluate("""async () => {
            const out = [], wait = ms => new Promise(r => setTimeout(r, ms));
            const w = window.__mockFb.writes;
            let hw = w.find(x => x.id === '__hero');
            if (!hw || hw.data.id !== 'shu225' || !(hw.data.u > 0)) out.push('로컬 case-hero 가 __hero 로 올라가지 않아요');
            let loc = JSON.parse(localStorage.getItem('case-local') || '{}');
            if (Object.prototype.hasOwnProperty.call(loc, '__hero')) out.push('case-local 에 __hero 가 섞여요');
            if (Object.keys(loc).length !== 1 || !loc.shu2 || loc.shu2.s !== 'w') out.push('초기 기록이 오염돼요: ' + Object.keys(loc).join(','));
            if (!(+localStorage.getItem('case-hero-u') > 0)) out.push('로컬 case-hero 시각이 기록되지 않아요');
            window.__mockFb.hero('shu57', Date.now() + 60000);
            await wait(400);
            if (localStorage.getItem('case-hero') !== 'shu57') out.push('원격 __hero 가 실시간으로 적용되지 않아요: ' + localStorage.getItem('case-hero'));
            const pill = (document.querySelector('.tt-pill') || {}).innerText || '';
            if (pill.indexOf('토가') < 0) out.push('턴테이블이 바로 바뀌지 않아요: ' + pill);
            if (document.querySelectorAll('#view .wrow').length !== 1) out.push('위시 줄 수가 오염돼요: ' + document.querySelectorAll('#view .wrow').length);
            loc = JSON.parse(localStorage.getItem('case-local') || '{}');
            if (Object.prototype.hasOwnProperty.call(loc, '__hero')) out.push('실시간 반영 뒤 case-local 에 __hero 가 섞여요');
            return out;
        }""")
        hg.locator('#view .wrow .wbtn').first.click(); hg.wait_for_timeout(400)
        if not hg.locator('#dlg[open] #dpick').count(): her.append('위시 상세에 대표로 세우기 버튼이 없어요')
        else:
            hg.locator('#dlg #dpick').click(); hg.wait_for_timeout(600)
            hw2 = hg.evaluate("(()=>{const w=window.__mockFb.writes.filter(x=>x.id==='__hero');return w.length?w[w.length-1].data:null})()")
            if not hw2 or hw2.get('id') != 'shu2': her.append('대표로 세우기가 __hero 로 올라가지 않아요: ' + str(hw2))
            if hg.evaluate("localStorage.getItem('case-hero')") != 'shu2': her.append('대표로 세우기가 case-hero 를 바꾸지 않아요')
            hg.evaluate("window.__mockFb.hero('shu57', 1000)"); hg.wait_for_timeout(250)
            if hg.evaluate("localStorage.getItem('case-hero')") != 'shu2': her.append('오래된 원격 __hero 가 로컬 대표를 덮어써요')
            hloc = hg.evaluate("JSON.parse(localStorage.getItem('case-local')||'{}')")
            if '__hero' in hloc or list(hloc.keys()) != ['shu2']: her.append('대표 동기화 뒤 기록이 오염돼요: ' + ','.join(hloc.keys()))
        if hg.locator('#dlg[open]').count(): hg.locator('#dlg [data-dclose]').first.click(); hg.wait_for_timeout(200)
        hg.click('#n0'); hg.wait_for_timeout(400)
        if hg.evaluate('document.documentElement.scrollWidth') > 390: her.append('대표 동기화 뒤 화면이 옆으로 넘쳐요')
        hctx.close(); hsv.shutdown()
        bad += ['hero-sync: ' + e for e in her]
        # PR 4: market.json 3곳 가격 비교 — 직구 총액 일치 · 실거래 최저 배지 분리 · 넘침/오류 없음
        # PR 50: 미화 150달러(물건값 ≤ 199,920원) 이하면 관세·부가세 0원
        mdf_limit = jsround(150 * (float(mk.get('fx_usd') or 0) or 1332.8))
        def mk_imp(jpy, r):
            goods = jsround(jpy * r); ship = 25000
            if 0 < goods <= mdf_limit:
                return {'goods': goods, 'ship': ship, 'duty': 0, 'vat': 0, 'total': goods + ship, 'dutyFree': True, 'limit': mdf_limit}
            base = goods + ship
            d = jsround(base * .08); v = jsround((base + d) * .10)
            return {'goods': goods, 'ship': ship, 'duty': d, 'vat': v, 'total': jsround(base * 1.08 * 1.10), 'dutyFree': False, 'limit': mdf_limit}
        if mk and isinstance(mk.get('items'), dict):
            fxv = float(mk.get('fx_jpy_100') or 0); rt = fxv / 100 if fxv > 0 else 9.3
            seedm = {'shu583': {'s': 'w', 'u': 1}, 'shu2': {'s': 'w', 'u': 1}, 'shu712': {'s': 'w', 'u': 1}, 'shu248': {'s': 'w', 'u': 1}, 'shu720': {'s': 'w', 'u': 1}, 'shu590': {'s': 'w', 'u': 1}}
            mock = {'updated': '2026-12-30', 'fx_jpy_100': 819.08, 'fx_date': '2026-12-30', 'fx_usd': 1332.8, 'fx_usd_date': '2026-12-30', 'items': {
                'shu583': {'mercari': {'date': '2026-12-30', 'kind': 'sold', 'jpy': 42999, 'krw': 352196, 'url': 'https://jp.mercari.com/item/m98953305806'}, 'kream': {'date': '2026-12-29', 'krw': 600000, 'url': None}, 'bunjang': {'date': '2026-12-29', 'krw': 100000, 'url': 'https://m.bunjang.co.kr/products/1'}},
                'shu712': {'mercari': {'date': '2026-12-30', 'kind': 'sold', 'jpy': 10000, 'krw': 81908, 'url': 'https://jp.mercari.com/item/m1'}, 'kream': {'date': '2026-12-29', 'krw_lo': 46000, 'krw_hi': 54000, 'url': None}, 'bunjang': {'date': '2026-12-29', 'krw': 30000, 'url': 'https://m.bunjang.co.kr/products/2'}},
                'shu248': {'mercari': {'date': '2026-12-30', 'kind': 'sold', 'jpy': 22000, 'krw': 180198, 'url': 'https://jp.mercari.com/item/m2'}, 'kream': {'date': '2026-12-29', 'krw_lo': 200000, 'krw_hi': 250000, 'url': None}, 'bunjang': {'date': '2026-12-29', 'krw': 20000, 'url': 'https://m.bunjang.co.kr/products/3'}},
            }}
            for d in ('app', 'trial'):
                msv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(R / d)))
                threading.Thread(target=msv.serve_forever, daemon=True).start()
                # 실제 market.json: 비교 카드 렌더링 · 직구 총액 공식 일치 · 320px
                mc1 = b.new_context(viewport={'width': 390, 'height': 844})
                mg = mc1.new_page(); me = []
                mg.on('pageerror', lambda e: me.append('pageerror: ' + str(e)))
                mg.add_init_script("localStorage.setItem('case-local', JSON.stringify(%s));" % json.dumps(seedm))
                mg.goto(f'http://127.0.0.1:{msv.server_port}/'); mg.wait_for_timeout(1200)
                if '메루카리 · KREAM 최근 거래 · 카드샵 판매가 기준' not in mg.inner_text('.hsub'): me.append('홈 시세 기준 문구에 KREAM 이 빠졌어요')
                mg.click('#view [data-htab="box"]'); mg.wait_for_timeout(400)
                mg.locator('.wrow .wbtn[data-f="shu583"]').click(); mg.wait_for_timeout(450)
                mg.locator('#dlg [data-sheet="price"]').first.click(); mg.wait_for_timeout(400)
                if not mg.locator('#mkcard').count(): me.append('거래 시세 시트에 3곳 비교 카드(#mkcard)가 없어요')
                else:
                    card = mg.inner_text('#mkcard'); ex = mk_imp(42999, rt)
                    if f"{ex['total']:,}원" not in card: me.append(f"메루카리 직구 총액이 계산기 공식과 달라요: {ex['total']}")
                    for kk in ('goods', 'ship', 'duty', 'vat'):
                        if f"{ex[kk]:,}원" not in card: me.append(f'직구 총액 내역 {kk} 값이 달라요: {ex[kk]}')
                    if mg.get_attribute('#mkcard [data-mk="mercari"]', 'data-mk-total') != str(ex['total']): me.append('data-mk-total 이 계산값과 달라요')
                    bt = mg.inner_text('#mkcard [data-mk="bunjang"]')
                    if '판매 희망가' not in bt or '실거래 아님' not in bt: me.append('번개장터 줄에 판매 희망가/실거래 아님 라벨이 없어요')
                    if '판매 희망가 (실거래 아님)' not in card: me.append('판매 희망가 구분선이 없어요')
                    if mg.locator('#mkcard [data-mk="bunjang"] .mkbadge').count(): me.append('번개장터에 실거래 최저 배지가 붙었어요')
                    if not ex['dutyFree']:
                        if '150달러 이하 면세' in card: me.append('shu583 과세 카드에 면세 라벨이 붙었어요')
                        if mg.get_attribute('#mkcard [data-mk="mercari"]', 'data-mk-df') != '0': me.append('shu583 과세 카드에 data-mk-df=0 이 없어요')
                mg.locator('#sheet [data-imp]').first.click(); mg.wait_for_timeout(300)
                if not mg.locator('#imp[open]').count(): me.append('시세 시트에서 직구 계산기가 열리지 않아요')
                else:
                    mg.fill('#i_jpy', '42999'); mg.fill('#i_rate', str(rt)); mg.fill('#i_ship', '25000'); mg.fill('#i_duty', '8'); mg.fill('#i_vat', '10'); mg.wait_for_timeout(250)
                    ex = mk_imp(42999, rt)
                    if f"{ex['total']:,}원" not in mg.inner_text('#o_total'): me.append('직구 계산기 결과가 비교 카드와 달라요: ' + mg.inner_text('#o_total'))
                    if not mg.locator('#o_df').is_hidden(): me.append('직구 계산기 과세(¥42,999)인데 면세 안내가 보여요')
                    mg.click('#imp [data-impreset]'); mg.wait_for_timeout(200)
                    if [mg.input_value('#i_rate'), mg.input_value('#i_ship'), mg.input_value('#i_duty'), mg.input_value('#i_vat')] != ['9.3', '25000', '8', '10']: me.append('직구 계산기 되돌리기 기본값이 달라요')
                    mg.fill('#i_jpy', '10000'); mg.wait_for_timeout(200)
                    # PR 50: ¥10,000×9.3=93,000원 ≤ 199,920원 → 면세 118,000원
                    if '118,000' not in mg.inner_text('#o_total'): me.append('직구 계산기 면세 결과가 달라요: ' + mg.inner_text('#o_total'))
                    if mg.locator('#o_df').is_hidden() or '150달러 이하 면세' not in mg.inner_text('#o_df'): me.append('직구 계산기 면세 안내 한 줄이 없어요')
                    mg.fill('#i_jpy', '30000'); mg.wait_for_timeout(200)
                    if '361,152' not in mg.inner_text('#o_total'): me.append('직구 계산기 과세 결과가 달라요: ' + mg.inner_text('#o_total'))
                    if not mg.locator('#o_df').is_hidden(): me.append('직구 계산기 과세(¥30,000)인데 면세 안내가 보여요')
                    mg.click('#imp [data-impclose]'); mg.wait_for_timeout(250)
                mg.locator('#sheet [data-sheetclose]').click(); mg.wait_for_timeout(200)
                mg.locator('#dlg [data-dclose]').click(); mg.wait_for_timeout(200)
                mg.locator('.wrow .wbtn[data-f="shu712"]').click(); mg.wait_for_timeout(450)
                mg.locator('#dlg [data-sheet="price"]').first.click(); mg.wait_for_timeout(400)
                kt = mg.inner_text('#mkcard') if mg.locator('#mkcard').count() else ''
                if '48,000' not in kt or '47,000' not in kt or '12/30' not in kt: me.append('shu712 KREAM 최근 체결가·즉시구매·날짜가 없어요')
                if '48,000' not in kt or '52,000' not in kt: me.append('shu712 번개장터 판매 희망가 범위가 없어요')
                if mg.locator('#mkcard .mkbadge').count(): me.append('한쪽 실거래만 있을 때 실거래 최저 배지가 붙었어요')
                if mg.locator('#mkcard [data-mk="mercari"] .mkprice.none').count() < 1: me.append('메루카리 값이 없는 항목이 조사 대기로 안 나와요')
                mg.set_viewport_size({'width': 320, 'height': 568}); mg.wait_for_timeout(350)
                if mg.evaluate('document.documentElement.scrollWidth') > 320: me.append('320px 에서 비교 카드 화면이 옆으로 넘쳐요')
                if mg.evaluate("document.getElementById('sheet').scrollWidth > document.getElementById('sheet').clientWidth + 1"): me.append('320px 에서 시세 시트 안이 옆으로 넘쳐요')
                if mg.evaluate("[...document.images].filter(i=>i.complete&&!i.naturalWidth).length") > 0: me.append('깨진 이미지가 있어요')
                mg.locator('#sheet [data-sheetclose]').click(); mg.wait_for_timeout(200)
                mg.locator('#dlg [data-dclose]').click(); mg.wait_for_timeout(200)
                mg.click('#view [data-htab="fig"]'); mg.wait_for_timeout(350)
                mg.locator('.wrow .wbtn[data-f="shu2"]').click(); mg.wait_for_timeout(450)
                mg.locator('#dlg [data-sheet="price"]').first.click(); mg.wait_for_timeout(400)
                if not mg.locator('#mkcard').count(): me.append('피규어(shu2) 거래 시세 시트에 3곳 비교 카드가 없어요')
                else:
                    ex = mk_imp(47200, rt); c2 = mg.inner_text('#mkcard')
                    if f"{ex['total']:,}원" not in c2: me.append(f"shu2 메루카리 직구 총액이 달라요: {ex['total']}")
                    if '판매중 최저 ¥51,111' not in c2: me.append('shu2 판매중 최저가 표시가 없어요')
                    if '거래 없음' not in c2 or '즉시구매 최저 700,000원' not in c2: me.append('shu2 KREAM 거래 없음·즉시구매 700,000원 안내가 없어요')
                    if '560,000' not in c2 or '600,000' not in c2: me.append('shu2 번개장터 판매 희망가 범위가 없어요')
                if mg.evaluate('document.documentElement.scrollWidth') > 320: me.append('320px 피규어 비교 카드가 옆으로 넘쳐요')
                mg.locator('#sheet [data-sheetclose]').click(); mg.wait_for_timeout(200)
                mg.locator('#dlg [data-dclose]').click(); mg.wait_for_timeout(200)
                mg.set_viewport_size({'width': 390, 'height': 844}); mg.wait_for_timeout(250)
                mg.click('#view [data-htab="box"]'); mg.wait_for_timeout(350)
                # PR 50: 면세(150달러 이하) — shu720 ¥7,300 · shu590 중앙값 ¥14,499
                for did in ('shu720', 'shu590'):
                    djm = mk['items'][did]['mercari']['jpy']; dex = mk_imp(djm, rt)
                    mg.locator(f'.wrow .wbtn[data-f="{did}"]').click(); mg.wait_for_timeout(450)
                    mg.locator('#dlg [data-sheet="price"]').first.click(); mg.wait_for_timeout(400)
                    if not mg.locator('#mkcard').count(): me.append(f'{did} 거래 시세 시트에 3곳 비교 카드가 없어요')
                    else:
                        dcard = mg.inner_text('#mkcard')
                        if not dex['dutyFree']: me.append(f'{did} 면세 기준 아래여야 하는데 테스트 계산이 과세로 나와요: ¥{djm}')
                        if f"{dex['total']:,}원" not in dcard: me.append(f"{did} 면세 직구 총액이 달라요: {dex['total']}")
                        if '150달러 이하 면세' not in dcard: me.append(f'{did} 면세 카드에 150달러 이하 면세 라벨이 없어요')
                        if '관·부가세 0원' not in dcard: me.append(f'{did} 면세 카드에 관·부가세 0원 내역이 없어요')
                        if mg.get_attribute('#mkcard [data-mk="mercari"]', 'data-mk-df') != '1': me.append(f'{did} 면세 카드에 data-mk-df=1 이 없어요')
                        if did == 'shu590' and ('중앙값' not in dcard or '8,222' in dcard): me.append('shu590 비교 카드에 중앙값 근거가 없거나 8,222엔이 남아 있어요')
                        if did == 'shu720' and ('70,000' not in dcard or '90,000' not in dcard): me.append('shu720 번개장터 판매 희망가 범위가 없어요')
                    mg.locator('#sheet [data-sheetclose]').click(); mg.wait_for_timeout(200)
                    mg.locator('#dlg [data-dclose]').click(); mg.wait_for_timeout(200)
                mc1.close()
                # PR 51: prices.json 시세가 없는 위시 박스 4종 → 홈 박스 위시 줄에 market.json 폴백(직구 총액·출처 배지)
                seedw = {k: {'s': 'w', 'u': i + 1} for i, k in enumerate(('shu580', 'shu585', 'shu595', 'shu755'))}
                wc = b.new_context(viewport={'width': 390, 'height': 844})
                wg = wc.new_page(); we = []
                wg.on('pageerror', lambda e: we.append('pageerror: ' + str(e)))
                wg.add_init_script("localStorage.setItem('case-local', JSON.stringify(%s));" % json.dumps(seedw))
                wg.goto(f'http://127.0.0.1:{msv.server_port}/'); wg.wait_for_timeout(1200)
                wg.click('#view [data-htab="box"]'); wg.wait_for_timeout(450)
                wt = wg.inner_text('#view')
                if wg.locator('.wrow').count() != 4: we.append('위시 박스 4종 줄이 4개가 아니에요')
                if '시세 없음' in wt: we.append('위시 박스 4종에 시세 없음이 남아 있어요')
                for wid in ('shu580', 'shu585', 'shu595', 'shu755'):
                    wj = mk['items'][wid]['mercari']['jpy']; wexp = mk_imp(wj, rt)['total']
                    sel = f'.wrow .wbtn[data-f="{wid}"]'
                    if not wg.locator(sel).count(): we.append(f'{wid} 위시 줄이 없어요'); continue
                    row = wg.inner_text(sel); lab = f"{wexp / 10000:.1f}만원"
                    if lab not in row: we.append(f'{wid} 위시 줄 폴백 금액이 달라요: {lab}')
                    if wg.locator(sel + ' .psrc').count() != 1 or '메루카리' not in wg.inner_text(sel + ' .psrc'): we.append(f'{wid} 위시 줄 출처 배지가 없어요')
                    if '직구 총액' not in row: we.append(f'{wid} 위시 줄에 직구 총액 표시가 없어요')
                if wg.locator('.wrow .wdate').count() != 4: we.append('위시 박스 4종 줄에 기준 날짜가 없어요')
                wg.locator('.wrow .wbtn[data-f="shu585"]').click(); wg.wait_for_timeout(450)
                wg.locator('#dlg [data-sheet="price"]').first.click(); wg.wait_for_timeout(450)
                mb = wg.inner_text('#mpbox')
                if '메루카리 직구 총액' not in mb or '시세 없음' in mb: we.append('shu585 거래 시세 시트에 메루카리 직구 총액 폴백이 없어요')
                if '시세 없음' in wg.inner_text('#pp'): we.append('shu585 상세 대표가가 시세 없음으로 남아 있어요')
                kc = wg.inner_text('#mkcard') if wg.locator('#mkcard').count() else ''
                if '거래 없음' not in kc or '즉시구매가 없음' not in kc: we.append('shu585 KREAM 거래 없음(상품 페이지 있음) 표시가 없어요')
                if 'kream.co.kr/products/1216101' not in wg.inner_html('#mkcard'): we.append('shu585 KREAM 상품 링크가 없어요')
                wg.locator('#sheet [data-sheetclose]').click(); wg.wait_for_timeout(200)
                wg.locator('#dlg [data-dclose]').click(); wg.wait_for_timeout(200)
                wg.locator('.wrow .wbtn[data-f="shu595"]').click(); wg.wait_for_timeout(450)
                wg.locator('#dlg [data-sheet="price"]').first.click(); wg.wait_for_timeout(450)
                c595 = wg.inner_text('#mkcard')
                if '73,000' not in c595 or '81,000' not in c595 or '즉시구매 73,000원' not in c595: we.append('shu595 KREAM 체결 범위·즉시구매가가 없어요')
                if '80,000원' not in c595: we.append('shu595 번개장터 80,000원이 없어요')
                if '78,000원' not in c595: we.append('shu595 국내샵 78,000원이 없어요')
                if wg.evaluate('document.documentElement.scrollWidth') > 390: we.append('위시 폴백 화면이 옆으로 넘쳐요')
                wg.locator('#sheet [data-sheetclose]').click(); wg.wait_for_timeout(200)
                wg.locator('#dlg [data-dclose]').click(); wg.wait_for_timeout(200)
                wg.set_viewport_size({'width': 320, 'height': 568}); wg.wait_for_timeout(350)
                if wg.evaluate('document.documentElement.scrollWidth') > 320: we.append('320px 에서 위시 폴백 화면이 옆으로 넘쳐요')
                wc.close()
                # 합성 market.json: 실거래 최저 배지(메루카리/KREAM)와 번개장터 판매 희망가 제외 확인
                mctx = b.new_context(viewport={'width': 390, 'height': 844})
                mp = mctx.new_page(); mpe = []
                mp.on('pageerror', lambda e: mpe.append('pageerror(mock): ' + str(e)))
                mp.route('**/market.json', lambda r: r.fulfill(status=200, headers={'Content-Type': 'application/json'}, body=json.dumps(mock, ensure_ascii=False)))
                mp.add_init_script("localStorage.setItem('case-local', JSON.stringify(%s));" % json.dumps(seedm))
                mp.goto(f'http://127.0.0.1:{msv.server_port}/'); mp.wait_for_timeout(1100)
                mp.click('#view [data-htab="box"]'); mp.wait_for_timeout(350)
                mp.locator('.wrow .wbtn[data-f="shu583"]').click(); mp.wait_for_timeout(400)
                mp.locator('#dlg [data-sheet="price"]').first.click(); mp.wait_for_timeout(350)
                if '실거래 최저' not in mp.inner_text('#mkcard [data-mk="mercari"]'): mpe.append('메루카리 직구 총액이 더 쌀 때 메루카리 실거래 최저 배지가 없어요')
                if mp.locator('#mkcard [data-mk="kream"] .mkbadge, #mkcard [data-mk="bunjang"] .mkbadge').count(): mpe.append('메루카리가 최저일 때 다른 곳에 배지가 붙어요')
                mp.locator('#sheet [data-sheetclose]').click(); mp.wait_for_timeout(150); mp.locator('#dlg [data-dclose]').click(); mp.wait_for_timeout(150)
                mp.locator('.wrow .wbtn[data-f="shu712"]').click(); mp.wait_for_timeout(400)
                mp.locator('#dlg [data-sheet="price"]').first.click(); mp.wait_for_timeout(350)
                if '실거래 최저' not in mp.inner_text('#mkcard [data-mk="kream"]'): mpe.append('KREAM이 더 쌀 때 KREAM 실거래 최저 배지가 없어요')
                if mp.locator('#mkcard [data-mk="mercari"] .mkbadge, #mkcard [data-mk="bunjang"] .mkbadge').count(): mpe.append('KREAM이 최저일 때 다른 곳에 배지가 붙어요')
                mp.locator('#sheet [data-sheetclose]').click(); mp.wait_for_timeout(150); mp.locator('#dlg [data-dclose]').click(); mp.wait_for_timeout(150)
                mp.click('#view [data-htab="fig"]'); mp.wait_for_timeout(350)
                mp.locator('.wrow .wbtn[data-f="shu248"]').click(); mp.wait_for_timeout(400)
                mp.locator('#dlg [data-sheet="price"]').first.click(); mp.wait_for_timeout(350)
                if mp.locator('#mkcard .mkbadge').count(): mpe.append('직구 총액이 KREAM 체결 범위 안일 때 배지가 붙어요')
                if not mp.locator('#mkcard .mknear').count(): mpe.append('직구 총액이 KREAM 체결 범위 안일 때 비슷 표시가 없어요')
                if mp.locator('#mkcard [data-mk="bunjang"] .mkbadge').count(): mpe.append('번개장터 판매 희망가에 배지가 붙어요')
                mctx.close()
                bad += [f'market({d}): ' + e for e in me + mpe]
                msv.shutdown()
        # PR 52: 시세 그래프(history.json) — 실제 수집 2개↑ 항목은 꺾은선+목표 점선, 2개 미만은 '시세를 모으는 중'
        if isinstance(HZ, dict) and h_over2 and h_under2:
            seedh = {'shu720': {'s': 'w', 'u': 1, 't': 60000, 'px': [{'d': '2026-12-28', 'v': 59000, 'c': 0, 'src': '메루카리'}]},
                     'shu724': {'s': 'w', 'u': 2, 't': 110000}}
            for d in ('app', 'trial'):
                hsv2 = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(R / d)))
                threading.Thread(target=hsv2.serve_forever, daemon=True).start()
                hc = b.new_context(viewport={'width': 390, 'height': 844})
                hg2 = hc.new_page(); he = []
                hg2.on('pageerror', lambda e: he.append('pageerror: ' + str(e)))
                hg2.add_init_script("localStorage.setItem('case-local', JSON.stringify(%s));" % json.dumps(seedh))
                hg2.goto(f'http://127.0.0.1:{hsv2.server_port}/'); hg2.wait_for_timeout(1200)
                hg2.click('#view [data-htab="box"]'); hg2.wait_for_timeout(450)
                hg2.locator('.wrow .wbtn[data-f="shu720"]').click(); hg2.wait_for_timeout(500)
                ch = hg2.inner_text('#pchartOpen')
                if hg2.locator('#pchartOpen svg.hsvg').count() != 1: he.append('실제 수집 2개 이상 항목에 시세 그래프(svg)가 없어요')
                if hg2.locator('#pchartOpen polyline').count() < 2: he.append('메루카리·KREAM 두 꺾은선이 다 그려지지 않아요')
                if hg2.locator('#pchartOpen circle').count() < 10: he.append('시세 그래프에 수집 포인트 점이 부족해요')
                if hg2.locator('#pchartOpen line[stroke-dasharray]').count() != 1: he.append('목표가 점선이 없어요')
                if '목표 6.0만' not in ch: he.append('목표가 점선 라벨이 없어요: ' + ch[:80])
                for lab in ('메루카리 판매완료', 'KREAM 판매완료', '내 기록', '목표가'):
                    if lab not in ch: he.append('그래프 범례에 ' + lab + ' 가 없어요')
                if hg2.locator('#pchartOpen circle[fill="#182238"]').count() != 1: he.append('내 거래 기록 점이 그래프에 1개로 안 찍혀요')
                if '시세를 모으는 중' in ch: he.append('수집 포인트가 있는데 시세를 모으는 중이 보여요')
                if not hg2.locator('#dlg #tgtbox[hidden] #go').count(): he.append('목표가 슬라이더가 처음부터 펼쳐져 있어요')
                hg2.click('#dlg #pchartOpen'); hg2.wait_for_timeout(250)
                if not hg2.locator('#dlg #tgtbox:not([hidden]) #go').count(): he.append('그래프를 눌러도 목표가 슬라이더가 안 열려요')
                hg2.eval_on_selector('#go', "el => { el.value = 58000; el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true})); }"); hg2.wait_for_timeout(400)
                if '5.8만' not in hg2.inner_text('#dtt'): he.append('그래프에서 바꾼 목표가가 표시되지 않아요: ' + hg2.inner_text('#dtt'))
                if hg2.evaluate("(JSON.parse(localStorage.getItem('case-local')||'{}').shu720||{}).t") != 58000: he.append('그래프에서 바꾼 목표가가 저장되지 않아요')
                if '목표 5.8만' not in hg2.inner_text('#pchartOpen'): he.append('목표가를 바꾸면 점선 라벨도 바뀌어야 해요')
                if '살까, 뽑을까' in hg2.inner_text('#dlg'): he.append('상세 화면에 살까, 뽑을까가 남아 있어요')
                if not hg2.locator('#dlg [data-w]').count(): he.append('상세 화면 위시 버튼이 사라졌어요')
                # 거래 시세 시트: 살까, 뽑을까 없음 · 거래가 기록·3곳 비교는 그대로 (PR 52 추가 요청)
                hg2.locator('#dlg [data-sheet="price"]').first.click(); hg2.wait_for_timeout(450)
                sh = hg2.inner_text('#sheet')
                if '살까, 뽑을까' in sh or hg2.locator('#sheet .buybox, #sheet #cnt, #sheet #pr, #sheet #tr').count(): he.append('거래 시세 시트에 살까, 뽑을까가 남아 있어요')
                if not hg2.locator('#sheet #pf #p_v').count(): he.append('거래 시세 시트에 거래가 기록 입력이 없어요')
                if not hg2.locator('#sheet #mkcard').count(): he.append('거래 시세 시트에 3곳 가격 비교 카드가 없어요')
                if not hg2.locator('#sheet #log').count(): he.append('거래 시세 시트에 거래 기록 목록이 없어요')
                hg2.fill('#p_v', '61000'); hg2.click('#sheet #pf button'); hg2.wait_for_timeout(400)
                if '61,000' not in hg2.inner_text('#log'): he.append('거래 시세 시트에서 거래가 기록이 안 돼요')
                if hg2.locator('#pchartOpen circle[fill="#182238"]').count() < 1: he.append('새 거래가 기록이 그래프 점으로 안 보여요')
                hg2.locator('#sheet [data-sheetclose]').click(); hg2.wait_for_timeout(200)
                if '61,000' not in hg2.evaluate("[...document.querySelectorAll('#pchartOpen circle title')].map(t=>t.textContent).join(' | ')"): he.append('새 거래가 기록이 그래프 점 설명에 안 보여요')
                hg2.set_viewport_size({'width': 320, 'height': 568}); hg2.wait_for_timeout(350)
                if hg2.evaluate('document.documentElement.scrollWidth') > 320: he.append('320px 에서 상세 화면이 옆으로 넘쳐요')
                if hg2.evaluate("document.getElementById('dlg').scrollWidth > document.getElementById('dlg').clientWidth + 1"): he.append('320px 에서 상세 창 안이 옆으로 넘쳐요')
                if not hg2.evaluate("(()=>{const s=document.querySelector('#pchartOpen svg');return !!(s&&s.getBoundingClientRect().width>0)})()"): he.append('320px 에서 그래프가 그려지지 않아요')
                hg2.set_viewport_size({'width': 390, 'height': 844}); hg2.wait_for_timeout(250)
                hg2.locator('#dlg [data-dclose]').click(); hg2.wait_for_timeout(250)
                # 수집 포인트 2개 미만 → '시세를 모으는 중', 빈 축·가짜 선 없음
                hg2.locator('.wrow .wbtn[data-f="shu724"]').click(); hg2.wait_for_timeout(500)
                ct = hg2.inner_text('#pchartOpen')
                if '시세를 모으는 중' not in ct: he.append('수집 포인트 2개 미만 항목에 시세를 모으는 중이 없어요')
                if hg2.locator('#pchartOpen svg, #pchartOpen polyline, #pchartOpen circle').count(): he.append('수집 포인트 2개 미만인데 빈 그래프 요소가 그려졌어요')
                hg2.click('#dlg #pchartOpen'); hg2.wait_for_timeout(250)
                if not hg2.locator('#dlg #tgtbox:not([hidden]) #go').count(): he.append('시세를 모으는 중 상태에서도 목표가를 바꿀 수 있어야 해요')
                if hg2.evaluate('document.documentElement.scrollWidth') > 390: he.append('수집 중 화면이 옆으로 넘쳐요')
                hc.close(); hsv2.shutdown()
                bad += [f'history({d}): ' + e for e in he]
# PR 61: ko_prices.json (한글판 미감정 시세) — 카드 id 별 별도 표시 · 파일이 없으면 기존 일본판 표시 그대로
kop = R / 'app/ko_prices.json'; ktp = R / 'trial/ko_prices.json'
KOZ = None
if not kop.is_file(): bad.append('app/ko_prices.json 이 없어요')
else:
    try: KOZ = json.loads(kop.read_text(encoding='utf-8'))
    except Exception: bad.append('app/ko_prices.json 을 읽지 못해요')
if not ktp.is_file(): bad.append('trial/ko_prices.json 이 없어요')
elif kop.is_file() and ktp.read_bytes() != kop.read_bytes(): bad.append('trial/ko_prices.json 이 app/ko_prices.json 과 바이트가 달라요')
KO_WANT = (
    ('cd-m06a-10134', 16000, 53, '2026-12-29'), ('cd-m06a-10135', 22000, 35, '2026-12-24'),
    ('cd-m06a-10124', 5000, 6, '2026-11-26'), ('cd-m06a-10125', 9000, 17, '2026-12-10'),
    ('cd-m06a-10126', 21000, 53, '2026-12-25'), ('cd-m06a-10127', 25000, 38, '2026-12-15'),
    ('cd-m06a-10128', 12000, 30, '2026-12-16'), ('cd-m06a-10129', 22000, 32, '2026-12-26'),
    ('cd-m06a-10130', 12000, 25, '2026-12-17'), ('cd-m06a-10131', 12000, 27, '2026-12-22'),
)
koi = {}
if isinstance(KOZ, dict):
    for fld in ('updated', 'source', 'basis', 'note'):
        if not KOZ.get(fld): bad.append(f'ko_prices.json 에 {fld} 가 없어요')
    koi = KOZ.get('items') if isinstance(KOZ.get('items'), dict) else {}
    if not koi: bad.append('ko_prices.json items 가 비었어요')
    if cd:
        kc = {x['id']: x for st in cd.get('sets', []) for x in st.get('c', [])}
        for k, v in koi.items():
            if k not in kc: bad.append(f'ko_prices.json 항목이 cards.json 에 없어요: {k}'); continue
            if not isinstance(v, dict): bad.append(f'ko_prices.json {k} 형식이 이상해요'); continue
            if not (isinstance(v.get('price'), int) and v['price'] > 0): bad.append(f'ko_prices.json {k} price 가 없어요')
            if not (isinstance(v.get('count'), int) and v['count'] > 0): bad.append(f'ko_prices.json {k} count 가 없어요')
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(v.get('date'))): bad.append(f'ko_prices.json {k} date 형식이 이상해요: {v.get("date")}')
    for k, pr, cnt, dt in KO_WANT:
        v = koi.get(k)
        if not v: bad.append(f'ko_prices.json 에 {k} 가 없어요')
        elif (v.get('price'), v.get('count'), v.get('date')) != (pr, cnt, dt): bad.append(f'ko_prices.json {k} 값이 달라요: {v}')
if sync_playwright and isinstance(KOZ, dict) and koi:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for d in ('app', 'trial'):
            ksv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(R / d)))
            threading.Thread(target=ksv.serve_forever, daemon=True).start()
            kc1 = b.new_context(viewport={'width': 390, 'height': 844})
            kg = kc1.new_page(); ke = []
            kg.on('pageerror', lambda e: ke.append('pageerror: ' + str(e)))
            ko_req = []
            kg.on('request', lambda r: ko_req.append(r.url) if 'ko_prices.json' in r.url else None)
            kg.goto(f'http://127.0.0.1:{ksv.server_port}/'); kg.wait_for_timeout(1100)
            if ko_req: ke.append('첫 화면에서 ko_prices.json 을 불러왔어요')
            kg.click('#n4'); kg.wait_for_timeout(1300)
            kg.fill('#cq', '126/103'); kg.wait_for_timeout(450)
            if kg.locator('#cres .cdrow').count() < 1: ke.append('카드 검색 126/103 결과가 없어요')
            kt = kg.inner_text('#cres')
            for lab in ('한글판 시세(미감정)', '마지막 거래가', '21,000원', '누적 53건', '2026-12-25 기준'):
                if lab not in kt: ke.append('카드 목록에 한글판 시세가 없어요: ' + lab)
            if kg.evaluate('document.documentElement.scrollWidth') > 390: ke.append('한글판 시세 카드 목록이 옆으로 넘쳐요')
            kg.locator('#cres .cdrow .cdbtn').first.click(); kg.wait_for_timeout(400)
            ks = kg.inner_text('#sheet')
            for lab in ('한글판 시세(미감정)', '마지막 거래가', '일본판 기준 참고가', '21,000원', '누적 53건', '2026-12-25 기준'):
                if lab not in ks: ke.append('카드 상세에 ' + lab + ' 가 없어요')
            if '한글판 시세는 아직 별도 미연동이에요' in ks: ke.append('한글판 시세가 있는데 미연동 안내가 남아 있어요')
            if kg.evaluate("document.getElementById('sheet').scrollWidth > document.getElementById('sheet').clientWidth + 1"): ke.append('카드 상세 시트가 옆으로 넘쳐요')
            kg.click('#sheet [data-sheetclose]'); kg.wait_for_timeout(200)
            kg.fill('#cq', '116/080'); kg.wait_for_timeout(450)
            if '한글판 시세(미감정)' in kg.inner_text('#cres'): ke.append('한글판 시세가 없는 카드 목록에 한글판 시세가 보여요')
            kg.locator('#cres .cdrow .cdbtn').first.click(); kg.wait_for_timeout(400)
            ks2 = kg.inner_text('#sheet')
            if '일본판 기준 참고가' not in ks2: ke.append('한글판 시세 없는 카드 상세에 일본판 기준 참고가가 없어요')
            if '한글판 시세(미감정)' in ks2: ke.append('한글판 시세가 없는 카드 상세에 한글판 시세가 보여요')
            if '한글판 시세는 아직 별도 미연동이에요' not in ks2: ke.append('한글판 시세 없는 포켓몬 카드에 미연동 안내가 없어요')
            kg.click('#sheet [data-sheetclose]'); kg.wait_for_timeout(200)
            kg.locator('[data-scan]').first.click(); kg.wait_for_timeout(350)
            kg.fill('#scText', '126/103'); kg.wait_for_timeout(500)
            ks3 = kg.inner_text('#scres')
            for lab in ('한글판 시세(미감정)', '마지막 거래가', '일본판 기준 참고가', '21,000원', '누적 53건', '2026-12-25 기준'):
                if lab not in ks3: ke.append('번호 인식 결과에 ' + lab + ' 가 없어요')
            kg.fill('#scText', '116/080'); kg.wait_for_timeout(500)
            if '한글판 시세(미감정)' in kg.inner_text('#scres'): ke.append('번호 인식 결과: 한글판 시세 없는 카드에 한글판 시세가 보여요')
            kg.click('#sheet [data-sheetclose]'); kg.wait_for_timeout(200)
            kc1.close(); ksv.shutdown()
            # ko_prices.json 이 없거나 실패해도 앱이 깨지지 않고 기존 일본판 표시로 폴백
            fsv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(R / d)))
            threading.Thread(target=fsv.serve_forever, daemon=True).start()
            fc1 = b.new_context(viewport={'width': 390, 'height': 844})
            fg = fc1.new_page(); fe = []
            fg.on('pageerror', lambda e: fe.append('pageerror: ' + str(e)))
            fg.route('**/ko_prices.json', lambda route: route.abort())
            fg.goto(f'http://127.0.0.1:{fsv.server_port}/'); fg.wait_for_timeout(1100)
            fg.click('#n4'); fg.wait_for_timeout(1300)
            fg.fill('#cq', '126/103'); fg.wait_for_timeout(450)
            if fg.locator('#cres .cdrow').count() < 1: fe.append('ko_prices.json 실패 시 카드 목록이 안 보여요')
            if '한글판 시세(미감정)' in fg.inner_text('#cres'): fe.append('ko_prices.json 실패 시 한글판 시세가 보여요')
            if '마지막 거래가' in fg.inner_text('#cres'): fe.append('ko_prices.json 실패 시 마지막 거래가가 보여요')
            fg.locator('#cres .cdrow .cdbtn').first.click(); fg.wait_for_timeout(400)
            fs = fg.inner_text('#sheet')
            if '일본판 기준 참고가' not in fs: fe.append('ko_prices.json 실패 시 카드 상세에 일본판 기준 참고가가 없어요')
            if '한글판 시세(미감정)' in fs: fe.append('ko_prices.json 실패 시 한글판 시세가 보여요')
            if '마지막 거래가' in fs: fe.append('ko_prices.json 실패 시 마지막 거래가가 보여요')
            fc1.close(); fsv.shutdown()
            bad += [f'ko({d}): ' + e for e in ke + fe]
# PR 62: card_sales.json (일본판 실거래) — 메루카리 판매완료 중앙값 · 한글판 시세·카드샵 판매가와 분리 표시
csp = R / 'app/card_sales.json'; ctp = R / 'trial/card_sales.json'
CSZ = None
if not csp.is_file(): bad.append('app/card_sales.json 이 없어요')
else:
    try: CSZ = json.loads(csp.read_text(encoding='utf-8'))
    except Exception: bad.append('app/card_sales.json 을 읽지 못해요')
if not ctp.is_file(): bad.append('trial/card_sales.json 이 없어요')
elif csp.is_file() and ctp.read_bytes() != csp.read_bytes(): bad.append('trial/card_sales.json 이 app/card_sales.json 과 바이트가 달라요')
CS_WANT = (
    ('cd-mha1-10059', 800, 3), ('cd-mha1-10087', 22000, 3), ('cd-mha2-10057', 3799, 3),
    ('cd-csm1-10028', 39999, 3), ('cd-csm1-10041', 2427.5, 2), ('cd-csm1-10063', 22000, 3),
    ('cd-csm1-10076', 16390, 4), ('cd-csm1-10084', 41666, 2),
    # PR 64: 보류였던 3장 — 메루카리 상품 페이지를 직접 확인해 확정 (2027-01-02)
    ('cd-mha1-10028', 1250, 4), ('cd-mha2-10016', 8499, 1), ('cd-csm1-10042', 266600, 3),
)
CS_HOLD = ()
csi = {}
if isinstance(CSZ, dict):
    for fld in ('updated', 'source', 'basis', 'note'):
        if not CSZ.get(fld): bad.append(f'card_sales.json 에 {fld} 가 없어요')
    csi = CSZ.get('items') if isinstance(CSZ.get('items'), dict) else {}
    if not csi: bad.append('card_sales.json items 가 비었어요')
    if cd:
        cc = {x['id']: x for st in cd.get('sets', []) for x in st.get('c', [])}
        for k, v in csi.items():
            if k not in cc: bad.append(f'card_sales.json 항목이 cards.json 에 없어요: {k}'); continue
            if not isinstance(v, dict): bad.append(f'card_sales.json {k} 형식이 이상해요'); continue
            if not (isinstance(v.get('median_jpy'), (int, float)) and v['median_jpy'] > 0): bad.append(f'card_sales.json {k} median_jpy 가 없어요')
            if not (isinstance(v.get('count'), int) and v['count'] > 0): bad.append(f'card_sales.json {k} count 가 없어요')
            if v.get('checked_at') not in ('2027-01-01', '2027-01-02'): bad.append(f'card_sales.json {k} checked_at 이 달라요: {v.get("checked_at")}')
            if v.get('source') != 'mercari_sold': bad.append(f'card_sales.json {k} source 가 mercari_sold 가 아니에요')
            ii = v.get('item_ids')
            if ii is not None and not (isinstance(ii, list) and ii and all(re.fullmatch(r'm\d{8,}', str(x)) for x in ii)): bad.append(f'card_sales.json {k} item_ids 형식이 이상해요: {ii}')
        for k, med, cnt in CS_WANT:
            v = csi.get(k)
            if not v: bad.append(f'card_sales.json 에 {k} 가 없어요')
            elif (v.get('median_jpy'), v.get('count')) != (med, cnt): bad.append(f'card_sales.json {k} 값이 달라요: {v}')
        for k in CS_HOLD:
            if k in csi: bad.append(f'card_sales.json 에 보류 카드가 들어 있어요: {k}')
        for k, ids in (('cd-mha1-10087', ['m97974515910', 'm60507264705', 'm76771895400']), ('cd-mha2-10057', ['m35496791601', 'm61950302848', 'm59653725954'])):
            if (csi.get(k) or {}).get('item_ids') != ids: bad.append(f'card_sales.json {k} item_ids 가 달라요')
        if '상처품' not in str((csi.get('cd-csm1-10063') or {}).get('note') or ''): bad.append('card_sales.json cd-csm1-10063 note 에 상처품 제외가 없어요')
        if len(csi) != len(CS_WANT): bad.append(f'card_sales.json 항목 수가 {len(CS_WANT)}장이 아니에요: {len(csi)}')
if sync_playwright and isinstance(CSZ, dict) and csi:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for d in ('app', 'trial'):
            ssv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(R / d)))
            threading.Thread(target=ssv.serve_forever, daemon=True).start()
            seedw = {'cd-mha1-10087': {'s': 'w'}, 'cd-m06a-10126': {'s': 'w'}}
            sc = b.new_context(viewport={'width': 390, 'height': 844})
            sg = sc.new_page(); se = []
            sg.on('pageerror', lambda e: se.append('pageerror: ' + str(e)))
            sg.add_init_script("(()=>{if(!localStorage.getItem('case-local'))localStorage.setItem('case-local',JSON.stringify(%s));})()" % json.dumps(seedw))
            sg.goto(f'http://127.0.0.1:{ssv.server_port}/'); sg.wait_for_timeout(1300)
            sg.click('#view [data-htab="card"]'); sg.wait_for_timeout(900)
            # 위시 화면: 카드샵 판매가 · 일본판 실거래 · 한글판 시세가 각각 따로 보인다
            wt = sg.inner_text('#view')
            for lab in ('230,640원', '¥24,800', '일본판 실거래', '¥22,000', '누적 3건 · 2027-01-01 조사 · 약 204,600원',
                        '한글판 시세(미감정)', '마지막 거래가', '21,000원', '누적 53건 · 2026-12-25 기준', '46,314원', '¥4,980'):
                if lab not in wt: se.append('카드 위시 화면에 ' + lab + ' 가 없어요')
            if sg.evaluate('document.documentElement.scrollWidth') > 390: se.append('카드 위시 화면이 옆으로 넘쳐요')
            sg.locator('.wrow .wbtn', has_text='미도리야').first.click(); sg.wait_for_timeout(450)
            st1 = sg.inner_text('#sheet')
            for lab in ('일본판 기준 참고가', '230,640원', '¥24,800', '일본판 실거래', '¥22,000', '누적 3건 · 2027-01-01 조사 · 약 204,600원'):
                if lab not in st1: se.append('일본판 실거래 카드 상세에 ' + lab + ' 가 없어요')
            if sg.evaluate("document.getElementById('sheet').scrollWidth > document.getElementById('sheet').clientWidth + 1"): se.append('일본판 실거래 카드 상세 시트가 옆으로 넘쳐요')
            sg.click('#sheet [data-sheetclose]'); sg.wait_for_timeout(200)
            sg.locator('.wrow .wbtn', has_text='피카츄').first.click(); sg.wait_for_timeout(450)
            st2 = sg.inner_text('#sheet')
            for lab in ('한글판 시세(미감정)', '마지막 거래가', '21,000원', '누적 53건 · 2026-12-25 기준', '일본판 기준 참고가', '46,314원'):
                if lab not in st2: se.append('한글판 시세 카드 상세에 ' + lab + ' 가 없어요')
            if '일본판 실거래' in st2: se.append('일본판 실거래가 없는 카드에 일본판 실거래가 보여요')
            sg.click('#sheet [data-sheetclose]'); sg.wait_for_timeout(200)
            # 카드 목록·검색에서도 분리 표시
            sg.click('#n4'); sg.wait_for_timeout(900)
            sg.fill('#cq', 'MHA-1-060'); sg.wait_for_timeout(450)
            lt = sg.inner_text('#cres')
            for lab in ('일본판 실거래', '¥22,000', '누적 3건', '230,640원', '¥24,800'):
                if lab not in lt: se.append('카드 목록에 ' + lab + ' 가 없어요')
            if '한글판 시세(미감정)' in lt: se.append('한글판 시세가 없는 카드 목록에 한글판 시세가 보여요')
            sg.locator('#cres .cdrow', has_text='일본판 실거래').first.locator('.cdbtn').click(); sg.wait_for_timeout(450)
            st3 = sg.inner_text('#sheet')
            if '일본판 실거래' not in st3 or '¥22,000' not in st3: se.append('카드 목록에서 연 상세에 일본판 실거래가 없어요')
            if '230,640원' not in st3 or '일본판 기준 참고가' not in st3: se.append('카드 목록에서 연 상세에 카드샵 판매가가 없어요')
            sg.click('#sheet [data-sheetclose]'); sg.wait_for_timeout(200)
            sg.fill('#cq', '126/103'); sg.wait_for_timeout(450)
            if '일본판 실거래' in sg.inner_text('#cres'): se.append('일본판 실거래가 없는 카드 목록에 일본판 실거래가 보여요')
            sc.close()
            # count 1 이면 "1건"으로 보인다 (라우트로 count 1 주입)
            one = json.loads(json.dumps(CSZ)); one['items']['cd-mha1-10087']['count'] = 1; one['items']['cd-mha1-10087']['median_jpy'] = 18000
            sc2 = b.new_context(viewport={'width': 390, 'height': 844})
            sg2 = sc2.new_page(); se2 = []
            sg2.on('pageerror', lambda e: se2.append('pageerror: ' + str(e)))
            sg2.route('**/card_sales.json', lambda route: route.fulfill(status=200, content_type='application/json', body=json.dumps(one, ensure_ascii=False)))
            sg2.add_init_script("(()=>{if(!localStorage.getItem('case-local'))localStorage.setItem('case-local',JSON.stringify(%s));})()" % json.dumps(seedw))
            sg2.goto(f'http://127.0.0.1:{ssv.server_port}/'); sg2.wait_for_timeout(1300)
            sg2.click('#view [data-htab="card"]'); sg2.wait_for_timeout(900)
            t1 = sg2.inner_text('#view')
            if '¥18,000' not in t1: se2.append('count 1 주입 시 ¥18,000 이 없어요')
            if not re.search(r'(?<![\d])1건', t1): se2.append('count 1 이면 1건으로 보여야 해요')
            if '누적 1건' in t1: se2.append('count 1 인데 누적 1건으로 보여요')
            sc2.close()
            # 둘 다 없으면 해당 섹션은 깔끔히 숨는다
            sc3 = b.new_context(viewport={'width': 390, 'height': 844})
            sg3 = sc3.new_page(); se3 = []
            sg3.on('pageerror', lambda e: se3.append('pageerror: ' + str(e)))
            sg3.route('**/card_sales.json', lambda route: route.abort())
            sg3.route('**/ko_prices.json', lambda route: route.abort())
            sg3.goto(f'http://127.0.0.1:{ssv.server_port}/'); sg3.wait_for_timeout(1300)
            sg3.click('#n4'); sg3.wait_for_timeout(1200)
            sg3.fill('#cq', 'MHA-1-060'); sg3.wait_for_timeout(450)
            if '일본판 실거래' in sg3.inner_text('#cres') or '한글판 시세(미감정)' in sg3.inner_text('#cres'): se3.append('두 파일이 없는데 시세 섹션이 보여요')
            if sg3.locator('#cres .cspr, #cres .kopr').count(): se3.append('두 파일이 없는데 시세 줄 요소가 남아 있어요')
            sg3.locator('#cres .cdrow .cdbtn').first.click(); sg3.wait_for_timeout(450)
            st4 = sg3.inner_text('#sheet')
            if '일본판 실거래' in st4 or '한글판 시세(미감정)' in st4 or '마지막 거래가' in st4: se3.append('두 파일이 없는데 상세에 시세 섹션이 보여요')
            if sg3.locator('#sheet .cspr, #sheet .kopr').count(): se3.append('두 파일이 없는데 상세에 시세 줄 요소가 남아 있어요')
            sc3.close()
            ssv.shutdown()
            bad += [f'cs({d}): ' + e for e in se + se2 + se3]
if cd:
    seen = set()
    for st in cd.get('sets', []):
        for k in ('id', 'g', 's', 'w', 'c'):
            if not st.get(k): bad.append(f"카드 세트 {st.get('id')}: {k} 없음")
        for x in st.get('c', []):
            if x.get('id') in seen: bad.append(f"카드 id 중복: {x.get('id')}")
            seen.add(x.get('id'))
            if not x.get('n') or not isinstance(x.get('y'), int): bad.append(f"카드 {x.get('id')}: 이름이나 가격 형식이 이상해요")
print('\n'.join('문제: ' + x for x in bad) if bad else f'이상 없음 (피규어 {len(c)}종)' + (f' · 카드 {sum(len(s.get("c", [])) for s in cd.get("sets", []))}장' if cd else ''))
sys.exit(bool(bad))
