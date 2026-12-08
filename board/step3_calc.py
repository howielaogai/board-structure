# -*- coding: utf-8 -*-
"""STEP3 计算全部看板指标
用法: python step3_calc.py 20261130 [prev_date]
输出: out/YYYYMMDD/metrics.json
"""
import sys, os, json, statistics, collections, datetime
from common import CACHE, OUT, from_json, to_json, batch_map, http_get, exists

# ---------- 日K / 均线 ----------
def kline_ma(sina_code, datalen=30):
    url = ('https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/'
           'CN_MarketData.getKLineData?symbol=%s&scale=240&ma=20&datalen=%d'
           % (sina_code, datalen))
    try:
        raw = http_get(url, timeout=15)
        if not raw.strip() or raw.strip() == 'null':
            return None
        rows = json.loads(raw)
    except Exception:
        return None
    if not rows or len(rows) < 6:
        return None
    cl = [float(r['close']) for r in rows]
    def ma(n):
        return sum(cl[-n:]) / n if len(cl) >= n else None
    ma5, ma10, ma20 = ma(5), ma(10), ma(20)
    ma5_prev = sum(cl[-6:-1]) / 5 if len(cl) >= 6 else None
    ma5_up = (ma5 is not None and ma5_prev is not None and ma5 > ma5_prev)
    ret = (cl[-1] / cl[-2] - 1) * 100 if len(cl) >= 2 else 0
    return {'close': cl[-1], 'ma5': ma5, 'ma10': ma10, 'ma20': ma20,
            'ma5_up': ma5_up, 'closes': cl[-10:]}


def sina_code(code, market=None):
    code = str(code).zfill(6)
    if market == 1 or code[0] == '6':
        return 'sh' + code
    return 'sz' + code


# ---------- 归一化工具 ----------
def norm(v, lo, hi):
    if v is None:
        return 0.0
    if hi == lo:
        return 0.0
    x = (v - lo) / (hi - lo)
    return max(0.0, min(1.0, x))


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else '20261130'
    prev = sys.argv[2] if len(sys.argv) > 2 else '20261127'

    pool = from_json(os.path.join(CACHE, 'pool_%s.json' % date))
    snap = from_json(os.path.join(CACHE, 'snap_%s.json' % date))
    con = from_json(os.path.join(CACHE, 'concept_%s.json' % date))
    pool_p = from_json(os.path.join(CACHE, 'pool_%s.json' % prev))

    zt = {str(x['c']): x for x in pool['zt']['pool']}
    zb = {str(x['c']): x for x in pool['zb']['pool']}
    snap_map = {x['code']: x for x in snap}
    prev_zt = {str(x['c']): x for x in pool_p['zt']['pool']}

    n_zt = len(zt)
    n_zb = len(zb)
    n_total = len(snap)
    up = sum(1 for x in snap if (x['pct'] or 0) > 0)
    amt_all = sum(x['amt'] or 0 for x in snap)
    lb_cnt = sum(1 for x in zt.values() if (x.get('lbc') or 0) >= 2)
    max_lb = max((x.get('lbc') or 0) for x in zt.values()) if zt else 0
    zb_rate = n_zb / (n_zt + n_zb) * 100 if (n_zt + n_zb) else 0
    lb_ratio = lb_cnt / n_zt * 100 if n_zt else 0
    adv_ratio = up / n_total * 100 if n_total else 0

    # 昨涨停股今日表现
    prev_ret = []
    for c in prev_zt:
        s = snap_map.get(c)
        if s and s['pct'] is not None:
            prev_ret.append(s['pct'])
    relay_avg = statistics.mean(prev_ret) if prev_ret else 0
    relay_win = sum(1 for x in prev_ret if x > 0) / len(prev_ret) * 100 if prev_ret else 0

    # 连板晋级率：今日连板数 / 昨日涨停数
    promote = lb_cnt / len(prev_zt) * 100 if prev_zt else 0

    # ---------- 题材聚合（一只票可归多题材） ----------
    th_all = collections.defaultdict(list)
    th_main = collections.defaultdict(list)
    for code, v in con.items():
        if code not in zt:
            continue
        for t in v.get('tags') or []:
            th_all[t['name']].append(code)
        if v.get('main'):
            th_main[v['main']].append(code)

    def theme_stat(codes):
        codes = [c for c in codes if c in zt]
        if not codes:
            return None
        lbs = [zt[c].get('lbc') or 0 for c in codes]
        funds = [zt[c].get('fund') or 0 for c in codes]
        amts = [zt[c].get('amount') or 0 for c in codes]
        top = max(codes, key=lambda c: ((zt[c].get('lbc') or 0), (zt[c].get('fund') or 0)))
        return {
            'n': len(codes), 'max_lb': max(lbs), 'lb_cnt': sum(1 for x in lbs if x >= 2),
            'fund_sum': sum(funds), 'amt_sum': sum(amts),
            'leader': top,
            'codes': codes,
        }

    themes = []
    for name, codes in th_all.items():
        if len(codes) < 3:
            continue
        st = theme_stat(codes)
        if not st:
            continue
        # 题材分：封板数(40) + 高度(25) + 连板占比(20) + 封单(15)
        score = (norm(st['n'], 3, 60) * 40
                 + norm(st['max_lb'], 1, 6) * 25
                 + norm(st['lb_cnt'] / st['n'], 0, 0.9) * 20
                 + norm(st['fund_sum'] / 1e8, 1, 60) * 15)
        st['name'] = name
        st['score'] = round(score, 1)
        themes.append(st)
    themes.sort(key=lambda x: -x['score'])

    # ---------- 龙头 / 趋势核心 / 容量核心 ----------
    top_themes = themes[:6]
    cand = set()
    for t in top_themes:
        cand.update(t['codes'])
    # 抱团票候选：封单额前 15
    hug = sorted(zt.values(), key=lambda x: -(x.get('fund') or 0))[:15]
    for x in hug:
        cand.add(str(x['c']))

    ma_map = {}
    seqs = [(c, zt[c].get('m') if c in zt else None) for c in cand]
    res = batch_map(seqs, lambda it: (it[0], kline_ma(sina_code(it[0], it[1]))),
                    workers=6, label='kline')
    for r in res:
        if r and r[1]:
            ma_map[r[0]] = r[1]

    def trend_score(c):
        m = ma_map.get(c)
        if not m or not m['ma5'] or not m['ma10']:
            return None
        px = m['close']
        dist5 = (px / m['ma5'] - 1) * 100
        bull = 1 if (m['ma10'] and m['ma5'] > m['ma10'] and m['ma20'] and m['ma10'] > m['ma20']) else 0
        sc = 100 - min(45, abs(dist5 - 6) * 2.2) - (0 if bull else 12) + (5 if m['ma5_up'] else 0)
        return {'score': round(max(0, min(100, sc)), 1), 'dist5': round(dist5, 1),
                'bull': bull, 'ma5': round(m['ma5'], 2), 'ma10': round(m['ma10'], 2),
                'ma20': round(m['ma20'], 2) if m['ma20'] else None}

    def pick_three(t):
        codes = t['codes']
        # 龙头 = 连板最高，其次封单最大
        leader = max(codes, key=lambda c: ((zt[c].get('lbc') or 0), (zt[c].get('fund') or 0)))
        # 容量核心 = 该题材成交额最大（含涨停股）
        cap = max(codes, key=lambda c: (zt[c].get('amount') or 0))
        # 趋势核心 = 非涨停 + 多头 + 趋势分最高
        trend = None
        best = -1
        for c in codes:
            if (zt[c].get('lbc') or 0) > 0:
                continue
        # 说明：涨停池里都是涨停股，趋势核心需从概念成分股里找，详见 step3b
        return {'leader': leader, 'cap': cap, 'trend': trend}

    picks = {}
    for t in top_themes:
        picks[t['name']] = pick_three(t)

    # ---------- 温度 ----------
    # 🚨 2026-12-08 重标：原区间把手盘架空了。
    #   旧：涨停占比 norm(2,6) —— 2% 等于 111 家涨停才算及格，108 家直接 0 分；
    #       连板占比 norm(30,70) —— A 股多数日子 10% 至 20%，该因子常年恒 0。
    #   两项合计 45% 权重长期归零，温度天花板只有 50 出头，档位表 70/85 永远打不到。
    #   新区间按真实分布定，使 0 至 100 的下半段到上半段都能走到。
    f_zt = norm(n_zt / n_total * 100 if n_total else 0, 0.3, 2.0)
    f_lb = norm(lb_ratio, 4, 18)
    f_seal = norm(100 - zb_rate, 60, 95)
    f_adv = norm(adv_ratio, 30, 90)
    f_amt = norm(amt_all / 1e8 / 18000, 0.5, 1.4)
    f_relay = norm(relay_avg, -3, 6)
    temp = 100 * (0.25 * f_zt + 0.20 * f_lb + 0.15 * f_seal
                  + 0.15 * f_adv + 0.15 * f_amt + 0.10 * f_relay)

    metrics = {
        'date': date, 'prev': prev,
        # 数据生成时点：CI 里每次真跑脚本才会更新，用来判断页面是不是新鲜的
        'generated_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'market': {
            'n_total': n_total, 'n_zt': n_zt, 'n_zb': n_zb, 'lb_cnt': lb_cnt,
            'max_lb': max_lb, 'zb_rate': round(zb_rate, 1), 'lb_ratio': round(lb_ratio, 1),
            'adv_ratio': round(adv_ratio, 1), 'up': up,
            'amt_yi': round(amt_all / 1e8, 0),
            'promote': round(promote, 1),
        },
        'prev_zt_perf': {
            'n': len(prev_ret), 'avg': round(relay_avg, 2), 'win': round(relay_win, 1),
        },
        'temp': {'score': round(temp, 1),
                 'parts': {'zt': round(f_zt, 2), 'lb': round(f_lb, 2), 'seal': round(f_seal, 2),
                           'adv': round(f_adv, 2), 'amt': round(f_amt, 2), 'relay': round(f_relay, 2)}},
        'themes_raw_top': [{'name': t['name'], 'n': t['n'], 'max_lb': t['max_lb'],
                            'lb_cnt': t['lb_cnt'], 'score': t['score'],
                            'leader': t['leader']} for t in themes[:15]],
        'themes_main_top': [{'name': k, 'n': len(v)} for k, v in
                            sorted(th_main.items(), key=lambda kv: -len(kv[1]))[:15]],
        'picks': picks,
        'ma': ma_map,
        'trend_scores': {c: trend_score(c) for c in ma_map},
    }
    od = os.path.join(OUT, date)
    os.makedirs(od, exist_ok=True)
    to_json(os.path.join(od, 'metrics.json'), metrics)

    print('=== %s 盘面结构 ===' % date)
    print('涨停 %d | 炸板 %d | 炸板率 %.1f%% | 连板 %d | 最高 %d 板 | 连板占比 %.1f%%'
          % (n_zt, n_zb, zb_rate, lb_cnt, max_lb, lb_ratio))
    print('上涨 %d/%d (%.1f%%) | 成交 %.0f 亿 | 连板晋级 %.1f%%'
          % (up, n_total, adv_ratio, amt_all / 1e8, promote))
    print('昨涨停 %d 只 今日均幅 %+.2f%% | 上涨占比 %.1f%%'
          % (len(prev_ret), relay_avg, relay_win))
    print('温度 %.1f / 100' % temp)
    print('题材 TOP8（按综合分）:')
    for t in themes[:8]:
        print('   %-14s %5.1f 分 | 涨停 %2d | 最高 %d 板 | 连板 %2d'
              % (t['name'], t['score'], t['n'], t['max_lb'], t['lb_cnt']))


if __name__ == '__main__':
    main()
