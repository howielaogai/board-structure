# -*- coding: utf-8 -*-
"""六步盘面检查（Kevin 短线体系落地版）

顺序固定，不可调换：大盘 → 涨跌家数 → 连板高度 → 周期定位 → 板块位置 → 次日推演。
前五步只做过滤，第六步才推到明天。所有判断都由当日真实数字按显式规则算出，
不使用任何主观估计；取不到的数字一律标「未取到」，绝不猜测。

输出 out/<YYYYMMDD>/sixstep.json，供 build_site 渲染。
"""
import json
import os
import sys
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')

IDX_CODE = [('sh000001', '上证'), ('sz399001', '深成'),
            ('sz399006', '创指'), ('sh000688', '科创50')]

TONE_GOOD, TONE_MID, TONE_WARN, TONE_BAD = 'good', 'mid', 'warn', 'bad'


def fetch_index(timeout=12):
    """腾讯行情：一次取四个指数。失败返回 {}，绝不编数字。"""
    url = 'https://qt.gtimg.cn/q=' + ','.join(c for c, _ in IDX_CODE)
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        raw = urllib.request.urlopen(req, timeout=timeout).read().decode('gbk', 'ignore')
    except Exception as e:
        print('[idx] 抓取失败：%s' % e)
        return {}
    res = {}
    for line in raw.split(';'):
        line = line.strip()
        if not line or '=' not in line:
            continue
        key, val = line.split('=', 1)
        code = key.replace('v_', '').strip()
        p = val.strip().strip('"').split('~')
        if len(p) < 40:
            continue
        try:
            res[code] = {'name': p[1], 'price': float(p[3]),
                         'pct': float(p[32]), 't': p[30]}
        except Exception:
            continue
    return res


def pct_band(v, bands, default=(TONE_MID, '中性')):
    """bands = [(下限, tone, 标签), ...] 从高到低，取第一个 v>=下限 的档。"""
    for lo, tone, label in bands:
        if v >= lo:
            return tone, label
    return default


def step1_index(idx, amt_yi, prev_amt, d):
    if not idx.get('sz399006'):
        return {'no': 1, 'k': '大盘', 'v': '指数未取到', 'j': '未知',
                'tone': TONE_MID, 'note': '行情接口无返回，不做判断'}
    cyb = idx['sz399006']
    # 🚨 指数是实时值，看板数据是某天收盘值。两者不同日时禁止拼接，否则会串日期。
    t = cyb.get('t', '')
    tdate = t[:8] if len(t) >= 8 else ''
    if tdate and tdate != d:
        return {'no': 1, 'k': '大盘', 'v': '指数 %s-%s %s:%s 实时' % (
            tdate[4:6], tdate[6:8], t[8:10], t[10:12]),
                'j': '与看板不同日', 'tone': TONE_MID,
                'note': '看板是 %s-%s 收盘数据，指数是实时值，两者不同日，此处不做判断' % (
                    d[4:6], d[6:8])}
    tone, label = pct_band(cyb['pct'], [
        (2.0, TONE_GOOD, '强势反攻'), (1.0, TONE_GOOD, '偏强'),
        (0.0, TONE_MID, '弱修复'), (-1.0, TONE_WARN, '偏弱'),
        (-99, TONE_BAD, '走弱')])
    parts = ['创指 %+.2f%%' % cyb['pct']]
    if idx.get('sh000001'):
        parts.append('上证 %+.2f%%' % idx['sh000001']['pct'])
    if idx.get('sh000688'):
        parts.append('科创50 %+.2f%%' % idx['sh000688']['pct'])
    note = ''
    if amt_yi and prev_amt:
        r = amt_yi / prev_amt
        note = '两市成交 %.2f 万亿，较前日%s %.0f%%' % (
            amt_yi / 1e4, '放量' if r >= 1 else '缩量', abs(r - 1) * 100)
    elif amt_yi:
        note = '两市成交 %.2f 万亿' % (amt_yi / 1e4)
    return {'no': 1, 'k': '大盘', 'v': ' · '.join(parts), 'j': label,
            'tone': tone, 'note': note}


def step2_breadth(m):
    up, tot = m.get('up', 0), m.get('n_total', 0)
    if not tot:
        return {'no': 2, 'k': '涨跌家数', 'v': '未取到', 'j': '未知',
                'tone': TONE_MID, 'note': ''}
    ratio = up / tot * 100
    rest = tot - up
    tone, label = pct_band(ratio, [
        (70, TONE_GOOD, '全面普涨'), (55, TONE_GOOD, '多数上涨'),
        (45, TONE_MID, '涨跌分化'), (30, TONE_WARN, '多数下跌'),
        (-1, TONE_BAD, '普跌')])
    return {'no': 2, 'k': '涨跌家数', 'v': '涨 %d · 其余 %d' % (up, rest),
            'j': label, 'tone': tone,
            'note': '上涨占比 %.1f%%（共 %d 只，其余含下跌与平盘）' % (ratio, tot)}


def step3_height(m):
    hl, lb, zt = m.get('max_lb', 0), m.get('lb_cnt', 0), m.get('n_zt', 0)
    tone, label = pct_band(hl, [
        (6, TONE_GOOD, '高度充足'), (4, TONE_MID, '高度中等'),
        (3, TONE_WARN, '高度偏低'), (-1, TONE_BAD, '冰点')])
    share = (lb / zt * 100) if zt else 0
    return {'no': 3, 'k': '连板高度', 'v': '最高 %d 板 · 连板 %d 家' % (hl, lb),
            'j': label, 'tone': tone,
            'note': '连板占涨停 %.1f%%，涨停 %d 家' % (share, zt)}


def step4_cycle(m, prev_zt):
    """周期定位：四项指标打正负分，冲突时自然落到「分歧」。"""
    zb = m.get('zb_rate', 0)
    promote = m.get('promote', 0)
    avg = (prev_zt or {}).get('avg', 0)
    hl = m.get('max_lb', 0)
    score, why = 0, []
    if zb < 35:
        score += 1
        why.append('炸板率 %.1f%% 偏低' % zb)
    elif zb < 45:
        why.append('炸板率 %.1f%% 中性' % zb)
    elif zb < 55:
        score -= 1
        why.append('炸板率 %.1f%% 偏高' % zb)
    else:
        score -= 2
        why.append('炸板率 %.1f%% 很高' % zb)
    if promote >= 30:
        score += 2
        why.append('晋级率 %.1f%% 强' % promote)
    elif promote >= 20:
        score += 1
        why.append('晋级率 %.1f%% 尚可' % promote)
    elif promote < 10:
        score -= 1
        why.append('晋级率 %.1f%% 很弱' % promote)
    else:
        why.append('晋级率 %.1f%% 一般' % promote)
    if avg > 2:
        score += 2
        why.append('昨涨停今均 %+.2f%% 有钱赚' % avg)
    elif avg > 0:
        score += 1
        why.append('昨涨停今均 %+.2f%%' % avg)
    elif avg > -2:
        score -= 1
        why.append('昨涨停今均 %+.2f%% 转亏' % avg)
    else:
        score -= 2
        why.append('昨涨停今均 %+.2f%% 亏钱' % avg)
    if hl >= 6:
        score += 1
    elif hl <= 3:
        score -= 1

    if score >= 4:
        tone, label = TONE_GOOD, '主升发酵'
    elif score >= 2:
        tone, label = TONE_GOOD, '修复偏强'
    elif score >= 0:
        tone, label = TONE_MID, '分歧'
    elif score >= -2:
        tone, label = TONE_WARN, '退潮初期'
    else:
        tone, label = TONE_BAD, '退潮'
    # 盘面结构那张六格卡已并入六步（2026-12-08）：炸板家数在这里交代，别只剩一个比率。
    return {'no': 4, 'k': '周期定位', 'v': '评分 %+d · 炸板 %d 家/%.1f%% · 晋级 %.1f%%' % (
        score, m.get('n_zb', 0), zb, promote), 'j': label,
            'tone': tone, 'note': '；'.join(why)}


def step5_sector(m, themes):
    if not themes:
        return {'no': 5, 'k': '板块位置', 'v': '无板块数据', 'j': '未知',
                'tone': TONE_MID, 'note': ''}
    top = themes[0]
    n, hl = top.get('n', 0), top.get('max_lb', 0)
    if n >= 8 and hl >= 3:
        tone, label = TONE_GOOD, '主线在发酵'
    elif n >= 5 and hl >= 3:
        tone, label = TONE_MID, '局部有主线'
    elif n >= 5:
        tone, label = TONE_MID, '首板扩散未成势'
    else:
        tone, label = TONE_WARN, '无主线·轮动'
    names = '、'.join('%s(%d家)' % (t['name'], t['n']) for t in themes[:3])
    return {'no': 5, 'k': '板块位置', 'v': '%s %d 家 · 最高 %d 板' % (
        top['name'], n, hl), 'j': label, 'tone': tone,
            'note': '前三位：' + names}


def step6_tomorrow(m, bt, pred=None):
    """次日推演：口径＝step7_predict 的六因子近邻（pred.json）。

    🚨 2026-12-08 换口径（用户定）：原来读 backtest 的「同档位中位」——单因子切法，
       12-07 当日 51 家落在 33至69 档、档内中位 51 家，次日实际 108 家，直接打穿。
       现在与「预测复盘」「竞价页·昨日预测」共用一份 pred.json，三处同一个数。
    """
    zt = m.get('n_zt', 0)
    nz = (pred or {}).get('next_zt') or {}
    if nz.get('p50') is not None:
        mid, lo, hi = nz['p50'], nz.get('p15'), nz.get('p85')
        sh = (pred or {}).get('shrink_p')
        # 🚨 判定词按「缩水概率」定档，不按「今日是否落在区间内」——
        #    12-08 就是这样：108 家在 55 至 117 区间内会判「持平」，
        #    但同一份 pred 写着缩水概率 81.7%，两句话互相打脸。现在同一根标尺。
        tone, label = TONE_MID, '预计中性'
        if sh is not None:
            if sh >= 60:
                tone, label = TONE_WARN, '预计缩水'
            elif sh <= 40:
                tone, label = TONE_GOOD, '预计扩张'
        return {'no': 6, 'k': '次日推演',
                'v': '涨停中位 %d 家' % mid, 'j': label, 'tone': tone,
                'note': '近邻区间 %d 至 %d 家（覆盖约七成）· 缩水概率 %.1f%% · %d 日近邻'
                        % (lo, hi, sh or 0, (pred or {}).get('neighbors') or 0)}

    cur = (bt or {}).get('cur', {})
    band = cur.get('band') or []
    mid = None
    for key in ('recent3y', 'all'):
        blk = (bt or {}).get(key) or {}
        if blk.get('next_zt_median'):
            mid = blk['next_zt_median']
            break
    if mid is None:
        return {'no': 6, 'k': '次日推演', 'v': '无回测基数', 'j': '未知',
                'tone': TONE_MID, 'note': ''}
    tone, label = (TONE_MID, '预期平稳')
    if band and len(band) == 2:
        lo, hi = band
        if zt > hi:
            tone, label = TONE_WARN, '预计缩水'
        elif zt < lo:
            tone, label = TONE_GOOD, '预计扩张'
        else:
            tone, label = TONE_MID, '预计持平'
    # 原写「历史同档次日区间 70至146 家」——70至146 是**今日涨停数所在的档**，
    # 不是次日的区间，读起来像次日会落在 70 至 146，与中位 71 自相矛盾。
    # 另外 v 里已经有「中位 71 家」，note 不再重复这个数，改交代样本量与缩水占比。
    blk = (bt or {}).get('recent3y') or (bt or {}).get('all') or {}
    return {'no': 6, 'k': '次日推演', 'v': '涨停中位 %.0f 家' % mid,
            'j': label, 'tone': tone,
            'note': '今日 %d 家落在 %s 家这一档；%s样本 %d 日，次日缩水占 %.1f%%' % (
                zt, '至'.join(str(x) for x in band) if band else '未知',
                (blk.get('label') or '').replace(' 2023 起', '').replace(' 2016 起', ''),
                blk.get('n') or 0, blk.get('shrink_ratio') or 0)}


def one_line(steps):
    """把六步压成一句人话——只做串联，不加新判断。"""
    g = {s['no']: s for s in steps}
    seg = ['指数' + g[1]['j'], '家数' + g[2]['j'], g[3]['j'],
           '周期' + g[4]['j'], g[5]['j'], '次日' + g[6]['j']]
    return '，'.join(seg) + '。'


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else None
    if not d:
        import datetime
        d = datetime.date.today().strftime('%Y%m%d')
    fp = os.path.join(OUT, d, 'metrics.json')
    if not os.path.exists(fp):
        print('[sixstep] 缺 %s，无法生成' % fp)
        return 2
    mt = json.load(open(fp, encoding='utf-8'))
    m = mt.get('market', {})
    prev = mt.get('prev', '')
    prev_amt = 0
    if prev:
        pf = os.path.join(OUT, prev, 'metrics.json')
        if os.path.exists(pf):
            try:
                prev_amt = json.load(open(pf, encoding='utf-8')).get('market', {}).get('amt_yi', 0)
            except Exception:
                prev_amt = 0

    idx = fetch_index()
    pf = os.path.join(OUT, d, 'pred.json')
    pred = {}
    if os.path.exists(pf):
        try:
            pred = json.load(open(pf, encoding='utf-8'))
        except Exception:
            pred = {}
    steps = [
        step1_index(idx, m.get('amt_yi', 0), prev_amt, d),
        step2_breadth(m),
        step3_height(m),
        step4_cycle(m, mt.get('prev_zt_perf')),
        step5_sector(m, mt.get('themes_raw_top') or []),
        step6_tomorrow(m, mt.get('backtest'), pred),
    ]
    data = {'date': d, 'steps': steps, 'read': one_line(steps),
            'idx_time': (idx.get('sh000001') or {}).get('t', '')}
    p = os.path.join(OUT, d, 'sixstep.json')
    json.dump(data, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for s in steps:
        print('%d %s | %s | %s | %s' % (s['no'], s['k'], s['v'], s['j'], s['tone']))
    print('总读：' + data['read'])
    print('写入 ' + p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
