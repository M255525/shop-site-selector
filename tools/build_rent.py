# -*- coding: utf-8 -*-
"""實價登錄租賃 → 各行政區一樓店面租金行情（rent_data.js）。
來源：內政部不動產交易實價查詢服務網 不動產租賃實價登錄 按季資料（政府資料開放授權條款第 1 版）
下載：https://plvr.land.moi.gov.tw/DownloadSeason?season=115S3&type=zip&fileName=lvr_landcsv.zip
放在 tools/raw/lvr/<季>/<縣市代碼>_lvr_land_c.csv（a 臺北市 f 新北市 h 桃園市 o 新竹市 j 新竹縣）。
篩選：建物型態含「店面」、租賃層次只有「一層」、單筆、面積 3～300 坪、月租 3 千～200 萬，
排除備註含親友、員工、特殊關係等非一般租賃；編號重複只算一次。"""
import csv, glob, json, os, re, statistics, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CITY = {'a': '臺北市', 'f': '新北市', 'h': '桃園市', 'o': '新竹市', 'j': '新竹縣'}
BAD = re.compile('親友|員工|特殊關係|關係人|二親等|股東|共有人|身分|關係企業|宗教|公益|政府機關')
MIN_N = 8
ids = set(re.findall(r'"id":"([^"]+)"', open(os.path.join(ROOT, 'districts_data.js'), encoding='utf-8').read()))
seen, rows, seasons = set(), {}, set()
for f in sorted(glob.glob(os.path.join(HERE, 'raw', 'lvr', '*', '?_lvr_land_c.csv'))):
    s = os.path.basename(os.path.dirname(f)); seasons.add(s)
    city = CITY[os.path.basename(f)[0]]
    with open(f, encoding='utf-8-sig', newline='') as fh:
        rd = csv.reader(fh); next(rd); next(rd)
        for x in rd:
            if len(x) < 29 or '店面' not in x[11] or x[9] != '一層' or x[8].count('建物') == 0: continue
            if x[28] in seen: continue
            if BAD.search(x[27]): continue
            try: area = float(x[15]) * .3025; rent = float(x[22])
            except ValueError: continue
            try: park = float(x[26] or 0)
            except ValueError: park = 0
            rent -= park
            if not (3 <= area <= 300 and 3000 <= rent <= 2000000): continue
            town = x[0]
            if town == '新竹市':  # 新竹市的鄉鎮市區欄只寫市名，從門牌取區
                m = re.search('(東區|北區|香山區)', x[2]); town = m.group(1) if m else '*'
            did = city + town.replace('台', '臺')
            if did not in ids and town != '*': continue
            seen.add(x[28]); rows.setdefault(did, []).append((rent, area, x[7]))
def q(v, p):
    v = sorted(v); k = (len(v) - 1) * p; i = int(k); return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (k - i)
out = {}
for did, r in rows.items():
    tot = [a for a, _, _ in r]; pp = [a / b for a, b, _ in r]; ar = [b for _, b, _ in r]
    out[did] = {'n': len(r), 'med': round(q(tot, .5) / 1e4, 1), 'p25': round(q(tot, .25) / 1e4, 1), 'p75': round(q(tot, .75) / 1e4, 1),
                'ping': round(q(pp, .5)), 'pp25': round(q(pp, .25)), 'pp75': round(q(pp, .75)), 'area': round(q(ar, .5)),
                'from': min(d for _, _, d in r), 'to': max(d for _, _, d in r)}
# 新竹市多數門牌沒寫區：全市合併算一份，給筆數不足的三個區用（標 pool）
allh = [r for k, r in rows.items() if k.startswith('新竹市')]
if '新竹市*' in out:
    pool = out.pop('新竹市*'); allr = [z for r in allh for z in r]
    pool = {**pool, **{'n': len(allr)}}
    tot = [a for a, _, _ in allr]; pp = [a / b for a, b, _ in allr]; ar = [b for _, b, _ in allr]
    pool.update({'med': round(q(tot, .5) / 1e4, 1), 'p25': round(q(tot, .25) / 1e4, 1), 'p75': round(q(tot, .75) / 1e4, 1),
                 'ping': round(q(pp, .5)), 'pp25': round(q(pp, .25)), 'pp75': round(q(pp, .75)), 'area': round(q(ar, .5)), 'pool': '新竹市'})
    for k in ('新竹市東區', '新竹市北區', '新竹市香山區'):
        if out.get(k, {}).get('n', 0) < MIN_N: out[k] = pool
ss = sorted(seasons)
meta = {'seasons': [ss[0], ss[-1]], 'minN': MIN_N, 'total': len(seen),
        'src': '內政部不動產交易實價查詢服務網・不動產租賃實價登錄（%s～%s 按季資料），政府資料開放授權條款第 1 版' % (ss[0], ss[-1])}
js = ('/* 自動產生：tools/build_rent.py。%s。一樓店面、單筆、排除親友員工等特殊關係；金額為月租（萬元），ping 為每坪月租（元）。 */\n'
      'var SSS_RENT = %s;\nif(typeof module !== \'undefined\') module.exports = SSS_RENT;\n') %(meta['src'], json.dumps({'meta': meta, 'd': out}, ensure_ascii=False, separators=(',', ':')))
open(os.path.join(ROOT, 'rent_data.js'), 'w', encoding='utf-8').write(js)
ok = [k for k, v in out.items() if v['n'] >= MIN_N]
print('筆數', meta['total'], '有資料區', len(out), f'n>={MIN_N}', len(ok), '/', len(ids))
for k in sorted(out, key=lambda k: -out[k]['ping'])[:8] + sorted(out, key=lambda k: out[k]['ping'])[:5]:
    print(k, out[k])
print('不足:', sorted(set(ids) - set(ok)))
