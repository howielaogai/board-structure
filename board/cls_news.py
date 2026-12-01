# -*- coding: utf-8 -*-
"""财联社电报抓取（cls.cn）
- 签名：md5(sha1(urlencode(sorted(params))))
- 接口：/v1/roll/get_roll_list
- 用途：给盘面结构看板补当日快讯，B 级以上（含重要）优先展示
"""
import os
import re
import json
import time
import hashlib
import datetime
import urllib.request
import urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, 'cache')
os.makedirs(CACHE, exist_ok=True)

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

BASE_PARAMS = {'app': 'CailianpressWeb', 'os': 'web', 'sv': '8.4.6'}


def _sign(params):
    s = urllib.parse.urlencode(sorted(params.items()))
    return hashlib.md5(hashlib.sha1(s.encode()).hexdigest().encode()).hexdigest()


def _get(params, timeout=8):
    q = urllib.parse.urlencode(sorted(params.items()))
    url = 'https://www.cls.cn/v1/roll/get_roll_list?%s&sign=%s' % (q, _sign(params))
    req = urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Referer': 'https://www.cls.cn/telegraph',
        'Accept': 'application/json, text/plain, */*',
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode('utf-8', 'ignore')
    d = json.loads(raw)
    if d.get('errno') not in (0, '0'):
        raise RuntimeError('财联社返回错误 %s: %s' % (d.get('errno'), d.get('msg')))
    return (d.get('data') or {}).get('roll_data') or []


def _norm(x):
    """把原始条目压成需要的字段"""
    try:
        ts = int(x.get('ctime') or 0)
    except Exception:
        ts = 0
    dt = datetime.datetime.fromtimestamp(ts) if ts > 0 else None
    title = (x.get('title') or '').strip()
    content = (x.get('content') or '').strip()

    # content 往往以「【标题】财联社X月X日电，」开头，会把标题重复一遍，先剥掉
    body = content
    for _ in range(2):
        body = re.sub(r'^【[^】]{2,90}】\s*', '', body)
        body = re.sub(r'^财联社\d+月\d+日(?:电|讯)[，,、]\s*', '', body)
        body = re.sub(r'^(?:证券时报|上证报|科创板日报)[，,]\s*', '', body)
    body = body.strip()
    # 剥完空了（说明原条目只有标题）或明显比标题短，就退回用标题
    if not body or len(body) + 6 < len(title):
        body = title or content
    # 标题若已完整包含在正文开头，去掉重复的标题壳
    if title and body != title and body.startswith(title):
        body = body[len(title):].lstrip('　 ，,。')

    stocks = []
    for k in ('stock_list', 'stocks'):
        v = x.get(k)
        if isinstance(v, list):
            for s in v:
                if isinstance(s, dict):
                    nm = s.get('name') or s.get('stock_name') or ''
                    cd = s.get('StockID') or s.get('stock_id') or s.get('code') or ''
                    if nm:
                        stocks.append({'name': nm, 'code': str(cd)})
    return {
        'id': x.get('id'),
        'ts': ts,
        'time': dt.strftime('%H:%M') if dt else '',
        'day': dt.strftime('%Y-%m-%d') if dt else '',
        'level': (x.get('level') or 'C').upper()[:1],
        'brief': (x.get('brief') or '').strip(),
        'text': body,
        'stocks': stocks,
        'shareurl': x.get('shareurl') or '',
    }


def fetch_page(last_time='', rn=40):
    p = dict(BASE_PARAMS)
    p.update({'category': '', 'last_time': str(last_time), 'refresh_type': '1', 'rn': str(rn)})
    return [_norm(x) for x in _get(p)]


def fetch_day(day=None, max_pages=30, stop_before=None, budget=None):
    """抓某一天 00:00 起的全部电报
    day: 'YYYY-MM-DD'，默认今天
    stop_before: 'HH:MM'，只保留该时刻及之前的
    budget: 秒。总时长上限，超了就带着已抓到的返回。
            海外 runner 访问 cls.cn 可能极慢，不设上限会把 CI 卡死。
    """
    if budget is None:
        # 本地可放大（CLS_BUDGET=200 抓全天），CI 默认 75 秒防止海外 runner 卡死
        budget = float(os.environ.get('CLS_BUDGET', '75'))
    if day is None:
        day = datetime.date.today().strftime('%Y-%m-%d')
    day_start = int(datetime.datetime.strptime(day, '%Y-%m-%d').timestamp())
    out, seen = [], set()
    last = ''
    t0 = time.time()
    for _ in range(max_pages):
        if time.time() - t0 > budget:
            print('[cls] 已用 %d 秒，达到时间上限，带着 %d 条返回' % (time.time() - t0, len(out)))
            break
        try:
            page = fetch_page(last_time=last, rn=40)
        except Exception as e:
            print('[cls] 第 %d 页失败：%s' % (len(out) // 40 + 1, e))
            break
        if not page:
            break
        added = 0
        for it in page:
            if it['id'] in seen:
                continue
            seen.add(it['id'])
            if it['ts'] and it['ts'] < day_start:
                continue
            if it['day'] and it['day'] != day:
                continue
            out.append(it)
            added += 1
        if added == 0:
            break
        oldest = min([it['ts'] for it in page if it['ts']] or [0])
        if not oldest or oldest < day_start:
            break
        last = str(oldest)
        time.sleep(0.35)
    if stop_before:
        out = [it for it in out if it['time'] and it['time'] <= stop_before]
    out.sort(key=lambda x: x['ts'], reverse=True)
    return out


# ══ 板块归类（关键词命中，纯展示用，不参与任何打分）══
SECTOR_KW = [
    ('AI算力', ['算力', '英伟达', 'GPU', 'H200', 'H100', 'Blackwell', '数据中心', 'CPO', '光模块',
                '1.6T', '液冷', '服务器', '推理', '训练', 'CUDA', 'TPU', 'ASIC', 'Token']),
    ('半导体', ['半导体', '芯片', '晶圆', '光刻', '存储', 'HBM', 'DRAM', 'NAND', '封测', '先进封装',
                '台积电', '中芯', '设备', '刻蚀', 'EDA', '昇腾']),
    ('机器人', ['机器人', '人形', '灵巧手', '减速器', '丝杠', '特斯拉', 'Optimus', '具身']),
    ('电力设备', ['变压器', '电网', '特高压', '储能', '电力', '核电', '虚拟电厂', '充电桩', '光伏', '风电']),
    ('宏观政策', ['央行', '降准', '降息', 'LPR', 'MLF', '财政部', '国常会', '政治局', '发改委',
                  '关税', '国务院', '降费', '逆回购', '专项债', '十五五', '免签', '出口管制']),
    ('公司事件', ['立案', '处罚', '警示函', '问询', '解禁', '减持', '回购', '定增', '并购',
                  '重组', '终止', '解除合同', '违约', '诉讼', '拍卖', '易主']),
    ('海外市场', ['美联储', '美股', '纳斯达克', '道指', '标普', '美债', '美元', '原油', '黄金',
                  '降息预期', '非农', 'CPI', '鲍威尔']),
    ('产业订单', ['中标', '订单', '签约', '合同', '扩产', '投产', '涨价', '提价', '供货']),
]


def tag_sector(text):
    hits = []
    t = text or ''
    for name, kws in SECTOR_KW:
        for kw in kws:
            if kw in t:
                hits.append(name)
                break
    return hits


def prepare(day=None, stop_before=None, keep=0):
    """返回给渲染层用的结构
    keep=0 表示不截断
    """
    items = fetch_day(day=day, stop_before=stop_before)
    if keep:
        items = items[:keep]
    for it in items:
        it['sectors'] = tag_sector(it['text'])
    imp = [x for x in items if x['level'] in ('A', 'B')]
    return {'day': day or datetime.date.today().strftime('%Y-%m-%d'),
            'fetched_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'stop_before': stop_before or '',
            'count': len(items),
            'items': items,
            'important': imp[:20]}


def save(data, day=None):
    day = day or datetime.date.today().strftime('%Y%m%d')
    f = os.path.join(CACHE, 'cls_%s.json' % day.replace('-', ''))
    json.dump(data, open(f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return f


if __name__ == '__main__':
    # 用法：python cls_news.py [YYYY-MM-DD] [--stop HH:MM] [--out 文件]
    # 供 build_site 以子进程方式调用，超时可直接 kill，不会把 CI 拖死
    import sys
    args = sys.argv[1:]
    out_file = stop = day = None
    if '--out' in args:
        i = args.index('--out'); out_file = args[i + 1]; del args[i:i + 2]
    if '--stop' in args:
        i = args.index('--stop'); stop = args[i + 1]; del args[i:i + 2]
    if args:
        day = args[0]
    d = prepare(day=day, stop_before=stop)
    d['source'] = 'cls'
    if out_file:
        json.dump(d, open(out_file, 'w', encoding='utf-8'), ensure_ascii=False)
        print('[cls] %d 条（B 级以上 %d）-> %s' % (d['count'], len(d['important']), out_file))
    else:
        print('抓取 %d 条，B 级以上 %d 条，时间 %s' % (d['count'], len(d['important']), d['fetched_at']))
        for it in d['important'][:10]:
            print(' ', it['time'], it['level'], '|', '/'.join(it['sectors']) or '—', '|', it['text'][:70])
    sys.exit(0 if d['count'] else 3)
