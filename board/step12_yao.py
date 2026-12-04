# -*- coding: utf-8 -*-
"""step12_yao.py — 抓妖筛选（多隆 12-03 九条，逐条落成可算的判据）

来源：多隆财富圈 2026-12-03 16:23《讲讲没有主线时抓妖的逻辑》（56 赞）。九条原文
已写进 yao.json 的 rules 字段，页面原样展示，不改成我的说法。

可算的只有六条（C1 至 C6）；C7 买点、C8 卖点、C9 仓位属于「盘中确认 / 铁律」，
盘后算不出来，只在卡片上给条件文案，不参与打分——这是刻意的，不是漏了。

  C1 底层逻辑：拒绝弱势超跌反弹 —— 20 日涨幅 > 5% 且 现价距 250 日低 ≥ 15%
  C2 辨识度  ：前期主升浪基因   —— 250 日（约一年）内 涨停 ≥ 3 次
                                  或 出现过一段 ≥ 60% 的上涨
                                  「老妖有资金记忆」是一年尺度的事，60 日太短
  C3 题材包容：多概念叠加       —— 东财概念标签 ≥ 3 个
  C4 形态    ：强趋势 或 横盘反包 —— 收 > MA5 > MA10，或 近 10 日振幅 ≤ 18% 且 收 > 前 3 日高
  C5 筹码量能：放量确认、不抄底  —— 换手 ≥ 5% 且 当日量 / 前 5 日均量 ≥ 1.5 且 收 > MA20
  C6 启动 K  ：缩量横盘后倍量吞阴 —— 前 5 日均量 ≤ 前 20 日均量 × 1.15
                                    且 当日量 / 前 5 日均量 ≥ 2 且 收 > 前 3 日最高

除六条之外另算两件事，都不参与打分，只用于把票放到该在的位置：

  pos  位置四档 —— 主升中 / 山脚启动 / 中继区 / 破位下行
       抓妖找的是「启动点」，一只已经走完主升的票和一只刚点火的票，
       分数可能一样但性质完全不同，必须分开，不能混在一个名单里。
  zbt  炸板类型 —— 分歧 / 弱分歧 / 出货
       第 7 条说「买在分歧转一致」、第 8 条说「炸板回封无力第一时间止盈」，
       这两句指向的就是炸板的两种性质，不能一律写「次日直接放弃」。

用法：python step12_yao.py [YYYYMMDD]
产物：out/<date>/yao.json
"""
import datetime
import json
import math
import os
import sys
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')
CACHE = os.path.join(BASE, 'cache')
KCACHE = os.path.join(CACHE, 'k')
UA = {'User-Agent': 'Mozilla/5.0'}
EM_UA = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://quote.eastmoney.com/'}
TZ = datetime.timezone(datetime.timedelta(hours=8))

KN = 320          # 日 K 取 320 根，够算 250 日窗口 + 剔除最近 20 日
W = 250           # 基因窗口：250 个交易日（约一年）
SKIP = 20         # 基因窗口要剔掉最近 20 日——否则「今天这根涨停」本身会被算成主升浪
GENE_UP = 60.0    # 基因门槛：一年内出现过 ≥60% 的一段上涨
GENE_ZT = 3       # 或 一年内涨停 ≥3 次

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
             '弱转强或分歧低吸（高开 3 至 5% 快速换手承接住、分时均线不破；'
             '或低开后迅速放量翻红吃掉早盘抛压）。次日直接低开低走破位，说明不是真妖，直接放弃'),
    ('卖点', '见好就收。天量滞涨（换手骤增但封不住板）、炸板回封无力、尾盘抢筹次日却低开'
             '——任一出现，第一时间止盈'),
    ('仓位铁律', '一成以内的娱乐仓试错，「看对了吃最肥的溢价，看错了不伤筋动骨」。'
                 '仅供参考——靠抓妖无法财富自由'),
]

POS_DOC = [
    ('主升中', '距一年新高 20% 以内 + 站上 MA20 且 MA20 > MA60 + 近 60 日涨幅 ≥25%。'
               '已经在走主升，这不是启动点，追进去吃的是接力溢价。'),
    ('山脚启动', '距一年新高还有 20% 以上，但距一年低点只抬高 15 至 60%，且站上 MA20。'
                 '低位第一次点火，赔率最高的一档。'),
    ('中继区', '距一年低点已抬高 60% 以上（涨过一大波），在回调或横盘，仍在半年线上方。'
               '第 4 条说的「第一波暴涨后在关键支撑止跌横盘，放量反包」就是这一档等的事。'),
    ('破位下行', '已跌破半年线。这类涨停是跌下来的反弹，不是启动。'),
]

ZBT_DOC = [
    ('分歧', '收盘距涨停价 ≤3%、量比 <2.5、炸板次数 ≤3。'
             '反复争夺、量没失控、收盘还贴着板——第 7 条的「分歧转一致」看的就是这类。'),
    ('天量换手', '收盘距涨停价 ≤3%，但量比 ≥2.5 或炸板次数 ≥4。'
                 '板被反复打开又拉回，代价是换手极大——多空在高位真刀真枪换了一遍，'
                 '次日不立刻走强就是接最后一棒。'),
    ('弱分歧', '收盘距涨停 3 至 6%，量比 <3。冲高有回落但没崩，次日要盯承接。'),
    ('出货', '收盘离涨停 >6%，或量比 ≥3 且已回落。'
             '第 8 条：天量滞涨、炸板回封无力，第一时间止盈。'),
]


def _sym(code):
    if code[0] == '6':
        return 'sh' + code
    if code[0] in '03':
        return 'sz' + code
    return 'bj' + code


def _secid(code):
    """东财 secid：沪市 1.，深市/北交所 0."""
    return ('1.' if code[0] == '6' else '0.') + code


def _k_em(code, n, tries=3):
    """东财日 K（前复权）。klines 每行：日期,开,收,高,低,量,额,振幅"""
    url = ('https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=%s'
           '&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58'
           '&klt=101&fqt=1&end=20500101&lmt=%d' % (_secid(code), n))
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(
                urllib.request.Request(url, headers=EM_UA), timeout=15))
            ks = ((d.get('data') or {}).get('klines') or [])
            if not ks:
                raise ValueError('空数据')
            out = []
            for s in ks:
                a = s.split(',')
                out.append({'d': a[0], 'o': float(a[1]), 'c': float(a[2]),
                            'h': float(a[3]), 'l': float(a[4]), 'v': float(a[5]),
                            'a': float(a[6]) if len(a) > 6 else 0.0})
            return out
        except Exception as e:
            last = e
            time.sleep(0.5 + i * 0.8)
    print('   [yao] %s 东财 K 线失败（%d 次）：%s' % (code, tries, last))
    return None


def _k_tx(code, n, tries=3):
    """腾讯日 K（前复权）。走 proxy.finance.qq.com 这个入口。

    🚨 2026-12-04 实测：老的 web.ifzq.gtimg.cn/appstock/app/fqkline 在被连续请求
       300+ 次后整段返回 HTTP 501（连重试也不给），而 proxy.finance.qq.com 上
       同一份数据（newfqkline）仍可正常返回——两个入口是分开限流的。
       所以主源走 proxy，老域名只作最后兜底。
    """
    sym = _sym(code)
    urls = [
        ('https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get'
         '?param=%s,day,,,%d,qfq' % (sym, n)),
        ('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,qfq'
         % (sym, n)),
    ]
    last = None
    for url in urls:
        for i in range(tries):
            try:
                d = json.load(urllib.request.urlopen(
                    urllib.request.Request(url, headers=UA), timeout=15))
                k = d['data'][sym]
                rows = k.get('qfqday') or k.get('day') or []
                if not rows:
                    raise ValueError('空数据')
                return [{'d': r[0], 'o': float(r[1]), 'c': float(r[2]),
                         'h': float(r[3]), 'l': float(r[4]), 'v': float(r[5]),
                         'a': float(r[8]) * 1e4 if len(r) > 8 and r[8] else 0.0}
                        for r in rows]
            except Exception as e:
                last = e
                time.sleep(0.6 + i * 0.9)
    print('   [yao] %s 腾讯 K 线失败：%s' % (code, last))
    return None


# ---- 第三源：同花顺 ----------------------------------------------------------
# 🚨 2026-12-04 加。腾讯 501、东财 RemoteDisconnected 之后，两个源是同一天倒的，
#    说明「只有两个源」本身不够——它们都是 push2/fqkline 这一类接口，限流策略趋同。
#    同花顺走的是 d.10jqka.com.cn 的静态 JS 文件，另一条链路，实测 20 只连发 4.4s
#    全过、5 次重试无 502 以外的错误。
#    但同花顺有个硬伤：01 线（不复权日线）当日数据入库慢，21:00 时部分票还停在
#    昨天（600519、002384 都停在 12-03）。抓妖所有判据都落在当日这根 K 上，
#    所以缺当日时用腾讯快照批量补一根，不能让滞后 K 冒充今日。
THS_UA = {
    'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                   '(KHTML, like Gecko) Chrome/120.0 Safari/537.36'),
    'Referer': 'https://stockpage.10jqka.com.cn/',
}
THS_CACHE = os.path.join(CACHE, 'ths')
SRC_STAT = {}
TODAY_FIX = 0


def _limit_pct(code):
    """涨跌停幅度：创业板/科创板 20cm，其余 10cm（ST 5cm，这里不区分，只用于认除权）"""
    return 0.20 if code[:2] in ('30', '68') else 0.10


def _fix_gap(rows, code):
    """把不复权的 01 线修成近似前复权。

    同花顺 01 线是不复权：10 送 10 那天价格直接腰斩，K 线上凭空一个 -50% 的断崖。
    对抓妖是实打实的伤害——_maxup 会把这个断崖当成「一年低点」，后面随便涨一点
    就凑出「主升浪基因」，凭空多出几只假妖。
    做法：逐日比，跌幅超过跌停限制 1 个点以上的判为除权，按当日比例把之前所有
    价格等比缩放。真跌停（-10%）不会触发；20cm 票按 -21% 判。
    """
    lim = _limit_pct(code) + 0.01
    rws = [dict(r) for r in rows]
    for i in range(1, len(rws)):
        c0, c1 = rws[i - 1]['c'], rws[i]['c']
        if not c0 or not c1:
            continue
        if c1 / c0 - 1 < -lim:
            ratio = c1 / c0
            for j in range(i):
                for f in ('o', 'c', 'h', 'l'):
                    rws[j][f] = round(rws[j][f] * ratio, 4)
    return rws


def _ths_year(code, y):
    """取同花顺某个自然年的日 K。非当年文件永久缓存（历史不会变），当年每次拉。"""
    cur = datetime.datetime.now(TZ).year
    cp = os.path.join(THS_CACHE, '%s_%d.json' % (code, y))
    if y != cur and os.path.exists(cp):
        try:
            c = json.load(open(cp, encoding='utf-8'))
            if c:
                return c
        except Exception:
            pass
    url = 'https://d.10jqka.com.cn/v6/line/hs_%s/01/%d.js' % (code, y)
    for i in range(2):
        try:
            s = urllib.request.urlopen(
                urllib.request.Request(url, headers=THS_UA), timeout=15
            ).read().decode('utf-8', 'replace')
            p = s.strip()
            l, r = p.find('('), p.rfind(')')
            if l < 0 or r < 0:
                raise ValueError('非 JSONP 返回')
            d = json.loads(p[l + 1:r])
            out = []
            for line in (d.get('data') or '').split(';'):
                a = line.split(',')
                if len(a) < 6:
                    continue
                out.append({'d': a[0], 'o': float(a[1]), 'h': float(a[2]),
                            'l': float(a[3]), 'c': float(a[4]), 'v': float(a[5]),
                            'a': float(a[6]) if len(a) > 6 else 0.0})
            if not out:
                raise ValueError('空数据')
            if y != cur:
                try:
                    os.makedirs(THS_CACHE, exist_ok=True)
                    json.dump(out, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
                except Exception:
                    pass
            return out
        except Exception:
            time.sleep(0.5 + i * 0.8)
    return []


def _k_ths(code, n=KN):
    """同花顺日 K。当年 + 上一年拼起来才够 n 根（单年只有 220 至 245 根）。"""
    now = datetime.datetime.now(TZ)
    rows = []
    for y in (now.year - 1, now.year):
        rows.extend(_ths_year(code, y))
    if not rows:
        print('   [yao] %s 同花顺 K 线失败' % code)
        return None
    seen = {}
    for r in rows:
        seen[r['d']] = r
    out = [seen[k] for k in sorted(seen)][-n:]
    return _fix_gap(out, code) if len(out) >= 21 else out


def _unit(x):
    """把「成交量 ÷ 成交额反算的股数」这个比值归到 10 的整数次幂。

    🚨 不能直接用估算均价算股数再相乘：均价用 (最高+最低+收盘)/3 只是个近似，
       振幅大的票能偏 20%，乘回去量比就跟着偏 20%（000545 实测 2.55 对 2.09）。
       这里只要知道它是「股」还是「手」，归到 1e0 或 1e-2 就够，精度不参与。
    """
    if x <= 0:
        return 1.0
    return 10.0 ** round(math.log10(x))


def _fill_today(pairs, date):
    """给「末根不是今天」的 K 补一根当日 K（腾讯快照，批量一次请求）。

    pairs = [(code, klist), ...]，补进去是原地 append，调用方手里的引用直接生效。
    快照走 qt.gtimg.cn，跟 K 线接口不是同一条链路——K 线被限流时它通常还活着。
    """
    need = [(c, k) for c, k in pairs if k and k[-1]['d'].replace('-', '') != date]
    if not need:
        return 0
    syms = ','.join(_sym(c) for c, _ in need)
    url = 'https://qt.gtimg.cn/q=%s' % syms
    try:
        txt = urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=15
        ).read().decode('gbk', 'replace')
    except Exception as e:
        print('   [yao] 快照补当日失败：%s' % e)
        return 0
    got = 0
    for line in txt.split(';'):
        if '="' not in line:
            continue
        v = line.split('="', 1)[1].rstrip('"').split('~')
        if len(v) < 35:
            continue
        code = v[2]
        try:
            c, o = float(v[3]), float(v[5])
            hi, lo, raw = float(v[33]), float(v[34]), float(v[6])
            amt = float(v[37])          # 成交额（万元）
        except Exception:
            continue
        if c <= 0:
            continue
        # 🚨 成交量单位不统一：腾讯对主板返回「手」、对科创板（688）返回「股」，
        #    同花顺统一「股」。2026-12-04 三次踩坑：
        #    ① 一律 ×100 → 688 量比放大 100 倍（浩欧博 4.06 变 405.96）；
        #    ② 用「与前一日量比」判量纲 → 北化股份当日是前日 43 倍（炸板天量），
        #       正好抵掉 100 倍单位差，判成同级，量比算成 0.06（应为 5.6）；
        #    ③ 修好换算但没对齐历史口径 → 混源时分子是股、分母是手，还是错。
        #    定论：两边都用「成交额 ÷ 均价 = 股数」定标，先把快照换成股，
        #    再按历史那一根的口径折回去——分子分母必须是同一个单位。
        avg = (hi + lo + c) / 3.0 if (hi and lo) else c
        for cc, k in need:
            if cc != code:
                continue
            vol = raw
            if amt > 0 and avg > 0:
                shares = amt * 1e4 / avg              # 快照这根大约多少股
                u_s = _unit(raw / shares) if shares else 1.0   # 快照口径
                pa, pc = k[-1].get('a') or 0, k[-1]['c']
                u_k = 1.0                                      # 历史那一根的口径
                if pa > 0 and pc > 0:
                    ps = pa / ((k[-1]['h'] + k[-1]['l'] + pc) / 3.0)
                    if ps > 0:
                        u_k = _unit(k[-1]['v'] / ps)
                if u_s > 0:
                    vol = raw / u_s * u_k
            k.append({'d': date, 'o': o or c, 'h': hi or c,
                      'l': lo or c, 'c': c, 'v': vol})
            got += 1
    return got


def kline(code, n=KN):
    """双源日 K：腾讯 proxy 为主、东财为备。都失败返回 None——不编造。

    🚨 2026-12-04 踩过：腾讯 fqkline 在连续 60+ 次请求后整段返回 HTTP 501，
       一次限流把 64 只票全打成「数据不足」，统计直接归零（还看不出是限流）。
       随后东财也因请求过密被 RemoteDisconnected 封了 IP。
       现在主源走腾讯 proxy（另一入口、未限流），东财只做备用。

    YAO_CACHE=1 时读缓存（只用于调代码时反复重跑，云端不设）。
    """
    cp = os.path.join(KCACHE, '%s.json' % code)
    if os.environ.get('YAO_CACHE') and os.path.exists(cp):
        try:
            c = json.load(open(cp, encoding='utf-8'))
            if c.get('n') >= 21 and c.get('k'):
                return c['k']
        except Exception:
            pass
    k = None
    src = '腾讯'
    if os.environ.get('YAO_SRC') == 'ths':
        # 对照用：强制只走同花顺，验证「换源结论是否一致」
        k = _k_ths(code, n)
        src = '同花顺'
    else:
        k = _k_tx(code, n)
        if not (k and len(k) >= 21):
            k = _k_em(code, n)
            src = '东财'
        if not (k and len(k) >= 21):
            k = _k_ths(code, n)
            src = '同花顺'
    if k and len(k) >= 21:
        SRC_STAT[src] = SRC_STAT.get(src, 0) + 1
    if k and len(k) >= 21 and os.environ.get('YAO_CACHE'):
        try:
            os.makedirs(KCACHE, exist_ok=True)
            json.dump({'n': len(k), 'k': k},
                      open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
        except Exception:
            pass
    return k


def _ma(rows, n):
    return sum(r['c'] for r in rows[-n:]) / n if len(rows) >= n else None


def _pct(a, b):
    return (a / b - 1) * 100 if b else 0


def _zt_count(seg):
    """区间内涨停次数：逐根比前收，避免用 list.index 在重复 dict 上取错位置"""
    n = 0
    for i in range(1, len(seg)):
        if seg[i - 1]['c'] and _pct(seg[i]['c'], seg[i - 1]['c']) >= 9.8:
            n += 1
    return n


def _lb_prev(k):
    """炸板票：算「炸之前已经连了几个板」（从 k 的倒数第二根往前数）"""
    n = 0
    for i in range(len(k) - 1, 0, -1):
        if k[i - 1]['c'] and _pct(k[i]['c'], k[i - 1]['c']) >= 9.8:
            n += 1
        else:
            break
    return n


def _maxup(win):
    """窗口内最大一段上涨（低点必须在前、高点在后），返回 (幅度%, 高点距窗口末几根, 起点价)"""
    if not win:
        return 0.0, 0, 0.0
    run_min = win[0]['l']
    best, best_i = 0.0, 0
    for i, r in enumerate(win):
        if r['l'] < run_min:
            run_min = r['l']
        up = (r['h'] / run_min - 1) if run_min else 0
        if up > best:
            best, best_i = up, i
    return best * 100, len(win) - 1 - best_i, run_min


def zone(c, m20, m60, off_hi, off_lo, ret60):
    """位置四档。顺序判断，先特殊后一般。

    🚨 2026-12-04 修过两处：①原先「距一年低 10% 以上」没有上界，
       把一年已涨 117% 的票（万向德农）也算成「山脚」，加了 60% 上界；
       ②「距新高 8% 以内」太紧，把回调 20% 又拉回的主升票（华胜天成）挤成中继区，
       放宽到 20% 且要求近 60 日 ≥25%，用「还在涨」替代「贴着新高」。
    """
    if off_hi >= -20 and ret60 >= 25 and m20 and m60 and c > m20 > m60:
        return '主升中'
    if off_hi <= -20 and 15 <= off_lo <= 60 and m20 and c > m20:
        return '山脚启动'
    if m60 and c > m60:
        return '中继区'
    return '破位下行'


def zb_type(gap_zt, zbc, hs, lb_prev, vol_r):
    """炸板性质：分歧 / 天量换手 / 弱分歧 / 出货

    🚨 第一版把「换手 ≥25%」当出货硬阈值，结果 2026-12-04 的 27 只炸板里
       一只「分歧」都没有——因为大跌日换手普遍大。换手绝对值受流通盘影响太大，
       改用「量比」这个相对量，并以收盘距涨停价（gap_zt）为第一层判据。
    """
    if gap_zt <= 3:
        if vol_r < 2.5 and zbc <= 3:
            return '分歧'
        return '天量换手'
    if gap_zt <= 6 and vol_r < 3:
        return '弱分歧'
    return '出货'


def judge(item, tags, k, date, src):
    """返回 (score, conds, gate, extra)。conds 每项 (代号, 标题, ok, 说明)。"""
    if not k or len(k) < 21:
        return None
    # 只用到 date 当天为止；若接口末根不是当天，说明停牌或滞后，照实标
    k = [r for r in k if r['d'].replace('-', '') <= date]
    if len(k) < 21:
        return None
    # 🚨 涨停池里的 p 单位是「厘」不是「分」：000545 p=2200 对应 2.20 元。
    #    2026-12-04 实测踩过：按 /100 算成 22.00，20 日涨幅直接算出 +1045%。
    c = float(item['p']) / 1000.0
    m5, m10, m20, m60 = _ma(k, 5), _ma(k, 10), _ma(k, 20), _ma(k, 60)
    v5 = sum(r['v'] for r in k[-6:-1]) / 5.0
    v20 = sum(r['v'] for r in k[-21:-1]) / 20.0
    vol_r = k[-1]['v'] / v5 if v5 else 0
    hs = float(item.get('hs') or 0)

    hi3 = max(r['h'] for r in k[-4:-1]) if len(k) >= 4 else k[-1]['h']
    lo10 = min(r['l'] for r in k[-10:])
    hi10 = max(r['h'] for r in k[-10:])
    amp10 = _pct(hi10, lo10)

    # 一年窗口（250 交易日）；不足 250 根就用全部，并在数据里标出实际根数
    win = k[-W:]
    win_n = len(win)
    hi250 = max(r['h'] for r in win)
    lo250 = min(r['l'] for r in win)
    off_hi = _pct(c, hi250)          # 距一年新高（负数 = 还没到）
    off_lo = _pct(c, lo250)          # 距一年新低（正数 = 已抬高）
    ret60 = _pct(k[-1]['c'], k[-61]['c']) if len(k) >= 61 else 0
    ret120 = _pct(k[-1]['c'], k[-121]['c']) if len(k) >= 121 else 0
    ret20 = _pct(c, k[-21]['c'])

    maxup250, gene_ago, _ = _maxup(win)
    # 🚨 基因窗口要剔掉最近 20 日。不剔的话「今天这根涨停」本身就是窗口最高点，
    #    于是所有从一年低点起来、今天涨停的票都会算出 gene_ago=0 的「主升基因」——
    #    那不是前期基因，是当下这一涨。2026-12-04 实测有 12 只票是这种情况。
    gwin = k[-(W + 1):-SKIP] if len(k) > W + SKIP else k[:-SKIP] if len(k) > SKIP else k
    maxup_g, g_ago_raw, _ = _maxup(gwin)
    gene_ago = g_ago_raw + SKIP
    zt250 = _zt_count(k[-W - 1:])
    zt60 = _zt_count(k[-61:])
    zt_ct = (item.get('zttj') or {}).get('ct') or 0
    zt_days = (item.get('zttj') or {}).get('days') or 0

    # C1 拒绝弱势超跌反弹（低点基准也拉到 250 日，与 C2 同窗口，避免口径打架）
    c1 = ret20 > 5 and off_lo >= 15
    d1 = ('20 日 %+.1f%%，距一年低 %+.0f%%' % (ret20, off_lo)) if c1 else (
        '20 日 %+.1f%%（要求 >5%%）、距一年低 %+.0f%%（要求 ≥15%%）' % (ret20, off_lo))

    # C2 前期主升浪基因 —— 250 日窗口、且剔掉最近 20 日（60 日太短，老妖的资金记忆是一年尺度）
    c2 = (zt250 >= GENE_ZT) or (maxup_g >= GENE_UP) or (zt_ct >= 2)
    if zt250 >= GENE_ZT or maxup_g >= GENE_UP:
        d2 = ('近一年（剔除近 20 日）最大一段上涨 %+.0f%%（高点在 %d 个交易日前）、'
              '涨停 %d 次（近 60 日 %d 次）' % (maxup_g, gene_ago, zt250, zt60))
    elif zt_ct >= 2:
        d2 = ('近一年最大上涨 %+.0f%%、涨停 %d 次；靠东财近期统计兜底：%d 天 %d 板'
              % (maxup_g, zt250, zt_days, zt_ct))
    else:
        d2 = ('近一年（剔除近 20 日）最大上涨 %+.0f%%（要求 ≥%.0f%%）、'
              '涨停 %d 次（要求 ≥%d）——没有主升基因'
              % (maxup_g, GENE_UP, zt250, GENE_ZT))

    # C3 多概念叠加
    c3 = len(tags) >= 3
    d3 = ('%d 个概念：%s' % (len(tags), '、'.join(tags[:4]))) if tags else '无概念标签'

    # C4 形态
    trend = bool(m5 and m10 and c > m5 > m10)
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
    c5 = hs >= 5 and vol_r >= 1.5 and bool(m20 and c > m20)
    d5 = '换手 %.1f%%、量比 %.1f、%s MA20 %.2f' % (
        hs, vol_r, '站上' if (m20 and c > m20) else '未站上', m20 or 0)

    # C6 启动 K
    c6 = bool(v5 and v20 and v5 <= v20 * 1.15 and vol_r >= 2 and c > hi3)
    d6 = ('量比 %.1f（要求 ≥2）、前 5 日均量/前 20 日均量 %.2f（要求 ≤1.15）、%s前 3 日高 %.2f'
          % (vol_r, (v5 / v20) if v20 else 0, '已过' if c > hi3 else '未过', hi3))

    conds = [
        ('C1', '不是弱势超跌反弹', c1, d1),
        ('C2', '有前期主升浪基因（一年）', c2, d2),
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

    pos = zone(c, m20, m60, off_hi, off_lo, ret60)
    extra = {
        'pos': pos,
        'off_hi': round(off_hi, 1),
        'off_lo': round(off_lo, 1),
        'ret60': round(ret60, 1),
        'ret120': round(ret120, 1),
        'maxup_g': round(maxup_g, 0),
        'maxup1y': round(maxup250, 0),
        'gene_ago': gene_ago,
        'zt250': zt250,
        'zt60': zt60,
        'win_n': win_n,
        'ma20': round(m20, 2) if m20 else None,
        'ma60': round(m60, 2) if m60 else None,
        'vol_r': round(vol_r, 2),
    }
    if src == 'zb':
        ztp = float(item.get('ztp') or 0) / 1000.0
        gap = ((ztp - c) / ztp * 100) if ztp else 99.0
        lb_prev = _lb_prev(k)
        extra.update({
            'ztp': round(ztp, 2),
            'gap_zt': round(gap, 2),
            'lb_prev': lb_prev,
            'zbt': zb_type(gap, int(item.get('zbc') or 0), hs, lb_prev, vol_r),
        })
    return score, conds, gate, extra


def _tier(src, gate, c5, c6, extra):
    """档位：只描述六条的完成度，不掺位置（位置是另一维）"""
    if src == 'zb':
        return extra['zbt']
    if not gate:
        return '不合格'
    if c5 and c6:
        return '妖相足'
    if c5:
        return '观察 · 差启动 K'
    if c6:
        return '观察 · 差量能'
    return '只是涨停'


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
    kfail = []
    tasks = []
    for src, lst in (('zt', zt), ('zb', zb)):
        for x in lst:
            code = x.get('c') or ''
            if not code:
                continue
            tags = [t.get('name') for t in ((concept.get(code) or {}).get('tags') or [])][:6]
            k = kline(code)
            time.sleep(0.4)      # 腾讯/东财都对连续请求敏感，慢一点更稳
            tasks.append((src, x, tags, k, code))

    # 🚨 当日 K 必须在 judge 之前补齐：judge 的每一条判据都取 k[-1]，
    #    末根停在昨天就等于拿昨天的量能去判今天的板（量比、炸板、放量假信号全错）。
    #    同花顺兜底时这是常态，所以补根不能省。
    fixed = _fill_today([(c, k) for _, _, _, k, c in tasks], d)
    if fixed:
        print('[yao] 快照补当日 K：%d 只' % fixed)

    for src, x, tags, k, code in tasks:
            j = judge(x, tags, k, d, src)
            base = {
                'c': code, 'n': x.get('n') or '', 'ind': x.get('hybk') or '',
                'pct': round(float(x.get('zdp') or 0), 2),
                'lb': int(x.get('lbc') or 0) or 1,
                'hs': round(float(x.get('hs') or 0), 1),
                'zbc': int(x.get('zbc') or 0),
                'amt': round(float(x.get('amount') or 0) / 1e8, 1),
                'tags': tags,
                'grp': '涨停' if src == 'zt' else '炸板',
            }
            if not j:
                kfail.append('%s %s' % (code, base['n']))
                base.update({'score': None, 'state': '数据不足', 'pos': '—',
                             'tier': '数据不足',
                             'note': '日 K 取不到，不做判断（不是不合格）'})
                rows.append(base)
                continue
            score, conds, gate, extra = j
            c3, c4, c5, c6 = [x2[2] for x2 in conds[2:]]
            tier = _tier(src, gate, c5, c6, extra)
            miss = [x2[1] for x2 in conds if not x2[2]]
            base.update(extra)
            if src == 'zb':
                # 炸板池没有 lbc 字段，连板数得自己从日 K 数（炸之前连了几个 + 今天这根）
                base['lb'] = int(extra.get('lb_prev') or 0) + 1
            base.update({
                'score': score, 'gate': gate, 'tier': tier,
                'hit': [x2[0] for x2 in conds if x2[2]],
                'miss': miss,
                'conds': [{'k': x2[1], 'ok': x2[2], 'v': x2[3]} for x2 in conds],
                'state': tier if src == 'zt' else ('炸板 · %s' % extra['zbt']),
                'buy': ('次日只看弱转强或分歧低吸：高开 3 至 5% 快速换手且分时均线不破，'
                        '或低开后放量翻红吃掉早盘抛压；低开低走破位直接放弃'
                        if (gate and (c5 or c6) and extra['pos'] != '主升中') else ''),
            })
            rows.append(base)

    rows.sort(key=lambda r: (r['grp'] != '涨停',
                             not r.get('gate'),
                             -(r.get('score') if r.get('score') is not None else -1),
                             -r.get('amt', 0)))

    # 🚨 熔断：K 线大面积取不到时绝不能把「全是数据不足」写进 yao.json——
    #    那会让页面显示 0 只妖，等于静默失败。保留上一次的有效文件，宁可旧不可假。
    if rows and len(kfail) > max(6, 0.35 * len(rows)):
        print('[yao] !! %d/%d 只 K 线取不到，判定为接口限流或断网，'
              '本次不覆盖 yao.json（保留上一次有效数据）' % (len(kfail), len(rows)))
        return None

    def cnt(pred):
        return sum(1 for r in rows if pred(r))

    out = {
        'date': d,
        'asof': now.strftime('%Y-%m-%d %H:%M'),
        'rules': [{'k': a, 'v': b} for a, b in RULES],
        'pos_doc': [{'k': a, 'v': b} for a, b in POS_DOC],
        'zbt_doc': [{'k': a, 'v': b} for a, b in ZBT_DOC],
        'window': {'days': W, 'gene_up': GENE_UP, 'gene_zt': GENE_ZT,
                   'kn': KN, 'skip': SKIP},
        'kfail': kfail,
        'ksrc': SRC_STAT,          # 各数据源各喂了多少只（诊断用，页面也显示）
        'kfixed': fixed,           # 靠快照补当日 K 的只数
        'stat': {
            'zt': len(zt), 'zb': len(zb), 'rows': len(rows),
            'scored': cnt(lambda r: r.get('score') is not None),
            'noscore': cnt(lambda r: r.get('score') is None),
            'hot': cnt(lambda r: r.get('tier') == '妖相足' and r.get('pos') != '主升中'),
            'watch': cnt(lambda r: str(r.get('tier', '')).startswith('观察')
                         and r.get('pos') != '主升中'),
            'rising': cnt(lambda r: r.get('pos') == '主升中' and r['grp'] == '涨停'),
            'rising_zb': cnt(lambda r: r.get('pos') == '主升中' and r['grp'] == '炸板'),
            'plain': cnt(lambda r: r.get('tier') == '只是涨停'),
            'bad': cnt(lambda r: r.get('tier') == '不合格'),
            'broken': cnt(lambda r: r.get('pos') == '破位下行'),
            'z_div': cnt(lambda r: r.get('zbt') == '分歧'),
            'z_mid': cnt(lambda r: r.get('zbt') == '天量换手'),
            'z_weak': cnt(lambda r: r.get('zbt') == '弱分歧'),
            'z_out': cnt(lambda r: r.get('zbt') == '出货'),
        },
        'rows': rows,
    }
    os.makedirs(os.path.join(OUT, d), exist_ok=True)
    tag = os.environ.get('YAO_TAG')
    p = os.path.join(OUT, d, 'yao%s.json' % (('_' + tag) if tag else ''))
    json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    s = out['stat']
    print('[yao] %s 写入 yao.json：涨停 %d／炸板 %d' % (d, len(zt), len(zb)))
    print('   妖相足 %d／观察 %d／已在主升 %d／只是涨停 %d／不合格 %d'
          % (s['hot'], s['watch'], s['rising'], s['plain'], s['bad']))
    print('   K 线来源 %s；快照补当日 %d 只'
          % ('、'.join('%s %d' % (k, v) for k, v in SRC_STAT.items()) or '—', fixed))
    print('   炸板：分歧 %d／天量换手 %d／弱分歧 %d／出货 %d'
          % (s['z_div'], s['z_mid'], s['z_weak'], s['z_out']))
    return p


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else None)
