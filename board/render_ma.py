# -*- coding: utf-8 -*-
"""render_ma.py — 把 step13_ma.py 的 ma.json 渲染成「均线回踩池」卡。

排版只管显示，不做判断。五条均线各自一组，默认只展开 20 日线那一组
（短线最先用得上），其余点开看。每组 0 只也要写出来，不能消失——
否则打开页面会以为这条线漏抓了。
"""
import html

CSS = """
.ma{margin:16px 0 0;border:1px solid #232833;border-radius:12px;background:#141821;overflow:hidden}
.ma-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:13px 15px 10px;border-bottom:1px solid #232833}
.ma-h h2{margin:0;font-size:15px;font-weight:600;color:#E6EAEF}
.ma-h span{font-size:12px;color:#7C8798}
.ma-bar{display:flex;flex-wrap:wrap;gap:6px;padding:9px 15px;background:#151A22;border-bottom:1px solid #232833}
.ma-pill{font-size:11.5px;padding:2px 8px;border-radius:20px;background:#141821;border:1px solid #232833;color:#A9B3C1}
.ma-pill b{color:#E6EAEF;font-weight:600}
.ma-pill.on{border-color:#3A2622;background:#2E1A1C}
.ma-pill.on b{color:#F0564F}
.ma-seg{padding:0}
.ma-seg+.ma-seg{border-top:1px solid #1C222C}
.ma-seg>summary{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:11px 15px;cursor:pointer;list-style:none;-webkit-tap-highlight-color:transparent}
.ma-seg>summary::-webkit-details-marker{display:none}
.ma-seg>summary:hover{background:#171C25}
.ma-seg[open]>summary{border-bottom:1px solid #1C222C}
.ma-sh b{font-size:13px;font-weight:600;color:#E6EAEF}
.ma-sh i{font-style:normal;font-size:11px;padding:1px 6px;border-radius:4px;background:#1D222B;color:#A9B3C1}
.ma-sh em{font-style:normal;font-size:11.5px;color:#78839A}
.ma-caret{flex:0 0 auto;margin-left:auto;font-size:10px;line-height:1;color:#7C8798;transform:rotate(-90deg);transition:transform .15s}
.ma-seg[open] .ma-caret{transform:rotate(0)}
.ma-body{padding:3px 15px 12px}
.ma-row{display:flex;flex-wrap:wrap;align-items:baseline;gap:5px 7px;padding:7px 0 7px 9px;border-left:3px solid #232833}
.ma-row+.ma-row{margin-top:3px}
.ma-nm{font-size:13px;font-weight:600;color:#E6EAEF}
.ma-cd{font-size:11px;color:#78839A;font-variant-numeric:tabular-nums}
.ma-sind{font-size:11px;padding:1px 6px;border-radius:4px;background:#1A2431;color:#7FA8CF;white-space:nowrap;max-width:11em;overflow:hidden;text-overflow:ellipsis}
.ma-sth{font-size:11px;padding:1px 6px;border-radius:4px;background:#1D222B;color:#A9B3C1;white-space:nowrap;max-width:16em;overflow:hidden;text-overflow:ellipsis}
.ma-meta{font-size:11px;color:#8D97A6;font-variant-numeric:tabular-nums}
.ma-meta b{color:#A9B3C1;font-weight:600}
.ma-sh2{font-size:11px;padding:1px 6px;border-radius:4px;background:#1F2A1E;color:#7FC58E;white-space:nowrap;font-variant-numeric:tabular-nums}
.ma-px{margin-left:auto;font-size:12.5px;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}
.ma-empty{padding:11px 15px 13px;font-size:12px;line-height:1.7;color:#78839A}
.ma-f{margin:0;padding:9px 15px 11px;font-size:11px;line-height:1.7;color:#78839A;background:#0F1219;border-top:1px solid #1C222C}
@media(max-width:640px){
.ma-h h2{font-size:14px}
.ma-body{padding:3px 12px 11px}
.ma-seg>summary{padding:10px 12px}
.ma-nm{font-size:12.5px}
}
"""

LINE_READ = {
    20: '最短的一条，也是短线最先看的一条。回踩 20 日线带下影＝这一个月的成本线被摸到又被买回去。',
    30: '比 20 日线松一点，容得下更长的震荡。同一天同时踩 20 和 30 日线的票，支撑更硬。',
    60: '季线。打到这里的票已经不是短线洗盘，是趋势级别的换手，出现次数天然比 20 日线少。',
    120: '半年线。回踩半年线不破属于大级别，命中很少；一旦出现，说明这只票的大周期没坏。',
    365: '年线。一年只有两三次触碰机会，能踩两次还不破的极少，属于「大底区域」的量级。',
}


def esc(s):
    return html.escape(str(s or ''), quote=False)


def md(d):
    """2026-12-07 -> 12-07"""
    t = (d or '').replace('-', '')
    return t[4:6] + '-' + t[6:8] if len(t) == 8 else (d or '')


def pct_color(v):
    try:
        v = float(v)
    except Exception:
        return '#8D97A6'
    if v > 0:
        return '#F0564F'
    if v < 0:
        return '#3FD18B'
    return '#8D97A6'


def row_html(x):
    ev = x.get('ev') or []
    last = ev[-1] if ev else {}
    first = ev[0] if ev else {}
    span = ''
    if first and last and len(ev) >= 2:
        span = '%s 与 %s' % (md(first.get('d')), md(last.get('d')))
    shadow = last.get('shadow')
    return ''.join([
        '<div class="ma-row">',
        '<span class="ma-nm">%s</span>' % esc(x.get('name')),
        '<span class="ma-cd">%s</span>' % esc(x.get('code')),
        '<span class="ma-sind">%s</span>' % esc(x.get('ind') or '板块未知'),
        '<span class="ma-sth">%s</span>' % esc(x.get('theme') or '概念未知'),
        '<span class="ma-meta">回踩 <b>%s</b>（%d 次）· 末次低 %s · 距线 %+.1f%%</span>'
        % (esc(span), len(ev), ('%.2f' % last.get('low')) if last.get('low') is not None else '—',
           float(x.get('dma') or 0)),
        '<span class="ma-sh2">下影 %s%%</span>' % (int(shadow) if shadow is not None else '—'),
        '<span class="ma-px" style="color:%s">%+.2f%%</span>'
        % (pct_color(x.get('pct')), float(x.get('pct') or 0)),
        '</div>',
    ])


def ma_html(data):
    if not data or not data.get('lines'):
        return ''
    lines = data['lines']
    total_hit = sum(l.get('n') or 0 for l in lines)
    uniq = data.get('hit') or 0
    bar = ''.join(
        '<span class="ma-pill%s"><b>%d</b> 日线 %d 只</span>'
        % (' on' if (l.get('n') or 0) else '', l['ma'], l.get('n') or 0)
        for l in lines)
    bar = ('<div class="ma-bar">'
           '<span class="ma-pill">扫描 <b>%d</b> 只</span>'
           '<span class="ma-pill">命中 <b>%d</b> 只次</span>'
           '<span class="ma-pill">去重 <b>%d</b> 只</span>%s</div>'
           % (data.get('total') or 0, total_hit, uniq, bar))

    segs = []
    for idx, l in enumerate(lines):
        items = l.get('items') or []
        head = (
            '<summary><span class="ma-sh"><b class="ma-sh-b">%s</b>'
            '<i>%d 只</i><em>%s</em></span><span class="ma-caret">▾</span></summary>'
            % (esc(l.get('name')), len(items),
               esc(LINE_READ.get(l['ma'], '')))
        )
        if items:
            body = ('<div class="ma-body">%s</div>'
                    % ''.join(row_html(x) for x in items))
        else:
            body = ('<div class="ma-empty">今天这条线上没有符合「二次回踩＋带下影线」的票。'
                    '这不是筛漏了——长均线本来一年就只触碰两三次，'
                    '同时满足两次不破、末次还在 12 个交易日内，命中天然是 0。</div>')
        segs.append('<details class="ma-seg"%s>%s%s</details>'
                    % (' open' if idx == 0 else '', head, body))

    foot = (
        '<p class="ma-f">口径：最近 60 个交易日里，同一只票在这条均线上回踩过 <b>2 次以上</b>'
        '（两次间隔≥6 个交易日），每次都是<b>最低价打进均线</b>、<b>收盘又站回去</b>，'
        '并且当天<b>带下影线</b>（下影线占当日振幅 30% 以上）——'
        '下影线是「砸下去被买回来」的唯一 K 线证据，没有它就只能算贴着走，不算回踩。'
        '现价仍在均线上方、且不超过 8%，末次回踩在 12 个交易日内。<br>'
        '每只票后面：<b>蓝底＝所属板块</b>（东财行业），<b>灰底＝主概念</b>，'
        '绿底＝那次回踩的下影线占比。日 K 为不复权数据，'
        '跨分红除权（6 至 7 月）时均线会失真，其余时段可用。</p>'
    )

    return (
        '<div class="ma">'
        '<div class="ma-h"><h2>60 日内二次回踩均线不破</h2>'
        '<span>五条均线分档 · 回踩日必须带下影线 · 名字后面是所属板块与概念</span></div>'
        '%s%s%s</div>' % (bar, ''.join(segs), foot)
    )


def css():
    return CSS
