# -*- coding: utf-8 -*-
"""把《每日三屏》Markdown 解析成结构化 JSON，供看板页面渲染。

用法：
    python parse_sanping.py <三屏.md> [输出.json]

设计原则（去重）：
  · 涨停家数 / 炸板率 / 连板梯队 / 两市成交额 一律不取——看板已有同源数据，避免两个数字打架
  · 情绪八项只留「跌停家数」与「判读档位」这两个看板没有的
  · ⑮ 情绪玄学回测与 ⑫-1 事件回测是同一批票，合表，以 ⑫-1 的四档判定为准
"""
import io
import json
import os
import re
import sys

WD = '一二三四五六日'


# ---------- 基础解析 ----------

def split_blocks(md):
    """按一级标题切块，返回 [{type, date, weekday, lines}]"""
    blocks, cur = [], None
    for ln in md.split('\n'):
        if ln.startswith('# '):
            if cur:
                blocks.append(cur)
            cur = {'title': ln[2:].strip(), 'lines': []}
        elif cur is not None:
            cur['lines'].append(ln)
    if cur:
        blocks.append(cur)
    out = []
    for b in blocks:
        m = re.match(r'(盘后复盘|盘中提示|每日晨报)\s*·\s*(\d{2})-(\d{2})', b['title'])
        if not m:
            continue
        kind = {'盘后复盘': 'post', '盘中提示': 'mid', '每日晨报': 'pre'}[m.group(1)]
        out.append({
            'type': kind, 'date': '2026-%s-%s' % (m.group(2), m.group(3)),
            'md': '%s-%s' % (m.group(2), m.group(3)),
            'weekday': '周' + (m.group(4) if m.lastindex and m.lastindex >= 4 else ''),
            'lines': b['lines'],
            'title': b['title'],
        })
    # 补 weekday
    for b in out:
        m = re.search(r'（周(.)', b['title'])
        if m:
            b['weekday'] = '周' + m.group(1)
    return out


def split_sections(lines):
    secs, order, cur = {}, [], None
    for ln in lines:
        if ln.startswith('## '):
            cur = ln[3:].strip()
            secs[cur] = []
            order.append(cur)
        elif ln.startswith('### '):
            cur = ln[4:].strip()
            secs[cur] = []
            order.append(cur)
        elif cur:
            secs[cur].append(ln)
    return secs, order


def find_sec(secs, *keys):
    """按关键词匹配小节标题，返回行列表"""
    for title in secs:
        if all(k in title for k in keys):
            return secs[title]
    return []


def rows_of(lines):
    """把小节里的第一个表格转成二维数组"""
    buf = []
    for ln in lines:
        s = ln.strip()
        if s.startswith('|'):
            buf.append(s)
        elif buf:
            break
    if len(buf) < 2:
        return []
    rows = []
    for ln in buf:
        if re.match(r'^\|[\s\-:|]+\|$', ln):
            continue
        cells = [c.strip() for c in ln.strip('|').split('|')]
        while cells and cells[-1] == '':
            cells.pop()
        rows.append(cells)
    return rows


def all_tables(lines):
    tables, buf = [], []
    for ln in lines:
        s = ln.strip()
        if s.startswith('|'):
            buf.append(s)
        else:
            if len(buf) >= 2:
                tables.append(_to_rows(buf))
            buf = []
    if len(buf) >= 2:
        tables.append(_to_rows(buf))
    return [t for t in tables if t]


def _to_rows(buf):
    rows = []
    for ln in buf:
        if re.match(r'^\|[\s\-:|]+\|$', ln):
            continue
        cells = [c.strip() for c in ln.strip('|').split('|')]
        while cells and cells[-1] == '':
            cells.pop()
        rows.append(cells)
    return rows


def bullets(lines):
    """取 - 开头的行（去掉 ** 标记）"""
    out = []
    for ln in lines:
        s = ln.strip()
        if s.startswith('- ') or s.startswith('* '):
            s = s[2:]
            s = re.sub(r'\*\*(.+?)\*\*', r'\1', s)
            out.append(s.strip())
    return out


def strip_md(s):
    s = re.sub(r'\*\*(.+?)\*\*', r'\1', s)
    s = re.sub(r'`(.+?)`', r'\1', s)
    return s.strip()


def kv_from_table(rows):
    d = {}
    for r in rows:
        if len(r) >= 2:
            d[strip_md(r[0])] = strip_md(r[1])
    return d


def split_stock(cell):
    """'002384 东山精密 100 股' -> (code, name, extra)"""
    cell = strip_md(cell)
    m = re.match(r'^(\d{6})\s+(\S+)\s*(.*)$', cell)
    if m:
        return m.group(1), m.group(2), m.group(3).strip()
    return '', cell, ''


# ---------- 各块提取 ----------

def parse_windows(notes):
    """拆「事件日＋T−N（自明日 12-02 起算）：航展 12-07（T−3·A 型·布局已过 T−8 → 只卖不买）｜…」
    成 [{event, date, tn, etype, window, action}]。拆不出来就返回空，不编。"""
    txt = ''
    for s in (notes or []):
        if 'T−N' in s or 'T-N' in s:
            txt = s
            break
    if not txt:
        return []
    body = txt.split('：', 1)[1] if '：' in txt else txt
    res = []
    for seg in re.split(r'[｜|]', body):
        seg = seg.strip().rstrip('。').strip()
        if not seg:
            continue
        m = re.match(r'(.+?)\s*(\d{2}-\d{2})\s*（(.+)）\s*$', seg)
        if not m:
            continue
        ev = m.group(1).strip()
        day = m.group(2)
        bits = [x.strip() for x in m.group(3).split('·') if x.strip()]
        tn = bits[0] if bits else ''
        etype = bits[1] if len(bits) > 1 else ''
        rest = '·'.join(bits[2:]).strip()
        if '→' in rest:
            win, act = [x.strip() for x in rest.split('→', 1)]
        else:
            win, act = rest, ''
        res.append({'event': ev, 'date': day, 'tn': tn,
                    'etype': etype, 'window': win, 'action': act})
    return res


def parse_post(b):
    secs, _ = split_sections(b['lines'])
    out = {}

    # ① 双勾选
    out['flags'] = [
        {'item': strip_md(r[0]), 'state': strip_md(r[1]) if len(r) > 1 else '',
         'note': strip_md(r[2]) if len(r) > 2 else ''}
        for r in rows_of(find_sec(secs, '双勾选'))[1:]
        if r and r[0]
    ]

    # ② 明日行情预测
    kv = kv_from_table(rows_of(find_sec(secs, '第二屏')))
    out['outlook'] = {
        'tone': kv.get('明日基调', ''),
        'range': kv.get('创指区间', ''),
        'up': kv.get('上分水岭', ''),
        'down': kv.get('下分水岭', ''),
        'confidence': kv.get('置信度', ''),
        'basis': bullets(find_sec(secs, '第二屏')),
    }

    # 情绪概率
    mood = {'lines': [], 'level': '', 'pLose': '', 'ztEstimate': '', 'sectors': []}
    for ln in find_sec(secs, '模型：次日情绪概率'):
        s = strip_md(ln.strip())
        if not s:
            continue
        m = re.search(r'涨停家数估计\s*(\d+)\s*家.*?区间\s*(\d+\s*至\s*\d+)', s)
        if m:
            mood['ztEstimate'] = '%s 家（区间 %s）' % (m.group(1), m.group(2))
        m = re.search(r'P\(明日打板亏钱\)\s*([\d.]+%)', s)
        if m:
            mood['pLose'] = m.group(1)
        m = re.search(r'档位\s*\*?\*?([偏中危]\S*?)\*?\*?｜', s)
        if m:
            mood['level'] = m.group(1).strip()
        if '板块异动概率' in s:
            m2 = re.search(r'：(.*)$', s)
            if m2:
                for part in re.split(r'｜', m2.group(1)):
                    mm = re.match(r'\s*(\S+?)\s+(\d+)\s*家\s+([\d.]+%)', part)
                    if mm:
                        mood['sectors'].append({'name': mm.group(1), 'zt': int(mm.group(2)),
                                                'p': mm.group(3)})
        if s.startswith('-') or s.startswith('·'):
            s = s.lstrip('-·').strip()
        if s and len(s) < 200:
            mood['lines'].append(s)
    out['mood'] = mood

    # ③ 三档剧本
    out['scenarios'] = [
        {'name': strip_md(r[0]), 'p': strip_md(r[1]), 'trigger': strip_md(r[2]),
         'action': strip_md(r[3]) if len(r) > 3 else ''}
        for r in rows_of(find_sec(secs, '三档剧本'))[1:] if r and r[0]
    ]

    # ④ 今日预判复盘
    out['review'] = [
        {'forecast': strip_md(r[0]), 'actual': strip_md(r[1]), 'verdict': strip_md(r[2])}
        for r in rows_of(find_sec(secs, '今日预判复盘'))[1:] if r and r[0]
    ]
    out['reviewNotes'] = bullets(find_sec(secs, '今日预判复盘'))

    # ⑤ 风控红线
    out['risk'] = [{'k': strip_md(r[0]), 'v': strip_md(r[1])}
                   for r in rows_of(find_sec(secs, '风控红线'))[1:] if len(r) >= 2]

    # ⑩ 持仓
    holds = []
    for r in rows_of(find_sec(secs, '持仓右侧启动'))[1:]:
        if len(r) < 4:
            continue
        code, name, extra = split_stock(r[0])
        cond = strip_md(r[2])
        holds.append({
            'code': code, 'name': name, 'shares': extra,
            'sectorCat': strip_md(r[1]), 'conds': cond,
            'verdict': strip_md(r[3]),
        })
    out['holdings'] = holds
    out['holdingNotes'] = bullets(find_sec(secs, '持仓右侧启动'))

    # ⑫-1 事件回测
    def stock_table(rows):
        res = []
        for r in rows:
            if len(r) < 3:
                continue
            code, name, extra = split_stock(r[0])
            if not code:
                continue
            res.append({
                'code': code, 'name': name,
                'sectorCat': strip_md(r[1]),
                'close': strip_md(r[2]),
                'verdict': strip_md(r[3]) if len(r) > 3 else '',
            })
        return res

    out['events'] = stock_table(rows_of(find_sec(secs, '3-A 事件回测'))[1:])
    out['eventNotes'] = bullets(find_sec(secs, '3-A 事件回测'))
    # 把「事件日＋T−N：航展 12-07（T−3·A 型·布局已过 T−8 → 只卖不买）｜…」
    # 拆成结构化窗口，供页面单独出一张「事件埋伏布局窗口」表
    out['eventWindows'] = parse_windows(out['eventNotes'])

    # ⑫-2 窗口新增
    out['newEvents'] = [{'kind': strip_md(r[0]), 'content': strip_md(r[1]),
                         'action': strip_md(r[2]) if len(r) > 2 else ''}
                        for r in rows_of(find_sec(secs, '3-B 窗口新增'))[1:] if r and r[0]]

    # ⑫-3 池内跟踪
    out['pool'] = stock_table(rows_of(find_sec(secs, '3-C 池内跟踪'))[1:])

    # ⑫-4 口径变更
    out['caliber'] = [{'item': strip_md(r[0]), 'check': strip_md(r[1]),
                       'verdict': strip_md(r[2]) if len(r) > 2 else ''}
                      for r in rows_of(find_sec(secs, '口径变更提示'))[1:] if r and r[0]]

    # ⑫-5 明日窗口预警
    out['watch'] = [{'kind': strip_md(r[0]), 'event': strip_md(r[1]),
                     'action': strip_md(r[2]) if len(r) > 2 else ''}
                    for r in rows_of(find_sec(secs, '明日窗口预警'))[1:] if r and r[0]]

    # ⑮ 玄学回测（只取主题阶段结论）
    out['themeNotes'] = [s for s in bullets(find_sec(secs, '3-A2')) if '主题' in s or '新主题' in s]

    # ⑬ 情绪八项：只留跌停与判读
    senti = {}
    for r in rows_of(find_sec(secs, '情绪面八项')):
        k = strip_md(r[0])
        if '跌停' in k:
            senti['dt'] = strip_md(r[1])
        if '炸板' in k:
            senti['zbCheck'] = strip_md(r[1])
    out['senti'] = senti
    out['sentiNotes'] = [s for s in bullets(find_sec(secs, '情绪面八项')) if '判读' in s]
    # 只取档位词，避免把「涨停 65 家」这类与看板重复的数字带出来
    for s in out['sentiNotes']:
        mm = re.search(r'判读：.*?＝([^·（]+)', s)
        if mm:
            senti['level'] = strip_md(mm.group(1)).strip()
            break

    # ⑯ 次日预测卡
    card_lines = find_sec(secs, '次日预测卡')
    head = ''
    for ln in card_lines:
        if ln.strip().startswith('>'):
            head = strip_md(ln.strip().lstrip('>').strip())
            break
    card_rows = rows_of(card_lines)
    picks = []
    for r in card_rows[1:]:
        if len(r) < 3:
            continue
        code, name, extra = split_stock(r[0])
        if not code:
            continue
        picks.append({
            'code': code, 'name': name, 'sectorCat': strip_md(r[1]),
            'p1p2': strip_md(r[2]), 'level': strip_md(r[3]) if len(r) > 3 else '',
        })
    notes = bullets(card_lines)
    trigger = next((s for s in notes if s.startswith('触发')), '')
    invalid = next((s for s in notes if s.startswith('失效')), '')
    out['pickCard'] = {'headline': head, 'picks': picks, 'trigger': trigger,
                       'invalid': invalid, 'notes': [n for n in notes if len(n) < 160]}

    # ⑧ 结尾
    tail = kv_from_table(rows_of(find_sec(secs, '结尾')))
    out['tail'] = {
        'checks': tail.get('明日三查', ''),
        'position': tail.get('仓位口径', ''),
        'status': tail.get('状态', ''),
        'hit': [s for s in bullets(find_sec(secs, '结尾')) if '命中率' in s or '校准' in s],
    }
    return out


def parse_mid(b):
    secs, _ = split_sections(b['lines'])
    out = {}
    out['snapshot'] = [{'k': strip_md(r[0]), 'v': strip_md(r[1])}
                       for r in rows_of(find_sec(secs, '市场快照'))[1:] if len(r) >= 2]
    out['actions'] = [{'name': strip_md(r[0]), 'event': strip_md(r[1]),
                       'action': strip_md(r[2]) if len(r) > 2 else ''}
                      for r in rows_of(find_sec(secs, '下午动作推演'))[1:] if r and r[0]]
    out['newMid'] = [{'kind': strip_md(r[0]), 'content': strip_md(r[1])}
                     for r in rows_of(find_sec(secs, '盘中新发'))[1:] if r and r[0]]
    out['notes'] = bullets(find_sec(secs, '口径校验'))
    return out


def parse_pre(b):
    secs, _ = split_sections(b['lines'])
    out = {}
    kv = kv_from_table(rows_of(find_sec(secs, '第二屏')))
    out['outlook'] = {'tone': kv.get('今日基调', kv.get('明日基调', '')),
                      'range': kv.get('创指区间', ''),
                      'confidence': kv.get('置信度', '')}
    out['flags'] = [{'item': strip_md(r[0]), 'state': strip_md(r[1]) if len(r) > 1 else ''}
                    for r in rows_of(find_sec(secs, '双勾选'))[1:] if r and r[0]]
    out['reviewPrev'] = [{'forecast': strip_md(r[0]), 'actual': strip_md(r[1]),
                          'verdict': strip_md(r[2]) if len(r) > 2 else ''}
                         for r in rows_of(find_sec(secs, '昨日预测复核'))[1:] if r and r[0]]
    # 今日候选卡
    picks = []
    for r in rows_of(find_sec(secs, '今日候选卡'))[1:]:
        if len(r) < 3:
            continue
        code, name, extra = split_stock(r[0])
        if not code:
            continue
        picks.append({'code': code, 'name': name, 'sectorCat': strip_md(r[1]),
                      'p1p2': strip_md(r[2]) if len(r) > 2 else '',
                      'level': strip_md(r[3]) if len(r) > 3 else ''})
    out['picks'] = picks
    # 隔夜发现
    out['overnight'] = [s for s in bullets(find_sec(secs, '隔夜发现')) if len(s) < 180][:6]
    return out


def main():
    if len(sys.argv) < 2:
        print('usage: python parse_sanping.py <三屏.md> [out.json]')
        return 2
    src = sys.argv[1]
    md = io.open(src, encoding='utf-8').read()
    blocks = split_blocks(md)

    post = [b for b in blocks if b['type'] == 'post']
    mid = [b for b in blocks if b['type'] == 'mid']
    pre = [b for b in blocks if b['type'] == 'pre']

    if not (post or pre or mid):
        print('未找到任何三屏块')
        return 1

    # 日期取「三块里最新的一天」，不再强制要求盘后块先落地。
    # 否则盘前/盘中时段（盘后尚未生成）整个看板会没有三屏内容。
    allb = post + pre + mid
    target = max(b['date'] for b in allb)
    pick = lambda arr: ([b for b in arr if b['date'] == target] or [None])[0]

    main_post = pick(post)
    m_mid = pick(mid)
    m_pre = pick(pre)

    head = main_post or m_mid or m_pre
    data = {
        'date': target,
        'md': head['md'],
        'weekday': head['weekday'],
    }
    if main_post:
        data['post'] = parse_post(main_post)
    if m_mid:
        data['mid'] = parse_mid(m_mid)
    if m_pre:
        data['pre'] = parse_pre(m_pre)
    data['blocks'] = [{'type': b['type'], 'date': b['date'], 'title': b['title']} for b in blocks]

    dst = sys.argv[2] if len(sys.argv) > 2 else None
    txt = json.dumps(data, ensure_ascii=False, indent=1)
    if dst:
        os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
        io.open(dst, 'w', encoding='utf-8').write(txt)
        print('写入 %s（%d 字符）' % (dst, len(txt)))
    else:
        print(txt)
    return 0


if __name__ == '__main__':
    sys.exit(main())
