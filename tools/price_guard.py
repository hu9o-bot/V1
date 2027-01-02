#!/usr/bin/env python3
"""시세 자동 병합 판정.

  python3 tools/price_guard.py            origin/main 과 비교해 판정만
  python3 tools/price_guard.py --drop     보류 항목을 이전 값으로 되돌리고 나머지만 남김

끝값: 0 = 자동 병합 가능 · 2 = 보류 항목 있음 · 1 = 시세 파일이 아닌 변경이나 형식 오류(자동 병합 금지)

보류 기준
  - 가운데 값이 30% 넘게 바뀜            - 거래 1건 · "오래된 거래" · 마지막 거래가 180일 이전
  - 이전 값이 없는 새 항목(박스·피규어)  - 새 카드 실거래인데 상품번호 2개 미만
  - 카드샵 판매가와 4배 넘게 차이        - 최고가가 최저가의 3배 초과 · 있던 항목이 사라짐
확인이 끝난 값은 tools/price_ok.json 에 {"항목": 값} 으로 적는다. 클부장만 고친다.
(tools/ 변경은 시세 파일이 아니라서 자동 병합으로는 올라갈 수 없다)
"""
import datetime, json, re, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
args = [a for a in sys.argv[1:] if not a.startswith('--')]
DROP = '--drop' in sys.argv
BASE = args[0] if args else 'origin/main'
NAMES = ('prices.json', 'card_sales.json', 'ko_prices.json')
ALLOW = {f'{d}/{n}' for d in ('app', 'trial') for n in NAMES}
LIMIT, OLD = 0.30, 180
TODAY = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()
err, hold = [], {n: {} for n in NAMES}


def git(*a):
    return subprocess.run(['git', *a], cwd=R, capture_output=True, text=True, check=True).stdout


def old(n): return json.loads(git('show', f'{MB}:app/{n}'))


def day(s):
    try: return datetime.date.fromisoformat(str(s))
    except ValueError: return None


def num(x): return isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0


try: MB = git('merge-base', BASE, 'HEAD').strip()
except subprocess.CalledProcessError as e: sys.exit('오류: 기준 브랜치를 찾지 못했어요: ' + e.stderr.strip())
files = {x for x in (git('-c', 'core.quotePath=false', 'diff', '--name-only', '--no-renames', MB) + git('-c', 'core.quotePath=false', 'ls-files', '--others', '--exclude-standard')).splitlines() if x}
for f in sorted(files - ALLOW): err.append(f'시세 파일이 아닌 변경이 있어요: {f}')
okp = R / 'tools/price_ok.json'
# 승인 목록은 main 에 있는 것만 인정 (같은 PR 안에서 스스로 승인하지 못하게)
try: OK = json.loads(git('show', f'{MB}:tools/price_ok.json'))
except (subprocess.CalledProcessError, ValueError): OK = {}
new, changed = {}, 0
shop = {x['id']: x.get('y') for st in json.loads((R / 'app/cards.json').read_text(encoding='utf-8')).get('sets', []) for x in st.get('c', [])}


def sig(n, v): return [v[1], v[2]] if n == 'prices.json' else v.get('median_jpy') if n == 'card_sales.json' else v.get('price')


def mid(n, v): return (v[1] + v[2]) / 2 if n == 'prices.json' else sig(n, v)


def judge(n, k, v, o):
    """보류 이유 목록. 형식이 틀리면 err 에 넣는다"""
    why = []
    if n == 'prices.json':
        if not (isinstance(v, list) and len(v) in (3, 4) and num(v[1]) and num(v[2]) and v[1] <= v[2]): err.append(f'{n} {k} 형식이 이상해요: {v}'); return why
        d, lab = day(v[0]), str(v[3]) if len(v) > 3 else ''
        if o is None: why.append('새 항목')
        if v[2] > v[1] * 3: why.append('최고가가 최저가의 3배 초과')
        if re.search(r'(?<!\d)1건|오래된', lab): why.append(lab)
    else:
        if not (isinstance(v, dict) and num(sig(n, v)) and isinstance(v.get('count'), int) and v['count'] > 0): err.append(f'{n} {k} 형식이 이상해요: {v}'); return why
        if v['count'] == 1: why.append('거래 1건')
        if re.search(r'오래된|반년', str(v.get('note') or '')): why.append('오래된 거래')
        if n == 'card_sales.json':
            d = day(v.get('checked_at'))
            if len(v.get('item_ids') or []) < 2 and (o is None or sig(n, o) != sig(n, v)): why.append('상품번호 2개 미만')
            y = shop.get(k)
            if num(y) and not 0.25 <= sig(n, v) / y <= 4: why.append(f'카드샵 판매가 ¥{y:,}와 4배 넘게 차이')
        else:
            d = day(v.get('date'))
            if d and (TODAY - d).days > OLD: why.append('마지막 거래가 180일 이전'); d = TODAY
            if o and v['count'] < o.get('count', 0): why.append('누적 거래 수가 줄었음')
    if d is None: err.append(f'{n} {k} 날짜 형식이 이상해요')
    elif d > TODAY: err.append(f'{n} {k} 날짜가 미래예요: {d}')
    if o is not None and mid(n, o):
        c = mid(n, v) / mid(n, o) - 1
        if abs(c) > LIMIT: why.append(f'{c * 100:+.0f}% 변동')
    return why


for n in NAMES:
    try: new[n] = json.loads((R / 'app' / n).read_text(encoding='utf-8'))
    except Exception as e: err.append(f'app/{n} 을 읽지 못해요: {e}'); continue
    a, b = old(n)['items'], new[n].get('items')
    if not isinstance(b, dict): err.append(f'app/{n} items 가 없어요'); continue
    for k in a:
        if k not in b: hold[n][k] = ['있던 항목이 사라짐']; changed += 1
    for k, v in b.items():
        if a.get(k) == v: continue
        changed += 1
        why = judge(n, k, v, a.get(k))
        if why and OK.get(k) != sig(n, v): hold[n][k] = why
    if (R / 'trial' / n).read_bytes() != (R / 'app' / n).read_bytes(): err.append(f'trial/{n} 이 app/{n} 과 달라요 (make_trial.py 를 실행해 주세요)')

if err:
    print('\n'.join('오류: ' + x for x in err)); print('판정: 자동 병합 금지'); sys.exit(1)
nh = sum(map(len, hold.values()))
for n in NAMES:
    for k, w in hold[n].items(): print(f'보류: {n} {k} · ' + ' · '.join(w))
if nh and DROP:
    for n in NAMES:
        if not hold[n]: continue
        raw, a, b = (R / 'app' / n).read_text(encoding='utf-8'), old(n)['items'], new[n]['items']
        for k in hold[n]:
            if k in a: b[k] = a[k]
            else: b.pop(k, None)
        out = json.dumps(new[n], ensure_ascii=False, **({'separators': (',', ':')} if n == 'prices.json' else {'indent': 1})) + ('\n' if raw.endswith('\n') else '')
        for d in ('app', 'trial'): (R / d / n).write_text(out, encoding='utf-8')
    print(f'판정: 보류 {nh}개를 이전 값으로 되돌렸어요. 나머지 {changed - nh}개는 다시 검사한 뒤 병합하세요'); sys.exit(0 if changed > nh else 2)
print(f'판정: 바뀐 항목 {changed}개 · 보류 {nh}개' + ('' if nh else ' · 자동 병합 가능'))
sys.exit(2 if nh else 0)
