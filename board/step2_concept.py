# -*- coding: utf-8 -*-
"""STEP2 给每个涨停股打题材标签（东财 F10 所属板块，取精确概念按 rank 排序）
用法: python step2_concept.py 20261130
输出: cache/concept_YYYYMMDD.json  { code: {name, tags:[{name,code,rank}], main:主题材, ind:行业} }
"""
import sys, os, json
from common import http_get, to_json, from_json, exists, CACHE, sec_prefix, batch_map

# 东财"伪概念"黑名单：这些不是产业题材，不能参与题材打分
FAKE = {
    '昨日涨停', '昨日涨停_含一字', '昨日连板', '昨日连板_含一字', '昨日首板', '昨日涨停_含一字',
    '昨日打二板以上表现', '昨日高振幅', '昨日高换手', '最近多板', '题材股', '趋势股', '百日新高',
    '近期新高', '东方财富热股', '连续亏损', '私募重仓', 'QFII新进', 'QFII重仓', '机构重仓',
    '融资融券', '深股通', '沪股通', '标准普尔', '富时罗素', 'MSCI中国', '上证50_', '央视50_',
    '小盘股', '小盘价值', '大盘股', '大盘价值', '中盘股', '微盘股', '低价股', '高股息',
    '破净股', '预亏预减', '预盈预增', 'ST板块', '股权转让', '参股新三板', '举牌',
    'AH股', 'B股', '转债标的', '同花顺漂亮100', '百元股', '次新股',
}
# 地域板块前缀（不算题材）
GEO_SUFFIX = ('板块',)


def is_theme(b):
    n = (b.get('BOARD_NAME') or '').strip()
    if not n:
        return False
    if n in FAKE:
        return False
    # 接口返回是字符串 '1'，必须转 str 再比
    if str(b.get('IS_PRECISE')).strip() != '1':
        return False
    return True


def fetch_one(code_m):
    code, market = code_m
    pfx = sec_prefix(code, market)
    url = ('https://emweb.securities.eastmoney.com/PC_HSF10/CoreConception/PageAjax'
           '?code=%s%s' % (pfx, code))
    try:
        d = json.loads(http_get(url, timeout=25))
    except Exception:
        return None
    boards = d.get('ssbk') or []
    tags = []
    for b in boards:
        if is_theme(b):
            tags.append({'name': b['BOARD_NAME'], 'code': b.get('BOARD_CODE'),
                         'rank': b.get('BOARD_RANK') or 99})
    tags.sort(key=lambda x: x['rank'])
    return {'tags': tags, 'main': tags[0]['name'] if tags else None}


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else '20261130'
    pool = from_json(os.path.join(CACHE, 'pool_%s.json' % date))
    zt = pool['zt']['pool']
    f_out = os.path.join(CACHE, 'concept_%s.json' % date)
    if exists(f_out) and '--force' not in sys.argv:
        got = from_json(f_out)
        print('[concept] cached %d' % len(got))
        return
    items = [(str(x['c']), x.get('m')) for x in zt]
    names = {str(x['c']): x['n'] for x in zt}
    inds = {str(x['c']): x.get('hybk') for x in zt}
    res = batch_map(items, fetch_one, workers=6, label='f10')
    out = {}
    fail = 0
    for (code, m), r in zip(items, res):
        if not r:
            fail += 1
            continue
        out[code] = {'name': names.get(code), 'ind': inds.get(code),
                     'tags': r['tags'], 'main': r['main']}
    to_json(f_out, out)
    print('[concept] ok=%d fail=%d 总=%d' % (len(out), fail, len(items)))
    from collections import Counter
    c = Counter(v['main'] for v in out.values() if v.get('main'))
    print('主题材 TOP10:', c.most_common(10))
    print('无题材:', sum(1 for v in out.values() if not v.get('main')))


if __name__ == '__main__':
    main()
