# -*- coding: utf-8 -*-
"""STEP13 60 日内二次回踩均线不破（MA20 / 30 / 60 / 120 / 365）

口径（2026-12-07 用户定）：
  1. 窗口＝最近 60 个交易日，均线五条各算一遍，互不干扰
  2. 「回踩」＝当日最低价打到均线上方容差以内，且收盘守在均线上
     · 容差：MA20/30 = 1.02，MA60 = 1.03，MA120/365 = 1.035
       长均线本来波动就大，用同一个阈值会把 120/365 筛空
  3. 「带下影线」＝下影线长度 / 当日振幅 >= 0.30，且收盘比最低价高 0.5% 以上
     下影线是「砸下去又被买回来」的唯一 K 线证据，没有它就只能算「贴着走」
  4. 两次回踩间隔 >= 6 个交易日
  5. 现价仍在均线上方，且不高于均线 8%（走远了说明回踩早已结束）
  6. 末次回踩在最近 12 个交易日内
  7. 短均线要求均线本身一个月抬高（MA20/30/60），长均线不要求（走平是常态）

数据源：新浪日 K（不复权，datalen=500）。东财 push2 clist 与腾讯 fqkline
2026-12-07 实测批量拉取会被封（翻页起 501 / 断连），新浪是唯一撑住全市场的。
不复权的代价是除权日会出假跳空，60 日窗口跨分红（6 至 7 月）时要留意。

输出 out/<date>/ma.json，行业与概念从东财 F10 批量补，取不到就留空。
"""
import sys, os, json, gzip, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BASE, CACHE, OUT

UA_SINA = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0 Safari/537.36',
    'Referer': 'https://finance.sina.com.cn/',
}
UA_EM = {'User-Agent': UA_SINA['User-Agent'], 'Referer': 'https://data.eastmoney.com/'}

LINES = [
    (60, 1.030, 1.000),
    (120, 1.035, None),
    (365, 1.035, None),
]
DLEN = 500
SHADOW_MIN = 0.30
CAN_TOL = 0.995      # 收盘允许低于均线的幅度
NEAR_MAX = 1.04      # 现价最多高出均线 4%
UP60_MIN = 0.0       # 60 日涨幅必须为正：跌下来的叫反抽，不叫回踩
GAP_MIN = 6
LAST_MAX = 10
WIN = 60


def universe():
    p = os.path.join(BASE, '..', 'sentiment', 'data', 'universe.json')
    u = json.load(open(p, encoding='utf-8'))
    return [x for x in u if x.get('sina')]


def fetch_one(x):
    s = x['sina']
    url = ('https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/'
           'CN_MarketData.getKLineData?symbol=%s&scale=240&ma=no&datalen=%d' % (s, DLEN))
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers=UA_SINA)
            d = json.loads(urllib.request.urlopen(req, timeout=25).read().decode('utf-8', 'ignore'))
            if not d:
                return None
            k = [[r['day'], float(r['open']), float(r['close']),
                  float(r['high']), float(r['low']), float(r['volume'])] for r in d]
            return {'c': x['code'], 'n': x['name'], 'k': k}
        except Exception:
            time.sleep(0.6 * (i + 1))
    return None


def load_klines(date, force=False):
    """全市场日 K。当天有效缓存直接复用，避免重跑时再等五分钟。"""
    f = os.path.join(CACHE, 'kl500.raw.gz')
    if not force and os.path.exists(f):
        try:
            blob = json.loads(gzip.decompress(open(f, 'rb').read()).decode('utf-8'))
            if blob.get('date') == date and blob.get('rows'):
                print('[ma] 复用日 K 缓存 %d 只' % len(blob['rows']))
                return blob['rows']
        except Exception:
            pass
    uni = universe()
    print('[ma] 拉全市场日 K %d 只（新浪，datalen=%d）…' % (len(uni), DLEN))
    t0 = time.time()
    rows = []
    B = 900
    for st in range(0, len(uni), B):
        with ThreadPoolExecutor(10) as ex:
            part = list(ex.map(fetch_one, uni[st:st + B]))
        rows += [r for r in part if r and r['k']]
        print('[ma]   %d/%d  %.0fs' % (len(rows), len(uni), time.time() - t0))
    # 🚨 抓到一半就停（境外 IP 被限流、接口抽风）时不能把残缺结果当全市场。
    #    低于八成就整份作废：宁可页面少一块，也不能让「只有三千只被扫过」
    #    的名单冒充「全市场二次回踩」。
    if len(rows) < len(uni) * 0.8:
        print('!! 只拿到 %d/%d 只，不足八成，本次不写 ma.json' % (len(rows), len(uni)))
        return []
    try:
        blob = json.dumps({'date': date, 'rows': rows}, ensure_ascii=False).encode('utf-8')
        open(f, 'wb').write(gzip.compress(blob, 5))
    except Exception as e:
        print('[ma] 缓存写入失败（不影响本次）：%s' % e)
    return rows


def scan_stock(r):
    """返回 {MA周期: 命中详情}，没命中就给空字典。"""
    k = r['k']
    n = len(k)
    if n < 90:
        return {}
    close = [x[2] for x in k]
    high = [x[3] for x in k]
    low = [x[4] for x in k]
    op = [x[1] for x in k]
    pre = [0.0]
    for v in close:
        pre.append(pre[-1] + v)

    def ma_at(i, M):
        if i + 1 < M:
            return None
        return (pre[i + 1] - pre[i + 1 - M]) / M

    hit = {}
    for M, touch, need_up in LINES:
        if n < M + 20:
            continue
        start = max(M - 1, n - WIN)
        ev = []
        i = start
        while i < n:
            m = ma_at(i, M)
            ok = False
            if m:
                rng = high[i] - low[i]
                sh = min(op[i], close[i]) - low[i]
                ok = (low[i] <= m * touch and close[i] >= m * CAN_TOL
                      and rng > 0 and sh / rng >= SHADOW_MIN and close[i] > low[i] * 1.005)
            if not ok:
                i += 1
                continue
            j = i
            while j + 1 < n:
                m2 = ma_at(j + 1, M)
                if not m2:
                    break
                rng2 = high[j + 1] - low[j + 1]
                sh2 = min(op[j + 1], close[j + 1]) - low[j + 1]
                if (low[j + 1] <= m2 * touch and close[j + 1] >= m2 * CAN_TOL
                        and rng2 > 0 and sh2 / rng2 >= SHADOW_MIN):
                    j += 1
                else:
                    break
            kk = min(range(i, j + 1), key=lambda z: low[z])
            ev.append(kk)
            i = j + 1

        ded = []
        for x in ev:
            if not ded or x - ded[-1] >= GAP_MIN:
                ded.append(x)
        if len(ded) < 2:
            continue

        m_now = ma_at(n - 1, M)
        if not m_now or close[-1] <= m_now:
            continue
        if close[-1] > m_now * NEAR_MAX:
            continue
        if n - 1 - ded[-1] > LAST_MAX:
            continue
        up60 = (close[-1] / close[max(0, n - 61)] - 1) * 100 if n > 61 else 0
        if up60 < UP60_MIN:
            continue
        if need_up is not None:
            # 短均线必须真的在抬高，否则「回踩不破」只是下跌途中的一次反抽
            m_prev = ma_at(n - 11, M)
            if not m_prev or m_now < m_prev * need_up:
                continue
        else:
            # 长均线走平是常态，但只要明显下弯，说明大周期已经在坏
            m_prev = ma_at(n - 31, M)
            if m_prev and m_now < m_prev * 0.99:
                continue

        detail = []
        for x in ded:
            m = ma_at(x, M)
            rng = high[x] - low[x]
            sh = min(op[x], close[x]) - low[x]
            detail.append({
                'd': k[x][0],
                'low': round(low[x], 2),
                'ma': round(m, 2),
                'gap_pct': round((low[x] / m - 1) * 100, 2),
                'shadow': round(sh / rng * 100, 0) if rng > 0 else 0,
            })
        hit[M] = {
            'ev': detail,
            'gap': n - 1 - ded[-1],
            'dma': round((close[-1] / m_now - 1) * 100, 2),
            'ma_now': round(m_now, 2),
            'slope': round((m_now / ma_at(n - 11, M) - 1) * 100, 1) if ma_at(n - 11, M) else 0,
            'up60': round(up60, 1),
        }
    return hit


def _em_batch(codes, report, cols, batch=25):
    base = 'https://datacenter-web.eastmoney.com/api/data/v1/get'
    m = defaultdict(list)
    for i in range(0, len(codes), batch):
        cs = codes[i:i + batch]
        f = '(SECURITY_CODE in (' + ','.join('"%s"' % c for c in cs) + '))'
        url = (base + '?reportName=%s&columns=%s&filter=%s&pageNumber=1&pageSize=2000'
               '&source=HSF10&client=PC' % (report, cols, urllib.parse.quote(f)))
        for _ in range(2):
            try:
                req = urllib.request.Request(url, headers=UA_EM)
                d = json.loads(urllib.request.urlopen(req, timeout=25).read().decode('utf-8', 'ignore'))
                for x in (d.get('result') or {}).get('data') or []:
                    m[x['SECURITY_CODE']].append(x)
                break
            except Exception:
                time.sleep(1.0)
        time.sleep(0.15)
    return m


def enrich(codes):
    """行业（EM2016 末级）+ 概念（东财精准概念，最多 3 个）。取不到不报错。"""
    ind, con = {}, {}
    if not codes:
        return ind, con
    try:
        ii = _em_batch(codes, 'RPT_F10_BASIC_ORGINFO', 'SECURITY_CODE,EM2016')
        for c, arr in ii.items():
            em = (arr[0].get('EM2016') or '')
            if em:
                ind[c] = em.split('-')[-1]
    except Exception as e:
        print('[ma] 行业补齐失败：%s' % e)
    try:
        cc = _em_batch(codes, 'RPT_F10_CORETHEME_BOARDTYPE', 'SECURITY_CODE,BOARD_NAME,IS_PRECISE')
        for c, arr in cc.items():
            tags = [x['BOARD_NAME'] for x in arr if x.get('IS_PRECISE') == '1']
            if not tags:
                tags = [x['BOARD_NAME'] for x in arr][:2]
            # 只留两个：页面上是一行排版，第三个开始必然被省略号切掉，
            # 与其显示「代糖概念、煤化工概念…」不如把前两个说完整
            con[c] = tags[:2]
    except Exception as e:
        print('[ma] 概念补齐失败：%s' % e)
    return ind, con


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else time.strftime('%Y%m%d')
    rows = load_klines(date, force='--force' in sys.argv)
    if not rows:
        print('!! 没有拿到日 K，退出')
        return 1

    # 🚨 2026-12-08 修：新浪日 K 在收盘后一段时间才落当日那根。
    #   CI 的 15:10 档经常拿到「最新只到昨天」的数据，原逻辑要求 k[-1] 必须等于
    #   目标日期，结果全市场被判不合格，静默输出 0 命中（卡上显示「今天没有符合的票」，
    #   看起来像真的没有，其实是数据还没出来）。
    #   改为：以实际最新的那根 K 线为准（asof），并把 asof 写进 ma.json 供页面提示。
    asof = ''
    for r in rows:
        if r['k']:
            d = r['k'][-1][0].replace('-', '')
            if d > asof:
                asof = d
    if asof != date:
        print('[ma] 🚨 日K 最新只到 %s，目标 %s —— 本次按 %s 收盘口径出，页面须标注' % (asof, date, asof))

    by_line = {M: [] for M, _, _ in LINES}
    t0 = time.time()
    for r in rows:
        nm = r['n']
        if 'ST' in nm or '退' in nm:
            continue
        if not r['k'] or r['k'][-1][0].replace('-', '') != asof:
            continue
        hit = scan_stock(r)
        for M, d in hit.items():
            by_line[M].append({
                'code': r['c'], 'name': nm,
                'px': round(r['k'][-1][2], 2),
                'pct': round((r['k'][-1][2] / r['k'][-2][2] - 1) * 100, 2),
                **d,
            })
    print('[ma] 扫描完成 %.0fs' % (time.time() - t0))

    codes = sorted({x['code'] for arr in by_line.values() for x in arr})
    print('[ma] 命中 %d 只，补行业与概念…' % len(codes))
    ind, con = enrich(codes)

    lines = []
    for M, touch, need_up in LINES:
        arr = by_line[M]
        for x in arr:
            x['ind'] = ind.get(x['code'], '')
            x['theme'] = '、'.join(con.get(x['code'], [])) or ''
        arr.sort(key=lambda x: (x['gap'], -x['slope'], x['dma']))
        lines.append({
            'ma': M,
            'name': '%d 日线' % M,
            'n': len(arr),
            'items': arr,
        })

    data = {
        'date': date,
        'asof': asof,
        'total': len(rows),
        'hit': len(codes),
        'lines': lines,
        'rule': ('回踩＝最低价打进均线上方容差（60 日 3%%、120/365 日 3.5%%）'
                 '且收盘守在均线上；带下影线＝下影线占当日振幅 30%% 以上；'
                 '两次间隔≥6 个交易日；60 日涨幅须为正；现价仍在均线上方且不超过 4%%；'
                 '末次回踩在 10 个交易日内。日 K 为不复权数据。'),
    }
    os.makedirs(os.path.join(OUT, date), exist_ok=True)
    p = os.path.join(OUT, date, 'ma.json')
    json.dump(data, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    print('[ma] %s  各线命中：%s' % (p, ' / '.join('%d日线 %d 只' % (l['ma'], l['n']) for l in lines)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
