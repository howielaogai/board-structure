# -*- coding: utf-8 -*-
"""STEP3b 补趋势核心 / 容量核心 / 抱团票 / 历史回测
趋势核心与容量核心必须来自"非涨停"个股，涨停池里找不到，
所以从当日成交额前列的非涨停票里反查 F10 题材标签。
用法: python step3b_trend.py 20261130
"""
import sys, os, json, statistics
from common import CACHE, OUT, from_json, to_json, batch_map, http_get, sec_prefix
from step2_concept import is_theme, FAKE

TOP_AMT = 70          # 取成交额前 N 只非涨停票做候选
TOP_THEME = 5         # 只给前 N 个题材配三层


def fetch_tags(code, market):
    url = ('https://emweb.securities.eastmoney.com/PC_HSF10/CoreConception/PageAjax?code=%s%s'
           % (sec_prefix(code, market), code))
    try:
        d = json.loads(http_get(url, timeout=25))
    except Exception:
        return []
    out = []
    for b in d.get('ssbk') or []:
        if is_theme(b):
            out.append(b['BOARD_NAME'])
    return out


def kline(seq, datalen=30):
    url = ('https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/'
           'CN_MarketData.getKLineData?symbol=%s&scale=240&ma=20&datalen=%d' % (seq, datalen))
    try:
        raw = http_get(url, timeout=15)
        rows = json.loads(raw) if raw and raw.strip() not in ('', 'null') else None
    except Exception:
        return None
    if not rows or len(rows) < 6:
        return None
    cl = [float(r['close']) for r in rows]
    def ma(n):
        return sum(cl[-n:]) / n if len(cl) >= n else None
    return {'close': cl[-1], 'ma5': ma(5), 'ma10': ma(10), 'ma20': ma(20),
            'ma5_prev': sum(cl[-6:-1]) / 5 if len(cl) >= 6 else None}


def tscore(m):
    """趋势分：越靠 5 日线越好，多头排列加分"""
    if not m or not m['ma5'] or not m['ma10']:
        return None
    dist5 = (m['close'] / m['ma5'] - 1) * 100
    bull = bool(m['ma20'] and m['ma5'] > m['ma10'] > m['ma20'])
    sc = 100 - min(50, abs(dist5 - 5) * 2.4) + (8 if bull else -10)
    if m['ma5_prev'] and m['ma5'] < m['ma5_prev']:
        sc -= 6
    return {'score': round(max(0, min(100, sc)), 1), 'dist5': round(dist5, 1),
            'bull': bull, 'ma5': round(m['ma5'], 2), 'ma10': round(m['ma10'], 2),
            'ma20': round(m['ma20'], 2) if m['ma20'] else None}


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else '20261130'
    od = os.path.join(OUT, date)
    M = from_json(os.path.join(od, 'metrics.json'))
    snap = from_json(os.path.join(CACHE, 'snap_%s.json' % date))
    con = from_json(os.path.join(CACHE, 'concept_%s.json' % date))
    pool = from_json(os.path.join(CACHE, 'pool_%s.json' % date))
    zt = {str(x['c']): x for x in pool['zt']['pool']}

    # 候选：成交额前 N 的非涨停票
    cand = [x for x in snap if x['code'] not in zt and x['amt']]
    cand.sort(key=lambda x: -x['amt'])
    cand = cand[:TOP_AMT]

    # 补 F10 标签
    res = batch_map([(x['code'], None) for x in cand],
                    lambda it: (it[0], fetch_tags(it[0], None)), workers=6, label='tag')
    tag_map = {}
    for r in res:
        if r:
            tag_map[r[0]] = r[1]

    # 日K
    seqs = []
    for x in cand:
        c = x['code']
        seqs.append((c, ('sh' if c[0] == '6' else 'sz') + c))
    kres = batch_map(seqs, lambda it: (it[0], kline(it[1])), workers=6, label='kl')
    kk = {r[0]: r[1] for r in kres if r and r[1]}

    themes = M['themes_raw_top'][:TOP_THEME]
    by_name = {}
    for x in cand:
        c = x['code']
        for t in tag_map.get(c) or []:
            by_name.setdefault(t, []).append(c)

    out = []
    for th in themes:
        name = th['name']
        members = by_name.get(name) or []
        # 趋势核心：今日必须红盘、且不能已接近涨停（那是龙头属性），再比趋势分
        trend = None
        best = -1
        for c in members:
            row = next((y for y in cand if y['code'] == c), None)
            if not row:
                continue
            pct = row['pct'] or 0
            if pct <= 0 or pct >= 7.5:
                continue
            s = tscore(kk.get(c))
            if s and s['bull'] and s['score'] > best:
                best = s['score']
                trend = dict(s, code=c, name=row['name'])
        cap = None
        if members:
            c = max(members, key=lambda x: next((y['amt'] for y in cand if y['code'] == x), 0))
            row = next((y for y in cand if y['code'] == c), None)
            if row:
                cap = {'code': c, 'name': row['name'], 'pct': row['pct'],
                       'amt_yi': round(row['amt'] / 1e8, 1), 'turn': row['turn']}
        # 龙头：取自涨停池
        leader = None
        lc = th.get('leader')
        if lc and lc in zt:
            z = zt[lc]
            leader = {'code': lc, 'name': z['n'], 'pct': round(z['zdp'], 2),
                      'lbc': z.get('lbc'), 'fund_yi': round((z.get('fund') or 0) / 1e8, 2),
                      'ind': z.get('hybk')}
        out.append({'theme': name, 'score': th['score'], 'n': th['n'],
                    'max_lb': th['max_lb'], 'lb_cnt': th['lb_cnt'],
                    'leader': leader, 'trend': trend, 'cap': cap})

    # 抱团票：封单额前列，带距 5 日线
    hug = sorted(zt.values(), key=lambda x: -(x.get('fund') or 0))[:8]
    hseq = [(str(x['c']), ('sh' if str(x['c'])[0] == '6' else 'sz') + str(x['c'])) for x in hug]
    hres = batch_map(hseq, lambda it: (it[0], kline(it[1])), workers=5, label='hug')
    hk = {r[0]: r[1] for r in hres if r and r[1]}
    hout = []
    for x in hug:
        c = str(x['c'])
        s = tscore(hk.get(c))
        dist5 = s['dist5'] if s else None
        if dist5 is None:
            state = '数据缺'
        elif dist5 > 15:
            state = '位置过热'
        elif dist5 > 8:
            state = '位置偏热'
        else:
            state = '封板观察'
        hout.append({'code': c, 'name': x['n'], 'pct': round(x['zdp'], 2),
                     'lbc': x.get('lbc'), 'fund_yi': round((x.get('fund') or 0) / 1e8, 2),
                     'dist5': dist5, 'state': state, 'ind': x.get('hybk'),
                     'turn': round(x.get('hs') or 0, 2)})

    M['themes_picks'] = out
    M['hug'] = hout
    M['cand_tagged'] = len(tag_map)
    to_json(os.path.join(od, 'metrics.json'), M)

    print('=== 题材三层（前 %d）===' % TOP_THEME)
    for t in out:
        ld = t['leader']
        tr = t['trend']
        cp = t['cap']
        print('%-12s %5.1f分 涨停%2d 最高%d板' % (t['theme'], t['score'], t['n'], t['max_lb']))
        print('   龙头   %s %s %+.2f%% %s板 封单%.2f亿' % (
            ld['code'], ld['name'], ld['pct'], ld['lbc'], ld['fund_yi']) if ld else '   龙头  -')
        print('   趋势   %s %s %+.2f%% 趋势%.1f分 距5日线%s%% 多头%s' % (
            tr['code'], tr['name'], next((x['pct'] for x in cand if x['code'] == tr['code']), 0),
            tr['score'], tr['dist5'], tr['bull']) if tr else '   趋势  -')
        print('   容量   %s %s %+.2f%% %.1f亿' % (
            cp['code'], cp['name'], cp['pct'], cp['amt_yi']) if cp else '   容量  -')
    print()
    print('=== 抱团票（封单前 8）===')
    for h in hout:
        print('  %s %-6s %+5.2f%% %s板 封单%5.2f亿 距5日线%s%% [%s]' % (
            h['code'], h['name'], h['pct'], h['lbc'], h['fund_yi'],
            h['dist5'], h['state']))


if __name__ == '__main__':
    main()
