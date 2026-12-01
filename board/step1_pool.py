# -*- coding: utf-8 -*-
"""STEP1 抓当日打板三池 + 全市场快照
用法: python step1_pool.py 20261130
"""
import sys, os, json, time
from common import http_get, to_json, from_json, exists, CACHE

UT = '7eea3edcaed734bea9cbfc24409ed989'


def pool(kind, date, pagesize=500):
    """kind: ZT / ZB / DT"""
    fn = {'ZT': 'getTopicZTPool', 'ZB': 'getTopicZBPool', 'DT': 'getTopicDTPool'}[kind]
    url = ('https://push2ex.eastmoney.com/%s?ut=%s&dpt=wz.ztzt&Pageindex=0&pagesize=%d'
           '&sort=fbt%%3Aasc&date=%s' % (fn, UT, pagesize, date))
    d = json.loads(http_get(url))
    if d.get('rc') != 0:
        return {'tc': 0, 'pool': [], 'err': d.get('rc')}
    data = d.get('data') or {}
    return {'tc': data.get('tc', 0), 'pool': data.get('pool') or [], 'qdate': data.get('qdate')}


FS = ('m%3A0%2Bt%3A6%2Cm%3A0%2Bt%3A80%2Cm%3A1%2Bt%3A2%2Cm%3A1%2Bt%3A23'
      '%2Cm%3A0%2Bt%3A81%2Bs%3A2048')


def _snap_page(pn):
    url = ('https://push2.eastmoney.com/api/qt/clist/get?pn=%d&pz=100&po=1&np=1&fltt=2&invt=2'
           '&fid=f3&fs=%s&fields=f12,f14,f2,f3,f5,f6,f8,f20,f21,f127' % (pn, FS))
    d = json.loads(http_get(url)).get('data')
    if not d:
        return 0, []
    return d.get('total', 0), (d.get('diff') or [])


def _tencent_batch(codes):
    """腾讯批量行情，一次最多 60 只"""
    from common import http_get
    url = 'http://qt.gtimg.cn/q=' + ','.join(codes)
    t = http_get(url, timeout=20, encoding='gbk')
    rows = []
    for line in t.split(';'):
        line = line.strip()
        if '="' not in line:
            continue
        body = line.split('="', 1)[1].rstrip('"')
        p = body.split('~')
        if len(p) < 45:
            continue
        def f(i, d=0.0):
            try:
                return float(p[i])
            except Exception:
                return d
        rows.append({
            'code': p[2], 'name': p[1].strip(),
            'price': f(3), 'pct': f(32), 'amt': f(37) * 1e4,
            'turn': f(38), 'fcap': f(44) * 1e8, 'mcap': f(45) * 1e8,
            'high': f(33), 'low': f(34),
        })
    return rows


def snapshot():
    """全市场 A 股快照：东财 clist 易被限流，改走腾讯批量（每批 50 只）"""
    import json as _j
    from common import batch_map
    up = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      '..', 'sentiment', 'data', 'universe.json')
    uni = _j.load(open(up, encoding='utf-8'))
    seqs = [x['sina'] for x in uni if x.get('sina')]
    chunks = [seqs[i:i + 50] for i in range(0, len(seqs), 50)]
    parts = batch_map(chunks, _tencent_batch, workers=6, label='snap')
    out = []
    seen = set()
    for p in parts:
        if not p:
            continue
        for r in p:
            if r['code'] in seen:
                continue
            seen.add(r['code'])
            out.append(r)
    return out


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else '20261130'
    f_pool = os.path.join(CACHE, 'pool_%s.json' % date)
    f_snap = os.path.join(CACHE, 'snap_%s.json' % date)
    if exists(f_pool) and '--force' not in sys.argv:
        d = from_json(f_pool)
        print('[pool] cached zt=%d zb=%d dt=%d' % (d['zt']['tc'], d['zb']['tc'], d['dt']['tc']))
    else:
        zt = zb = dt = None
        # 东财在当日无数据时会回退返回上一交易日的数据（qdate 不同），
        # 必须校验，否则凌晨或休市日会把昨天的盘子当成今天。
        # 15:10 出图时东财有时还没刷完当日涨停池，重试窗口留足 90 秒
        for attempt in range(6):
            zt = pool('ZT', date)
            zb = pool('ZB', date)
            dt = pool('DT', date)
            qd = str(zt.get('qdate') or '')
            if qd == date and zt['tc']:
                break
            if attempt < 5:
                print('[pool] 第 %d 次未取到 %s 数据（qdate=%s），15 秒后重试'
                      % (attempt + 1, date, qd or '空'))
                time.sleep(15)
        d = {'date': date, 'zt': zt, 'zb': zb, 'dt': dt}
        to_json(f_pool, d)
        print('[pool] zt=%d zb=%d dt=%d qdate=%s'
              % (zt['tc'], zb['tc'], dt['tc'], zt.get('qdate')))
    if exists(f_snap) and '--force' not in sys.argv:
        s = from_json(f_snap)
        print('[snap] cached %d' % len(s))
    else:
        s = snapshot()
        to_json(f_snap, s)
        print('[snap] %d' % len(s))

    # 空盘保护：休市日、未开盘或接口回退旧数据时，不生成垃圾页面
    qd = str(d['zt'].get('qdate') or '')
    if not d['zt']['tc'] or qd != date:
        print('!! %s 无当日涨停池（tc=%d, qdate=%s）：休市或接口未更新，中止'
              % (date, d['zt']['tc'], qd or '空'))
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
