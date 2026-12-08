# -*- coding: utf-8 -*-
"""step9_lead.py — 日内带队分析（数据自动生成，规则判定，不编造）

三块输出，对应复盘稿的三节：
  1) timeline 日内谁在带队：按首次封板时间分三段，列出封板股与封板质量
  2) main/subs/loss 主线、支线、亏钱效应：概念梯队 + 炸板亏钱量化
  3) tomorrow 明早怎么用：由当日分歧度与连板结构推出的可执行剧本

数据来源（全部为当日收盘实抓，非估算）：
  cache/pool_<date>.json   东财涨停池 zt/zb/dt：fbt 首封时间、lbt 末封时间、
                           zbc 开板次数、lbc 连板数、fund 封单额、ltsz 流通市值、hybk 行业
  cache/concept_<date>.json 个股概念 tags，用于按概念聚合梯队
  out/<date>/metrics.json   themes_raw_top 题材强度、prev_zt_perf 昨日涨停今日表现
  out/<date>/pred.json      次日温度与仓位档
"""
import io
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, 'cache')
OUT = os.path.join(BASE, 'out')


def load(p, default=None):
    try:
        with io.open(p, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def hhmm(fbt):
    """92500 -> 09:25 ; 130512 -> 13:05"""
    s = str(int(fbt)).zfill(6)
    return '%s:%s' % (s[:2], s[2:4])


def yi(v):
    """元 -> 亿元，一位小数"""
    try:
        return round(float(v) / 1e8, 1)
    except Exception:
        return 0.0


# ---------- 块一：日内谁在带队 ----------

SEGS = [
    ('竞价至 09:35', 0, 93500, '开盘半个小时，看谁先表态'),
    ('上午 09:35至11:30', 93500, 113000, '看接力有没有跟上，还是只有早盘那一下'),
    ('午后至收盘', 113000, 240000, '看是修复回封，还是另起新方向'),
]


def seg_read(seg_name, rows, all_rows):
    """每一段的读法。只陈述该段可观测到的事实，不预测。"""
    if not rows:
        return '本段无新增封板，资金没有在这一段发动'
    n = len(rows)
    tot = max(1, len(all_rows))
    fresh = [r for r in rows if r['lb'] >= 3]
    solid = [r for r in rows if r['_zbc'] == 0 and r['_fbt'] <= 93500]
    reopen = [r for r in rows if r['_zbc'] >= 1]
    out = []
    if seg_name.startswith('竞价'):
        if solid and fresh:
            out.append('高位股竞价直接封，一致性最强——低位有主动买盘，不是被动跟风')
        elif solid:
            out.append('%d 只在早盘一次性封死，开盘就定调' % len(solid))
        else:
            out.append('%d 只在这一段封板，但没有一只是干净的一次性封板' % n)
    elif seg_name.startswith('上午'):
        if reopen and fresh:
            out.append('高位股炸过又封回（%s），这是换手承接不是纯一致性'
                       % '、'.join(r['n'] for r in reopen if r['lb'] >= 3)[:22])
        elif n >= 3:
            out.append('%d 只在这一段接着封，梯队有延续' % n)
        else:
            out.append('只有 %d 只在这一段封板，接力明显跟不上' % n)
    else:
        clean = [r for r in rows if r['_zbc'] == 0]
        inds = {}
        for r in rows:
            inds[r['ind']] = inds.get(r['ind'], 0) + 1
        top_ind = max(inds, key=inds.get) if inds else ''
        if len(clean) / n >= 0.6 and top_ind:
            out.append('收盘前新封 %d 只、其中 %d 只一次性封住，且集中在%s——'
                       '这是尾盘另起一个新方向，不是老方向的修复回封'
                       % (n, len(clean), top_ind))
        elif reopen:
            # 🚨 说几只就列几只：原来只给「6 只里 4 只」两个数字，看不到是哪 6 只
            out.append('收盘前封板 %d 只（%s），其中 %d 只是炸过再回封，属于分歧之后的修复'
                       % (n, '、'.join(r['n'] for r in rows), len(reopen)))
        else:
            out.append('收盘前只补了 %d 只，尾盘没有新方向' % n)
    return '；'.join(out)


def main_theme(concept, code):
    """一只票的主概念：优先 concept 的 main，其次 tags 里排第一的那个。

    🚨 2026-12-07 用户要求带队名单也带概念标签（截图样式：名字 代码 N板 板块 概念），
       板块已经在 row.ind 里（东财 hybk），这里只补概念。
    """
    cg = concept.get(code) or {}
    if cg.get('main'):
        return cg['main']
    tags = cg.get('tags') or []
    return tags[0]['name'] if tags else ''


def build_timeline(zt, concept=None):
    concept = concept or {}
    pool = zt.get('pool') or []
    rows_all = []
    for x in pool:
        fbt = int(x.get('fbt') or 0)
        zbc = int(x.get('zbc') or 0)
        lb = int(x.get('lbc') or 1)
        fund = float(x.get('fund') or 0)
        ltsz = float(x.get('ltsz') or 1) or 1
        # 封单强度：封单额占流通市值比
        strg = fund / ltsz * 100
        if fbt <= 92500 and zbc == 0:
            tag = '竞价一字' if lb >= 2 else '竞价封板'
        elif zbc == 0 and fbt <= 93500:
            tag = '早盘秒板'
        elif zbc == 0:
            tag = '一次封住'
        elif zbc == 1:
            tag = '开板1次回封'
        else:
            tag = '开板%d次' % zbc
        rows_all.append({
            'n': x.get('n'), 'c': x.get('c'), 'lb': lb,
            't': hhmm(fbt), 'zbc': zbc, 'tag': tag,
            'amt': yi(x.get('amount')), 'fund': yi(fund),
            'str': round(strg, 2), 'ind': x.get('hybk') or '',
            'theme': main_theme(concept, x.get('c')),
            '_fbt': fbt, '_zbc': zbc,
        })
    rows_all.sort(key=lambda r: (-r['lb'], -r['fund']))

    segs = []
    for name, lo, hi, hint in SEGS:
        sub = [r for r in rows_all if lo < r['_fbt'] <= hi] if lo else \
              [r for r in rows_all if r['_fbt'] <= hi]
        sub.sort(key=lambda r: (-r['lb'], -r['fund']))
        # 🚨 2026-12-04 用户定：说几只就列几只。
        #    原来只留前 4 只（最高板必留），结果「本段 12 只」下面挂 4 个名字，
        #    另外 8 只看不见——复盘时想知道「这一段到底谁在带队」就没法查。
        top = sub
        segs.append({
            'seg': name, 'hint': hint, 'n': len(sub),
            'maxlb': max([r['lb'] for r in sub]) if sub else 0,
            'rows': [{k: v for k, v in r.items() if not k.startswith('_')} for r in top],
            'read': seg_read(name, sub, rows_all),
        })
    return segs, rows_all


# ---------- 块二：主线、支线、亏钱效应 ----------

def ladder(zt_pool, concept, theme_name):
    """某概念下的连板梯队分布"""
    members = []
    for x in zt_pool:
        code = x.get('c')
        cg = concept.get(code) or {}
        tags = [t.get('name') for t in (cg.get('tags') or [])]
        if theme_name in tags:
            members.append({'n': x.get('n'), 'c': code,
                            'lb': int(x.get('lbc') or 1),
                            't': hhmm(int(x.get('fbt') or 0))})
    members.sort(key=lambda m: -m['lb'])
    dist = {}
    for m in members:
        dist[m['lb']] = dist.get(m['lb'], 0) + 1
    parts = []
    for lb in sorted(dist, reverse=True):
        parts.append('%d板%d只' % (lb, dist[lb]) if lb > 1 else '首板%d只' % dist[lb])
    return members, '・'.join(parts)


def build_lines(metrics, zt, zb, dt, concept):
    pool = zt.get('pool') or []
    themes = metrics.get('themes_raw_top') or []
    out = {'main': None, 'subs': [], 'overlap': 0}

    def codes_of(theme_name):
        s = set()
        for x in pool:
            cg = concept.get(x.get('c')) or {}
            if theme_name in [t.get('name') for t in (cg.get('tags') or [])]:
                s.add(x.get('c'))
        return s

    main_codes = set()
    if themes:
        t0 = themes[0]
        main_codes = codes_of(t0['name'])
        mem, dist = ladder(pool, concept, t0['name'])
        leader = next((m for m in mem if m['c'] == t0.get('leader')), mem[0] if mem else None)
        out['main'] = {
            'name': t0['name'], 'n': t0.get('n'), 'max_lb': t0.get('max_lb'),
            'dist': dist, 'leader': leader,
            'read': ('%d 家涨停、最高 %d 板，梯队是 %s。龙头 %s（%s 封板）。'
                     '主线看的是「有没有梯队」而不是「有几家」——有 5 板还有 4 板 3 板接着，'
                     '说明资金在这个方向上分层建仓；只有一堆首板才是纯情绪一日游。'
                     % (t0.get('n'), t0.get('max_lb'), dist,
                        leader['n'] if leader else '未取到', leader['t'] if leader else '')),
        }
    # 支线去重：与主线成员重合度 >=80% 的概念不算独立方向
    seen = [main_codes]
    for t in themes[1:6]:
        cs = codes_of(t['name'])
        if not cs:
            continue
        dup = False
        for s0 in seen:
            if s0 and len(cs & s0) / len(cs) >= 0.8:
                dup = True
                break
        if dup:
            out['overlap'] += 1
            continue
        seen.append(cs)
        mem, dist = ladder(pool, concept, t['name'])
        out['subs'].append({
            'name': t['name'], 'n': t.get('n'), 'max_lb': t.get('max_lb'),
            'dist': dist,
            'read': '最高 %d 板，%s。' % (t.get('max_lb'), dist),
        })
        if len(out['subs']) >= 3:
            break

    # 行业口径支线：概念标签常是同一批股多挂，行业分组才能看出钱真正流向哪个制造环节
    ind_map = {}
    for x in pool:
        k = x.get('hybk') or '未分类'
        ind_map.setdefault(k, []).append(x)
    inds = []
    for k, arr in ind_map.items():
        if len(arr) < 3:
            continue
        lbs = [int(a.get('lbc') or 1) for a in arr]
        arr.sort(key=lambda a: (-int(a.get('lbc') or 1), -float(a.get('fund') or 0)))
        ft = [int(a.get('fbt') or 0) for a in arr]
        inds.append({
            'name': k, 'n': len(arr), 'max_lb': max(lbs),
            'lb_cnt': sum(1 for x in lbs if x >= 2),
            'first': hhmm(min(ft)), 'last': hhmm(max(ft)),
            'lead': arr[0].get('n'),
        })
    inds.sort(key=lambda i: (-i['n'], -i['max_lb']))
    out['inds'] = inds[:4]

    # 亏钱效应：炸板股的真实落点 = 打板者的亏损
    zbp = zb.get('pool') or []
    zdp = [float(x.get('zdp')) for x in zbp if isinstance(x.get('zdp'), (int, float))]
    zb_avg = round(sum(zdp) / len(zdp), 2) if zdp else 0.0
    hit_loss = round(zb_avg - 10, 2)  # 按涨停价成交，收到 zdp，故亏损 = zdp-10
    n_zt = len(pool)
    n_zb = len(zbp)
    rate = round(n_zb / (n_zt + n_zb) * 100, 1) if (n_zt + n_zb) else 0.0
    pz = metrics.get('prev_zt_perf') or {}
    prev_avg = pz.get('avg')
    prev_win = pz.get('win')
    dtc = dt.get('tc') or 0

    # 两个维度分开说：打板亏多少（hit_loss），接力赚不赚（prev_avg/prev_win）
    if hit_loss <= -5:
        tone = 'bad'
        seg1 = '炸板股平均只收 %+.2f%%，打板者平均亏 %.2f 个点，追高一次就是重伤' % (zb_avg, abs(hit_loss))
    elif hit_loss <= -2:
        tone = 'warn'
        seg1 = '炸板股平均收 %+.2f%%，打板者平均亏 %.2f 个点，追高明确亏钱' % (zb_avg, abs(hit_loss))
    else:
        tone = 'mid'
        seg1 = '炸板股平均收 %+.2f%%，打板者平均亏 %.2f 个点，炸了还有承接' % (zb_avg, abs(hit_loss))

    if prev_avg is None:
        seg2 = '昨日涨停今日表现未取到，接力强度未知'
    elif prev_avg < 0:
        seg2 = '昨日涨停 %s 只今天平均 %+.2f%%、胜率 %.1f%%，接力直接亏钱' % (pz.get('n'), prev_avg, prev_win or 0)
        tone = 'bad'
    elif prev_avg < 1.5:
        seg2 = '昨日涨停 %s 只今天平均 %+.2f%%、胜率 %.1f%%，接力基本不赚钱' % (pz.get('n'), prev_avg, prev_win or 0)
    else:
        seg2 = '昨日涨停 %s 只今天平均 %+.2f%%、胜率 %.1f%%，接力仍有溢价' % (pz.get('n'), prev_avg, prev_win or 0)

    out['loss'] = {
        'zb': n_zb, 'zb_rate': rate, 'zb_avg': zb_avg, 'hit_loss': hit_loss,
        'prev_avg': prev_avg, 'prev_win': prev_win, 'prev_n': pz.get('n'),
        'dt': dtc, 'tone': tone,
        'read': ('炸板 %d 家、炸板率 %.1f%%。%s；%s；跌停 %d 家。'
                 % (n_zb, rate, seg1, seg2, dtc)),
    }
    return out


# ---------- 块三：明早怎么用 ----------

def build_tomorrow(metrics, zt, zb, pred, lines):
    pool = zt.get('pool') or []
    zbp = zb.get('pool') or []
    grade = (pred or {}).get('grade') or ''
    position = (pred or {}).get('position') or ''
    rate = lines['loss']['zb_rate']

    tops = [x for x in pool if int(x.get('lbc') or 1) >= 5]
    tops.sort(key=lambda x: -int(x.get('lbc') or 1))
    top_n = [x.get('n') for x in tops[:3]]
    maxlb = max([int(x.get('lbc') or 1) for x in pool]) if pool else 0

    items = []
    # 1 龙头延续
    if tops:
        items.append({
            'k': '高位延续', 'tone': 'mid',
            'v': '盯 %s（%d 板）能否继续封' % ('、'.join(top_n), maxlb),
            'note': '它是这一轮的高度标。高位股封住，低位才有比价空间；高位炸了，低位封板也只是一日游。',
        })
    else:
        items.append({
            'k': '高位延续', 'tone': 'warn',
            'v': '今日无 5 板以上个股，高度在 %d 板' % maxlb,
            'note': '没有绝对高度标，明天看谁先摸到最高板，那个票就是新的情绪锚。',
        })
    # 2 分歧中的低位
    if rate >= 35:
        items.append({
            'k': '低位独立', 'tone': 'good',
            'v': '炸板率 %.1f%% 偏高，重点看低位能否独立封板' % rate,
            'note': '分歧越大，越要区分「跟着龙头一起炸的」和「自己封住的」。后者是明天的候选。',
        })
    else:
        items.append({
            'k': '低位独立', 'tone': 'mid',
            'v': '炸板率 %.1f%%，分歧不算极端' % rate,
            'note': '分歧小时低位跟风容易封，但也容易一起退。看的是封板资金占流通市值比，不是封没封。',
        })
    # 3 仓位
    if grade:
        items.append({
            'k': '仓位', 'tone': 'bad' if '退' in grade else 'mid',
            'v': '%s｜%s' % (grade, position),
            'note': '来自次日预判（六因子近邻的温度档 + 仓位档），不由当日盘面情绪决定。',
        })
    # 4 前提失效条件
    items.append({
        'k': '什么情况不成立', 'tone': 'warn',
        'v': '明日 9:25 竞价若高位股低开超过 3%，上面三条全部作废',
        'note': '竞价是唯一验证窗口：低开说明隔夜筹码松动，盘中任何拉升都只是反抽。',
    })

    seg = '、'.join(i['k'] for i in items[:3])
    return {
        'items': items,
        'sum': '明早先看 %s。' % seg if seg else '',
        'maxlb': maxlb, 'top': top_n,
    }


def main(date):
    pool_p = os.path.join(CACHE, 'pool_%s.json' % date)
    if not os.path.exists(pool_p):
        print('缺涨停池缓存：%s' % pool_p)
        return 2
    pk = load(pool_p, {})
    zt = pk.get('zt') or {}
    zb = pk.get('zb') or {}
    dt = pk.get('dt') or {}
    if not zt.get('pool'):
        print('涨停池为空，不做带队分析')
        return 2
    metrics = load(os.path.join(OUT, date, 'metrics.json'), {})
    pred = load(os.path.join(OUT, date, 'pred.json'), {})
    concept = load(os.path.join(CACHE, 'concept_%s.json' % date), {})

    segs, rows_all = build_timeline(zt, concept)
    lines = build_lines(metrics, zt, zb, dt, concept)
    tomorrow = build_tomorrow(metrics, zt, zb, pred, lines)

    data = {
        'date': date,
        'zt': len(zt.get('pool') or []),
        'zb': len(zb.get('pool') or []),
        'dt': dt.get('tc') or 0,
        'timeline': segs,
        'lines': lines,
        'tomorrow': tomorrow,
    }
    dp = os.path.join(OUT, date)
    if not os.path.isdir(dp):
        os.makedirs(dp)
    with io.open(os.path.join(dp, 'lead.json'), 'w', encoding='utf-8') as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=1))

    print('=== 日内谁在带队 ===')
    for s in segs:
        print('[%s] 封板 %d 只 最高 %d 板' % (s['seg'], s['n'], s['maxlb']))
        for r in s['rows']:
            print('   %s %s %d板 %s %s 额%.1f亿 封单%.1f亿(%.2f%%) %s'
                  % (r['c'], r['n'], r['lb'], r['t'], r['tag'], r['amt'], r['fund'], r['str'], r['ind']))
        print('   读：', s['read'])
    print()
    print('=== 主线 / 支线 / 亏钱效应 ===')
    if lines['main']:
        print('主线：', lines['main']['name'], lines['main']['dist'])
        print('  读：', lines['main']['read'])
    if lines['overlap']:
        print('（另有 %d 个概念与主线成员重合≥80%%，已合并，不单列）' % lines['overlap'])
    for s in lines['subs']:
        print('概念支线：', s['name'], s['dist'])
    for i in lines.get('inds', []):
        print('行业支线：%s 涨停%d家 最高%d板 连板%d家 首封%s 末封%s 领涨%s'
              % (i['name'], i['n'], i['max_lb'], i['lb_cnt'], i['first'], i['last'], i['lead']))
    print('亏钱：', lines['loss']['read'])
    print()
    print('=== 明早怎么用 ===')
    for i in tomorrow['items']:
        print(' [%s] %s — %s' % (i['k'], i['v'], i['note']))
    return 0


if __name__ == '__main__':
    d = sys.argv[1] if len(sys.argv) > 1 else None
    if not d:
        print('用法: python step9_lead.py 20261201')
        sys.exit(1)
    sys.exit(main(d))
