# -*- coding: utf-8 -*-
"""step10_sides.py — 个股三路归类：老周期抱团 / 新周期核心 / 超跌反弹

用户 12-02 要求：这类判断不能不做，但机器吃不准的必须标出来便于人工核对。

⚠️ 分类单元是**个股**不是概念。12-02 首版用概念做单位，结果所有概念共享同一只 5 板股
（证通电子一人挂 7 个标签），全部被判成「老周期抱团」，完全失真。个股才是资金下注的对象，
题材只用来度量「梯队有没有形成」。

判据全部可复算，写死在下面，不随情绪变动：

  超跌反弹   首板 且 同题材涨停 ≤2（无梯队） 且 20 日跌幅 ≤ -15%
             跌幅取不到就降级并标记，不硬判
  老周期抱团 连板 ≥4（已经走了多日、位置高）
             连板 ≥5 → 高置信；=4 → 中；同题材首板 ≥3 → 标「可能是主升中继」
  新周期核心 连板 2至3 且 同题材首板 ≥2（有高度也有新面孔）
             同题材首板 ≥3 且 当天首封 ≤10:00 → 高置信
  首板发酵   首板 且 同题材涨停 ≥3（新方向刚起，还没走成梯队）→ 中置信
  未定型     其余

消息面：在当日财联社快讯里按「题材关键词 + 个股名」匹配，命中的原文摘要作为催化证据；
找不到就明说「当日快讯未见直接催化」，不编。
"""
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, 'cache')
OUT = os.path.join(BASE, 'out')

CAT_CN = {
    # 🚨 2026-12-04 用户定：分组标题直接写「老周期／新周期／超跌」，
    #    一眼能对上他要的三分，细分（启动/扩散）挂在后面当小注。
    #    原来叫「新周期核心／首板发酵／无梯队首板」，三个名字看不出跟三分类的关系。
    'old': '老周期 · 高位抱团',
    'new': '新周期 · 核心启动',
    'seed': '新周期 · 首板扩散',
    'rebound': '超跌 · 跌下来的反弹',
    'solo': '无梯队首板 · 哪个都不是',
    'unclear': '未定型 · 中位跟风',
}
# 顺序＝先老后新（老周期是「钱还在里面」，新周期是「钱在进场」，超跌是「钱来抄底」），
# 新周期两块必须挨着，中间不能插别的，否则「扩散」看不出是「启动」的延伸。
ORDER = ['old', 'new', 'seed', 'rebound', 'solo', 'unclear']

# 泛盘面复述类快讯，不构成个股催化，匹配时必须剔除
NEWS_NOISE = ('收评', '午评', '早间新闻', '晚间新闻', '盘前要闻', '连板股分析',
              '涨停分析', '主力资金监控', '三大指数', '盯盘数据', '两市成交',
              '沪深两市', '复盘', '收盘：', '开盘：', '投资日历', '早知道',
              '公告速递', '机构调研', '龙虎榜')


def load(p, default=None):
    try:
        with io.open(p, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def hhmm(fbt):
    s = str(int(fbt)).zfill(6)
    return '%s:%s' % (s[:2], s[2:4])


def main_theme(x, concept):
    """取该股最强的一个题材标签（rank 最小 = 该股所属最强概念）"""
    cg = concept.get(x.get('c')) or {}
    tags = cg.get('tags') or []
    if not tags:
        return None
    tags = sorted(tags, key=lambda t: t.get('rank') or 999)
    return tags[0].get('name')


def peers_of(theme, pool, concept):
    """同题材涨停股（含自己），用于度量梯队"""
    if not theme:
        return []
    out = []
    for y in pool:
        cg = concept.get(y.get('c')) or {}
        if theme in [t.get('name') for t in (cg.get('tags') or [])]:
            out.append(y)
    return out


def _tencent_kline(sym, n=120):
    url = ('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,qfq'
           % (sym, n))
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    d = json.load(urllib.request.urlopen(req, timeout=8))
    k = d['data'][sym]
    rows = k.get('qfqday') or k.get('day') or []
    return [(r[0], float(r[2])) for r in rows], True   # True = 已复权


def _sina_kline(sym, n=120):
    url = ('https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/'
           'CN_MarketData.getKLineData?symbol=%s&scale=240&ma=no&datalen=%d' % (sym, n))
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0', 'Referer': 'https://finance.sina.com.cn'})
    raw = urllib.request.urlopen(req, timeout=8).read().decode('utf-8', 'ignore')
    raw = re.sub(r'([{,])(\w+):', r'\1"\2":', raw)
    d = json.loads(raw)
    return [(x['day'], float(x['close'])) for x in d], False  # False = 未复权


RET20_CACHE = {}


def fetch_ret20(code, date):
    """返回 (20日涨跌幅%, 截断后根数, 总根数, 数据源, 是否复权)。取不到返回 (None,0,0,'','')。

    🚨 腾讯 kline 有频率限制：本机连发几十次后整段返回 501（12-02 实测），所以
       ①同一交易日内结果落盘复用 ②失败自动切新浪 ③再失败就老实返回 None，绝不编。
    """
    key = '%s_%s' % (date, code)
    if key in RET20_CACHE:
        return RET20_CACHE[key]
    sym = ('sh' if str(code).startswith(('6', '5', '9')) else 'sz') + str(code)
    rows, adj, src = None, None, ''
    for attempt in range(2):
        try:
            rows, adj = _tencent_kline(sym)
            src = '腾讯'
            break
        except Exception:
            if attempt == 0:
                time.sleep(0.6)
    if rows is None:
        try:
            rows, adj = _sina_kline(sym)
            src = '新浪'
        except Exception:
            rows = None
    if not rows:
        RET20_CACHE[key] = (None, 0, 0, '', '')
        return RET20_CACHE[key]
    total = len(rows)
    rows = [(d, c) for d, c in rows if d.replace('-', '') <= date]
    if len(rows) < 21:
        RET20_CACHE[key] = (None, len(rows), total, src, adj)
        return RET20_CACHE[key]
    last, base = rows[-1][1], rows[-21][1]
    val = round((last / base - 1) * 100, 1) if base > 0 else None
    RET20_CACHE[key] = (val, len(rows), total, src, adj)
    return RET20_CACHE[key]


def news_hits(cls, keywords, limit=1):
    """按关键词找快讯，剔除泛盘面复述类条目，避免把「收评」当成个股催化。"""
    if not cls:
        return []
    its = (cls.get('items') or []) + (cls.get('important') or [])
    hits = []
    seen = set()
    for x in its:
        txt = (x.get('brief') or '') + (x.get('text') or '')
        if any(z in txt[:40] for z in NEWS_NOISE):
            continue
        for kw in keywords:
            if kw and kw in txt:
                i = x.get('id')
                if i in seen:
                    break
                seen.add(i)
                hits.append({'time': x.get('time') or '', 'level': x.get('level') or '',
                             'brief': (x.get('brief') or '')[:72], 'kw': kw})
                break
        if len(hits) >= limit:
            break
    return hits


def classify_one(lb, ct, days_n, t_first, peer_n, peer_first, peer_maxlb, peers_at_max):
    """返回 (cat, conf, why[], flag)。peers_at_max = 同题材里与最高板同高的只数（含自己）"""
    why = []
    flag = ''

    # 1 首板：跟风发酵 / 无梯队首板（是不是超跌，由调用方用 20 日跌幅再判）
    if lb <= 1:
        if peer_n >= 3 and peer_maxlb >= 2:
            why.append('首板，同题材有 %d 家一起涨，方向在扩散' % peer_n)
            why.append('同题材已有 %d 板打头，它属于跟风位' % peer_maxlb)
            return 'seed', 'mid', why, '首板跟风位，不是本轮核心'
        if peer_n >= 3:
            why.append('首板，同题材有 %d 家一起涨，但还没有 2 板打头' % peer_n)
            return 'seed', 'mid', why, ''
        why.append('首板，同题材只有 %d 家涨停，没有梯队' % peer_n)
        return 'solo', 'mid', why, ''

    # 2 高位：老周期抱团
    if lb >= 4:
        why.append('已经连续 %d 个涨停，位置在高位' % lb)
        if days_n and ct and days_n >= 5:
            why.append('%d 天 %d 板，是反复涨停的老面孔' % (days_n, ct))
        # 先看新面孔：高位 + 大量首板跟进 = 主升中继，不能一句「抱团」带过
        if peer_first >= 3 and peer_n and peer_first / peer_n >= 0.5:
            why.append('同题材 %d 家里有 %d 家是首板，新面孔还在大量涌入' % (peer_n, peer_first))
            return 'old', 'mid', why, \
                '高位仍有 %d 家首板跟进，抱团与主升中继难区分' % peer_first
        if peers_at_max <= 1:
            why.append('同题材没有第二只同高的票，高度只剩它自己')
            return 'old', ('high' if lb >= 5 else 'mid'), why, ''
        why.append('同题材还有 %d 只同为 %d 板，是并列高度' % (peers_at_max - 1, lb))
        return 'old', ('high' if lb >= 5 else 'mid'), why, ''

    # 3 中位连板：新周期核心，但要排除老周期内部的中位跟风
    if lb in (2, 3):
        if peer_maxlb - lb >= 2:
            why.append('%d 板，但同题材已有 %d 板在打头' % (lb, peer_maxlb))
            why.append('比高位龙头低 %d 档，属于老周期内部的中位跟风' % (peer_maxlb - lb))
            return 'unclear', 'mid', why, '同题材有更高龙头，本票不是新方向起点'
        why.append('%d 板，位置不高，属于启动段' % lb)
        if peer_first >= 2:
            why.append('同题材有 %d 家首板跟进，梯队正在形成' % peer_first)
            conf = 'high' if (peer_first >= 3 and t_first <= 100000) else 'mid'
            return 'new', conf, why, ''
        why.append('但同题材只有 %d 家首板，接力稀薄' % peer_first)
        return 'new', 'mid', why, '梯队不成型，缺后续接力，新周期定性偏弱'

    return 'unclear', 'low', why, '结构不满足任何一类硬条件'


def ensure_cls(date):
    """取当日财联社快讯。

    🚨 step10 在 run_all 里排在 build_site 之前，而快讯缓存是 build_site 才抓的，
    导致归类里的「催化」全部为空（12-02 云端实测 0/33 命中）。这里自己兜一次：
    有缓存直接用，没有就用子进程抓，硬超时 100 秒，抓不到就返回空、不阻断。
    """
    p = os.path.join(CACHE, 'cls_%s.json' % date)
    if os.path.exists(p) and os.path.getsize(p) > 200:
        return load(p, {}) or {}
    tmp = p + '.tmp'
    ds = '%s-%s-%s' % (date[:4], date[4:6], date[6:])
    try:
        r = subprocess.run([sys.executable, os.path.join(BASE, 'cls_news.py'),
                            '--out', tmp, ds],
                           timeout=100, capture_output=True, cwd=BASE)
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 200:
            os.replace(tmp, p)
            print('[cls] 快讯已抓取并缓存')
        else:
            print('[cls] 快讯抓取失败（退出码 %s），催化将为空' % r.returncode)
    except Exception as e:
        print('[cls] 快讯抓取出错：%s' % e)
    return load(p, {}) or {}


def main(date):
    pk = load(os.path.join(CACHE, 'pool_%s.json' % date), {})
    pool = ((pk or {}).get('zt') or {}).get('pool') or []
    if not pool:
        print('涨停池为空，跳过')
        return 2
    metrics = load(os.path.join(OUT, date, 'metrics.json'), {}) or {}
    concept = load(os.path.join(CACHE, 'concept_%s.json' % date), {}) or {}
    cls = ensure_cls(date)

    rows = []
    for x in pool:
        lb = int(x.get('lbc') or 1)
        t_first = int(x.get('fbt') or 0)
        zt = x.get('zttj') or {}
        days_n = zt.get('days')
        ct = zt.get('ct')
        theme = main_theme(x, concept)
        peers = peers_of(theme, pool, concept)
        # 🚨 泛概念（成员 >15 家）会把「同题材首板数」吹到十几家，让高位股看起来像主升中继。
        # 这时改用东财行业口径度量梯队——同一行业才是真正抢同一批资金的钱。
        if len(peers) > 15:
            ind = x.get('hybk') or ''
            if ind:
                peers = [p for p in pool if (p.get('hybk') or '') == ind]
                theme_used = ind + '（行业口径）'
            else:
                theme_used = theme or ''
        else:
            theme_used = theme or ''
        peer_n = len(peers)
        peer_first = sum(1 for p in peers if int(p.get('lbc') or 1) <= 1)
        peer_maxlb = max([int(p.get('lbc') or 1) for p in peers] or [lb])
        peers_at_max = sum(1 for p in peers if int(p.get('lbc') or 1) == peer_maxlb)

        cat, conf, why, flag = classify_one(lb, ct, days_n, t_first,
                                            peer_n, peer_first, peer_maxlb, peers_at_max)

        # 无梯队首板：只有 20 日跌幅够深才算超跌反弹，否则老实叫「无梯队首板」
        ret20 = None
        if cat == 'solo':
            ret20, nbars, ntotal, ksrc, kadj = fetch_ret20(x.get('c'), date)
            if ret20 is not None and not kadj:
                note = (note + '；' if note else '') + '跌幅用新浪未复权数据'
            if ret20 is None:
                flag = (flag + '；' if flag else '') + '日K 取不到，无法判断是否超跌'
            elif ntotal < 45:
                # 次新股：跌幅是上市后自然回落，不构成超跌
                flag = (flag + '；' if flag else '') + \
                    '上市仅 %d 个交易日（不足 45），跌幅不具可比性，不能算超跌' % ntotal
            elif ret20 <= -15:
                cat = 'rebound'
                conf = 'high'
                why.append('20 日跌幅 %.1f%%，达到超跌标准' % ret20)
            elif ret20 <= -8:
                cat = 'rebound'
                conf = 'mid'
                why.append('20 日跌幅 %.1f%%，跌幅偏浅但接近超跌' % ret20)
                flag = (flag + '；' if flag else '') + '跌幅未到 -15%，超跌程度偏浅'
            else:
                # 跌幅拿到了、确认不是超跌，这是「有依据的判断」，不是存疑
                conf = 'mid'
                why.append('20 日 %+.1f%%，不属于超跌' % ret20)
                flag = (flag + '；' if flag else '') + \
                    '20 日 %+.1f%%，未达超跌标准' % ret20

        # 消息面证据：先按个股名，再按题材。只是信息缺失，不算判断存疑
        note = ''
        hits = news_hits(cls, [x.get('n')])
        kw_src = '个股'
        if not hits and theme:
            kw = re.sub(r'(概念|板块|\(.*?\))', '', theme)
            hits = news_hits(cls, [kw])
            kw_src = '题材'
        if not hits:
            note = '当日快讯未见直接催化'
        if not theme:
            note = (note + '；' if note else '') + '无概念标签，梯队无法度量'
            if cat in ('rebound', 'solo'):
                # 「无梯队」这个前提没法验证，不能给高置信
                conf = 'mid'
                flag = (flag + '；' if flag else '') + \
                    '无概念标签，「无梯队」无法证实，超跌定性只能算中等把握'

        # 封板质量：开板次数过多先怀疑接口，不当确定事实
        zbc = int(x.get('zbc') or 0)
        if zbc >= 20:
            flag = (flag + '；' if flag else '') + '开板 %d 次，异常高频，建议核对行情接口' % zbc
            if conf == 'high':
                conf = 'mid'
        elif zbc >= 4:
            note = (note + '；' if note else '') + '开板 %d 次，封板质量差' % zbc

        rows.append({
            'n': x.get('n'), 'c': x.get('c'), 'lb': lb, 't': hhmm(t_first),
            'ind': x.get('hybk') or '', 'theme': theme_used,
            'zbc': zbc, 'ct': ct, 'days_n': days_n,
            'peer_n': peer_n, 'peer_first': peer_first, 'peer_maxlb': peer_maxlb,
            'peers_at_max': peers_at_max,
            'cat': cat, 'ccn': CAT_CN[cat], 'conf': conf,
            'why': why, 'flag': flag, 'note': note,
            'hits': hits, 'hit_src': kw_src if hits else '',
            'ret20': ret20,
            'hs': round(float(x.get('hs') or 0), 1),
            'amt': round(float(x.get('amount') or 0) / 1e8, 1),
        })


    rows.sort(key=lambda r: (ORDER.index(r['cat']), -r['lb'], -r['amt']))
    groups = []
    for c in ORDER:
        items = [r for r in rows if r['cat'] == c]
        if not items:
            continue
        # 🚨 2026-12-04 用户定：说几只就列几只，数据层不再截断（原来只留前 10 条，
        #    页面显示「另有 N 只未逐条列出」，等于给了个数字却看不到票）
        groups.append({'cat': c, 'cn': CAT_CN[c], 'n': len(items), 'items': items})

    # 待核对清单：只收「真的两可」和「数据可疑」，弱提示一律降到 note 不占清单
    SERIOUS = ('难区分', '异常高频', '不是新方向起点', '无法证实', '不具可比性')
    checks = []
    for r in rows:
        if r['conf'] == 'low' or any(k in r['flag'] for k in SERIOUS):
            checks.append({'n': r['n'], 'c': r['c'], 'ccn': r['ccn'],
                           'conf': r['conf'], 'flag': r['flag']})
    data = {
        'date': date,
        'groups': groups,
        'checks': checks,
        'stat': {
            'zt': len(rows),
            'high': sum(1 for r in rows if r['conf'] == 'high'),
            'mid': sum(1 for r in rows if r['conf'] == 'mid'),
            'low': sum(1 for r in rows if r['conf'] == 'low'),
            'need_check': len(checks),
        },
    }
    dp = os.path.join(OUT, date)
    if not os.path.isdir(dp):
        os.makedirs(dp)
    io.open(os.path.join(dp, 'sides.json'), 'w', encoding='utf-8').write(
        json.dumps(data, ensure_ascii=False, indent=1))

    print('=== 个股三路归类 %s ===' % date)
    for g in groups:
        print('\n【%s】%d 只' % (g['cn'], g['n']))
        for r in g['items']:
            print('  %s %s %d板 %s | %s | 同题材%d家(首板%d,最高%d) | %s'
                  % (r['c'], r['n'], r['lb'], r['t'], r['theme'],
                     r['peer_n'], r['peer_first'], r['peer_maxlb'], r['conf']))
            for w in r['why']:
                print('      ·', w)
            if r['hits']:
                print('      催化:', r['hits'][0]['brief'][:56])
            if r['flag']:
                print('      ⚠️', r['flag'])
    s = data['stat']
    print('\n统计：涨停 %d 只｜高置信 %d／中 %d／低 %d｜待核对 %d'
          % (s['zt'], s['high'], s['mid'], s['low'], s['need_check']))
    return 0


if __name__ == '__main__':
    d = sys.argv[1] if len(sys.argv) > 1 else None
    if not d:
        print('用法: python step10_sides.py 20261201')
        sys.exit(1)
    sys.exit(main(d))
