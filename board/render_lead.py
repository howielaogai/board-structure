# -*- coding: utf-8 -*-
"""render_lead.py — 把 step9_lead.py 的 lead.json 渲染成三张卡。

只管排版，不做判断；所有文字照抄 JSON，避免渲染层二次加工出错。
手机端用弹性行，不用宽表格（沿用 12-02 表头错位事故后的定案）。
"""
import html

TONE = {
    'good': ('#B42318', '#FEF0EC'),
    'mid': ('#185FA5', '#E9F2FB'),
    'warn': ('#B45309', '#FEF4E6'),
    'bad': ('#0F6E56', '#E6F5EF'),
}

CSS = """
.ld{margin:0 0 16px;border:1px solid #E3E5EA;border-radius:12px;background:#fff;overflow:hidden}
.ld-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:13px 15px 10px;border-bottom:1px solid #EEF0F4}
.ld-h h2{margin:0;font-size:15px;font-weight:600;color:#1A1D24}
.ld-h span{font-size:12px;color:#8A909C}
.ld-seg{padding:11px 15px 13px}
.ld-seg+.ld-seg{border-top:1px solid #F0F2F5}
.ld-sh{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;margin-bottom:9px}
.ld-sh b{font-size:13px;font-weight:600;color:#1A1D24}
.ld-sh i{font-style:normal;font-size:11px;padding:1px 6px;border-radius:4px;background:#F1F3F6;color:#5A6270}
.ld-sh em{font-style:normal;font-size:11.5px;color:#A0A6B2}
.ld-row{display:flex;flex-wrap:wrap;align-items:baseline;gap:5px 8px;padding:7px 0 7px 9px;border-left:3px solid #E3E5EA}
.ld-row+.ld-row{margin-top:3px}
.ld-nm{font-size:13px;font-weight:600;color:#1A1D24}
.ld-cd{font-size:11px;color:#A0A6B2;font-variant-numeric:tabular-nums}
.ld-lb{font-size:11px;font-weight:600;padding:1px 6px;border-radius:4px;background:#FEF0EC;color:#B42318;white-space:nowrap}
.ld-tag{font-size:11px;padding:1px 6px;border-radius:4px;background:#F1F3F6;color:#5A6270;white-space:nowrap}
.ld-tag.z{background:#E6F5EF;color:#0F6E56}
.ld-meta{font-size:11.5px;color:#7C8494;font-variant-numeric:tabular-nums}
.ld-read{margin:9px 0 0;padding:8px 11px;font-size:12.5px;line-height:1.65;color:#3A4150;background:#FAFBFC;border-radius:7px}
.ld-sub{padding:12px 15px}
.ld-sub+.ld-sub{border-top:1px solid #F0F2F5}
.ld-k{font-size:12px;font-weight:600;color:#8A909C;margin-bottom:7px;letter-spacing:.3px}
.ld-main{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 9px}
.ld-main b{font-size:14px;font-weight:600;color:#B42318}
.ld-main span{font-size:12px;color:#5A6270}
.ld-ind{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 9px;padding:6px 0 6px 9px;border-left:3px solid #E3E5EA}
.ld-ind+.ld-ind{margin-top:2px}
.ld-ind b{font-size:12.5px;font-weight:600;color:#1A1D24;min-width:66px}
.ld-ind span{font-size:11.5px;color:#7C8494;font-variant-numeric:tabular-nums}
.ld-nums{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-bottom:8px}
.ld-num{padding:8px 10px;border-radius:8px;background:#FAFBFC;border:1px solid #EEF0F4;min-width:0}
.ld-num i{display:block;font-style:normal;font-size:11px;color:#8A909C;margin-bottom:2px;line-height:1.4}
.ld-num b{font-size:15px;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}
.ld-num em{display:block;font-style:normal;font-size:11px;color:#8A909C;margin-top:1px;font-variant-numeric:tabular-nums}
.ld-i{display:flex;gap:9px;align-items:flex-start;padding:9px 0}
.ld-i+.ld-i{border-top:1px solid #F3F4F7}
.ld-ik{flex:0 0 auto;font-size:11px;font-weight:600;padding:2px 7px;border-radius:4px;white-space:nowrap;margin-top:1px}
.ld-ib{flex:1 1 auto;min-width:0}
.ld-iv{font-size:12.5px;font-weight:600;color:#1A1D24;line-height:1.5;word-break:break-word}
.ld-in{margin-top:2px;font-size:11.5px;line-height:1.55;color:#8A909C;word-break:break-word}
.ld-f{margin:0;padding:9px 15px 11px;font-size:11px;line-height:1.6;color:#A0A6B2;background:#FCFCFD;border-top:1px solid #F0F2F5}
@media(max-width:640px){
.ld-h h2{font-size:14px}
.ld-seg{padding:10px 12px 12px}
.ld-sub{padding:11px 12px}
.ld-nm{font-size:12.5px}
.ld-v{font-size:12px}
.ld-read{font-size:12px;padding:7px 9px}
.ld-nums{grid-template-columns:repeat(2,minmax(0,1fr))}
.ld-num b{font-size:14px}
.ld-ind b{min-width:56px;font-size:12px}
}
"""


def esc(s):
    return html.escape(str(s or ''), quote=False)


def row_html(r):
    zcls = ' z' if r.get('zbc', 0) >= 1 else ''
    strength = ''
    try:
        st = float(r.get('str') or 0)
        if st >= 4:
            strength = '封单强'
        elif st >= 1.5:
            strength = '封单中'
        else:
            strength = '封单弱'
    except Exception:
        strength = ''
    return (
        '<div class="ld-row">'
        '<span class="ld-nm">%s</span>'
        '<span class="ld-cd">%s</span>'
        '<span class="ld-lb">%d板</span>'
        '<span class="ld-tag%s">%s</span>'
        '<span class="ld-meta">%s 封 · 额%.1f亿 · 封单%.1f亿(%.2f%%) · %s</span>'
        '</div>'
        % (esc(r.get('n')), esc(r.get('c')), int(r.get('lb') or 1),
           zcls, esc(r.get('tag')), esc(r.get('t')),
           float(r.get('amt') or 0), float(r.get('fund') or 0),
           float(r.get('str') or 0), esc(strength))
    )


def timeline_html(data):
    segs = data.get('timeline') or []
    if not segs:
        return ''
    body = []
    for s in segs:
        rows = ''.join(row_html(r) for r in (s.get('rows') or []))
        if not rows:
            rows = '<div class="ld-row"><span class="ld-meta">本段无封板</span></div>'
        body.append(
            '<div class="ld-seg">'
            '<div class="ld-sh"><b>%s</b><i>封板 %d 只</i><i>最高 %d 板</i>'
            '<em>%s</em></div>'
            '%s<p class="ld-read">%s</p>'
            '</div>'
            % (esc(s.get('seg')), int(s.get('n') or 0), int(s.get('maxlb') or 0),
               esc(s.get('hint')), rows, esc(s.get('read')))
        )
    return (
        '<div class="ld">'
        '<div class="ld-h"><h2>日内谁在带队</h2>'
        '<span>按首次封板时间分三段 · 涨停池实抓</span></div>'
        '%s</div>' % ''.join(body)
    )


def lines_html(data):
    ln = data.get('lines') or {}
    if not ln:
        return ''
    blocks = []

    # 主线
    m = ln.get('main')
    if m:
        leader = m.get('leader') or {}
        blocks.append(
            '<div class="ld-sub">'
            '<div class="ld-k">主线</div>'
            '<div class="ld-main"><b>%s</b>'
            '<span>%s 家涨停 · 最高 %s 板</span></div>'
            '<div class="ld-ind"><b>梯队</b><span>%s</span></div>'
            '<div class="ld-ind"><b>龙头</b><span>%s（%s）· %s 封板</span></div>'
            '<p class="ld-read">%s</p>'
            '</div>'
            % (esc(m.get('name')), m.get('n'), m.get('max_lb'),
               esc(m.get('dist')), esc(leader.get('n')), esc(leader.get('c')),
               esc(leader.get('t')), esc(m.get('read')))
        )

    # 行业支线
    inds = ln.get('inds') or []
    if inds:
        rows = []
        for i in inds:
            rows.append(
                '<div class="ld-ind"><b>%s</b>'
                '<span>涨停 %d 家 · 最高 %d 板 · 连板 %d 家 · 首封 %s → 末封 %s · 领涨 %s</span></div>'
                % (esc(i.get('name')), i.get('n'), i.get('max_lb'),
                   i.get('lb_cnt'), esc(i.get('first')), esc(i.get('last')), esc(i.get('lead')))
            )
        ov = ln.get('overlap') or 0
        note = ('<p class="ld-read">概念标签经常是同一批股挂多个名字，'
                '%s所以支线按东财行业口径看——行业分不出重合，能看到钱真正流向哪个环节。</p>'
                % ('本轮另有 %d 个概念与主线成员重合超过 80%%，已合并。' % ov if ov else ''))
        blocks.append(
            '<div class="ld-sub"><div class="ld-k">支线（行业口径 · 涨停≥3 家）</div>%s%s</div>'
            % (''.join(rows), note)
        )

    # 亏钱效应
    ls = ln.get('loss') or {}
    if ls:
        def signc(v):
            """A股口径：红涨绿跌。数值为负用绿，为正用红。"""
            try:
                return '#B42318' if float(v) > 0 else ('#0F6E56' if float(v) < 0 else '#5A6270')
            except Exception:
                return '#5A6270'
        hl = ls.get('hit_loss') or 0
        pa = ls.get('prev_avg') or 0
        blocks.append(
            '<div class="ld-sub">'
            '<div class="ld-k">亏钱效应</div>'
            '<div class="ld-nums">'
            '<div class="ld-num"><i>炸板 / 炸板率</i><b>%d 家 · %.1f%%</b></div>'
            '<div class="ld-num"><i>打板平均亏损</i><b style="color:%s">%+.2f 个点</b></div>'
            '<div class="ld-num"><i>昨日涨停今日均幅</i><b style="color:%s">%+.2f%%</b>'
            '<em>胜率 %.1f%%</em></div>'
            '<div class="ld-num"><i>跌停</i><b>%d 家</b></div>'
            '</div>'
            '<p class="ld-read">%s</p>'
            '</div>'
            % (ls.get('zb'), ls.get('zb_rate'),
               signc(hl), hl,
               signc(pa), pa, ls.get('prev_win') or 0,
               ls.get('dt'), esc(ls.get('read')))
        )

    if not blocks:
        return ''
    return (
        '<div class="ld">'
        '<div class="ld-h"><h2>主线、支线和亏钱效应</h2>'
        '<span>梯队与打板亏损均为当日实算</span></div>'
        '%s</div>' % ''.join(blocks)
    )


def tomorrow_html(data):
    t = data.get('tomorrow') or {}
    items = t.get('items') or []
    if not items:
        return ''
    rows = []
    for i in items:
        c, bg = TONE.get(i.get('tone') or 'mid', TONE['mid'])
        rows.append(
            '<div class="ld-i">'
            '<span class="ld-ik" style="color:%s;background:%s">%s</span>'
            '<div class="ld-ib"><div class="ld-iv">%s</div>'
            '<div class="ld-in">%s</div></div>'
            '</div>' % (c, bg, esc(i.get('k')), esc(i.get('v')), esc(i.get('note')))
        )
    return (
        '<div class="ld">'
        '<div class="ld-h"><h2>明早怎么用这份复盘</h2>'
        '<span>由当日分歧度与连板结构推出，非行情预测</span></div>'
        '<div class="ld-sub">%s</div>'
        '<p class="ld-f">数据来源：东方财富涨停池（首封/末封时间、开板次数、封单额、流通市值）、'
        '炸板池、跌停池、昨日涨停今日表现、题材强度、历史同状态回测。'
        '所有数值为当日收盘实抓，判断规则写死在 step9_lead.py，不随时间与情绪变动。</p>'
        '</div>' % ''.join(rows)
    )


def lead_html(data, mid=''):
    """mid：插在「日内谁在带队」之后的额外一块（三路归类卡）"""
    if not data or not data.get('timeline'):
        return mid or ''
    return timeline_html(data) + (mid or '') + lines_html(data) + tomorrow_html(data)


def css():
    return CSS
