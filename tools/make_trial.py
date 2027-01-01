"""app/ 을 바탕으로 체험판(trial/)을 만든다. trial/ 은 손으로 고치지 않는다.
쓰는 법: python3 tools/make_trial.py"""
import pathlib, shutil
R = pathlib.Path(__file__).resolve().parent.parent
s = (R / 'app/index.html').read_text(encoding='utf-8')
CHANGES = [
    ('<title>棚</title>', '<title>棚 체험판</title>'),
    ("db=await window.claude?.use?.('db');", 'db=null;'),
    ("toast('이 기기에만 저장돼요')", "toast('체험판이라 이 기기에만 저장돼요. 사진 넣기는 빠져 있어요')"),
    ("window.claude.use('assets').then(a=>assets=a);", ''),
]
for old, new in CHANGES:
    if s.count(old) != 1:
        raise SystemExit(f'바꿀 자리를 못 찾았어요(1곳이어야 함): {old}')
    s = s.replace(old, new)
(R / 'trial').mkdir(exist_ok=True)
(R / 'trial/index.html').write_text(s, encoding='utf-8')
shutil.copy(R / 'app/catalog.json', R / 'trial/catalog.json')
if (R / 'app/firebase-config.js').is_file():
    shutil.copy(R / 'app/firebase-config.js', R / 'trial/firebase-config.js')
if (R / 'app/manifest.webmanifest').is_file():
    shutil.copy(R / 'app/manifest.webmanifest', R / 'trial/manifest.webmanifest')
if (R / 'app/cards.json').is_file():
    shutil.copy(R / 'app/cards.json', R / 'trial/cards.json')
if (R / 'app/card-thumbs.json').is_file():
    shutil.copy(R / 'app/card-thumbs.json', R / 'trial/card-thumbs.json')
if (R / 'app/prices.json').is_file():
    shutil.copy(R / 'app/prices.json', R / 'trial/prices.json')
if (R / 'app/market.json').is_file():
    shutil.copy(R / 'app/market.json', R / 'trial/market.json')
if (R / 'app/history.json').is_file():
    shutil.copy(R / 'app/history.json', R / 'trial/history.json')
if (R / 'app/ko_prices.json').is_file():
    shutil.copy(R / 'app/ko_prices.json', R / 'trial/ko_prices.json')
if (R / 'app/card_sales.json').is_file():
    shutil.copy(R / 'app/card_sales.json', R / 'trial/card_sales.json')
if (R / 'app/schedule.json').is_file():
    shutil.copy(R / 'app/schedule.json', R / 'trial/schedule.json')
if (R / 'app/assets').is_dir():
    shutil.copytree(R / 'app/assets', R / 'trial/assets', dirs_exist_ok=True)
print('trial/ 을 만들었어요')
