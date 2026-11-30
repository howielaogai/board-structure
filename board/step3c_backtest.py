# -*- coding: utf-8 -*-
"""STEP3c 历史同状态回测：现在这种盘面，历史上次日发生了什么
用法: python step3c_backtest.py 20261130
"""
import sys, os, csv, statistics
from common import OUT, from_json, to_json

CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   '..', 'sentiment', 'data', 'market_daily.csv')


def load():
    rows = []
    with open(CSV, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            def g(k):
                v = r.get(k)
                try:
                    return float(v)
                except Exception:
                    return None
            rows.append({
                'date': r['date'], 'zt': g('zt'), 'zb_rate': g('zb_rate'),
                'max_lb': g('max_lb'), 'next_zt': g('next_zt'),
                'next_relay_ret': g('next_relay_ret'),
                'amt_r20': g('amt_r20'), 'diffusion': g('diffusion'),
            })
    return rows


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else '20261130'
    od = os.path.join(OUT, date)
    M = from_json(os.path.join(od, 'metrics.json'))
    cur_zt = M['market']['n_zt']
    cur_zb = M['market']['zb_rate']

    rows = [r for r in load() if r['zt'] is not None and r['next_zt'] is not None]
    lo, hi = cur_zt * 0.65, cur_zt * 1.35

    def pick(window_rows, label):
        sim = [r for r in window_rows if lo <= r['zt'] <= hi]
        if len(sim) < 5:
            return None
        nxt = [r['next_zt'] for r in sim]
        chg = [(r['next_zt'] / r['zt'] - 1) * 100 for r in sim]
        shrink = sum(1 for c in chg if c < 0) / len(chg) * 100
        rr = [r['next_relay_ret'] for r in sim if r['next_relay_ret'] is not None]
        return {
            'label': label, 'n': len(sim),
            'next_zt_median': statistics.median(nxt),
            'next_zt_mean': round(statistics.mean(nxt), 1),
            'chg_median': round(statistics.median(chg), 1),
            'shrink_ratio': round(shrink, 1),
            'relay_ret_median': round(statistics.median(rr), 2) if rr else None,
            'sample_dates': [r['date'] for r in sim[-5:]],
        }

    r_all = pick(rows, '全历史 2016 起')
    recent = [r for r in rows if r['date'] >= '2023-01-01']
    r_3y = pick(recent, '近三年 2023 起')

    out = {
        'cur': {'zt': cur_zt, 'zb_rate': cur_zb, 'band': [round(lo), round(hi)]},
        'all': r_all, 'recent3y': r_3y,
    }
    M['backtest'] = out
    to_json(os.path.join(od, 'metrics.json'), M)

    print('当前涨停 %d｜相似日区间 %d 至 %d' % (cur_zt, lo, hi))
    for k in ('all', 'recent3y'):
        v = out[k]
        if not v:
            print(k, '样本不足')
            continue
        print('%s：样本 %d 日 ｜ 次日涨停中位 %.0f 家 ｜ 中位变化 %+.1f%% ｜ 缩水占比 %.1f%% ｜ 接力收益中位 %s%%'
              % (v['label'], v['n'], v['next_zt_median'], v['chg_median'],
                 v['shrink_ratio'], v['relay_ret_median']))


if __name__ == '__main__':
    main()
