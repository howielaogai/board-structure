# -*- coding: utf-8 -*-
"""render_mine.py — 持仓两只的右侧信号卡。只排版，不判断。"""
import html

TONE = {
    'hot': ('#B42318', '#FEF0EC'),
    'warm': ('#B45309', '#FEF4E6'),
    'cold': ('#5A6270', '#F1F3F6'),
}

CSS = """
.mn{margin:0 0 16px;border:1px solid #E3E5EA;border-radius:12px;background:#fff;overflow:hidden}
.mn-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:13px 15px 10px;border-bottom:1px solid #EEF0F4}
.mn-h h2{margin:0;font-size:15px;font-weight:600;color:#1A1D24}
.mn-h span{font-size:12px;color:#8A909C}
.mn-b{display:flex;flex-wrap:wrap;gap:6px;padding:9px 15px;background:#FAFBFC;border-bottom:1px solid #EEF0F4}
.mn-b .p{font-size:11.5px;padding:2px 8px;border-radius:20px;background:#fff;border:1px solid #E3E5EA;color:#5A6270}
.mn-b .p b{color:#1A1D24}
.mn-s{padding:12px 15px 13px}
.mn-s+.mn-s{border-top:1px solid #F0F2F5}
.mn-t{display:flex;align-items:baseline;gap:7px;flex-wrap:wrap}
.mn-nm{font-size:14px;font-weight:600;color:#1A1D24}
.mn-cd{font-size:11px;color:#A0A6B2;font-variant-numeric:tabular-nums}
.mn-st{font-size:11px;font-weight:600;padding:1px 7px;border-radius:4px;white-space:nowrap}
.mn-px{margin-left:auto;font-size:13px;font-weight:600;font-variant-numeric:tabular-nums;color:#1A1D24}
.mn-px i{font-style:normal;font-size:11px;margin-left:4px}
.mn-bs{margin-top:4px;font-size:11px;color:#A0A6B2}
.mn-cl{margin-top:9px;border-top:1px dashed #EDEFF3;padding-top:7px}
.mn-r{display:block;padding:2px 0 2px 24px;text-indent:-24px;font-size:11.5px;line-height:1.65}
.mn-r .m{display:inline-block;width:18px;text-align:center;font-size:10px;font-weight:600;
border-radius:3px;margin-right:6px;text-indent:0;line-height:1.5;vertical-align:1px}
.mn-r.ok .m{background:#FEF0EC;color:#B42318}
.mn-r.no .m{background:#F1F3F6;color:#8A909C}
.mn-r .k{font-weight:600;color:#5A6270}
.mn-r.no .k{color:#1A1D24}
.mn-r .v{color:#8A909C;font-size:11px;word-break:break-word}
.mn-lv{margin-top:10px;background:#FAFBFC;border:1px solid #EDEFF3;border-radius:8px;padding:8px 10px}
.mn-lv .h{font-size:11px;font-weight:600;color:#5A6270;margin-bottom:5px}
.mn-lr{display:flex;align-items:baseline;gap:7px;padding:3px 0;font-size:11.5px}
.mn-lr b{font-weight:600;color:#1A1D24;font-variant-numeric:tabular-nums}
.mn-lr .kk{color:#5A6270;flex:0 0 auto}
.mn-lr .src{color:#A0A6B2;font-size:10.5px}
.mn-lr.cur{background:#E9F2FB;border:1px solid #CFE0F3;border-radius:5px;margin:0 -5px;padding:3px 5px}
.mn-lr.cur .kk{color:#185FA5;font-weight:600}
.mn-rs{margin-top:8px;display:flex;flex-wrap:wrap;gap:8px;font-size:11px;color:#5A6270}
.mn-rs div{background:#F1F3F6;border-radius:5px;padding:3px 7px}
.mn-rs b{color:#1A1D24;font-weight:600;font-variant-numeric:tabular-nums}
.mn-adv{margin-top:9px;padding:7px 9px;border-left:3px solid #B42318;background:#FFFCFB;
font-size:11.5px;line-height:1.6;color:#3A4150}
.mn-adv b{color:#B42318}
.mn-w{margin-top:6px;font-size:11px;line-height:1.55;color:#B45309}
.mn-rl{margin-top:7px;padding-top:6px;border-top:1px dashed #EDEFF3;font-size:10.5px;line-height:1.55;color:#A0A6B2}
.mn-f{margin:0;padding:9px 15px 11px;font-size:11px;line-height:1.65;color:#A0A6B2;background:#FCFCFD;border-top:1px solid #F0F2F5}
@media(max-width:640px){
.mn-h h2{font-size:14px}
.mn-s{padding:11px 12px 12px}
.mn-b{padding:8px 12px}
.mn-nm{font-size:13.5px}
.mn-r{font-size:11px}
.mn-r .v{font-size:10.5px}
}
"""


def esc(s):
    return html.escape(str(s if s is not None else ''), quote=False)


def stock(s):
    if s.get('err'):
        return ('<div class="mn-s"><div class="mn-t"><span class="mn-nm">%s</span>'
                '<span class="mn-cd">%s</span></div>'
                '<div class="mn-w">⚠️ %s</div></div>'
                % (esc(s.get('n')), esc(s.get('c')), esc(s.get('err'))))

    ccol, cbg = TONE.get(s.get('tone'), TONE['cold'])
    px, chg = s.get('px'), s.get('chg')
    chg_html = ''
    if chg is not None:
        chg_html = ('<i style="color:%s">%+.2f%%</i>'
                    % ('#B42318' if chg > 0 else ('#0F7B3F' if chg < 0 else '#5A6270'), chg))

    rows = []
    for c in s.get('cond') or []:
        ok = c.get('ok')
        # 用「过 / 缺」色块代替 ✓ ✗：某些环境会把 ✓✗ 渲染成彩色 emoji 变成黑方块
        if ok:
            rows.append(
                '<div class="mn-r ok"><span class="m">过</span>'
                '<span class="k">%s</span></div>' % esc(c.get('k')))
        else:
            rows.append(
                '<div class="mn-r no"><span class="m">缺</span>'
                '<span class="k">%s</span><span class="v">— %s</span></div>'
                % (esc(c.get('k')), esc(c.get('v'))))

    # 加仓位：现价落在哪一档就高亮哪一档
    lv_rows = []
    for l in s.get('levels') or []:
        cur = ''
        if px is not None and l.get('lo') is not None and l['lo'] <= px <= l['hi']:
            cur = ' cur'
        lv_rows.append(
            '<div class="mn-lr%s"><span class="kk">%s</span>'
            '<b>%s</b><span class="src">%s</span></div>'
            % (cur, esc(l.get('k')), ('%s 至 %s' % (l.get('lo'), l.get('hi'))
                                      if l.get('lo') is not None else '—'),
               esc(l.get('src'))))

    risk = s.get('risk')
    rs = []
    rs.append('<div>止损 <b>%s</b></div>' % esc(s.get('stop')))
    if risk is not None:
        rs.append('<div>这笔风险 <b>%.1f%%</b></div>' % risk)
    if s.get('gap_now') is not None:
        rs.append('<div>现价距止损 <b>%s ATR</b></div>' % esc(s.get('gap_now')))

    warn_parts = []
    sf = s.get('sflag') or ''
    if sf and '可用' not in sf:
        warn_parts.append(sf)
    warn_parts += (s.get('flags') or [])
    warn = ''.join('<div class="mn-w">· %s</div>' % esc(f) for f in warn_parts)
    big = s.get('big') or ''
    adv = s.get('advice') or ''

    return (
        '<div class="mn-s">'
        '<div class="mn-t"><span class="mn-nm">%s</span>'
        '<span class="mn-cd">%s</span>'
        '<span class="mn-st" style="color:%s;background:%s">%s %d/5</span>'
        '<span class="mn-px">%s%s</span></div>'
        '<div class="mn-bs">判定基准 %s 收盘 %.2f · MA5 %.2f / MA10 %.2f / MA20 %.2f / MA60 %.2f · ATR14 %.2f（%.1f%%）</div>'
        '<div class="mn-cl">%s</div>'
        '<div class="mn-lv"><div class="h">加仓位（第一档＝右侧成立后的首选，不是现在就能买）</div>%s</div>'
        '<div class="mn-rs">%s</div>'
        '%s'
        '<div class="mn-adv">▶ %s</div>'
        '%s%s</div>'
        % (esc(s.get('n')), esc(s.get('c')), ccol, cbg,
           esc(s.get('state')), s.get('score') or 0,
           esc(px), chg_html,
           esc(s.get('base_date')), float(s.get('close') or 0),
           float((s.get('ma') or {}).get('5') or 0),
           float((s.get('ma') or {}).get('10') or 0),
           float((s.get('ma') or {}).get('20') or 0),
           float((s.get('ma') or {}).get('60') or 0),
           float(s.get('atr') or 0), float(s.get('atrpct') or 0),
           ''.join(rows), ''.join(lv_rows), ''.join(rs),
           warn,
           esc(adv) if adv else '—',
           ('<div class="mn-w">· %s</div>' % esc(big)) if big else '',
           ('<div class="mn-rl">纪律 · %s</div>' % esc(s.get('rule')))
           if s.get('rule') else '')
    )


def mine_html(data):
    if not data or not data.get('stocks'):
        return ''
    n = len([s for s in data['stocks'] if not s.get('err')])
    bar = ('<div class="mn-b">'
           '<span class="p">监控 <b>%d</b> 只</span>'
           '<span class="p">%s</span>'
           '<span class="p">数据 <b>%s</b></span>'
           '</div>'
           % (n, '盘中实时' if data.get('intraday') else '收盘后',
              esc(data.get('asof'))))
    body = ''.join(stock(s) for s in data['stocks'])
    foot = ('<p class="mn-f">右侧五项＝纪律原文（站上 MA5 与 MA10／MA5 上穿 MA10 且 MA10 不走低／'
            '放量站上 MA20 量比≥1.2／多头排列／回踩不破、低点在抬高），满 4 条算成立、3 条算酝酿。'
            '盘中一律用上一根已收盘 K 判定，实时价单列，不拿半天量当放量。'
            '止损＝第一档下沿 −1.2×ATR14；「现价距止损」低于 1.2 个 ATR 就是正常波动会被扫。</p>')
    return ('<div class="mn"><div class="mn-h"><h2>我的两只：右侧信号与加仓位</h2>'
            '<span>东山精密 002384 · 伊戈尔 002922</span></div>%s%s%s</div>'
            % (bar, body, foot))


def css():
    return CSS
