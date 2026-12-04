# -*- coding: utf-8 -*-
"""render_sides.py — 把 step10_sides.py 的 sides.json 渲染成一张卡。

只管排版，不做判断；文字全部照抄 JSON。
置信度用三种标记：
  ✅ 高置信   —— 多条硬条件同时成立
  〇 中等     —— 条件成立但有弱项
  ⚠️ 待核对   —— 置顶清单里逐条列出原因
"""
import html

CAT_TONE = {
    'old': ('#B45309', '#FEF4E6', '高位'),
    'new': ('#B42318', '#FEF0EC', '进攻'),
    'rebound': ('#185FA5', '#E9F2FB', '修复'),
    'seed': ('#185FA5', '#E9F2FB', '起步'),
    'solo': ('#5A6270', '#F1F3F6', '孤立'),
    'unclear': ('#5A6270', '#F1F3F6', '两可'),
}
CONF_MARK = {
    'high': ('✅', '#B42318', '#FEF0EC'),
    'mid': ('〇', '#5A6270', '#F1F3F6'),
    'low': ('⚠️', '#B45309', '#FEF4E6'),
}

CSS = """
.sd{margin:0 0 16px;border:1px solid #E3E5EA;border-radius:12px;background:#fff;overflow:hidden}
.sd-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:13px 15px 10px;border-bottom:1px solid #EEF0F4}
.sd-h h2{margin:0;font-size:15px;font-weight:600;color:#1A1D24}
.sd-h span{font-size:12px;color:#8A909C}
.sd-bar{display:flex;flex-wrap:wrap;gap:6px;padding:9px 15px;background:#FAFBFC;border-bottom:1px solid #EEF0F4}
.sd-pill{font-size:11.5px;padding:2px 8px;border-radius:20px;background:#fff;border:1px solid #E3E5EA;color:#5A6270}
.sd-pill b{color:#1A1D24;font-weight:600}
.sd-g{padding:11px 15px 12px}
.sd-g+.sd-g{border-top:1px solid #F0F2F5}
.sd-gh{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-bottom:8px}
.sd-gh b{font-size:13.5px;font-weight:600}
.sd-gh i{font-style:normal;font-size:11px;padding:1px 6px;border-radius:4px}
.sd-gh em{font-style:normal;font-size:11.5px;color:#A0A6B2}
.sd-s{padding:8px 0 8px 10px;border-left:3px solid #E3E5EA}
.sd-s+.sd-s{border-top:1px solid #F5F6F8}
.sd-s1{display:flex;align-items:baseline;gap:5px 7px;flex-wrap:wrap}
.sd-nm{font-size:13px;font-weight:600;color:#1A1D24}
.sd-cd{font-size:11px;color:#A0A6B2;font-variant-numeric:tabular-nums}
.sd-lb{font-size:11px;font-weight:600;padding:1px 6px;border-radius:4px;background:#FEF0EC;color:#B42318;white-space:nowrap}
.sd-th{font-size:11px;padding:1px 6px;border-radius:4px;background:#F1F3F6;color:#5A6270}
.sd-cf{font-size:11px;padding:1px 5px;border-radius:4px;white-space:nowrap;margin-left:auto}
.sd-s2{margin-top:3px;font-size:11.5px;line-height:1.6;color:#6B7384;word-break:break-word}
.sd-hit{margin-top:3px;font-size:11px;line-height:1.5;color:#185FA5;word-break:break-word}
.sd-hit b{color:#3A4150;font-weight:600}
.sd-warn{margin-top:3px;font-size:11px;line-height:1.5;color:#B45309;word-break:break-word}
.sd-chk{padding:11px 15px 12px;border-top:1px solid #F0F2F5;background:#FFFDF8}
.sd-chk .k{font-size:12px;font-weight:600;color:#B45309;margin-bottom:7px}
.sd-ci{display:flex;gap:7px;align-items:baseline;flex-wrap:wrap;padding:5px 0;font-size:11.5px;color:#5A6270}
.sd-ci+.sd-ci{border-top:1px solid #F5EFE4}
.sd-ci b{color:#1A1D24;font-weight:600}
.sd-f{margin:0;padding:9px 15px 11px;font-size:11px;line-height:1.6;color:#A0A6B2;background:#FCFCFD;border-top:1px solid #F0F2F5}
@media(max-width:640px){
.sd-h h2{font-size:14px}
.sd-g{padding:10px 12px 11px}
.sd-bar{padding:8px 12px;gap:5px}
.sd-pill{font-size:11px}
.sd-nm{font-size:12.5px}
.sd-s2{font-size:11px}
}
"""


def esc(s):
    return html.escape(str(s or ''), quote=False)


def stock_html(r):
    tone = CAT_TONE.get(r.get('cat'), CAT_TONE['unclear'])
    mark, ccol, cbg = CONF_MARK.get(r.get('conf'), CONF_MARK['mid'])
    why = '；'.join(r.get('why') or [])
    parts = [
        '<div class="sd-s">',
        '<div class="sd-s1">',
        '<span class="sd-nm">%s</span>' % esc(r.get('n')),
        '<span class="sd-cd">%s</span>' % esc(r.get('c')),
        '<span class="sd-lb">%d板</span>' % int(r.get('lb') or 1),
        '<span class="sd-th">%s</span>' % esc(r.get('theme') or '无概念标签'),
        '<span class="sd-cf" style="color:%s;background:%s">%s %s</span>'
        % (ccol, cbg, mark, '高置信' if r.get('conf') == 'high' else '中'),
        '</div>',
        '<div class="sd-s2">%s</div>' % esc(why),
    ]
    hits = r.get('hits') or []
    if hits:
        h = hits[0]
        # 标出是「个股名」命中还是「题材词」命中：前者是本股直接催化，后者只算题材级关联
        src = r.get('hit_src') or ''
        tag = '个股' if src == '个股' else ('题材' if src else '')
        parts.append('<div class="sd-hit"><b>催化%s %s</b> %s</div>'
                     % (('（%s）' % tag) if tag else '', esc(h.get('time')),
                        esc(h.get('brief'))))
    note = r.get('note') or ''
    if note:
        parts.append('<div class="sd-warn">· %s</div>' % esc(note))
    if r.get('flag'):
        parts.append('<div class="sd-warn">⚠️ %s</div>' % esc(r.get('flag')))
    parts.append('</div>')
    return ''.join(parts)


def sides_html(data):
    if not data or not data.get('groups'):
        return ''
    st = data.get('stat') or {}
    bar = (
        '<div class="sd-bar">'
        '<span class="sd-pill">涨停 <b>%d</b> 只</span>'
        '<span class="sd-pill">高置信 <b>%d</b></span>'
        '<span class="sd-pill">中等 <b>%d</b></span>'
        '<span class="sd-pill">待核对 <b>%d</b></span>'
        '</div>'
        % (st.get('zt') or 0, st.get('high') or 0, st.get('mid') or 0,
           len(data.get('checks') or []))
    )

    # 🚨 2026-12-04 用户定：说几只就列几只，渲染层不再按类别限条数。
    #    原来 LIMIT 会把 13 只只显示 5 只再补一句「另有 8 只未逐条列出」，
    #    等于给了数字却看不到票，复盘时没法用。
    body = []
    for g in data['groups']:
        tone = CAT_TONE.get(g['cat'], CAT_TONE['unclear'])
        items = g.get('items') or []
        if not items:
            continue
        shown = ''.join(stock_html(r) for r in items)
        more = ''
        if g.get('n', 0) > len(items):
            # 兜底：老日期的 sides.json 是 2026-12-04 之前生成的，只存了前 10 只。
            # 这是历史数据限制，不是当天漏抓，所以文案要说清楚，别让人以为又出 bug。
            more = ('<div class="sd-s2">该日为旧版数据，只保存了前 %d 只（本组共 %d 只）'
                    % (len(items), g['n']))
        body.append(
            '<div class="sd-g">'
            '<div class="sd-gh"><b style="color:%s">%s</b>'
            '<i style="color:%s;background:%s">%s</i>'
            '<em>%d 只</em></div>%s%s</div>'
            % (tone[0], esc(g.get('cn')), tone[0], tone[1], tone[2],
               g.get('n') or 0, shown, more)
        )

    chk = ''
    checks = data.get('checks') or []
    if checks:
        rows = []
        for c in checks:
            rows.append(
                '<div class="sd-ci"><b>%s %s</b><span>%s · %s</span><span>%s</span></div>'
                % (esc(c.get('n')), esc(c.get('c')), esc(c.get('ccn')),
                   '高置信' if c.get('conf') == 'high' else '中等', esc(c.get('flag')))
            )
        chk = ('<div class="sd-chk"><div class="k">⚠️ 待你核对（%d 条）</div>%s</div>'
               % (len(checks), ''.join(rows)))

    foot = (
        '<p class="sd-f">归类口径写死在 step10_sides.py：'
        '老周期抱团＝连板≥4；新周期核心＝连板 2至3 且同题材首板≥2（同题材若有高 2 档以上的龙头，'
        '则判为未定型的中位跟风）；超跌反弹＝首板＋无梯队＋20 日跌幅≤-15%。'
        '梯队用东财概念标签聚合，题材只用来度量梯队、不单独下结论。'
        '催化取自当日财联社快讯原文，泛盘面复述类（收评/午评/连板股分析）已剔除。</p>'
    )

    return (
        '<div class="sd">'
        '<div class="sd-h"><h2>资金在哪一段：老周期／新周期／超跌</h2>'
        '<span>逐股归类 · 机器初判 · 吃不准的已标出</span></div>'
        '%s%s%s%s</div>' % (bar, ''.join(body), chk, foot)
    )


def css():
    return CSS
