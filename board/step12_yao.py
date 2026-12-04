# -*- coding: utf-8 -*-
"""step12_yao.py — 抓妖筛选（多隆 12-03 九条，逐条落成可算的判据）

来源：多隆财富圈 2026-12-03 16:23《讲讲没有主线时抓妖的逻辑》（56 赞）。九条原文
已写进 yao.json 的 rules 字段，页面原样展示，不改成我的说法。

可算的只有六条（C1 至 C6）；C7 买点、C8 卖点、C9 仓位属于「盘中确认 / 铁律」，
盘后算不出来，只在卡片上给条件文案，不参与打分——这是刻意的，不是漏了。

  C1 底层逻辑：拒绝弱势超跌反弹 —— 20 日涨幅 > 5% 且 现价距 60 日低 ≥ 15%
  C2 辨识度  ：前期主升浪基因   —— 60 日内涨停 ≥ 2 次 或 阶段最大涨幅 ≥ 50%
  C3 题材包容：多概念叠加       —— 东财概念标签 ≥ 3 个
  C4 形态    ：强趋势 或 横盘反包 —— 收 > MA5 > MA10，或 近 10 日振幅 ≤ 18% 且 收 > 前 3 日高
  C5 筹码量能：放量确认、不抄底  —— 换手 ≥ 5% 且 当日量 / 前 5 日均量 ≥ 1.5 且 收 > MA20
  C6 启动 K  ：缩量横盘后倍量吞阴 —— 前 5 日均量 ≤ 前 20 日均量 × 1.15
                                    且 当日量 / 前 5 日均量 ≥ 2 且 收 > 前 3 日最高

用法：python step12_yao.py [YYYYMMDD]
产物：out/<date>/yao.json
"""
import datetime
import json
import os
import re
import sys
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')
CACHE = os.path.join(BASE, 'cache')
UA = {'User-Agent': 'Mozilla/5.0'}
TZ = datetime.timezone(datetime.timedelta(hours=8))

RULES = [
    ('底层逻辑', '无主线时大资金群龙无首，唯一能出暴利的是情绪冰点期的局部抱团。'
                 '但能走成大妖的从来不是弱势超跌反弹（那种大多一日游），'
                 '而是拒绝深调、趋势加速、或龙回头的纯强势品种'),
    ('辨识度', '必须有前期主升浪基因，老妖有资金记忆，主力深度运作过，'
               '全市场短线客都盯着它，一旦重新点火号召力远非冷门杂毛可比'),
    ('题材包容性', '必须多概念叠加。无主线期板块轮动极快，单一题材很难持续吸金，'
                   '多标签等于多张入场券'),
    ('形态', '要么均线多头排列下沿 5 日或 10 日线强趋势，要么第一波暴涨后'
             '在关键支撑（前期启动中枢或半年线）止跌横盘，放量反包才算二波启动'),
    ('筹码量能', '不抄底，只等放量抢筹的确认。上方有套牢盘没关系，关键是下方已凝聚'
                 '扎实的红色获利筹码峰——恐慌盘出清，剩下的是锁仓资金和新高买盘'),
    ('启动 K 线', '前面连续缩量横盘、波动极窄，突然放倍量一举吞掉前面多根阴线的大阳线，'
                  '「这不是散户能买出来的，这是游资或量化在试盘并向全市场发出信号」'),
    ('买点', '买在分歧转一致，绝不左侧潜伏。首板启动当天能扫板就扫板；没上车就次日只看'
             '弱转强或分歧低吸（高开 3% 至 5% 快速换手承接住、分时均线不破；'
             '或低开后迅速放量翻红吃掉早盘抛压）。次日直接低开低走破位，说明不是真妖，直接放弃'),
    ('卖点', '见好就收。天量滞涨（换手骤增但封不住板）、炸板回封无力、尾盘抢筹次日却低开'
             '——任一出现，第一时间止盈'),
    ('仓位铁律', '一成以内的娱乐仓试错，「看对了吃最肥的溢价，看错了不伤筋动骨」。'
                 '仅供参考——靠抓妖无法财富自由'),
]


def _sym(code):
    if code[0] == '6':
        return 'sh' + code
    if code[0] in '03':
        return 'sz' + code
    return 'bj' + code


def kline(code, n=90):
    """腾讯前复权日 K。失败返回 None，不编造。"""
    sym = _sym(code)
    url = ('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,qfq'
           % (sym, n))
    try:
        d = json.load(urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=12))
        k = d['data'][sym]
        rows = k.get('qfqday') or k.get('day') or []
        return [{'d': r[0], 'o': float(r[1]), 'c': float(r[2]), 'h': float(r[3]),
                 'l': float(r[4]), 'v': float(r[5])} for r in rows]
    except Exception as e:
        print('   [yao] %s K 线失败：%s' % (code, e))
        return None


def _ma(rows, n):
    return sum(r['c'] for r in rows[-n:]) / n if len(rows) >= n else None


def judge(item, tags, k, date):
    """返回 (score, conds)。conds 每项 (代号, 标题, ok, 说明)。"""
    if not k or len(k) < 21:
        return None
    # 只用到 date 当天为止；若接口末根不是当天，说明停牌或滞后，照实标
    k = [r for r in k if r['d'].replace('-', '') <= date]
    if len(k) < 21:
        return None
    # 🚨 涨停池里的 p 单位是「厘」不是「分」：000545 p=2200 对应 2.20 元。
    #    2026-12-04 实测踩过：按 /100 算成 22.00，20 日涨幅直接算出 +1045%。
    c = float(item['p']) / 1000.0
    m5, m10, m20 = _ma(k, 5), _ma(k, 10), _ma(k, 20)
    v5 = sum(r['v'] for r in k[-6:-1]) / 5.0
    v20 = sum(r['v'] for r in k[-21:-1]) / 20.0
    vol_r = k[-1]['v'] / v5 if v5 else 0
    hs = float(item.get('hs') or 0)

    hi3 = max(r['h'] for r in k[-4:-1]) if len(k) >= 4 else k[-1]['h']
    lo10 = min(r['l'] for r in k[-10:])
    hi10 = max(r['h'] for r in k[-10:])
    lo60 = min(r['l'] for r in k[-60:]) if len(k) >= 60 else min(r['l'] for r in k)
    hi60 = max(r['h'] for r in k[-60:]) if len(k) >= 60 else max(r['h'] for r in k)
    ret20 = (c / k[-21]['c'] - 1) * 100 if len(k) >= 21 else 0
    off_lo60 = (c / lo60 - 1) * 100 if lo60 else 0
    wave60 = (hi60 / lo60 - 1) * 100 if lo60 else 0
    # 60 日内涨停次数：逐根比前收，避免用 list.index 在重复 dict 上取错位置
    zt60 = 0
    if len(k) >= 5:
        seg = k[-61:]
        for i in range(1, len(seg)):
            if seg[i - 1]['c'] and (seg[i]['c'] / seg[i - 1]['c'] - 1) * 100 >= 9.8:
                zt60 += 1
    amp10 = (hi10 / lo10 - 1) * 100 if lo10 else 0

    # C1 拒绝弱势超跌反弹
    c1 = ret20 > 5 and off_lo60 >= 15
    d1 = ('20 日 %+.1f%%，距 60 日低 %+.0f%%'
          % (ret20, off_lo60)) if c1 else (
        '20 日 %+.1f%%（要求 >5%%）、距 60 日低 %+.0f%%（要求 ≥15%%）'
        % (ret20, off_lo60))
    # C2 前期主升浪基因
    zt_ct = (item.get('zttj') or {}).get('ct') or 0
    c2 = zt60 >= 2 or wave60 >= 50 or zt_ct >= 2
    d2 = ('60 日内涨停 %d 次、阶段最大涨幅 %.0f%%、近期 %d 天 %d 板'
          % (zt60, wave60, (item.get('zttj') or {}).get('days') or 0, zt_ct))
    # C3 多概念叠加
    c3 = len(tags) >= 3
    d3 = ('%d 个概念：%s' % (len(tags), '、'.join(tags[:4]))) if tags else '无概念标签'
    # C4 形态
    trend = (m5 and m10 and c > m5 > m10)
    flat = amp10 <= 18 and c > hi3
    c4 = bool(trend or flat)
    if trend:
        d4 = '强趋势：收 %.2f > MA5 %.2f > MA10 %.2f' % (c, m5, m10)
    elif flat:
        d4 = '横盘 %.0f%% 后反包：收 %.2f > 前 3 日高 %.2f' % (amp10, c, hi3)
    else:
        d4 = ('未成强趋势（收 %.2f / MA5 %.2f / MA10 %.2f），近 10 日振幅 %.0f%% 也没收窄'
              % (c, m5 or 0, m10 or 0, amp10))
    # C5 筹码量能
    c5 = hs >= 5 and vol_r >= 1.5 and (m20 and c > m20)
    d5 = '换手 %.1f%%、量比 %.1f、%s MA20 %.2f' % (
        hs, vol_r, '站上' if (m20 and c > m20) else '未站上', m20 or 0)
    # C6 启动 K
    c6 = (v5 and v20 and v5 <= v20 * 1.15 and vol_r >= 2 and c > hi3)
    d6 = '量比 %.1f（要求 ≥2）、前 5 日均量/前 20 日均量 %.2f（要求 ≤1.15）、%s前 3 日高 %.2f' % (
        vol_r, (v5 / v20) if v20 else 0, '已过' if c > hi3 else '未过', hi3)

    conds = [
        ('C1', '不是弱势超跌反弹', c1, d1),
        ('C2', '有前期主升浪基因', c2, d2),
        ('C3', '多概念叠加', c3, d3),
        ('C4', '形态：强趋势或横盘反包', c4, d4),
        ('C5', '放量确认、不抄底', c5, d5),
        ('C6', '缩量横盘后倍量吞阴', c6, d6),
    ]
    # 🚨 2026-12-04 实测（37 只涨停）后定的权重：
    #   C1/C2 当门槛（等权计数时 33/37 都算出 4 至 5 分，等于没筛）；
    #   C3 概念 33/37 命中、C4 形态 36/37 命中——这两条几乎恒真，只值 1 分；
    #   C5 量能 18/37、C6 启动 K 3/37——这两条才真正区分「妖」和「只是涨停」，各 2 分。
    #   九条原文里第 5 条（放量确认）和第 6 条（倍量吞阴）本来就是最硬的，权重从原文来。
    gate = bool(c1 and c2)
    score = (1 if c3 else 0) + (1 if c4 else 0) + (2 if c5 else 0) + (2 if c6 else 0)
    return score, conds, gate


def run(date=None):
    now = datetime.datetime.now(TZ)
    d = date or now.strftime('%Y%m%d')
    pf = os.path.join(CACHE, 'pool_%s.json' % d)
    if not os.path.exists(pf):
        print('[yao] 缺 %s，跳过' % pf)
        return None
    pool = json.load(open(pf, encoding='utf-8'))
    cf = os.path.join(CACHE, 'concept_%s.json' % d)
    concept = json.load(open(cf, encoding='utf-8')) if os.path.exists(cf) else {}

    zt = (pool.get('zt') or {}).get('pool') or []
    zb = (pool.get('zb') or {}).get('pool') or []

    rows = []
    for src, lst in (('zt', zt), ('zb', zb)):
        for x in lst:
            code = x.get('c') or ''
            if not code:
                continue
            tags = [t.get('name') for t in ((concept.get(code) or {}).get('tags') or [])][:6]
            k = kline(code)
            j = judge(x, tags, k, d)
            if not j:
                rows.append({
                    'c': code, 'n': x.get('n') or '', 'ind': x.get('hybk') or '',
                    'pct': round(float(x.get('zdp') or 0), 2),
                    'lb': int(x.get('lbc') or 1),
                    'hs': round(float(x.get('hs') or 0), 1),
                    'tags': tags, 'score': None, 'state': '数据不足',
                    'grp': '涨停' if src == 'zt' else '炸板',
                    'note': '日 K 取不到，不做判断（不是不合格）',
                })
                continue
            score, conds, gate = j
            c3, c4, c5, c6 = [x[2] for x in conds[2:]]
            if not gate:
                state = '不合格（超跌或没基因）' if src == 'zt' else '炸板 · 不合格'
            elif src == 'zt':
                if c5 and c6:
                    state = '妖相足'
                elif c5:
                    state = '观察 · 差启动 K'
                elif c6:
                    state = '观察 · 差量能'
                else:
                    state = '只是涨停'
            else:
                state = '炸板 · 放弃' if not (c5 and c6) else '炸板 · 有妖相'
            miss = [x2[1] for x2 in conds if not x2[2]]
            rows.append({
                'c': code, 'n': x.get('n') or '', 'ind': x.get('hybk') or '',
                'pct': round(float(x.get('zdp') or 0), 2),
                'lb': int(x.get('lbc') or 1),
                'hs': round(float(x.get('hs') or 0), 1),
                'zbc': int(x.get('zbc') or 0),
                'amt': round(float(x.get('amount') or 0) / 1e8, 1),
                'tags': tags, 'score': score, 'gate': gate,
                'hit': [x2[0] for x2 in conds if x2[2]],
                'miss': miss, 'conds': [{'k': x2[1], 'ok': x2[2], 'v': x2[3]}
                                        for x2 in conds],
                'state': state,
                'grp': '涨停' if src == 'zt' else '炸板',
                'buy': ('次日只看弱转强或分歧低吸：高开 3 至 5% 快速换手且分时均线不破，'
                        '或低开后放量翻红吃掉早盘抛压；低开低走破位直接放弃'
                        if (gate and (c5 or c6)) else ''),
            })

    rows.sort(key=lambda r: (r['grp'] != '涨停',
                             not r.get('gate'),
                             -(r.get('score') if r.get('score') is not None else -1),
                             -r.get('amt', 0)))
    pick = [r for r in rows if r['grp'] == '涨停' and r['state'] != '只是涨停'
            and r['state'] != '不合格（超跌或没基因）']
    out = {
        'date': d,
        'asof': now.strftime('%Y-%m-%d %H:%M'),
        'rules': [{'k': a, 'v': b} for a, b in RULES],
        'stat': {'zt': len(zt), 'zb': len(zb), 'rows': len(rows),
                 'pick': len(pick),
                 'scored': sum(1 for r in rows if r.get('score') is not None),
                 'noscore': sum(1 for r in rows if r.get('score') is None)},
        'rows': rows,
    }
    os.makedirs(os.path.join(OUT, d), exist_ok=True)
    p = os.path.join(OUT, d, 'yao.json')
    json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('[yao] %s 写入 yao.json：涨停 %d／炸板 %d／达标 %d'
          % (d, len(zt), len(zb), len(pick)))
    for r in rows[:8]:
        print('   %s %s %s %s/%s 板 %s' % (r['c'], r['n'], r['grp'], r['lb'],
                                           r.get('score'), r['state']))
    return p


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else None)
