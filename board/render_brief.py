# -*- coding: utf-8 -*-
"""把 parse_sanping.py 产出的 JSON 渲染成看板顶部的「今日结论」区块。

用法：from render_brief import brief_html; html = brief_html(json_dict)
"""
import html as H


def esc(s):
    return H.escape(str(s or ''), quote=False)


def cls_verdict(v):
    v = str(v or '')
    if v.startswith('🟢') or '可埋伏' in v or '已启动' in v:
        return 'v-ok'
    if v.startswith('🔴') or '破位' in v or '退潮' in v:
        return 'v-bad'
    if v.startswith('🟡') or '启动中' in v:
        return 'v-mid'
    return 'v-flat'


def pct_color(s):
    """从 '55.58 +0.16%' / '21.27 一字跌停' 判断涨跌着色"""
    s = str(s or '').strip()
    if not s:
        return ''
    last = s.split()[-1] if s.split() else ''
    if '−' in last or last.startswith('-'):
        return 'c-down'
    if last.startswith('+'):
        return 'c-up'
    return ''


CSS = """
<style>
.brief{--bd:#232833;--bg2:#141821;--bg3:#181d27;--tx:#dfe4ea;--mu:#8b95a7;--or:#f07a3c;
 margin:14px 0 18px;padding:0;font:14px/1.65 "Microsoft YaHei",system-ui,-apple-system,sans-serif;color:var(--tx)}
.brief *{box-sizing:border-box}
.brief .bh{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;margin:0 0 10px}
.brief .bh h2{margin:0;font-size:17px;font-weight:700;letter-spacing:.5px;color:#fff}
.brief .bh .bt{font-size:12px;color:var(--or);border:1px solid rgba(240,122,60,.45);
 border-radius:4px;padding:1px 7px}
.brief .bh .bs{margin-left:auto;font-size:12px;color:var(--mu)}
.brief .card{background:var(--bg2);border:1px solid var(--bd);border-radius:9px;padding:13px 15px;margin:0 0 11px}
.brief .ct{font-size:12.5px;color:var(--or);font-weight:700;letter-spacing:.6px;margin:0 0 9px;
 display:flex;align-items:center;gap:7px}
.brief .ct::before{content:"";width:3px;height:13px;background:var(--or);border-radius:2px}
.brief .ct .sm{color:var(--mu);font-weight:400;letter-spacing:0;font-size:11.5px}
.brief .tone{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:0 0 10px}
.brief .tone .big{font-size:19px;font-weight:700;color:#fff;background:rgba(240,122,60,.14);
 border:1px solid rgba(240,122,60,.4);border-radius:7px;padding:5px 13px;letter-spacing:.5px}
.brief .tone .kv{font-size:12.5px;color:var(--mu)}
.brief .tone .kv b{color:var(--tx);font-weight:600;font-variant-numeric:tabular-nums}
.brief table{width:100%;border-collapse:collapse;font-size:12.8px}
.brief table th{text-align:left;color:var(--mu);font-weight:600;font-size:11.5px;letter-spacing:.4px;
 padding:5px 8px;border-bottom:1px solid var(--bd);white-space:nowrap}
.brief table td{padding:6px 8px;border-bottom:1px solid #1c212b;vertical-align:top}
.brief table tr:last-child td{border-bottom:0}
.brief .num{font-variant-numeric:tabular-nums;white-space:nowrap}
.brief .c-up{color:#f0503c;font-weight:600}
.brief .c-down{color:#2fa84f;font-weight:600}
.brief .v-ok{color:#f0503c}
.brief .v-bad{color:#2fa84f}
.brief .v-mid{color:#e0a33e}
.brief .v-flat{color:var(--mu)}
.brief .note{font-size:12px;color:var(--mu);line-height:1.7;margin:8px 0 0;padding-left:2px}
.brief .note b{color:#b9c2d0;font-weight:600}
.brief .lead{font-size:13px;color:#f2f5f9;background:var(--bg3);border-left:3px solid var(--or);
 border-radius:0 6px 6px 0;padding:8px 11px;margin:0 0 10px;line-height:1.6}
.brief .chips{display:flex;gap:7px;flex-wrap:wrap;margin:9px 0 0}
.brief .chip{font-size:11.8px;color:#c2cad6;background:var(--bg3);border:1px solid var(--bd);
 border-radius:5px;padding:3px 9px;font-variant-numeric:tabular-nums}
.brief .chip b{color:#fff}
.brief details{background:var(--bg2);border:1px solid var(--bd);border-radius:9px;margin:0 0 9px}
.brief details summary{cursor:pointer;padding:11px 15px;font-size:13px;color:#c8d0dc;
 list-style:none;display:flex;align-items:center;gap:8px;user-select:none}
.brief details summary::-webkit-details-marker{display:none}
.brief details summary::before{content:"▸";color:var(--or);font-size:11px;transition:transform .15s}
.brief details[open] summary::before{transform:rotate(90deg)}
.brief details summary .cnt{color:var(--mu);font-size:11.5px;margin-left:auto}
.brief details .dbody{padding:0 15px 13px}
.brief .sub{font-size:11.5px;color:var(--mu);margin:10px 0 5px;letter-spacing:.4px}
.brief .tw{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:0}
.brief .tw::-webkit-scrollbar{height:4px}
.brief .tw::-webkit-scrollbar-thumb{background:#2b3140;border-radius:2px}
.brief .swipe{display:none}
.brief .foot{margin:10px 0 0;font-size:11.5px;color:#6c7688;line-height:1.7}
.brief .cllist{display:flex;flex-direction:column;gap:7px;margin:2px 0 0}
.brief .cli{display:flex;gap:7px;align-items:flex-start;font-size:12.5px;line-height:1.6;
 padding:5px 0;border-bottom:1px dashed rgba(255,255,255,.06)}
.brief .cli:last-child{border-bottom:0}
.brief .clt{color:#8b95a7;font-variant-numeric:tabular-nums;flex:0 0 40px;font-size:11.5px;padding-top:1px}
.brief .cllv{flex:0 0 17px;height:17px;line-height:17px;text-align:center;border-radius:4px;
 font-size:10.5px;font-weight:700;margin-top:1px}
.brief .lvA{background:rgba(232,69,60,.18);color:#ff6b60;border:1px solid rgba(232,69,60,.45)}
.brief .lvB{background:rgba(224,138,60,.15);color:#e8a35c;border:1px solid rgba(224,138,60,.4)}
.brief .lvC{background:rgba(255,255,255,.05);color:#7d879a;border:1px solid rgba(255,255,255,.1)}
.brief .clsec{flex:0 0 auto;font-size:10.5px;color:#5f9ee0;background:rgba(95,158,224,.1);
 border-radius:4px;padding:1px 5px;margin-top:1px;white-space:nowrap}
.brief .clx{flex:1;min-width:0;color:#c9d1dd;word-break:break-word}
@media(max-width:640px){
 .brief{font-size:13px}
 .brief .card{padding:10px 11px}
 .brief .tone .big{font-size:15.5px;padding:4px 9px;line-height:1.45}
 .brief table{font-size:12px;min-width:520px}
 .brief table th,.brief table td{padding:5px 6px}
 .brief .swipe{display:block;font-size:11px;color:#6c7688;margin:5px 0 0;text-align:right}
 .brief details summary{padding:10px 12px;font-size:12.5px}
 .brief details .dbody{padding:0 12px 11px}
}
</style>
"""


def row_scenarios(sc):
    if not sc:
        return ''
    rows = ''.join(
        '<tr><td class="num">%s</td><td class="num">%s</td><td>%s</td><td>%s</td></tr>'
        % (esc(s.get('name')), esc(s.get('p')), esc(s.get('trigger')), esc(s.get('action')))
        for s in sc)
    return ('<table><thead><tr><th>情景</th><th>概率</th><th>触发</th>'
            '<th>动作</th></tr></thead><tbody>%s</tbody></table>' % rows)


def row_holdings(hs):
    if not hs:
        return '<div class="note">未取到持仓段</div>'
    rows = ''
    for h in hs:
        shares = ('<span style="color:#6c7688;font-size:11px"> %s</span>' % esc(h['shares'])
                  if h.get('shares') else '')
        rows += ('<tr><td><b>%s</b> %s%s</td>'
                 '<td>%s</td><td class="num">%s</td><td class="%s">%s</td></tr>'
                 % (esc(h['code']), esc(h['name']), shares,
                    esc(h.get('sectorCat')), esc(h.get('conds')),
                    cls_verdict(h.get('verdict')), esc(h.get('verdict'))))
    return ('<table><thead><tr><th>标的</th><th>板块｜催化</th><th>右侧三条件</th>'
            '<th>判定</th></tr></thead><tbody>%s</tbody></table>' % rows)


def row_picks(picks):
    if not picks:
        return '<div class="note">今日无候选</div>'
    rows = ''
    for p in picks:
        rows += ('<tr><td><b>%s</b> %s</td><td>%s</td><td class="num">%s</td><td class="%s">%s</td></tr>'
                 % (esc(p['code']), esc(p['name']), esc(p.get('sectorCat')),
                    esc(p.get('p1p2')), cls_verdict(p.get('level')), esc(p.get('level'))))
    return ('<table><thead><tr><th>标的</th><th>板块｜催化</th><th>P1／P2</th>'
            '<th>档位·能不能做</th></tr></thead><tbody>%s</tbody></table>' % rows)


def row_events(ev):
    if not ev:
        return ''
    rows = ''
    for e in ev:
        rows += ('<tr><td><b>%s</b> %s</td><td>%s</td><td class="num %s">%s</td><td class="%s">%s</td></tr>'
                 % (esc(e['code']), esc(e['name']), esc(e.get('sectorCat')),
                    pct_color(e.get('close')), esc(e.get('close')),
                    cls_verdict(e.get('verdict')), esc(e.get('verdict'))))
    return ('<table><thead><tr><th>标的</th><th>板块｜催化</th><th>收盘·涨</th>'
            '<th>判定</th></tr></thead><tbody>%s</tbody></table>' % rows)


def row_watch(ws):
    if not ws:
        return ''
    rows = ''.join('<tr><td class="num">%s</td><td>%s</td><td>%s</td></tr>'
                   % (esc(w.get('kind')), esc(w.get('event')), esc(w.get('action'))) for w in ws)
    return ('<table><thead><tr><th>类型</th><th>事件·T−N·布局</th><th>处置</th></tr></thead>'
            '<tbody>%s</tbody></table>' % rows)


def row_caliber(cs):
    if not cs:
        return ''
    rows = ''.join('<tr><td>%s</td><td>%s</td><td class="%s">%s</td></tr>'
                   % (esc(c.get('item')), esc(c.get('check')),
                      cls_verdict(c.get('verdict')), esc(c.get('verdict'))) for c in cs)
    return ('<table><thead><tr><th>口径</th><th>验证</th><th>判定</th></tr></thead>'
            '<tbody>%s</tbody></table>' % rows)


def row_kv(items):
    if not items:
        return ''
    rows = ''.join('<tr><td style="color:#8b95a7;white-space:nowrap">%s</td><td>%s</td></tr>'
                   % (esc(i.get('k') or i.get('kind')), esc(i.get('v') or i.get('content')))
                   for i in items)
    return '<table><tbody>%s</tbody></table>' % rows


def _cut(s, n=92):
    s = (s or '').replace('\n', ' ').strip()
    if len(s) <= n:
        return s
    return s[:n] + '…'


LV_STYLE = {'A': ('lvA', 'A'), 'B': ('lvB', 'B'), 'C': ('lvC', 'C')}


def row_cls(items, n=110):
    """财联社电报列表"""
    if not items:
        return ''
    out = []
    for it in items:
        lv = it.get('level') or 'C'
        cls, tag = LV_STYLE.get(lv, ('lvC', 'C'))
        sec = (it.get('sectors') or [''])[0]
        out.append(
            '<div class="cli"><span class="clt">%s</span>'
            '<span class="cllv %s">%s</span>'
            '%s<span class="clx">%s</span></div>'
            % (esc(it.get('time')), cls, tag,
               '<span class="clsec">%s</span>' % esc(sec) if sec else '',
               esc(_cut(it.get('text'), n))))
    return '<div class="cllist">%s</div>' % ''.join(out)


def _nm(x):
    return '%s%s' % (x.get('name') or '', x.get('code') or '')


def hit_news(holdings, cls):
    """持仓股相关的消息：把财联社当消息源用，命中的直接挂到持仓旁。
    扫全部级别（C 级里也常出现「东山精密跌超10%」这类关键信息），
    但排序上 A/B 级优先，同级按时间倒序。
    """
    if not cls or not holdings:
        return {}
    def rank(x):
        lv = x.get('level') or 'C'
        return (0 if lv == 'A' else 1 if lv == 'B' else 2, -int(x.get('ts') or 0))
    pool = sorted(cls.get('items') or [], key=rank)
    out = {}
    for h in holdings:
        nm = (h.get('name') or '').strip()
        cd = (h.get('code') or '').strip()
        if not nm:
            continue
        hits = []
        for it in pool:
            ok = False
            for s in (it.get('stocks') or []):
                if isinstance(s, dict):
                    if (cd and str(s.get('code') or '') == cd) or \
                       (nm and s.get('name') == nm):
                        ok = True
                        break
            if not ok and nm in (it.get('text') or ''):
                ok = True
            if ok:
                hits.append(it)
        if hits:
            out[nm] = hits[:3]
    return out


def row_news(hits, targets, sub='消息面 · 相关快讯（原文照录，未做归因）'):
    """把命中的消息挂在对应标的旁边。消息源＝财联社，只照录不改写。"""
    if not hits or not targets:
        return ''
    out = ''
    for t in targets:
        nm = (t.get('name') or '').strip()
        for it in (hits.get(nm) or [])[:1]:
            lv = it.get('level') or 'C'
            lvc, lvt = LV_STYLE.get(lv, ('lvC', 'C'))
            out += ('<div class="note" style="border-left:2px solid #f07a3c;'
                    'padding-left:7px;margin-top:6px"><b>%s</b> '
                    '<span class="clt">%s</span><span class="cllv %s">%s</span>%s</div>'
                    % (esc(nm), esc(it.get('time')), lvc, lvt,
                       esc(_cut(it.get('text'), 74))))
    if not out:
        return ''
    return '<div class="sub" style="margin-top:9px">%s</div>%s' % (esc(sub), out)


def cls_block(c, n=16):
    """消息面：财联社 A/B 级重要快讯，嵌进事件跟踪卡内，不单独成块"""
    if not c:
        return ''
    imp = (c.get('important') or [])[:n]
    total = c.get('count') or len(c.get('items') or [])
    at = (c.get('fetched_at') or '')[11:16]
    src = c.get('source') or 'cls'
    name = '财联社' if src == 'cls' else '东财快讯'
    if not imp:
        return ('<div class="sub">消息面 · %s（抓取 %s）</div>'
                '<div class="note">当日 %d 条电报中无 A/B 级重要消息。</div>'
                % (esc(name), esc(at), total))
    return ('<div class="sub">消息面 · %s A/B 级 %d 条 / 当日 %d 条 · 抓取 %s</div>%s'
            % (esc(name), len(c.get('important') or []), total, esc(at), row_cls(imp, n=120)))


def brief_html(d, cls=None):
    """d = parse_sanping 输出"""
    if not d or 'post' not in d:
        return ''
    p = d['post']
    o = p.get('outlook') or {}
    m = p.get('mood') or {}
    tail = p.get('tail') or {}
    card = p.get('pickCard') or {}
    # 财联社当消息源用：持仓与明日候选一起匹配，命中的直接挂到对应卡里
    picks = card.get('picks') or []
    hits = hit_news((p.get('holdings') or []) + picks, cls)

    parts = [CSS, '<section class="brief">']

    parts.append(
        '<div class="bh"><h2>今日结论 · %s %s</h2>'
        '<span class="bt">盘后 18:00</span>'
        '<span class="bs">数据来自云端三屏，与下方盘面结构同源核对</span></div>'
        % (esc(d.get('md')), esc(d.get('weekday'))))

    # 1. 明日基调 + 三档剧本
    tone = esc(o.get('tone')) or '未取到'
    chips = []
    if o.get('range'):
        chips.append('<span class="chip">创指区间 <b>%s</b></span>' % esc(o['range']))
    if o.get('up'):
        chips.append('<span class="chip">上分水岭 <b>%s</b></span>' % esc(o['up']))
    if o.get('down'):
        chips.append('<span class="chip">下分水岭 <b>%s</b></span>' % esc(o['down']))
    if o.get('confidence'):
        chips.append('<span class="chip">置信度 <b>%s</b></span>' % esc(o['confidence']))
    parts.append('<div class="card"><div class="ct">明日基调与三档剧本<span class="sm">'
                 '三条触发明日收盘逐条可验</span></div>'
                 '<div class="tone"><span class="big">%s</span></div>'
                 '<div class="chips">%s</div>%s</div>'
                 % (tone, ''.join(chips), row_scenarios(p.get('scenarios'))))

    # 2. 持仓（顺带挂出当日与持仓相关的消息，消息源＝财联社）
    news_html = row_news(hits, p.get('holdings') or [])
    if cls and not news_html:
        news_html = ('<div class="note" style="margin-top:6px">消息面：当日快讯中'
                     '没有与持仓直接相关的条目。</div>')
    parts.append('<div class="card"><div class="ct">我的持仓 · 右侧启动'
                 '<span class="sm">只判右侧，不给买卖动作</span></div>%s%s%s</div>'
                 % (row_holdings(p.get('holdings')),
                    ''.join('<div class="note">%s</div>' % esc(n)
                            for n in (p.get('holdingNotes') or [])[:3]),
                    news_html))

    # 3. 明日预测卡
    if card.get('picks') or card.get('headline'):
        parts.append('<div class="card"><div class="ct">明日预测卡<span class="sm">'
                     'P1/P2 基准不同，不能比大小</span></div>'
                     '%s%s%s%s%s</div>'
                     % ('<div class="lead">%s</div>' % esc(card.get('headline'))
                        if card.get('headline') else '',
                        row_picks(card.get('picks')),
                        '<div class="note"><b>触发</b> %s</div>' % esc(card['trigger'])
                        if card.get('trigger') else '',
                        '<div class="note"><b>失效</b> %s</div>' % esc(card['invalid'])
                        if card.get('invalid') else '',
                        row_news(hits, picks,
                                 '消息面 · 与候选相关的快讯（原文照录，未做归因）')))

    # 4. 情绪概率 + 风控 + 三查
    mood_bits = []
    if m.get('ztEstimate'):
        mood_bits.append('<span class="chip">明日涨停估计 <b>%s</b></span>' % esc(m['ztEstimate']))
    if m.get('pLose'):
        mood_bits.append('<span class="chip">P(打板亏钱) <b>%s</b></span>' % esc(m['pLose']))
    if m.get('level'):
        mood_bits.append('<span class="chip">情绪档位 <b>%s</b></span>' % esc(m['level']))
    secs_txt = ''
    if m.get('sectors'):
        secs_txt = ('<div class="note"><b>板块异动概率</b>（次日跑赢大盘 3% 以上）　'
                    + '　'.join('%s %d家 %s' % (esc(s['name']), s['zt'], esc(s['p']))
                               for s in m['sectors']) + '</div>')
    checks = ''
    if tail.get('checks'):
        checks = '<div class="note"><b>明日三查</b>　%s</div>' % esc(tail['checks'])
    # 风控：剔除「右侧启动」——已在上方持仓表逐条展示，不重复
    risk_txt = ''
    risk_items = [r for r in (p.get('risk') or []) if '右侧' not in r.get('k', '')]
    if risk_items:
        risk_txt = '<div class="note"><b>仓位与风控</b>　' + '　｜　'.join(
            '%s %s' % (esc(r['k']), esc(r['v'])) for r in risk_items) + '</div>'
    if mood_bits or checks or risk_txt:
        parts.append('<div class="card"><div class="ct">情绪、仓位与明日检查点</div>'
                     '<div class="chips">%s</div>%s%s%s</div>'
                     % (''.join(mood_bits), secs_txt, checks, risk_txt))

    # 5. 命中率
    if tail.get('hit'):
        parts.append('<div class="card"><div class="ct">昨日预测结算</div>%s</div>'
                     % ''.join('<div class="note">%s</div>' % esc(x) for x in tail['hit']))

    # 6. 消息面 · 事件跟踪（折叠）：晨报点名个股核对 ＋ 财联社重要快讯
    #    财联社在这里只作为消息来源出现，不单独占一个板块
    cls_html = cls_block(cls) if cls else ''
    if p.get('events') or cls_html:
        inner = ''
        cnt = []
        if p.get('events'):
            inner += ('<div class="sub">晨报点名个股 · 今日逐只核对（%d 只）</div>%s'
                      % (len(p['events']), row_events(p['events'])))
            inner += ''.join('<div class="note">%s</div>' % esc(n)
                             for n in (p.get('eventNotes') or [])[:3])
            cnt.append('点名 %d 只' % len(p['events']))
        if cls_html:
            inner += cls_html
            cnt.append('重要快讯 %d 条' % len(cls.get('important') or []))
        parts.append('<details><summary>消息面 · 事件跟踪'
                     '<span class="cnt">%s</span></summary>'
                     '<div class="dbody">%s</div></details>'
                     % (' · '.join(cnt), inner))

    # 7. 明日窗口预警（折叠）
    if p.get('watch'):
        parts.append('<details><summary>明日窗口预警 · %d 条'
                     '<span class="cnt">事件日与布局窗口</span></summary>'
                     '<div class="dbody">%s</div></details>'
                     % (len(p['watch']), row_watch(p['watch'])))

    # 8. 盘中速记（折叠）
    mid = d.get('mid') or {}
    if mid.get('snapshot') or mid.get('newMid'):
        body = ''
        if mid.get('newMid'):
            body += '<div class="sub">盘中新发（11:15 前新出现且已异动，只登记不参与）</div>'
            body += row_kv(mid['newMid'])
        if mid.get('actions'):
            body += '<div class="sub">下午可触发动作（未授权，仅价位提示）</div>'
            body += row_kv(mid['actions'])
        if mid.get('notes'):
            body += ''.join('<div class="note">%s</div>' % esc(x) for x in mid['notes'][:3])
        parts.append('<details><summary>盘中速记 · 11:15 那次提示'
                     '<span class="cnt">盘后结论文里已含</span></summary>'
                     '<div class="dbody">%s</div></details>' % body)

    # 9. 口径变更（折叠）
    if p.get('caliber'):
        parts.append('<details><summary>口径变更 · 哪条判断被盘面否掉了'
                     '<span class="cnt">%d 条</span></summary>'
                     '<div class="dbody">%s</div></details>'
                     % (len(p['caliber']), row_caliber(p['caliber'])))

    # 10. 盘面补充（只放看板没有的：跌停家数与情绪档位）
    senti = p.get('senti') or {}
    if senti.get('dt') or senti.get('level'):
        bits = []
        if senti.get('dt'):
            bits.append('跌停 %s' % esc(senti['dt']))
        if senti.get('level'):
            bits.append('情绪档位 <b style="color:#dfe4ea">%s</b>' % esc(senti['level']))
        parts.append('<div class="foot">盘面补充：%s　（涨停、连板、炸板、成交额见下方盘面结构，'
                     '同源数据不重复列）</div>' % '　｜　'.join(bits))

    # 11. 消息面已并入第 6 项「消息面 · 事件跟踪」，不再单独成卡

    parts.append('<div class="foot">本节由云端三屏整理，消息面取自财联社电报，'
                 '不构成投资建议。</div>')
    parts.append('</section>')
    out = ''.join(parts)
    # 所有表格套一层可横向滑动的容器（窄屏不挤压列宽）
    out = out.replace('<table>', '<div class="tw"><table>').replace(
        '</table>', '</table></div><div class="swipe">← 左右滑动看全部 →</div>')
    return out
