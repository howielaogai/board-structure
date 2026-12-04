# -*- coding: utf-8 -*-
"""step11_mine.py — 持仓两只的右侧信号与加仓位置。

标的：东山精密 002384、伊戈尔 002922（写死在 HOLD，改这里即可）

判定原则全部照抄 MEMORY 的纪律，不另立标准：
  · 真右侧 = 站上 MA5 且站上 MA10 + MA5 上穿 MA10 且 MA10 不走低
             + 放量站上 MA20 + 多头排列 + 回踩不破、低点在抬高
  · ATR14 是唯一分母：生产止损位 = 支撑 − 1至1.5×ATR；体检 =（买入价 − 止损）÷ ATR14
  · MA60 在现价上方 => 只能算下跌趋势里的反弹，按反弹级做，不当趋势

盘中处理：日 K 最后一根在盘中带当日未完成数据（量只有半天），
所以「收盘判定」一律剔除当日、用上一根已收盘 K；当日实时价单独一行展示。
"""
import datetime
import json
import os
import re
import sys
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')
UA = {'User-Agent': 'Mozilla/5.0'}
TZ = datetime.timezone(datetime.timedelta(hours=8))

# 第四项是这个标的自己的纪律，照抄 MEMORY，不在页面里另立规则
HOLD = [
    ('东山精密', '002384', 'sz002384',
     '只剩 1 手，没有「减仓」这个动作：要么清、要么持有；加仓只在右侧成立后做'),
    ('伊戈尔', '002922', 'sz002922',
     '禁摊平：下跌途中不加，只在上穿 MA10 且放量确认后加；补的是逻辑，不是成本'),
]

COND_KEYS = ['站上 MA5 与 MA10', 'MA5 上穿 MA10 且 MA10 不走低', '放量站上 MA20',
             '多头排列 MA5>MA10>MA20', '回踩不破、低点在抬高']


# ---------- 取数 ----------
def _tx_kline(sym, n=260):
    url = ('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,qfq'
           % (sym, n))
    d = json.load(urllib.request.urlopen(
        urllib.request.Request(url, headers=UA), timeout=10))
    k = d['data'][sym]
    rows = k.get('qfqday') or k.get('day') or []
    return ([{'d': r[0], 'o': float(r[1]), 'c': float(r[2]), 'h': float(r[3]),
              'l': float(r[4]), 'v': float(r[5])} for r in rows], '腾讯前复权')


def _sina_kline(sym, n=260):
    url = ('https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/'
           'CN_MarketData.getKLineData?symbol=%s&scale=240&ma=no&datalen=%d' % (sym, n))
    raw = urllib.request.urlopen(urllib.request.Request(
        url, headers={**UA, 'Referer': 'https://finance.sina.com.cn'}),
        timeout=10).read().decode('utf-8', 'ignore')
    raw = re.sub(r'([{,])(\w+):', r'\1"\2":', raw)
    d = json.loads(raw)
    return ([{'d': x['day'], 'o': float(x['open']), 'c': float(x['close']),
              'h': float(x['high']), 'l': float(x['low']), 'v': float(x['volume'])}
             for x in d], '新浪未复权')


def _tx_quote(sym):
    """腾讯实时快照，只用来和日 K 末根交叉核对价格。"""
    raw = urllib.request.urlopen(urllib.request.Request(
        'https://qt.gtimg.cn/q=%s' % sym, headers=UA), timeout=8).read()
    f = raw.decode('gbk', 'ignore').split('"')[1].split('~')
    return float(f[3]), float(f[32])


def fetch(sym):
    try:
        return _tx_kline(sym)
    except Exception as e1:
        try:
            return _sina_kline(sym)
        except Exception as e2:
            print('[mine] %s 取数失败 腾讯:%s 新浪:%s' % (sym, e1, e2))
            return None, ''


# ---------- 指标 ----------
def ma(rows, n):
    return sum(r['c'] for r in rows[-n:]) / n if len(rows) >= n else None


def atr14(rows, n=14):
    tr = []
    for i in range(1, len(rows)):
        h, l, pc = rows[i]['h'], rows[i]['l'], rows[i - 1]['c']
        tr.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(tr[-n:]) / n if len(tr) >= n else None


def judge(hist, code):
    """hist 只含已收盘 K（不含当日未完成）。返回逐条判定与位置。"""
    if len(hist) < 65:
        return None
    c = hist[-1]['c']
    m5, m10, m20, m30, m60 = [ma(hist, n) for n in (5, 10, 20, 30, 60)]
    m10p = ma(hist[:-5], 10)
    a = atr14(hist)
    v5 = sum(r['v'] for r in hist[-6:-1]) / 5.0
    vol_r = round(hist[-1]['v'] / v5, 2) if v5 else 0.0
    lo5 = min(r['l'] for r in hist[-5:])
    lo5p = min(r['l'] for r in hist[-10:-5])
    lo10 = min(r['l'] for r in hist[-10:])
    hi10 = max(r['h'] for r in hist[-10:])
    hi20 = max(r['h'] for r in hist[-20:])

    m10chg = (m10 / m10p - 1) * 100
    c_up5 = 'MA5 %.2f %s MA10 %.2f' % (m5, '>' if m5 > m10 else '≤', m10)
    # short = 不成立时给人看的那句话，避免在建议里堆一长串公式
    # 说明文字一律「失败主因」放最前，否则会出现「MA5 明明大于 MA10 却打叉」的困惑
    c1 = ('收 %.2f 低于 MA5 %.2f' % (c, m5) if c <= m5
          else '收 %.2f 低于 MA10 %.2f' % (c, m10))
    if m5 <= m10:
        c2 = 'MA5 %.2f 还在 MA10 %.2f 下方，没上穿' % (m5, m10)
    elif m10 < m10p:
        c2 = 'MA10 五日 %+.2f%% 还在走低（MA5 %.2f 已上穿 MA10 %.2f）' % (m10chg, m5, m10)
    else:
        c2 = '%s · MA10 五日 %+.2f%%' % (c_up5, m10chg)
    if c <= m20:
        c3 = '收 %.2f 还没站上 MA20 %.2f' % (c, m20)
    elif vol_r < 1.2:
        c3 = '量比 %.2f 不足 1.2（收 %.2f 已站上 MA20 %.2f，就差量）' % (vol_r, c, m20)
    else:
        c3 = '收 %.2f 站上 MA20 %.2f · 量比 %.2f' % (c, m20, vol_r)
    c4 = ('MA5 %.2f / MA10 %.2f / MA20 %.2f 未成多头排列' % (m5, m10, m20)
          if not (m5 > m10 > m20) else 'MA5 %.2f > MA10 %.2f > MA20 %.2f' % (m5, m10, m20))
    c5 = ('近 5 日最低 %.2f 已高于前 5 日 %.2f' % (lo5, lo5p) if lo5 > lo5p
          else '近 5 日最低 %.2f 低于前 5 日 %.2f，低点还在下移' % (lo5, lo5p))

    cond = [
        ('站上 MA5 与 MA10', c > m5 and c > m10, c1, '还没站上 MA5 与 MA10'),
        ('MA5 上穿 MA10 且 MA10 不走低', m5 > m10 and m10 >= m10p, c2,
         'MA5 还没上穿 MA10' if m5 <= m10 else 'MA10 还在走低'),
        ('放量站上 MA20', c > m20 and vol_r >= 1.2, c3,
         '还没站上 MA20' if c <= m20 else '站上 MA20 但量没跟上'),
        ('多头排列 MA5>MA10>MA20', m5 > m10 > m20, c4, '均线还没成多头排列'),
        ('回踩不破、低点在抬高', lo5 > lo5p, c5, '低点还在下移'),
    ]
    score = sum(1 for x in cond if x[1])
    over20 = c > m20
    if score >= 4:
        state, tone = '右侧成立', 'hot'
    elif score == 3:
        state, tone = '右侧酝酿', 'warm'
    elif score == 2:
        state, tone = ('反弹中 · 右侧未成' if over20 else '右侧未成'), 'cold'
    else:
        state, tone = ('反弹中 · 结构未修复' if over20 else '左侧／破位'), 'cold'

    # ---- 位置：把低于现价的均线与近 10 日低当支撑，从近到远排 ----
    sup = []
    for lbl, val in (('MA5', m5), ('MA10', m10), ('MA20', m20),
                     ('MA30', m30), ('MA60', m60), ('近 10 日低', lo10)):
        if val and val < c * 0.999:
            sup.append((round(val, 2), lbl))
    # 同价位合并（差 < 0.3 ATR 视为同一支撑）
    sup.sort(key=lambda x: -x[0])
    merged = []
    for p, lbl in sup:
        if merged and abs(merged[-1][0] - p) < 0.3 * a:
            merged[-1] = (merged[-1][0], merged[-1][1] + '/' + lbl)
        else:
            merged.append((p, lbl))

    levels = []
    if merged:
        p1, l1 = merged[0]
        # 带宽取 0.4 ATR 与 2% 的较小值：高波动股按 ATR 开会宽到 5%，手机上没法用
        w1 = min(0.4 * a, 0.02 * p1)
        levels.append({'k': '第一档 · 强势回踩', 'src': l1,
                       'lo': round(p1 - w1, 2), 'hi': round(p1 + w1, 2),
                       'note': '离收盘价最近的一道支撑，右侧成立后的首选'})
        # 第二档必须与第一档拉开至少 0.9 个 ATR，否则往下顺延一档
        p2, l2 = None, ''
        for p, lbl in merged[1:]:
            if p <= p1 - 0.9 * a:
                p2, l2 = p, lbl
                break
        if p2 is None:
            # 没有更远的支撑就按「第一档下方 0.8ATR」造一道，并点名最近的被跳过支撑
            skipped = [lbl for p, lbl in merged[1:]]
            p2 = round(p1 - 0.8 * a, 2)
            l2 = '第一档下方 0.8ATR' + ('（参考 %s）' % skipped[0] if skipped else '')
        w2 = min(0.4 * a, 0.02 * p2)
        levels.append({'k': '第二档 · 回踩确认', 'src': l2,
                       'lo': round(p2 - w2, 2), 'hi': round(p2 + w2, 2),
                       'note': '跌破这一道，本轮反弹结构走坏'})
    levels.append({'k': '突破档 · 放量过前高', 'src': '近 10 日高 %.2f' % hi10,
                   'lo': round(hi10 * 1.002, 2), 'hi': round(hi10 * 1.012, 2),
                   'note': '只认放量突破，缩量假突破不追'})

    # 压力：还在现价上方的均线
    res = []
    for lbl, val in (('MA20', m20), ('MA30', m30), ('MA60', m60)):
        if val and val > c * 1.001:
            res.append('%s %.2f' % (lbl, val))

    # 止损 = 第一档下沿 − 1.2×ATR（生产止损尺子：支撑 −1至1.5 ATR）
    # risk = 这笔加仓的账面风险占价%；gap_now = 此刻的价格离止损几个 ATR（持仓体检尺子）
    if levels:
        buy = levels[0]['lo']
        stop = round(buy - 1.2 * a, 2)
        risk = round((buy - stop) / buy * 100, 1)
    else:
        buy = stop = risk = None
    gap_now = round((c - stop) / a, 2) if stop else None
    if gap_now is None:
        sflag = '取不到 ATR'
    elif gap_now < 1.2:
        sflag = '现价离止损不到 1.2 个 ATR，正常波动就会被扫'
    elif gap_now < 1.5:
        sflag = '现价离止损偏近，只能轻仓'
    elif gap_now <= 2.5:
        sflag = '现价离止损 1.5 至 2.5 个 ATR，敞口可用'
    else:
        sflag = '现价离止损太远，在这里买等于把止损放宽，单笔亏损会超预算'

    bias5 = round((c / m5 - 1) * 100, 1)
    big = ('MA60 %.2f 在现价上方，属下跌趋势中的反弹，只能按反弹级做' % m60
           if c < m60 else 'MA60 %.2f 已在现价下方，中期结构在修复' % m60)

    miss = [x[3] for x in cond if not x[1]]
    t1 = levels[0] if levels else None
    # 🚨 缺失条数必须按 len(miss) 算，不能写死「只差一条」：
    #    5 条里 3 条过＝缺 2 条，写「只差一条」会让人以为只差一个条件就成立。
    if score >= 4:
        adv = ('右侧成立（%d/5）%s，第一档 %s 至 %s 分批，止损 %.2f'
               % (score, ('，仍缺 ' + miss[0]) if miss else '',
                  t1['lo'], t1['hi'], stop))
    elif score == 3:
        adv = ('还差 %d 条：%s；位置没到，回踩 %s 至 %s 再看承接，不追高'
               % (len(miss), '、'.join(miss[:2]), t1['lo'], t1['hi']))
    else:
        # 说几条就列几条：只列前两条会和「还差 N 条」自相矛盾
        adv = ('右侧未成，还差 %d 条：%s%s；只看不动，等条件转过来再谈加仓'
               % (len(miss), '、'.join(miss[:3]), ' 等' if len(miss) > 3 else ''))
    if bias5 >= 8:
        adv += '。现价已偏离 MA5 %+.1f%%，这个位置追进去不划算' % bias5

    return {
        'c': code, 'close': round(c, 2), 'base_date': hist[-1]['d'],
        'ma': {'5': round(m5, 2), '10': round(m10, 2), '20': round(m20, 2),
               '30': round(m30, 2), '60': round(m60, 2)},
        'atr': round(a, 2), 'atrpct': round(a / c * 100, 2),
        'vol_r': vol_r,
        # short 只对「缺」的条件有意义，过了就置空，避免数据里出现「过了却写着失败原因」
        'cond': [{'k': x[0], 'ok': bool(x[1]), 'v': x[2],
                  'short': ('' if x[1] else x[3])} for x in cond],
        'score': score, 'state': state, 'tone': tone,
        'levels': levels, 'res': res,
        'buy': buy, 'stop': stop, 'risk': risk, 'gap_now': gap_now,
        'sflag': sflag, 'bias5': bias5,
        'big': big, 'advice': adv, 'miss': miss,
        'hi10': round(hi10, 2), 'hi20': round(hi20, 2), 'lo10': round(lo10, 2),
    }


def run(date=None):
    now = datetime.datetime.now(TZ)
    today = now.strftime('%Y%m%d')
    closed = (now.hour, now.minute) >= (15, 5)
    d = date or today
    intraday = (d == today and not closed)

    out = {'date': d, 'asof': now.strftime('%Y-%m-%d %H:%M'), 'intraday': intraday,
           'stocks': [], 'notes': []}

    for name, code, sym, rule in HOLD:
        rows, src = fetch(sym)
        if not rows:
            out['stocks'].append({'n': name, 'c': code, 'err': '日 K 取不到，不做判断'})
            continue
        rows = [r for r in rows if r['d'].replace('-', '') <= d]
        if len(rows) < 20:
            out['stocks'].append({'n': name, 'c': code, 'err': '无 %s 及之前的日 K' % d})
            continue
        live = rows[-1]
        lag = live['d'].replace('-', '') != d
        hist = rows if not intraday else [r for r in rows
                                          if r['d'].replace('-', '') < d]
        if len(hist) < 65:
            hist = rows

        r = judge(hist, code)
        if not r:
            out['stocks'].append({'n': name, 'c': code, 'err': 'K 线不足 65 根，均线不完整'})
            continue
        r['n'] = name
        r['rule'] = rule
        r['src'] = src
        r['bars'] = len(rows)
        r['px'] = round(live['c'], 2)
        r['chg'] = round((live['c'] / hist[-1]['c'] - 1) * 100, 2) if intraday else None

        flags = []
        if lag:
            flags.append('最后一根 K 是 %s，比看板日早，可能停牌或接口滞后' % live['d'])
        if src.startswith('新浪'):
            flags.append('数据源为新浪未复权，均线与行情软件会有偏差')
        if intraday:
            try:
                qpx, _ = _tx_quote(sym)
                if live['c'] and abs(qpx - live['c']) / live['c'] > 0.005:
                    flags.append('实时价 %.2f 与日 K 末根 %.2f 不一致，以券商为准'
                                 % (qpx, live['c']))
                    r['px'] = round(qpx, 2)
            except Exception:
                flags.append('实时价核对失败，显示的是日 K 末根')
        r['flags'] = flags
        out['stocks'].append(r)

    ok = [s for s in out['stocks'] if s.get('score') is not None]
    hot = [s for s in ok if s['score'] >= 4]
    if hot:
        out['notes'].append('%s 右侧成立，位置给到第一档' % '、'.join(s['n'] for s in hot))
    if ok:
        out['notes'].append('其余 %s 未成右侧，只观察不动手'
                            % '、'.join('%s %d/5' % (s['n'], s['score'])
                                       for s in ok if s['score'] < 4))

    os.makedirs(os.path.join(OUT, d), exist_ok=True)
    p = os.path.join(OUT, d, 'mine.json')
    json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('[mine] %s 写入 mine.json（%s）' % (d, '盘中' if intraday else '收盘'))
    for s in out['stocks']:
        if s.get('err'):
            print('   %s %s：%s' % (s['n'], s['c'], s['err']))
        else:
            print('   %s %s %d/5 %s · 基准 %s 收 %.2f · 实时 %.2f · 止损 %.2f 体检 %.2f'
                  % (s['n'], s['c'], s['score'], s['state'], s['base_date'],
                     s['close'], s['px'], s['stop'] or 0, s['gap_now'] or 0))
            print('      %s' % s['advice'])
    return p


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else None)
