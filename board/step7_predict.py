# -*- coding: utf-8 -*-
"""STEP7 次日预判 —— 给出像样的「次日档位」结论，而不是只给统计量

用法：
  python step7_predict.py 20261201          # 出当日 pred.json
  python step7_predict.py 20261201 --eval   # 附带滚动回测准确率

设计原则：
  1) 只用 t 日及以前的数据预测 t+1，绝不使用未来信息（walk-forward）
  2) 温度口径与 step3_calc 完全一致（六因子加权），保证同一枚数字
  3) 预测以分布给出（p25/p50/p75），不假装能算准单点
"""
import sys, os, csv, json, math, statistics
from common import OUT, from_json, to_json, exists

CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   '..', 'sentiment', 'data', 'market_daily.csv')

# ---------- 温度口径（与 step3_calc.py 逐项对齐） ----------


def norm(v, lo, hi):
    if v is None or hi == lo:
        return 0.0
    return max(0.0, min(1.0, (v - lo) / (hi - lo)))


def temp_of(zt, traded, lb_ratio, zb_rate, adv_ratio, amt, relay_avg):
    # 🚨 2026-12-08 与 step3_calc.py 同步重标，两处区间必须逐项一致，否则历史表
    #    的温度与当日温度不同刻度，KNN 相似态匹配会整体错位。
    f_zt = norm(zt / traded * 100 if traded else 0, 0.3, 2.0)
    f_lb = norm(lb_ratio, 4, 18)
    f_seal = norm(100 - zb_rate, 60, 95)
    f_adv = norm(adv_ratio, 30, 90)
    f_amt = norm(amt / 18000, 0.5, 1.4)
    f_relay = norm(relay_avg, -3, 6)
    return 100 * (0.25 * f_zt + 0.20 * f_lb + 0.15 * f_seal
                  + 0.15 * f_adv + 0.15 * f_amt + 0.10 * f_relay)


def q(vals, p):
    """线性插值分位数（不依赖 numpy）"""
    if not vals:
        return None
    s = sorted(vals)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * p
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    if lo == hi:
        return s[int(k)]
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


# ---------- 历史表 ----------
def load_hist():
    rows = []
    with open(CSV, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            def g(k):
                try:
                    return float(r[k])
                except Exception:
                    return None
            zt, traded, zbr = g('zt'), g('traded'), g('zb_rate')
            l2, l3, l4p = g('l2') or 0, g('l3') or 0, g('l4p') or 0
            adv, amt, relay = g('adv_ratio'), g('amt'), g('relay_ret')
            lb_ratio = (l2 + l3 + l4p) / zt * 100 if zt else 0
            t = temp_of(zt, traded, lb_ratio, (zbr or 0) * 100,
                        (adv or 0) * 100, amt or 0, relay or 0)
            rows.append({
                'date': r['date'], 'zt': zt, 'zb_rate': (zbr or 0) * 100,
                'adv_ratio': (adv or 0) * 100, 'amt': amt,
                'amt_r20': g('amt_r20'), 'zt_ma5': g('zt_ma5'),
                'max_lb': g('max_lb'), 'lb_ratio': lb_ratio,
                'next_zt': g('next_zt'), 'temp': t,
            })
    # 次日温度
    for i in range(len(rows) - 1):
        rows[i]['next_temp'] = rows[i + 1]['temp']
    rows[-1]['next_temp'] = None
    return [r for r in rows if r['zt'] is not None]


FEATS = ['zt', 'zb_rate', 'adv_ratio', 'amt_r20', 'zt_ma5', 'max_lb']


def standardize(train):
    """用训练集中位数与 IQR 做稳健标准化"""
    st = {}
    for k in FEATS:
        vals = [r[k] for r in train if r.get(k) is not None]
        if len(vals) < 30:
            st[k] = (0.0, 1.0)
            continue
        med = statistics.median(vals)
        s = sorted(vals)
        iqr = q(s, 0.75) - q(s, 0.25)
        st[k] = (med, iqr if iqr > 1e-9 else 1.0)
    return st


def knn_predict(cur, train, k=60):
    """KNN 相似态：返回 next_zt / next_temp 的分布统计

    🚨 2026-12-08 改口径（用户定）：涨停家数不再用「今日涨停数 ±35% 窗口」这种
       单因子切法——它只看一个维度，12-07 当日 51 家落在 33至69 档，档内中位仍是
       51 家，次日实际 108 家，直接被市场打穿。改成六因子近邻（涨停、炸板率、
       上涨占比、量能比、5 日均涨停、最高板），方向命中率回测 47.7% → 57.1%。
       区间同步从 p25/p75 展宽到 p15/p85：p25/p75 覆盖只有 50.4%，太窄；
       p15/p85 覆盖 69.5%，中位误差不变（16.6 家），说「区间」才站得住。
    """
    st = standardize(train)
    cand = [r for r in train
            if r['next_zt'] is not None and all(r.get(f) is not None for f in FEATS)]
    if len(cand) < 120:
        return None
    ds = []
    for r in cand:
        d = 0.0
        for f in FEATS:
            m, s = st[f]
            d += (((cur[f] - m) / s) - ((r[f] - m) / s)) ** 2
        ds.append((d, r))
    ds.sort(key=lambda x: x[0])
    nb = [r for _, r in ds[:k]]
    nz = [r['next_zt'] for r in nb]
    nt = [r['next_temp'] for r in nb if r['next_temp'] is not None]
    return {
        'n': len(nb),
        # 对外区间用 p15/p85，内部仍留 p25/p75 供回测对照
        'zt_p15': q(nz, .15), 'zt_p25': q(nz, .25), 'zt_p50': q(nz, .50),
        'zt_p75': q(nz, .75), 'zt_p85': q(nz, .85),
        'temp_p25': q(nt, .25), 'temp_p50': q(nt, .50), 'temp_p75': q(nt, .75),
        'shrink_p': 100.0 * sum(1 for x in nz if x < cur['zt']) / len(nz),
        'up_p': 100.0 * sum(1 for x in nz if x > cur['zt']) / len(nz),
    }


def band_predict(cur, train):
    """旧法（仅作回测对照，页面不再采用）：涨停数落在 ±35% 窗口内的样本取中位"""
    lo, hi = cur['zt'] * 0.65, cur['zt'] * 1.35
    sub = [r for r in train if lo <= r['zt'] <= hi and r['next_zt'] is not None]
    if len(sub) < 30:
        return None
    nz = [r['next_zt'] for r in sub]
    nt = [r['next_temp'] for r in sub if r['next_temp'] is not None]
    return {'n': len(sub), 'zt_p25': q(nz, .25), 'zt_p50': q(nz, .50),
            'zt_p75': q(nz, .75), 'temp_p25': q(nt, .25),
            'temp_p50': q(nt, .50), 'temp_p75': q(nt, .75),
            'shrink_p': 100.0 * sum(1 for x in nz if x < cur['zt']) / len(nz)}


def naive_flat(cur, train):
    """基线：不做预测，直接假设次日等于今日"""
    return {'n': len(train), 'zt_p25': cur['zt'] * .85, 'zt_p50': cur['zt'],
            'zt_p75': cur['zt'] * 1.15}


def naive_uncond(cur, train):
    """基线：无条件历史中位"""
    nz = [r['next_zt'] for r in train if r['next_zt'] is not None]
    if not nz:
        return None
    return {'n': len(nz), 'zt_p25': q(nz, .25), 'zt_p50': q(nz, .50),
            'zt_p75': q(nz, .75)}


MODELS = [('KNN六因子', knn_predict), ('涨停窗口(旧法)', band_predict),
          ('无条件中位', naive_uncond), ('随机游走', naive_flat)]


# ---------- 滚动回测 ----------
def _dir3(v, base, band=0.05):
    """三分类：涨停数相对基准 ±5% 内外判升/平/降"""
    if base <= 0:
        return 'flat'
    r = (v - base) / base
    if r > band:
        return 'up'
    if r < -band:
        return 'down'
    return 'flat'


def evaluate(hist, last_n=750, min_train=300):
    ok = [r for r in hist if r['next_zt'] is not None]
    start = max(min_train, len(ok) - last_n)
    res = {name: {'n': 0, 'cover': 0, 'dir': 0, 'mae': 0.0, 'err_pct': [],
                  'tmae': 0.0, 'tn': 0}
           for name, _ in MODELS}
    for i in range(start, len(ok)):
        cur = ok[i]
        train = ok[:i]
        for name, fn in MODELS:
            p = fn(cur, train)
            if not p:
                continue
            act = cur['next_zt']
            r = res[name]
            r['n'] += 1
            # 区间命中：有 p15/p85 用 p15/p85（新口径），没有就退回 p25/p75
            lo = p.get('zt_p15', p.get('zt_p25'))
            hi = p.get('zt_p85', p.get('zt_p75'))
            if lo <= act <= hi:
                r['cover'] += 1
            # 三分类方向：预测与实际的「升/平/降」是否同档
            if _dir3(p['zt_p50'], cur['zt']) == _dir3(act, cur['zt']):
                r['dir'] += 1
            r['mae'] += abs(p['zt_p50'] - act)
            if act > 1:
                r['err_pct'].append(abs(p['zt_p50'] - act) / act * 100)
            # 温度预测误差
            if p.get('temp_p50') is not None and cur.get('next_temp') is not None:
                r['tmae'] += abs(p['temp_p50'] - cur['next_temp'])
                r['tn'] += 1
    out = {}
    for name, r in res.items():
        if not r['n']:
            continue
        out[name] = {
            '样本': r['n'],
            '区间命中率%': round(100.0 * r['cover'] / r['n'], 1),
            '方向命中率%': round(100.0 * r['dir'] / r['n'], 1),
            '中位绝对误差': round(r['mae'] / r['n'], 1),
            '中位绝对百分比误差%': round(statistics.median(r['err_pct']), 1) if r['err_pct'] else None,
            '温度绝对误差': round(r['tmae'] / r['tn'], 1) if r['tn'] else None,
        }
    return out


# ---------- 档位判定 ----------
def grade(cur_temp, pred_temp, shrink_p):
    d = pred_temp - cur_temp
    if pred_temp < 15:
        g = '超退'
    elif pred_temp < 35:
        g = '退潮'
    elif pred_temp < 55:
        g = '震荡'
    elif pred_temp < 72:
        g = '修复'
    else:
        g = '主升'
    if d <= -8 and g in ('震荡', '修复'):
        g = '退潮'
    return g, d


def pos_advice(g):
    """仓位档跟着「档位」走，不另按预测温度绝对值算。

    🚨 2026-12-08 修：原来按 pred_temp 绝对值给仓位，于是 12-08 出现
       「退潮｜可 5 至 6 成」——温度 61.2 落在修复区间给 5-6 成，
       但同一份预判因当日 72.4→61.2 大幅回落已改判退潮。一句话里两个判断打架。
       现在档位是唯一入口：一档一个仓位，不再有第二套阈值。
    """
    if g == '超退':
        return '不超 2 成，只做减法', '冰点区：反弹是减仓窗口，不是加仓信号'
    if g == '退潮':
        return '不超 3 成，只做减法', '退潮期：等右侧，不做左侧抄底'
    if g == '震荡':
        return '不超 4 成，少动', '震荡区：打板胜率不足，宁可空仓'
    if g == '修复':
        return '可 5 至 6 成，择强', '修复期：主线明确才动手'
    return '可 7 成，跟主线', '主升期：顺势，但防高开必砸'


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else '20261201'
    do_eval = '--eval' in sys.argv
    od = os.path.join(OUT, date)
    M = from_json(os.path.join(od, 'metrics.json'))
    mk = M['market']

    cur = {
        'date': date[:4] + '-' + date[4:6] + '-' + date[6:],
        'zt': float(mk['n_zt']), 'zb_rate': float(mk['zb_rate']),
        'adv_ratio': float(mk['adv_ratio']), 'amt': float(mk['amt_yi']),
        'zt_ma5': None, 'max_lb': float(mk['max_lb']),
        'amt_r20': None, 'temp': float(M['temp']['score']),
    }
    hist = load_hist()
    # 今日的 5 日均涨停与量能比，用历史尾部 + 今日拼接
    recent = [r['zt'] for r in hist[-4:]] + [cur['zt']]
    cur['zt_ma5'] = sum(recent) / len(recent)
    a20 = [r['amt'] for r in hist[-20:] if r['amt']]
    cur['amt_r20'] = cur['amt'] / (sum(a20) / len(a20)) if a20 else 1.0
    # 历史行补 zt_ma5 / amt_r20 缺失
    for i, r in enumerate(hist):
        if r['zt_ma5'] is None:
            seg = [x['zt'] for x in hist[max(0, i - 4):i + 1]]
            r['zt_ma5'] = sum(seg) / len(seg)
        if r['amt_r20'] is None:
            seg = [x['amt'] for x in hist[max(0, i - 19):i + 1] if x['amt']]
            r['amt_r20'] = r['amt'] / (sum(seg) / len(seg)) if seg and r['amt'] else 1.0

    p = knn_predict(cur, hist, k=60)
    if not p:
        print('历史样本不足，无法预判')
        return 1
    g, d = grade(cur['temp'], p['temp_p50'], p['shrink_p'])
    pos, note = pos_advice(g)

    pred = {
        'date': date, 'base_temp': round(cur['temp'], 1),
        'grade': g, 'temp_delta': round(d, 1),
        'method': '六因子近邻（涨停、炸板率、上涨占比、量能比、5日均涨停、最高板）',
        'next_temp': {'p25': round(p['temp_p25'], 1), 'p50': round(p['temp_p50'], 1),
                      'p75': round(p['temp_p75'], 1)},
        # 🚨 区间用 p15/p85（覆盖约 70%），页面与复盘一律读这三个数，不许再取旧档位表
        'next_zt': {'p15': int(round(p['zt_p15'])), 'p50': int(round(p['zt_p50'])),
                    'p85': int(round(p['zt_p85']))},
        'shrink_p': round(p['shrink_p'], 1), 'up_p': round(p['up_p'], 1),
        'neighbors': p['n'], 'position': pos, 'note': note,
        'verdict': '次日预判 %s｜温度 %.1f/100 → 次日 %.1f（%+.1f）｜涨停中位 %d 家（%d 至 %d）｜缩水概率 %.1f%%｜%s'
                   % (g, cur['temp'], p['temp_p50'], d,
                      int(round(p['zt_p50'])),
                      int(round(p['zt_p15'])), int(round(p['zt_p85'])),
                      p['shrink_p'], pos),
    }
    to_json(os.path.join(od, 'pred.json'), pred)
    print('=== %s 次日预判 ===' % date)
    print(pred['verdict'])
    print('邻近样本 %d 日｜次日温度分位 %.1f / %.1f / %.1f｜不易涨概率 %.1f%%'
          % (p['n'], p['temp_p25'], p['temp_p50'], p['temp_p75'], p['up_p']))
    print('理由：%s' % note)

    if do_eval:
        print('\n=== 滚动回测（近 750 交易日，逐日 walk-forward）===')
        ev = evaluate(hist, last_n=750)
        print('%-16s %6s %10s %10s %10s %12s'
              % ('模型', '样本', '区间命中%', '方向命中%', '中位误差', '百分比误差%'))
        for name in ['KNN六因子', '涨停窗口(旧法)', '无条件中位', '随机游走']:
            if name not in ev:
                continue
            e = ev[name]
            print('%-16s %6d %10.1f %10.1f %10.1f %12s'
                  % (name, e['样本'], e['区间命中率%'], e['方向命中率%'],
                     e['中位绝对误差'], e['中位绝对百分比误差%']))
        to_json(os.path.join(od, 'eval.json'), ev)
    return 0


if __name__ == '__main__':
    sys.exit(main())
