# -*- coding: utf-8 -*-
"""render_yao.py — 抓妖板块的排版。只排版，不判断。

2026-12-04 用户定：「所有提及的个股都要列出来，说 12 支就写出 12 支」。
所以这里没有「另有 N 只未列出」——涨停池、炸板池全部逐只出现在页面上。

同日用户又定三件事，这一版按它们重排：
  ① 基因窗口 60 日太短 → 拉到 250 日（约一年）
  ② 已经在走主升的票要单独拎出来，不许和「不合格」「只是涨停」混在一起
  ③ 有些炸板是分歧，不是死——按性质分开，不一律写「次日直接放弃」

所以页面分组是「位置 × 完成度」二维，不是一维打分排名：
  妖相足 / 观察  ← 山脚启动 + 中继区里，六条过得多的
  已在主升       ← 位置在主升段，性质不同（接力位，不是启动位）
  炸板 · 分歧     ← 收盘还贴着涨停、量没失控，第 7 条看的就是这类
  只是涨停 / 门槛未过 / 破位下行 / 炸板出货  ← 折叠，内容全在页面里
"""
import html

TONE = {
    'hot': ('#F0564F', '#2E1A1C'),
    'warm': ('#E8B44A', '#2B2216'),
    'cold': ('#A9B3C1', '#1D222B'),
}

# 🚨 类名必须带 ya- 前缀。2026-12-04 踩过两次撞名：
#    ① 行内元素用了 class="m"，撞上页面全局 .m{background:#0e1116} → 渲染成黑块；
#    ② 位置徽章用了 class="pos foot"，撞上页脚 .foot{margin-top:18px;border-top:1px}，
#      徽章被撑成整行宽 + 带一条深色边框线。
#    页面是拼接出来的，任何裸类名都可能被别的块污染，一律加前缀。
POS_CLS = {
    '主升中': 'ya-pos-rise',
    '山脚启动': 'ya-pos-foot',
    '中继区': 'ya-pos-mid',
    '破位下行': 'ya-pos-down',
}

CSS = """
.ya{margin:0 0 16px;border:1px solid #232833;border-radius:12px;background:#141821;overflow:hidden}
.ya-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:13px 15px 10px;border-bottom:1px solid #232833}
.ya-h h2{margin:0;font-size:15px;font-weight:600;color:#E6EAEF}
.ya-h span{font-size:12px;color:#7C8798}
.ya-b{display:flex;flex-wrap:wrap;gap:6px;padding:9px 15px;background:#151A22;border-bottom:1px solid #232833}
.ya-recon{padding:6px 15px 9px;background:#151A22;border-bottom:1px solid #232833;font-size:11px;line-height:1.7;color:#7C8798;font-variant-numeric:tabular-nums}
.ya-recon b{color:#A9B3C1;font-weight:600}
.ya-b .p{font-size:11.5px;padding:2px 8px;border-radius:20px;background:#141821;border:1px solid #232833;color:#A9B3C1}
.ya-b .p b{color:#E6EAEF}
.ya-b .p.on{background:#2E1A1C;border-color:#3A2622}
.ya-b .p.on b{color:#F0564F}
.ya-note{padding:9px 15px;background:#191610;border-bottom:1px solid #3A3122;
font-size:11.5px;line-height:1.75;color:#C6A574}
.ya-note b{color:#DDAE58}
.ya-note2{padding:0}
.ya-note2 details{padding:9px 15px}
.ya-note2 summary{cursor:pointer;font-size:11.5px;font-weight:600;color:#DDAE58;list-style:none;line-height:1.7}
.ya-note2 summary::-webkit-details-marker{display:none}
.ya-note2 summary:before{content:"▸ ";color:#C08A3E}
.ya-note2 details[open] summary:before{content:"▾ "}
.ya-nb{margin-top:8px;font-size:11.5px;line-height:1.78;color:#C6A574}
.ya-note .k{display:inline-block;font-weight:600;color:#DDAE58;margin-right:3px}
.ya-sec{padding:11px 15px 12px}
.ya-sec+.ya-sec{border-top:1px solid #1C222C}
.ya-sh{display:flex;align-items:baseline;gap:7px;margin-bottom:8px;flex-wrap:wrap}
.ya-sh b{font-size:13px;font-weight:600;color:#E6EAEF;white-space:nowrap}
.ya-sh i{font-style:normal;font-size:11px;color:#7C8798;line-height:1.6}
.ya-card{border:1px solid #3A2622;border-radius:9px;background:#1A1414;padding:10px 11px}
.ya-card+.ya-card{margin-top:8px}
.ya-t{display:flex;align-items:baseline;gap:7px;flex-wrap:wrap}
.ya-nm{font-size:14px;font-weight:600;color:#E6EAEF}
.ya-cd{font-size:11px;color:#78839A;font-variant-numeric:tabular-nums}
.ya-st{font-size:11px;font-weight:600;padding:1px 7px;border-radius:4px;white-space:nowrap;
background:#2E1A1C;color:#F0564F}
.ya-st.warm{background:#2B2216;color:#E8B44A}
.ya-st.cold{background:#1D222B;color:#A9B3C1}
.ya-px{margin-left:auto;font-size:13px;font-weight:600;color:#F0564F;font-variant-numeric:tabular-nums}
/* 🚨 2026-12-07 用户定：抓妖卡首行也要「名字 代码 N板 板块 概念」四件套，
   跟带队名单、三路归类同一套胶囊样式，一屏里三处不必来回适应。 */
.ya-lb{font-size:11px;font-weight:600;padding:1px 6px;border-radius:4px;background:#2E1A1C;color:#F0564F;white-space:nowrap}
.ya-sind{font-size:11px;padding:1px 6px;border-radius:4px;background:#1A2431;color:#7FA8CF;white-space:nowrap;max-width:11em;overflow:hidden;text-overflow:ellipsis}
.ya-sth{font-size:11px;padding:1px 6px;border-radius:4px;background:#1D222B;color:#A9B3C1;white-space:nowrap;max-width:12em;overflow:hidden;text-overflow:ellipsis}
.ya-meta{margin-top:4px;font-size:11px;color:#7C8798;line-height:1.6}
.ya-meta b{color:#A9B3C1;font-weight:600}
.ya-cl{margin-top:8px;border-top:1px dashed #242B36;padding-top:6px}
.ya-r{display:block;padding:2px 0 2px 22px;text-indent:-22px;font-size:11.5px;line-height:1.65}
.ya-mk{display:inline-block;width:17px;height:17px;text-align:center;font-size:10px;font-weight:600;
border:0;padding:0;border-radius:3px;margin-right:5px;text-indent:0;line-height:17px;vertical-align:-2px}
.ya-r.ok .ya-mk{background:#2E1A1C;color:#F0564F}
.ya-r.no .ya-mk{background:#1D222B;color:#7C8798}
.ya-r .k{font-weight:600;color:#E6EAEF}
.ya-r.no .k{color:#A9B3C1}
.ya-r .v{color:#7C8798;font-size:11px;word-break:break-word}
.ya-buy{margin-top:8px;padding:7px 9px;background:#171F2B;border:1px solid #263140;border-radius:7px;
font-size:11.5px;line-height:1.7;color:#A7BDD8}
.ya-buy b{color:#C2D6EC}
.ya-row{display:flex;align-items:baseline;gap:6px;padding:5px 0;border-top:1px dashed #1C222C;
font-size:11.5px;line-height:1.6;flex-wrap:wrap}
.ya-row:first-of-type{border-top:0}
.ya-row .n{font-weight:600;color:#E6EAEF;font-size:12px;white-space:nowrap}
.ya-row .c{color:#78839A;font-variant-numeric:tabular-nums;font-size:11px}
.ya-row .lb{color:#A9B3C1;background:#1B2029;border-radius:3px;padding:0 4px;font-size:10.5px}
.ya-row .pct{font-size:11px;font-weight:600;font-variant-numeric:tabular-nums}
.ya-pos{font-size:10px;font-weight:600;padding:0 5px;border-radius:3px;white-space:nowrap;
line-height:16px;display:inline-block}
.ya-pos-rise{background:#2B2216;color:#E8B44A}
.ya-pos-foot{background:#182635;color:#6FA8DC}
.ya-pos-mid{background:#1D222B;color:#A9B3C1}
.ya-pos-down{background:#1A1F27;color:#78839A}
.ya-row .s{color:#F0564F;font-weight:600;font-variant-numeric:tabular-nums;font-size:11px}
.ya-row .s.warm{color:#E8B44A}
.ya-row .s.cold{color:#7C8798;font-weight:500}
.ya-row .mt{margin-left:auto;background:transparent;border:0;color:#7C8798;font-size:10.5px;text-align:right;max-width:54%;line-height:1.5}
.ya-det{margin-top:9px;border-top:1px solid #1C222C;padding-top:8px}
.ya-det summary{cursor:pointer;font-size:11.5px;color:#A9B3C1;font-weight:600;list-style:none}
.ya-det summary::-webkit-details-marker{display:none}
.ya-det summary:before{content:"▸ ";color:#78839A}
.ya-det[open] summary:before{content:"▾ "}
.ya-fold summary{display:flex;align-items:baseline;gap:7px;flex-wrap:wrap;line-height:1.7}
.ya-rl{margin:7px 0 0;padding:0;list-style:none;counter-reset:rl}
.ya-rl li{counter-increment:rl;position:relative;padding:5px 0 5px 22px;font-size:11.5px;line-height:1.7;color:#A9B3C1}
.ya-rl li:before{content:counter(rl);position:absolute;left:0;top:6px;width:16px;height:16px;
border-radius:50%;background:#1D222B;color:#A9B3C1;font-size:10px;font-weight:600;
text-align:center;line-height:16px}
.ya-rl li b{color:#E6EAEF}
.ya-ft{padding:9px 15px 11px;font-size:10.5px;line-height:1.6;color:#78839A;background:#0F1219;
border-top:1px solid #1C222C}
@media(max-width:640px){
 .ya-h h2{font-size:14px}
 .ya-sec{padding:10px 12px 11px}
 .ya-row{gap:5px}
 .ya-row .mt{max-width:100%;text-align:left;margin-left:0;flex-basis:100%;padding-left:2px}
 .ya-rl li{font-size:11px}
}
"""


def esc(s):
    return html.escape(str(s or ''), quote=False)


def _tone(state):
    if '妖相足' in state or '分歧' == state:
        return TONE['hot'], ''
    if '观察' in state or '有妖相' in state or '天量' in state or '弱分歧' in state:
        return TONE['warm'], 'warm'
    return TONE['cold'], 'cold'


def _pos(r):
    p = r.get('pos') or ''
    cls = POS_CLS.get(p)
    if not cls:
        return ''
    return '<span class="ya-pos %s">%s</span>' % (cls, esc(p))


def _gene(r):
    """一行讲清基因：一年里最大一段上涨多少、发生在多久前、涨停几次"""
    up = r.get('maxup_g')
    ago = r.get('gene_ago')
    zt = r.get('zt250')
    if up is None:
        return ''
    s = '近一年（剔近 20 日）最大一段 +%.0f%%' % up
    if ago is not None:
        s += '（高点在 %d 日前）' % ago
    if zt is not None:
        s += ' · 涨停 %d 次' % zt
    return s


def card(r):
    (col, bg), cls = _tone(r['state'])
    conds = ''.join(
        '<span class="ya-r %s"><span class="ya-mk">%s</span>'
        '<span class="k">%s</span> <span class="v">— %s</span></span>'
        % ('ok' if c['ok'] else 'no', '过' if c['ok'] else '缺',
           esc(c['k']), esc(c['v']))
        for c in (r.get('conds') or []))
    tags = '、'.join(r.get('tags') or []) or '无概念标签'
    tag_list = [t for t in (r.get('tags') or []) if t]
    main_tag = tag_list[0] if tag_list else ''
    rest_tag = '、'.join(tag_list[1:5])
    main_html = ('<span class="ya-sth">%s</span>' % esc(main_tag)) if main_tag else ''
    buy = ''
    if r.get('buy'):
        buy = ('<div class="ya-buy"><b>第 7 条 · 次日买点：</b>%s</div>'
               % esc(r['buy']))
    gene = _gene(r)
    pos = _pos(r)
    return (
        '<div class="ya-card">'
        '<div class="ya-t">'
        '<span class="ya-nm">%s</span><span class="ya-cd">%s</span>'
        '<span class="ya-lb">%d板</span>'
        '<span class="ya-sind">%s</span>'
        '%s'
        '<span class="ya-st%s">%s</span>%s'
        '<span class="ya-px" style="color:%s">%+.2f%%</span>'
        '</div>'
        '<div class="ya-meta">换手 %.1f%% · 成交 %.1f 亿 · 分 %d/6</div>'
        '<div class="ya-meta">距一年高 <b>%+.0f%%</b> · 距一年低 <b>%+.0f%%</b> · 近 60 日 <b>%+.1f%%</b>'
        '　%s</div>'
        '<div class="ya-meta">其余概念：%s</div>'
        '<div class="ya-cl">%s</div>%s</div>'
        % (esc(r['n']), esc(r['c']), r.get('lb') or 1,
           esc(r.get('ind') or '板块未知'), main_html,
           cls, esc(r['state']), pos,
           col, r.get('pct') or 0,
           r.get('hs') or 0, r.get('amt') or 0, r.get('score') or 0,
           r.get('off_hi') or 0, r.get('off_lo') or 0, r.get('ret60') or 0,
           esc(gene), esc(rest_tag) if rest_tag else '无', conds, buy)
    )


SHORT = {
    '缩量横盘后倍量吞阴': '启动K',
    '放量确认、不抄底': '量能',
    '多概念叠加': '概念',
    '形态：强趋势或横盘反包': '形态',
    '有前期主升浪基因（一年）': '基因',
    '不是弱势超跌反弹': '20日强度',
}


def row(r, show_miss=True, note=None):
    (col, bg), cls = _tone(r.get('state') or r.get('tier') or '')
    if note:
        tail = note
    elif r.get('grp') == '炸板':
        parts = []
        gap = r.get('gap_zt')
        if gap is not None:
            parts.append('收盘距涨停 %.2f%%' % gap)
        ms = '、'.join(SHORT.get(x, x) for x in (r.get('miss') or [])[:2])
        if ms:
            parts.append('差 ' + ms)
        if r.get('zbc'):
            parts.append('炸 %d 次' % r['zbc'])
        tail = ' · '.join(parts)
    elif show_miss:
        m = [SHORT.get(x, x) for x in (r.get('miss') or [])]
        tail = ('差 %s' % '、'.join(m[:2])) if m else '六条全过'
        # 手机上这行本来就换到第二行，只写「差 启动K」太空。
        # 补上基因的三个数，不点开卡片也能判断它是不是老妖。
        up, zt = r.get('maxup_g'), r.get('zt250')
        if up is not None:
            tail += ' · 近一年 +%.0f%%' % up
        if zt is not None:
            tail += ' · 涨停 %d 次' % zt
    else:
        tail = ''
    score = r.get('score')
    return (
        '<div class="ya-row">'
        '<span class="n">%s</span><span class="c">%s</span>'
        '<span class="lb">%d板</span>'
        '<span class="pct" style="color:%s">%+.1f%%</span>%s'
        '<span class="s%s">%s/6</span>'
        '<span class="mt">%s</span>'
        '</div>'
        % (esc(r['n']), esc(r['c']), r.get('lb') or 1,
           '#F0564F' if (r.get('pct') or 0) >= 0 else '#3FD18B',
           r.get('pct') or 0, _pos(r), cls,
           score if score is not None else '—', esc(tail))
    )


def fold(title, sub, items, open_=False, extra=''):
    return (
        '<div class="ya-sec"><details class="ya-det ya-fold"%s>'
        '<summary><b style="color:#E6EAEF;font-size:13px">%s</b>'
        '<i style="font-style:normal;color:#7C8798;font-size:11px">%s</i></summary>'
        '<div style="margin-top:8px">%s%s</div></details></div>'
        % (' open' if open_ else '', title, esc(sub),
           ''.join(row(r) for r in items), extra)
    )


def yao_html(data):
    if not data or not data.get('rows'):
        return ''
    st = data.get('stat') or {}
    rows = data.get('rows') or []
    zt = [r for r in rows if r['grp'] == '涨停']
    zb = [r for r in rows if r['grp'] == '炸板']

    # 位置第一层，完成度第二层
    rising = [r for r in zt if r.get('pos') == '主升中']
    start = [r for r in zt if r.get('pos') != '主升中']
    hot = [r for r in start if r.get('tier') == '妖相足']
    watch = [r for r in start if str(r.get('tier') or '').startswith('观察')]
    plain = [r for r in start if r.get('tier') == '只是涨停'
             and r.get('pos') != '破位下行']
    broken = [r for r in start if r.get('tier') == '只是涨停'
              and r.get('pos') == '破位下行']
    gate_fail = [r for r in start if r.get('tier') == '不合格']
    # 六条过得多的票被门槛挡掉，是今天最容易被误读的一类（「形态这么好怎么会不合格」），
    # 所以从折叠里提出来单列，写清是缺基因还是缺超跌条件。
    high_nogene = [r for r in gate_fail if (r.get('score') or 0) >= 4]
    gate_fail = [r for r in gate_fail if (r.get('score') or 0) < 4]

    # 炸板：先按性质分，再看位置。已跌破半年线的炸板即使收盘离涨停很近，
    # 也只是下跌中的反抽，不能放进「能看的」那一组。
    def _alive(r):
        return r.get('pos') != '破位下行'
    zb_div = [r for r in zb if r.get('zbt') == '分歧' and _alive(r)]
    zb_mid = [r for r in zb if r.get('zbt') == '天量换手' and _alive(r)]
    zb_weak = [r for r in zb if r.get('zbt') == '弱分歧' and _alive(r)]
    zb_out = [r for r in zb if r.get('zbt') == '出货']
    zb_dead = [r for r in zb if r.get('zbt') != '出货' and not _alive(r)]

    # 🚨 兜底：分组靠 tier/pos 字符串匹配，字段一旦缺就整只票从页面消失。
    #    直接把没被任何组收走的票捞出来单列，宁可难看也不能丢票。
    used = set()
    for g in (rising, hot, watch, plain, broken, gate_fail, high_nogene,
              zb_div, zb_mid, zb_weak, zb_out, zb_dead):
        for r in g:
            used.add(r['c'])
    orphan = [r for r in rows if r['c'] not in used]
    # 🚨 2026-12-08 用户要求「数据要一致」：头部只显示 4 个小分组，加起来 27，
    #    离「涨停 108」差得远，看起来像漏了一大半。补一行对账，把七个分组全部写出来，
    #    加法必须正好等于涨停数／炸板数（这行本身就是自检：分组字段一变异就对不上）。
    bar = (
        '<div class="ya-b">'
        '<span class="p">涨停 <b>%d</b></span>'
        '<span class="p">炸板 <b>%d</b></span>'
        '<span class="p%s">妖相足 <b>%d</b></span>'
        '<span class="p%s">观察 <b>%d</b></span>'
        '<span class="p%s">已在主升 <b>%d</b></span>'
        '<span class="p%s">炸板分歧 <b>%d</b></span>'
        '</div>'
        % (len(zt), len(zb),
           ' on' if hot else '', len(hot),
           ' on' if watch else '', len(watch),
           ' on' if rising else '', len(rising),
           ' on' if zb_div else '', len(zb_div))
    )
    recon = (
        '<div class="ya-recon">'
        '<b>涨停 %d</b> ＝ 已在主升 %d ＋ 妖相足 %d ＋ 观察 %d ＋ 只是涨停 %d ＋ '
        '形态够但门槛没过 %d ＋ 门槛未过 %d ＋ 位置破位 %d'
        '<br><b>炸板 %d</b> ＝ 分歧 %d ＋ 天量换手 %d ＋ 弱分歧 %d ＋ 出货 %d ＋ 已破位 %d'
        '</div>'
        % (len(zt), len(rising), len(hot), len(watch), len(plain),
           len(high_nogene), len(gate_fail), len(broken),
           len(zb), len(zb_div), len(zb_mid), len(zb_weak), len(zb_out), len(zb_dead))
    )

    # 口径说明占屏太大（手机上一屏 844px，这段要 780px），改成折叠：
    # summary 一行把「改了哪三件事」点全，要看细节点开。用户 12-04 要的是判定明确，
    # 不是每次打开都读一遍同样的说明。
    note = (
        '<div class="ya-note ya-note2">'
        '<details><summary>判定口径改了哪三件事：基因窗口 250 日（剔近 20 日） · '
        '位置四档单列 · 炸板分四类 · 点开看定义</summary>'
        '<div class="ya-nb">'
        '<span class="k">① 基因窗口拉长了</span>'
        '第 2 条「前期主升浪基因」原来只算 60 日，太短。现在算 <b>250 个交易日（约一年）</b>：'
        '一年内涨停 ≥3 次，或出现过一段 ≥60% 的上涨。'
        '<b>并且剔掉最近 20 日</b>——不剔的话今天这根涨停本身就是窗口最高点，'
        '所有从低位起来的票都会被算成「有基因」，那是当下这一涨，不是前期基因。'
        '<br><span class="k">② 位置单独一维，不掺进打分</span>'
        '抓妖找的是启动点。同样的分数，在<b>山脚启动</b>和在<b>主升中</b>是两回事，'
        '所以「已在主升」单独成组，不跟「只是涨停」「门槛未过」混在一起。'
        '四档定义：主升中 = 距一年新高 20% 内 + MA20 在 MA60 上 + 近 60 日 ≥25%；'
        '山脚启动 = 距新高 20% 外、距一年低只抬 15 至 60%、站上 MA20；'
        '中继区 = 距一年低已抬 60% 以上、回调中、仍在半年线上；破位下行 = 跌破半年线。'
        '<br><span class="k">③ 炸板分四种，不是一律放弃</span>'
        '第 7 条说「买在分歧转一致」，第 8 条说「炸板回封无力就止盈」——'
        '同样是炸板，收盘还贴着涨停价的是<b>分歧</b>，收盘离得远的是<b>出货</b>。'
        '按收盘距涨停价 + 量比 + 炸板次数分：分歧 / 天量换手 / 弱分歧 / 出货。'
        '已跌破半年线的炸板一律不算分歧，单列「炸板但已破位」。'
        '<br><span class="k">④ 打分只算六条</span>'
        '概念 1 分、形态 1 分、<b>放量确认 2 分</b>、<b>缩量横盘后倍量吞阴 2 分</b>；'
        '第 7 买点、第 8 卖点、第 9 仓位算不出来，只在卡片给原文条件。'
        '</div></details></div>'
    )

    kfail = data.get('kfail') or []
    if kfail:
        note += ('<div class="ya-note" style="background:#2B1A18;border-color:#3A2622;'
                 'color:#F0564F"><b>注意：</b>本轮有 %d 只 K 线取不到，'
                 '这些票标注「数据不足」，没有做判断：%s</div>'
                 % (len(kfail), esc('、'.join(kfail[:8]))))

    secs = []

    # ① 妖相足
    if hot:
        secs.append(
            '<div class="ya-sec"><div class="ya-sh"><b>妖相足 · %d 只</b>'
            '<i>过门槛、六条全过、位置不在主升段——今天唯一能进「盯」名单的</i></div>%s</div>'
            % (len(hot), ''.join(card(r) for r in hot)))
    else:
        secs.append(
            '<div class="ya-sec"><div class="ya-sh"><b>妖相足</b>'
            '<i>今天 0 只</i></div>'
            '<div class="ya-meta">没有既过两道门槛、又同时具备「放量确认」和'
            '「缩量横盘后倍量吞阴」、位置还不在主升段的票。'
            '这不是筛漏了——弱市里本来就不出妖，没有就是没有。</div></div>')

    # ② 观察
    if watch:
        secs.append(
            '<div class="ya-sec"><div class="ya-sh"><b>观察 · 差一条 · %d 只</b>'
            '<i>过门槛、量能和启动 K 差一条；全部列出</i></div>%s</div>'
            % (len(watch), ''.join(row(r) for r in watch)))
    else:
        secs.append(
            '<div class="ya-sec"><div class="ya-sh"><b>观察 · 差一条</b>'
            '<i>今天 0 只 · 过门槛的票里没有「量能或启动 K 只差一条」的</i></div></div>')

    # ③ 炸板分歧（展开——用户特别问过「炸板可能是分歧」）
    if zb_div or zb_weak or zb_mid:
        inner = ''
        if zb_div:
            inner += ('<div class="ya-sh" style="margin-top:2px"><b>分歧 · %d 只</b>'
                      '<i>收盘还贴着涨停价、量没失控——第 7 条的「分歧转一致」看的就是这类，'
                      '次日盯弱转强，不是直接放弃</i></div>%s'
                      % (len(zb_div), ''.join(row(r) for r in zb_div)))
        if zb_mid:
            inner += ('<div class="ya-sh" style="margin-top:10px"><b>天量换手 · %d 只</b>'
                      '<i>收盘也贴着涨停，但量比 ≥2.5 或炸了 4 次以上——'
                      '板被反复打开又拉回，代价是换手极大，次日不立刻走强就是接最后一棒</i></div>%s'
                      % (len(zb_mid), ''.join(row(r) for r in zb_mid)))
        if zb_weak:
            inner += ('<div class="ya-sh" style="margin-top:10px"><b>弱分歧 · %d 只</b>'
                      '<i>收盘离涨停 3 至 6%%，冲高有回落但没崩，次日只看承接</i></div>%s'
                      % (len(zb_weak), ''.join(row(r) for r in zb_weak)))
        secs.append('<div class="ya-sec"><div class="ya-sh"><b>炸板里能看的 · %d 只</b>'
                    '<i>炸板不等于死，要看它是分歧还是出货</i></div>%s</div>'
                    % (len(zb_div) + len(zb_mid) + len(zb_weak), inner))
    elif zb:
        secs.append('<div class="ya-sec"><div class="ya-sh"><b>炸板里能看的</b>'
                    '<i>今天 0 只 · %d 只炸板全部属出货或已破位，'
                    '按第 8 条都属止盈/放弃</i></div></div>' % len(zb))

    # ④ 已在主升（展开，位置不同）
    if rising:
        secs.append(
            '<div class="ya-sec"><div class="ya-sh"><b>已在主升 · %d 只</b>'
            '<i>这不是「差」，是位置不同——它们已经在走主升段，'
            '买点性质是接力而不是启动，所以单独列，不跟下面几组混</i></div>%s'
            '<div class="ya-meta">判据：距一年新高 20%% 以内 + MA20 在 MA60 上 + '
            '近 60 日涨幅 ≥25%%。位置在主升段不代表六条齐，行内分数照实显示；'
            '第 7 条的「买分歧转一致、绝不左侧潜伏」对它们已经不适用——'
            '这里追的是溢价，赔率比山脚启动低。</div></div>'
            % (len(rising), ''.join(row(r) for r in rising)))

    # ⑤ 折叠组
    if plain:
        secs.append(fold('只是涨停 · 共 %d 只' % len(plain),
                         '过门槛但量能和启动 K 都没跟上，第 6 条说的「散户也能买出来」就是这类 · 点开看全部',
                         plain))
    if high_nogene:
        why = ('这些票六条过得不少（4 分以上），但栽在门槛上——'
               '要么一年内没有主升基因，要么仍是弱势超跌反弹。'
               '第 2 条「老妖有资金记忆」和第 1 条「不是弱势超跌反弹」是多隆的原话门槛，'
               '不是打分项，所以分数再高也不进候选。')
        secs.append(fold('形态够、但门槛没过 · 共 %d 只' % len(high_nogene),
                         why + ' · 点开看谁缺什么', high_nogene, open_=True))
    if broken:
        secs.append(fold('涨停但位置破位 · 共 %d 只' % len(broken),
                         '已跌破半年线，这类涨停是跌下来的反弹，不是启动 · 点开看全部',
                         broken))
    if gate_fail:
        secs.append(fold('门槛未过 · 共 %d 只' % len(gate_fail),
                         '闯不过两道门槛（弱势超跌反弹 或 没有主升基因），'
                         '六条过得也不进候选 · 点开看全部',
                         gate_fail))
    if zb_out:
        secs.append(fold('炸板 · 出货 · 共 %d 只' % len(zb_out),
                         '收盘离涨停 >6%，或天量回落——第 8 条：炸板回封无力，第一时间止盈 · 点开看全部',
                         zb_out))
    if zb_dead:
        secs.append(fold('炸板但已破位 · 共 %d 只' % len(zb_dead),
                         '收盘离涨停不远，但股价已在半年线下方——那是下跌中的反抽，不是分歧 · 点开看全部',
                         zb_dead))
    if orphan:
        secs.append(fold('未归类 · 共 %d 只' % len(orphan),
                         '数据不全（多为日 K 取不到），没有做判断，也不当成不合格 · 点开看全部',
                         orphan))

    rules = data.get('rules') or []
    if rules:
        li = ''.join('<li><b>%s</b>　%s</li>' % (esc(x['k']), esc(x['v']))
                     for x in rules)
        secs.append(
            '<div class="ya-sec"><details class="ya-det">'
            '<summary>九条原文（多隆 2026-12-03 16:23 · 56 赞）· 点开看全文</summary>'
            '<ol class="ya-rl">%s</ol></details></div>' % li)

    # 数据源写在标题行：换源时一眼能看出「这只票的 K 是哪个源给的」。
    # 抓妖全靠 K 线，源不对结论就废，所以不藏起来。
    ksrc = data.get('ksrc') or {}
    src_txt = '、'.join('%s %d' % (k, v) for k, v in ksrc.items())
    kfixed = data.get('kfixed') or 0
    if src_txt:
        src_txt = ' · K 线 ' + src_txt
        if kfixed:
            src_txt += '（当日补 %d）' % kfixed

    return (
        '<div class="ya" id="yao">'
        '<div class="ya-h"><h2>抓妖 · 九条筛出来的</h2>'
        '<span>口径源自多隆 12-03 原文 · 六条可算 · 数据 %s%s</span></div>'
        '%s%s%s%s'
        '<div class="ya-ft">仓位铁律（第 9 条）：一成以内娱乐仓试错，'
        '「看对了吃最肥的溢价，看错了不伤筋动骨」。靠抓妖无法财富自由。</div>'
        '</div>'
        % (esc(data.get('asof') or ''), src_txt, bar, recon, note, ''.join(secs))
    )


def css():
    return CSS
