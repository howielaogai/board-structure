# -*- coding: utf-8 -*-
"""东方财富 7×24 快讯（海外可达的备用源）
用途：GitHub Actions 的海外机器访问财联社经常超时，用它兜底，保证页面始终有快讯。
接口：np-listapi.eastmoney.com/comm/web/getFastNewsList
"""
import os
import re
import json
import time
import datetime
import urllib.request
import urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, 'cache')
os.makedirs(CACHE, exist_ok=True)

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')


def _fetch(page_size=80, sort_end='', timeout=10):
    q = urllib.parse.urlencode({
        'client': 'web', 'biz': 'web_724', 'fastColumn': '102',
        'sortEnd': sort_end, 'pageSize': str(page_size), 'req_trace': str(int(time.time() * 1000)),
    })
    url = 'https://np-listapi.eastmoney.com/comm/web/getFastNewsList?' + q
    req = urllib.request.Request(url, headers={
        'User-Agent': UA, 'Referer': 'https://kuaixun.eastmoney.com/',
        'Accept': 'application/json, text/plain, */*'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode('utf-8', 'ignore')
    d = json.loads(raw)
    return ((d.get('data') or {}).get('fastNewsList')) or []


def _norm(x):
    """转成与 cls_news 完全一致的结构，渲染层不用区分来源"""
    code = str(x.get('code') or '')
    ts = 0
    day = ''
    dt = None
    # code 形如 20261201223045（14 位）
    stamp = code[:14] if len(code) >= 14 else (code + '00' if len(code) == 12 else '')
    if stamp:
        try:
            dt = datetime.datetime.strptime(stamp, '%Y%m%d%H%M%S')
            ts = int(dt.timestamp())
            day = dt.strftime('%Y-%m-%d')
        except Exception:
            dt = None
    if not ts:
        try:
            dt = datetime.datetime.strptime((x.get('showTime') or ''), '%Y-%m-%d %H:%M:%S')
            ts = int(dt.timestamp())
            day = dt.strftime('%Y-%m-%d')
        except Exception:
            dt = None
    title = (x.get('title') or '').strip()
    digest = (x.get('digest') or '').strip()
    text = title or digest
    if title and digest and digest != title:
        text = title
    # 东财没有财联社那种 A/B 级，用「是否带【】标题」粗略区分：有标题的视为重要
    level = 'B' if (x.get('title') or '').strip() else 'C'
    stocks = []
    for s in (x.get('stockList') or []):
        if isinstance(s, dict):
            nm, cd = s.get('name') or '', str(s.get('code') or '')
        elif isinstance(s, str):
            nm, cd = s, ''
        else:
            continue
        if nm:
            stocks.append({'name': nm, 'code': cd})
    return {
        'id': code or str(ts),
        'ts': ts,
        'time': dt.strftime('%H:%M') if dt else '',
        'day': day,
        'level': level,
        'brief': digest,
        'text': text,
        'stocks': stocks,
        'shareurl': x.get('uniqueUrl') or '',
    }


def prepare(day=None, stop_before=None, keep=0):
    """与 cls_news.prepare 同结构；宁可少抓也不长时间阻塞"""
    if day is None:
        day = datetime.date.today().strftime('%Y-%m-%d')
    items, seen = [], set()
    t0 = time.time()
    sort_end = ''
    for _ in range(6):
        if time.time() - t0 > 45:
            break
        try:
            page = _fetch(sort_end=sort_end)
        except Exception as e:
            print('[em] 第 %d 页失败：%s' % (len(items) // 80 + 1, e))
            break
        if not page:
            break
        added = 0
        for x in page:
            it = _norm(x)
            if it['id'] in seen:
                continue
            seen.add(it['id'])
            if it['day'] and it['day'] != day:
                continue
            items.append(it)
            added += 1
        if added == 0:
            break
        sort_end = page[-1].get('code') or ''
        if not sort_end:
            break
        time.sleep(0.25)
    if stop_before:
        items = [it for it in items if it['time'] and it['time'] <= stop_before]
    items.sort(key=lambda x: x['ts'], reverse=True)
    if keep:
        items = items[:keep]

    # 板块标签复用财联社那套关键词
    try:
        from cls_news import tag_sector
        for it in items:
            it['sectors'] = tag_sector(it['text'])
    except Exception:
        for it in items:
            it['sectors'] = []

    imp = [x for x in items if x['level'] in ('A', 'B')]
    return {'day': day, 'source': 'eastmoney',
            'fetched_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'stop_before': stop_before or '', 'count': len(items),
            'items': items, 'important': imp[:20]}


if __name__ == '__main__':
    d = prepare()
    print('[em] %d 条，重要 %d 条' % (d['count'], len(d['important'])))
    for it in d['important'][:6]:
        print(' ', it['time'], it['level'], '|', '/'.join(it['sectors']) or '—', '|', it['text'][:70])
