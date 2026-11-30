# -*- coding: utf-8 -*-
"""盘面结构看板 · 公共工具（独立模块，不依赖云端三任务）"""
import json, os, gzip, time, urllib.request, urllib.error, io, sys

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, 'cache')
OUT = os.path.join(BASE, 'out')
for d in (CACHE, OUT):
    os.makedirs(d, exist_ok=True)

UA = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36',
    'Referer': 'https://quote.eastmoney.com/',
    'Accept': '*/*',
}


def http_get(url, timeout=20, retry=2, headers=None, encoding='utf-8'):
    h = dict(UA)
    if headers:
        h.update(headers)
    last = None
    for i in range(retry + 1):
        try:
            req = urllib.request.Request(url, headers=h)
            raw = urllib.request.urlopen(req, timeout=timeout).read()
            if raw[:2] == b'\x1f\x8b':
                raw = gzip.decompress(raw)
            return raw.decode(encoding, 'ignore')
        except Exception as e:
            last = e
            time.sleep(0.4 * (i + 1))
    raise RuntimeError('GET FAIL %s :: %s' % (url[:120], last))


def to_json(path, obj):
    with io.open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def from_json(path):
    with io.open(path, encoding='utf-8') as f:
        return json.load(f)


def exists(path):
    return os.path.exists(path) and os.path.getsize(path) > 2


def sec_prefix(code, market=None):
    """返回 SH/SZ/BJ 前缀。market: 0=深 1=沪"""
    code = str(code).zfill(6)
    if market == 1 or code[0] == '6':
        return 'SH'
    if market == 0 or code[0] in '03':
        return 'SZ'
    return 'BJ'


def batch_map(items, fn, workers=12, label=''):
    """并发执行，返回 [fn(x) for x in items]（保持顺序，失败填 None）"""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    res = [None] * len(items)
    if not items:
        return res
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fn, x): i for i, x in enumerate(items)}
        for fu in as_completed(futs):
            i = futs[fu]
            try:
                res[i] = fu.result()
            except Exception as e:
                res[i] = None
            done += 1
            if label and done % 40 == 0:
                sys.stderr.write('  %s %d/%d\n' % (label, done, len(items)))
                sys.stderr.flush()
    return res
