# -*- coding: utf-8 -*-
"""render_yao.py — 抓妖板块的排版。只排版，不判断。

2026-12-04 用户定：「所有提及的个股都要列出来，说 12 支就写出 12 支」。
所以这里没有「另有 N 只未列出」——涨停池 37 只、炸板池 27 只、观察 16 只，
全部逐只出现在页面上。
"""
import html

TONE = {
    'hot': ('#B42318', '#FEF0EC'),
    'warm': ('#B45309', '#FEF4E6'),
    'cold': ('#5A6270', '#F1F3F6'),
}

CSS = """
.ya{margin:0 0 16px;border:1px solid #E3E5EA;border-radius:12px;background:#fff;overflow:hidden}
.ya-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:13px 15px 10px;border-bottom:1px solid #EEF0F4}
.ya-h h2{margin:0;font-size:15px;font-weight:600;color:#1A1D24}
.ya-h span{font-size:12px;color:#8A909C}
.ya-b{display:flex;flex-wrap:wrap;gap:6px;padding:9px 15px;background:#FAFBFC;border-bottom:1px solid #EEF0F4}
.ya-b .p{font-size:11.5px;padding:2px 8px;border-radius:20px;background:#fff;border:1px solid #E3E5EA;color:#5A6270}
.ya-b .p b{color:#1A1D24}
.ya-note{padding:9px 15px;background:#FFFBF5;border-bottom:1px solid #F2E7D5;
font-size:11.5px;line-height:1.7;color:#7A5B2E}
.ya-note b{color:#8A5A18}
.ya-sec{padding:11px 15px 12px}
.ya-sec+.ya-sec{border-top:1px solid #F0F2F5}
.ya-sh{display:flex;align-items:baseline;gap:7px;margin-bottom:8px}
.ya-sh b{font-size:13px;font-weight:600;color:#1A1D24;white-space:nowrap}
.ya-sh i{font-style:normal;font-size:11px;color:#8A909C}
.ya-card{border:1px solid #F2D9CE;border-radius:9px;background:#FFFCFA;padding:10px 11px}
.ya-card+.ya-card{margin-top:8px}
.ya-t{display:flex;align-items:baseline;gap:7px;flex-wrap:wrap}
.ya-nm{font-size:14px;font-weight:600;color:#1A1D24}
.ya-cd{font-size:11px;color:#A0A6B2;font-variant-numeric:tabular-nums}
.ya-st{font-size:11px;font-weight:600;padding:1px 7px;border-radius:4px;white-space:nowrap;
background:#FEF0EC;color:#B42318}
.ya-st.warm{background:#FEF4E6;color:#B45309}
.ya-st.cold{background:#F1F3F6;color:#5A6270}
.ya-px{margin-left:auto;font-size:13px;font-weight:600;color:#B42318;font-variant-numeric:tabular-nums}
.ya-meta{margin-top:4px;font-size:11px;color:#8A909C;line-height:1.6}
.ya-cl{margin-top:8px;border-top:1px dashed #EDEFF3;padding-top:6px}
.ya-r{display:block;padding:2px 0 2px 22px;text-indent:-22px;font-size:11.5px;line-height:1.65}
.ya-r .m{display:inline-block;width:16px;text-align:center;font-size:10px;font-weight:600;
border-radius:3px;margin-right:5px;text-indent:0;line-height:1.5;vertical-align:1px}
.ya-r.ok .m{background:#FEF0EC;color:#B42318}
.ya-r.no .m{background:#F1F3F6;color:#8A909C}
.ya-r .k{font-weight:600;color:#1A1D24}
.ya-r.no .k{color:#5A6270}
.ya-r .v{color:#8A909C;font-size:11px;word-break:break-word}
.ya-buy{margin-top:8px;padding:7px 9px;background:#F7F9FC;border:1px solid #E7ECF3;border-radius:7px;
font-size:11.5px;line-height:1.7;color:#3C5675}
.ya-buy b{color:#1F3A5F}
.ya-row{display:flex;align-items:baseline;gap:6px;padding:5px 0;border-top:1px dashed #F0F2F5;
font-size:11.5px;line-height:1.6;flex-wrap:wrap}
.ya-row:first-of-type{border-top:0}
.ya-row .n{font-weight:600;color:#1A1D24;font-size:12px;white-space:nowrap}
.ya-row .c{color:#A0A6B2;font-variant-numeric:tabular-nums;font-size:11px}
.ya-row .lb{color:#5A6270;background:#F5F6F8;border-radius:3px;padding:0 4px;font-size:10.5px}
.ya-row .pct{font-size:11px;font-weight:600;font-variant-numeric:tabular-nums}
.ya-row .i{color:#5A6270;font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:34%}
.ya-row .s{color:#B42318;font-weight:600;font-variant-numeric:tabular-nums;font-size:11px}
.ya-row .s.warm{color:#B45309}
.ya-row .s.cold{color:#8A909C;font-weight:500}
.ya-row .mt{margin-left:auto;background:transparent;border:0;color:#8A909C;font-size:10.5px;text-align:right;max-width:52%;line-height:1.5;white-space:nowrap}
.ya-det{margin-top:9px;border-top:1px solid #F0F2F5;padding-top:8px}
.ya-det summary{cursor:pointer;font-size:11.5px;color:#5A6270;font-weight:600;list-style:none}
.ya-det summary::-webkit-details-marker{display:none}
.ya-det summary:before{content:"▸ ";color:#A0A6B2}
.ya-det[open] summary:before{content:"▾ "}
.ya-fold summary{display:flex;align-items:baseline;gap:7px;flex-wrap:wrap;line-height:1.7}
.ya-rl{margin:7px 0 0;padding:0;list-style:none;counter-reset:rl}
.ya-rl li{counter-increment:rl;position:relative;padding:5px 0 5px 22px;font-size:11.5px;line-height:1.7;color:#5A6270}
.ya-rl li:before{content:counter(rl);position:absolute;left:0;top:6px;width:16px;height:16px;
border-radius:50%;background:#F1F3F6;color:#5A6270;font-size:10px;font-weight:600;
text-align:center;line-height:16px}
.ya-rl li b{color:#1A1D24}
.ya-ft{padding:9px 15px 11px;font-size:10.5px;line-height:1.6;color:#A0A6B2;background:#FCFCFD;
border-top:1px solid #F0F2F5}
@media(max-width:640px){
 .ya-h h2{font-size:14px}
 .ya-sec{padding:10px 12px 11px}
 .ya-row .i{max-width:40%}
 .ya-row .m{max-width:55%}
 .ya-rl li{font-size:11px}
}
"""


def esc(s):
    return html.escape(str(s or ''), quote=False)


def _tone(state):
    if '妖相足' in state:
        return TONE['hot'], ''
    if '观察' in state or '有妖相' in state:
        return TONE['warm'], 'warm'
    return TONE['cold'], 'cold'


def card(r):
    (col, bg), cls = _tone(r['state'])
    conds = ''.join(
        '<span class="ya-r %s"><span class="m">%s</span>'
        '<span class="k">%s</span> <span class="v">— %s</span></span>'
        % ('ok' if c['ok'] else 'no', '过' if c['ok'] else '缺',
           esc(c['k']), esc(c['v']))
        for c in (r.get('conds') or []))
    tags = '、'.join(r.get('tags') or []) or '无概念标签'
    buy = ''
    if r.get('buy'):
        buy = ('<div class="ya-buy"><b>第 7 条 · 次日买点：</b>%s</div>'
               % esc(r['buy']))
    return (
        '<div class="ya-card">'
        '<div class="ya-t">'
        '<span class="ya-nm">%s</span><span class="ya-cd">%s</span>'
        '<span class="ya-st%s">%s</span>'
        '<span class="ya-px" style="color:%s">%+.2f%%</span>'
        '</div>'
        '<div class="ya-meta">%s · %d 板 · 换手 %.1f%% · 成交 %.1f 亿 · 分 %d/6 · 概念：%s</div>'
        '<div class="ya-cl">%s</div>%s</div>'
        % (esc(r['n']), esc(r['c']), cls, esc(r['state']), col, r.get('pct') or 0,
           esc(r.get('ind') or '—'), r.get('lb') or 1, r.get('hs') or 0,
           r.get('amt') or 0, r.get('score') or 0, esc(tags), conds, buy)
    )


SHORT = {
    '缩量横盘后倍量吞阴': '启动K',
    '放量确认、不抄底': '量能',
    '多概念叠加': '概念',
    '形态：强趋势或横盘反包': '形态',
    '有前期主升浪基因': '基因',
    '不是弱势超跌反弹': '超跌',
}


def row(r, show_miss=True):
    (col, bg), cls = _tone(r['state'])
    miss = ''
    if show_miss:
        m = [SHORT.get(x, x) for x in (r.get('miss') or [])]
        miss = ('差 %s' % '、'.join(m[:2])) if m else r['state']
    return (
        '<div class="ya-row">'
        '<span class="n">%s</span><span class="c">%s</span>'
        '<span class="lb">%d板</span>'
        '<span class="pct" style="color:%s">%+.1f%%</span>'
        '<span class="s%s">%s/6</span>'
        '<span class="mt">%s</span>'
        '</div>'
        % (esc(r['n']), esc(r['c']), r.get('lb') or 1,
           '#B42318' if (r.get('pct') or 0) >= 0 else '#0F7B3F',
           r.get('pct') or 0, cls,
           r.get('score') if r.get('score') is not None else '—', esc(miss))
    )


def yao_html(data):
    if not data or not data.get('rows'):
        return ''
    st = data.get('stat') or {}
    rows = data.get('rows') or []
    zt = [r for r in rows if r['grp'] == '涨停']
    zb = [r for r in rows if r['grp'] == '炸板']
    pick = [r for r in zt if r['state'] == '妖相足']
    watch = [r for r in zt if r['state'].startswith('观察')]
    plain = [r for r in zt if r['state'] == '只是涨停']
    bad = [r for r in zt if r['state'].startswith('不合格')]
    zb_bad = [r for r in zb if r['state'] != '炸板 · 有妖相']
    zb_ok = [r for r in zb if r['state'] == '炸板 · 有妖相']

    bar = (
        '<div class="ya-b">'
        '<span class="p">涨停 <b>%d</b> 只</span>'
        '<span class="p">炸板 <b>%d</b> 只</span>'
        '<span class="p">妖相足 <b>%d</b></span>'
        '<span class="p">观察 <b>%d</b></span>'
        '<span class="p">只是涨停 <b>%d</b></span>'
        '<span class="p">不合格 <b>%d</b></span>'
        '</div>'
        % (len(zt), len(zb), len(pick), len(watch), len(plain), len(bad))
    )

    note = (
        '<div class="ya-note">'
        '<b>两道门槛（不过就不进候选）：</b>① 不是弱势超跌反弹（20 日涨幅 &gt; 5%、'
        '距 60 日低 ≥ 15%）② 有前期主升浪基因（60 日内涨停 ≥ 2 次 或 阶段最大涨幅 ≥ 50%）。'
        '<br><b>过门槛才打分（满分 6）：</b>多概念 1 分、形态 1 分、'
        '<b>放量确认 2 分</b>、<b>缩量横盘后倍量吞阴 2 分</b>。'
        '后两条各 2 分是因为 2026-12-04 实测：概念 33/37 命中、形态 36/37 命中（几乎恒真），'
        '量能 18/37、启动 K 只有 3/37——真正区分「妖」和「只是涨停」的就是这两条。'
        '<br><b>算不出来的三条：</b>第 7 条买点、第 8 条卖点、第 9 条仓位，'
        '属于盘中确认与铁律，不参与打分，只在卡片上给条件。'
        '</div>'
    )

    secs = []

    if pick:
        secs.append(
            '<div class="ya-sec"><div class="ya-sh"><b>妖相足</b>'
            '<i>%d 只 · 六条全过，这是今天唯一能进「盯」名单的</i></div>%s</div>'
            % (len(pick), ''.join(card(r) for r in pick)))
    else:
        secs.append(
            '<div class="ya-sec"><div class="ya-sh"><b>妖相足</b>'
            '<i>今天 0 只</i></div>'
            '<div class="ya-meta">今日没有既过两道门槛、又同时具备「放量确认」和'
            '「缩量横盘后倍量吞阴」的票。这不是筛漏了——弱市里本来就不出妖，'
            '没有就是没有。</div></div>')

    if watch:
        secs.append(
            '<div class="ya-sec"><div class="ya-sh"><b>观察 · 差一条</b>'
            '<i>%d 只 · 过门槛且量能确认，只差启动 K（第 6 条）；全部列出</i></div>%s</div>'
            % (len(watch), ''.join(row(r) for r in watch)))

    # 噪声组默认折叠：内容全在页面里（点开就是全名单），但不让 64 行把候选挤到看不见。
    # 候选组（妖相足 / 观察）永远展开。
    def fold(title, sub, items, n):
        return (
            '<div class="ya-sec"><details class="ya-det ya-fold">'
            '<summary><b style="color:#1A1D24;font-size:13px">%s</b>'
            '<i style="font-style:normal;color:#8A909C;font-size:11px">%s</i></summary>'
            '<div style="margin-top:8px">%s</div></details></div>'
            % (title, esc(sub), ''.join(row(r) for r in items))
        )

    if plain:
        secs.append(fold('只是涨停 · 共 %d 只' % len(plain),
                         '过门槛但量能和启动 K 都没跟上，第 6 条说的「散户也能买出来」就是这类 · 点开看全部',
                         plain, len(plain)))

    if bad:
        secs.append(fold('不合格 · 共 %d 只' % len(bad),
                         '闯不过门槛（超跌反弹 或 没有主升基因），涨停也不算妖 · 点开看全部',
                         bad, len(bad)))

    zbs = ''
    if zb_ok:
        zbs += ('<div class="ya-sh" style="margin-top:10px"><b>炸板里有妖相</b>'
                '<i>%d 只 · 炸过但六条基本齐，第 8 条：炸板回封无力就第一时间止盈</i></div>%s'
                % (len(zb_ok), ''.join(row(r) for r in zb_ok)))
    if zb_bad:
        zbs += ('<details class="ya-det ya-fold" style="margin-top:10px">'
                '<summary><b style="color:#1A1D24;font-size:13px">今日炸板 · 共 %d 只</b>'
                '<i style="font-style:normal;color:#8A909C;font-size:11px">'
                '第 7 条：次日低开低走破位说明不是真妖，直接放弃 · 点开看全部</i></summary>'
                '<div style="margin-top:8px">%s</div></details>'
                % (len(zb_bad), ''.join(row(r) for r in zb_bad)))
    if zbs:
        secs.append('<div class="ya-sec">%s</div>' % zbs)

    rules = data.get('rules') or []
    if rules:
        li = ''.join('<li><b>%s</b>　%s</li>' % (esc(x['k']), esc(x['v']))
                     for x in rules)
        secs.append(
            '<div class="ya-sec"><details class="ya-det">'
            '<summary>九条原文（多隆 2026-12-03 16:23 · 56 赞）· 点开看全文</summary>'
            '<ol class="ya-rl">%s</ol></details></div>' % li)

    return (
        '<div class="ya" id="yao">'
        '<div class="ya-h"><h2>抓妖 · 九条筛出来的</h2>'
        '<span>口径源自多隆 12-03 原文 · 六条可算 · 数据 %s</span></div>'
        '%s%s%s'
        '<div class="ya-ft">仓位铁律（第 9 条）：一成以内娱乐仓试错，'
        '「看对了吃最肥的溢价，看错了不伤筋动骨」。靠抓妖无法财富自由。</div>'
        '</div>'
        % (esc(data.get('asof') or ''), bar, note, ''.join(secs))
    )


def css():
    return CSS
