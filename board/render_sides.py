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
    'old': ('#E8B44A', '#2B2216', '高位'),
    # 新周期两块同族不同深浅：一个是启动、一个是扩散，同属「钱在进场」，
    # 用两个完全不同的颜色会让人误读成两类性质。
    'new': ('#F0564F', '#2E1A1C', '进攻'),
    'seed': ('#F08A4B', '#2C2117', '扩散'),
    'rebound': ('#6FA8DC', '#182635', '修复'),
    'solo': ('#A9B3C1', '#1D222B', '孤立'),
    'unclear': ('#A9B3C1', '#1D222B', '两可'),
}

CSS = """
.sd{margin:0 0 16px;border:1px solid #232833;border-radius:12px;background:#141821;overflow:hidden}
.sd-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:13px 15px 10px;border-bottom:1px solid #232833}
.sd-h h2{margin:0;font-size:15px;font-weight:600;color:#E6EAEF}
.sd-h span{font-size:12px;color:#7C8798}
.sd-bar{display:flex;flex-wrap:wrap;gap:6px;padding:9px 15px;background:#151A22;border-bottom:1px solid #232833}
.sd-pill{font-size:11.5px;padding:2px 8px;border-radius:20px;background:#141821;border:1px solid #232833;color:#A9B3C1}
.sd-pill b{color:#E6EAEF;font-weight:600}
.sd-ck{border-color:#3A2E1C;background:#1F1A12;color:#C9852B}
.sd-ck b{color:#E8B44A}
.sd-g{padding:11px 15px 12px}
.sd-g+.sd-g{border-top:1px solid #1C222C}
.sd-gh{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-bottom:8px}
.sd-gh b{font-size:13.5px;font-weight:600}
.sd-gh i{font-style:normal;font-size:11px;padding:1px 6px;border-radius:4px}
.sd-gh em{font-style:normal;font-size:11.5px;color:#78839A}
/* 🚨 2026-12-04 用户定：一行一只，只留「名字 + 代码 + 板数 + 板块 + 概念」。
   原来每只票有 2 至 4 行（归类理由 / 催化原文 / 警告），一只占三行、
   同一屏只能看六七只；而且催化那行是从财联社原文截断的，读到一半就没。
   行结构与「日内谁在带队」完全对齐（同样的 border-left 3px + 间距），
   上下两块看起来才像同一套版面。 */
.sd-s{display:flex;flex-wrap:wrap;align-items:baseline;gap:5px 7px;
 padding:7px 0 7px 9px;border-left:3px solid #232833}
.sd-s+.sd-s{margin-top:3px}
.sd-nm{font-size:13px;font-weight:600;color:#E6EAEF}
.sd-cd{font-size:11px;color:#78839A;font-variant-numeric:tabular-nums}
.sd-lb{font-size:11px;font-weight:600;padding:1px 6px;border-radius:4px;background:#2E1A1C;color:#F0564F;white-space:nowrap}
.sd-th{font-size:11px;padding:1px 6px;border-radius:4px;background:#1D222B;color:#A9B3C1}
.sd-ind{font-size:11px;padding:1px 6px;border-radius:4px;background:#1A2431;color:#7FA8CF}
.sd-chk{padding:11px 15px 12px;border-top:1px solid #1C222C;background:#191610}
.sd-chk .k{font-size:12px;font-weight:600;color:#E8B44A;margin-bottom:7px}
.sd-ci{display:flex;gap:7px;align-items:baseline;flex-wrap:wrap;padding:5px 0;font-size:11.5px;color:#A9B3C1}
.sd-ci+.sd-ci{border-top:1px solid #33291C}
.sd-ci b{color:#E6EAEF;font-weight:600}
.sd-more{font-size:11px;color:#78839A;padding:2px 0 0 9px}
.sd-f{margin:0;padding:9px 15px 11px;font-size:11px;line-height:1.6;color:#78839A;background:#0F1219;border-top:1px solid #1C222C}
@media(max-width:640px){
.sd-h h2{font-size:14px}
.sd-g{padding:10px 12px 11px}
.sd-bar{padding:8px 12px;gap:5px}
.sd-pill{font-size:11px}
.sd-nm{font-size:12.5px}
}
"""


def esc(s):
    return html.escape(str(s or ''), quote=False)


# 🚨 东财 hybk（行业）字段限 4 个字，「计算机设备」存成「计算机设」。
#    页面直接显示会像打错字，这里在显示层补全——不改 sides.json，数据保持原样。
#    只收已经确认会被截断的；将来出现新的截断，漏补也只是显示成简称，不至于报错。
IND_FIX = {
    '计算机设': '计算机设备',
    '光学光电': '光学光电子',
    '房地产开': '房地产开发',
    '农产品加': '农产品加工',
    '汽车零部': '汽车零部件',
}
IND_SUFFIX = ('Ⅱ', 'Ⅲ')


def ind_name(s):
    """行业显示名：补全 4 字截断，去掉东财的二级行业标号 Ⅱ/Ⅲ"""
    t = (s or '').strip()
    if not t:
        return ''
    t = IND_FIX.get(t, t)
    for suf in IND_SUFFIX:
        if t.endswith(suf) and len(t) > len(suf):
            t = t[:-len(suf)]
    return t


def stock_html(r):
    """一只票一行：名字 · 代码 · N板 · 板块 · 概念。

    🚨 2026-12-04 用户定稿：不写催化事件解释。「以你的理解分类就可以」
       —— 分类已经由分组标题表达（新周期·核心启动 / 老周期·高位抱团 …），
       再给每只票挂一段理由和一段财联社原文，等于把名单读成了小作文。
       置信度也不挂：吃不准的票在页脚「待你核对」里逐条列，不在名单里加噪声。
    """
    return ''.join([
        '<div class="sd-s">',
        '<span class="sd-nm">%s</span>' % esc(r.get('n')),
        '<span class="sd-cd">%s</span>' % esc(r.get('c')),
        '<span class="sd-lb">%d板</span>' % int(r.get('lb') or 1),
        # 所属板块＝东财行业（hybk），概念＝同花顺/东财概念标签
        '<span class="sd-ind">%s</span>' % esc(ind_name(r.get('ind')) or '板块未知'),
        '<span class="sd-th">%s</span>' % esc(r.get('theme') or '无概念标签'),
        '</div>',
    ])


def sides_html(data):
    if not data or not data.get('groups'):
        return ''
    st = data.get('stat') or {}
    # 🚨 2026-12-04：按分类统计要写全四个数，包括 0 的。
    #    空组不渲染（没内容不该占屏），但摘要里必须交代「今天是 0，不是漏了」——
    #    否则打开页面只看到新周期，会以为老周期和超跌那两段没抓。
    cat_n = {}
    for g in data.get('groups') or []:
        cat_n[g['cat']] = cat_n.get(g['cat'], 0) + (g.get('n') or 0)
    n_old = cat_n.get('old', 0)
    n_new = cat_n.get('new', 0) + cat_n.get('seed', 0)
    n_reb = cat_n.get('rebound', 0)
    n_solo = cat_n.get('solo', 0) + cat_n.get('unclear', 0)
    # 🚨 2026-12-08 修：原来「待核对」也当成一个分类放进加法里，四类相加 1+74+13+20=108
    #    再加待核对 1 就变成 109，比涨停数多一只——用户一眼就能看出对不上。
    #    待核对是「已归入上列、但置信度低」的标记，不是第六类，必须移出加法。
    n_ck = len(data.get('checks') or [])
    bar = (
        '<div class="sd-bar">'
        '<span class="sd-pill">涨停 <b>%d</b> 只</span>'
        '<span class="sd-pill">老周期 <b>%d</b></span>'
        '<span class="sd-pill">新周期 <b>%d</b></span>'
        '<span class="sd-pill">超跌 <b>%d</b></span>'
        '<span class="sd-pill">哪个都不是 <b>%d</b></span>'
        '<span class="sd-pill sd-ck">四类合计 <b>%d</b> 只%s</span>'
        '</div>'
        % (st.get('zt') or 0, n_old, n_new, n_reb, n_solo,
           n_old + n_new + n_reb + n_solo,
           ('　另 %d 只已计入上列、置信度低（标在行内）' % n_ck) if n_ck else '')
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
            more = ('<div class="sd-more">该日为旧版数据，只保存了前 %d 只（本组共 %d 只）'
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
        '<p class="sd-f">归类按「钱在哪」分三段：'
        '<b>老周期</b>＝连板≥4，钱还在老方向里抱团；'
        '<b>新周期</b>＝连板 2至3 且同题材有首板跟进（核心启动），'
        '或首板但同题材≥3 家一起涨（首板扩散）——扩散是启动的延伸，两块挨着放；'
        '<b>超跌</b>＝首板＋无梯队＋20 日跌幅≤-15%，是跌下来的反弹。'
        '既不是新周期、也不是老周期、又没跌够的孤立首板，单列「哪个都不是」，'
        '不硬塞进三类——硬分就会把一日游说成新方向。'
        '每只票后面跟两个标签：<b>蓝底＝所属板块</b>（东财行业），<b>灰底＝概念标签</b>。'
        '板块和概念只用来认人，不单独下结论。</p>'
    )

    return (
        '<div class="sd">'
        '<div class="sd-h"><h2>资金在哪一段：老周期／新周期／超跌</h2>'
        '<span>逐股归类 · 名字后面是所属板块与概念 · 吃不准的在页脚单列</span></div>'
        '%s%s%s%s</div>' % (bar, ''.join(body), chk, foot)
    )


def css():
    return CSS
