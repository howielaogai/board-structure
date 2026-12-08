# -*- coding: utf-8 -*-
"""STEP4 渲染盘面结构看板 HTML（单文件、离线可看）
用法: python step4_render.py 20261130
"""
import sys, os, json, html
from common import OUT, from_json

RED = '#f0483c'
GRN = '#21b26b'
GLD = '#E8B44A'   # 看盘标签的琥珀色；深底上够亮，浅底那次改成 #B45309 已回滚
DIM = '#8D97A6'


def fmt_pct(v, digits=2):
    if v is None:
        return '—'
    c = RED if v > 0 else (GRN if v < 0 else DIM)
    return '<span style="color:%s">%+.2f%%</span>' % (c, v)


def fmt_num(v, digits=1):
    if v is None:
        return '—'
    return ('%.' + str(digits) + 'f') % v


def temp_band(t):
    if t >= 85:
        return '过热', RED
    if t >= 70:
        return '偏强', '#f07a3c'
    if t >= 50:
        return '中性', GLD
    if t >= 30:
        return '偏弱', GRN
    return '冰点', GRN


def hug_rows(hug):
    out = []
    for i, h in enumerate(hug, 1):
        sc = '#f0483c' if h['state'] == '位置过热' else ('#f07a3c' if h['state'] == '位置偏热' else GLD)
        out.append(
            '<div class="hrow"><span class="hno">%d</span>'
            '<span class="hname">%s</span><span class="hcode">%s</span>'
            '<span class="hpct">%s</span>'
            '<span class="hlb">%s 板</span>'
            '<span class="hfund">封单 %.2f 亿</span>'
            '<span class="hdist">距 5 日线 %s%%</span>'
            '<span class="htag" style="color:%s;border-color:%s">%s</span></div>'
            % (i, html.escape(h['name']), h['code'], fmt_pct(h['pct']), h['lbc'],
               h['fund_yi'], fmt_num(h['dist5'], 1), sc, sc, h['state']))
    return ''.join(out)


def hug_html(M):
    """抱团票条（折叠）：并进「日内谁在带队」卡，不再单独占一张卡。

    🚨 2026-12-08：这些票和带队卡里按「封单金额」排序看到的是同一批、同一组封单额，
       单开一张卡等于把同一份数据发两遍。这里只保留带队卡没有的「距 5 日线 + 位置档」。
    """
    hug = (M or {}).get('hug') or []
    if not hug:
        return ''
    return ('<div class="hugsec"><details class="hugdet"><summary>'
            '封单额前 %d · 距 5 日线判位置（与上面同一个涨停池，换位置视角）'
            '</summary><div class="hugbody">%s</div></details></div>'
            % (len(hug), hug_rows(hug)))


def build_verify(M):
    """预测复盘卡 + 竞价合并明细。build_site 把它插在「六步盘面检查」之后。

    🚨 2026-12-08 用户定：预测复盘原来是 body 最前面的一张卡，复盘要用时得翻到页底，
       所以从模板里摘出来，改由 build_site 注入到六步之后；竞价明细仍折叠在卡内。
    """
    date = M["date"]
    mk = M["market"]
    # ---- 昨日预测验证横幅 ----
    vf = os.path.join(OUT, date, 'verify.json')
    verify_card = ''
    if os.path.exists(vf):
        try:
            V = from_json(vf)
            its = V['items']
            hd = ''.join(
                '<div class="vitem %s"><div class="vk">%s</div>'
                '<div class="vp">预测 %s</div><div class="va">%s</div>'
                '<div class="vn">%s %s</div></div>' % (
                    'hit' if it['hit'] else 'miss', html.escape(it['name']),
                    html.escape(it['pred']), html.escape(it['actual']),
                    '&#10003;' if it['hit'] else '&#10007;',
                    html.escape(it.get('note') or ''))
                for it in its)
            verify_card = (
                '<div class="vcard"><h2>%s 对 %s 的预测复盘'
                '<em>%d/%d 命中</em></h2><div class="vgrid">%s</div></div>'
                % (V['cur_date'], V['pred_date'], V['score']['hit'],
                   V['score']['total'], hd))
        except Exception:
            verify_card = ''

    # ---- 次日验证线：有竞价数据就显示实况 ----
    # 🚨 2026-12-08 合并：原来竞价单独占一张卡，而「预测复盘」第 ④ 条已经把
    #    中位 +2.32%、高开 72.5% 写了一遍——同一组数字两处出现，用户会怀疑哪份是对的。
    #    现在竞价只作为预测复盘的展开明细（最强/最弱 + 取数时刻），不再单独成卡。
    af = os.path.join(OUT, date, 'auction.json')
    acard, adetail = '', ''
    if os.path.exists(af):
        try:
            A = from_json(af)
            acol = {'hot': '#e04a52', 'flat': '#e8a33d', 'weak': '#21b26b'}[A['level']]
            tops = A['rows'][:3]
            bots = A['rows'][-2:][::-1]
            tl = ''.join('<div class="hrow"><span class="hname">%s</span>'
                         '<span class="hcode">%s</span>'
                         '<span class="hpct" style="color:%s">%+.2f%%</span>'
                         '<span class="hlb">连板 %s</span></div>'
                         % (html.escape(t['name']), t['code'],
                            '#e04a52' if t['gap'] >= 0 else '#21b26b',
                            t['gap'], t['lbc']) for t in tops)
            bl = ''.join('<div class="hrow"><span class="hname">%s</span>'
                         '<span class="hcode">%s</span>'
                         '<span class="hpct" style="color:%s">%+.2f%%</span>'
                         '<span class="hlb">连板 %s</span></div>'
                         % (html.escape(t['name']), t['code'],
                            '#e04a52' if t['gap'] >= 0 else '#21b26b',
                            t['gap'], t['lbc']) for t in bots)
            adetail = (
                '<div style="font-size:12.5px;line-height:1.85">'
                '<div>昨日涨停 %d 只，<b style="color:%s">竞价溢价中位数 %+.2f%%</b>　'
                '<span style="color:%s">%s</span></div>'
                '<div>高开占比 <b>%.1f%%</b>　涨 2%% 以上 <b>%.1f%%</b>　低开 <b>%.1f%%</b></div>'
                '<div style="color:#8D97A6;font-size:11.5px;margin-top:3px">判据：中位≥2%% 且 高开≥70%% 为开盘高热；取数 %s</div>'
                '<div style="margin-top:8px;font-size:11px;color:#8D97A6">竞价最强</div>%s'
                '<div style="margin-top:6px;font-size:11px;color:#8D97A6">竞价最弱</div>%s'
                '</div>' % (A['n'], acol, A['median'], acol, A['verdict'],
                            A['up_ratio'], A['up2_ratio'], A['down_ratio'],
                            A['ts'], tl, bl))
            acard = ('<div class="card"><h2>次日验证线'
                     '<em>明早 9:25 可直接判定对错</em></h2>%s</div>' % adetail)
        except Exception:
            acard, adetail = '', ''
    if adetail and verify_card:
        verify_card = verify_card[:-6] + (
            '<details class="vmore"><summary>竞价明细 · 最强/最弱名单 · 点开</summary>'
            '%s</details></div>' % adetail)
        acard = ''
    # ---- 历史同档背景（原「历史同状态回测」整卡，2026-12-08 并进来）----
    # 🚨 合并理由：那张卡写「次日涨停中位 71 家」，六步·次日推演写「中位 82 家」，
    #    两个数字都“对”但口径不同，摆在一页里就是自相矛盾。现在中位数只留六步那一处
    #    （多因子近邻），这张表只作「同档位历史缩水概率」的背景，折叠起来默认不展开。
    bt = M.get('backtest') or {}
    btdetail = ''
    blks = [bt.get('recent3y'), bt.get('all')]
    blks = [b for b in blks if b]
    if blks:
        cells = ''.join(
            '<span class="tl-chip">%s：样本 <b>%d</b> 日 · 缩水占比 <b>%.1f%%</b></span>'
            % (html.escape((b.get('label') or '').replace('起', '起')),
               b.get('n') or 0, b.get('shrink_ratio') or 0) for b in blks)
        btdetail = (
            '<details class="vmore"><summary>历史同档位背景 · 缩水概率对照 · 点开</summary>'
            '<div style="font-size:11.5px;line-height:1.9;color:#A9B3C1">'
            '今日涨停 %d 家，落在此前历史 %s 至 %s 家这一档。同档位历史里次日缩水的比例见下；'
            '<br>注意：次日涨停<b>中位数</b>只用六步·次日推演那一处（六因子近邻），此处不再给第二个中位数。'
            '<div class="tl-chips" style="margin-top:6px">%s</div>'
            '</div></details>'
            % (mk['n_zt'],
               (bt.get('cur') or {}).get('band', ['—', '—'])[0],
               (bt.get('cur') or {}).get('band', ['—', '—'])[1], cells))
    if not adetail and not verify_card:
        acard = (
            '<div class="card"><h2>次日验证线<em>明早 9:25 可直接判定对错</em></h2>'
            '<div style="font-size:12.5px;line-height:1.9;color:#b8c2d0">'
            '<div>&#183; <b>开盘高热</b>：昨日涨停股今日<b>竞价溢价中位数 ≥ 2%%</b> 且 <b>高开占比 ≥ 70%%</b></div>'
            '<div>&#183; <b>开盘分歧</b>：溢价中位数 0 至 2%%，高开占比 50 至 70%%</div>'
            '<div>&#183; <b>开盘走弱</b>：溢价中位数 &lt; 0，或高开占比 &lt; 50%%</div>'
            '<div style="margin-top:6px;color:#8D97A6;font-size:11.5px">今日涨停 %d 家。明早 9:25 自动生成竞价确认页，点上方的「竞价确认线」即可查看。</div>'
            '</div></div>' % (M['market']['n_zt'],))
    # btdetail 挂载放在 fallback 之后：三种情况（有复盘卡／只有竞价卡／两者都没有）都要留住历史背景
    if btdetail:
        if verify_card:
            verify_card = verify_card[:-6] + btdetail + '</div>'
        elif acard:
            acard = acard[:-6] + btdetail + '</div>'
    auction_card = acard
    return verify_card, auction_card


def render(M):
    date = M['date']
    mk = M['market']
    bt = M.get('backtest') or {}
    t = M['temp']['score']
    band, bcol = temp_band(t)
    pp = M.get('prev_zt_perf') or {}

    # 题材榜
    themes = M.get('themes_raw_top') or []
    max_sc = max([x['score'] for x in themes], default=100) or 100

    # 三层
    picks = M.get('themes_picks') or []
    # 题材强度榜与三层表按题材名对齐：同一个题材在两处必须显示同一个家数/板数。
    th_by_name = {x['name']: x for x in themes}

    # 抱团
    hug = M.get('hug') or []

    rows_theme = []
    for i, x in enumerate(themes[:6], 1):
        w = x['score'] / max_sc * 100
        rows_theme.append(
            '<div class="trow"><span class="tno">%d</span>'
            '<span class="tname">%s</span>'
            '<span class="tbar"><i style="width:%.0f%%"></i></span>'
            '<span class="tsc">%.1f 分</span>'
            '<span class="tmeta">涨停 %d · 最高 %d 板 · 连板 %d</span></div>'
            % (i, html.escape(x['name']), w, x['score'], x['n'], x['max_lb'], x['lb_cnt']))

    rows_hug = hug_rows(hug)

    # 三层表格
    trows = []
    for p in picks:
        ld, tr, cp = p.get('leader'), p.get('trend'), p.get('cap')
        def cell_ld(d):
            if not d:
                return '<td class="dim">—</td>'
            return ('<td><b>%s</b> <span class="cd">%s</span><br>%s '
                    '<span class="mini">%s 板 · 封单 %.2f 亿</span><br>'
                    '<span class="note">行业 %s</span></td>'
                    % (html.escape(d['name']), d['code'], fmt_pct(d['pct']), d['lbc'],
                       d['fund_yi'], html.escape(d.get('ind') or '—')))
        def cell_tr(d):
            if not d:
                return '<td class="dim">—</td>'
            return ('<td><b>%s</b> <span class="cd">%s</span><br>趋势 %.1f 分 · 距 5 日线 %s%%<br>'
                    '<span class="note">MA5 %s / MA10 %s / MA20 %s · 多头%s</span></td>'
                    % (html.escape(d['name']), d['code'], d['score'], fmt_num(d['dist5'], 1),
                       fmt_num(d['ma5'], 2), fmt_num(d['ma10'], 2), fmt_num(d['ma20'], 2),
                       '是' if d['bull'] else '否'))
        def cell_cp(d):
            if not d:
                return '<td class="dim">—</td>'
            return ('<td><b>%s</b> <span class="cd">%s</span><br>%s '
                    '<span class="mini">成交 %.1f 亿 · 换手 %s%%</span><br>'
                    '<span class="note">题材内成交额第一</span></td>'
                    % (html.escape(d['name']), d['code'], fmt_pct(d['pct']),
                       d['amt_yi'], fmt_num(d.get('turn'), 1)))
        trows.append('<tr><td class="th">%s<br><span class="tsc2">%.1f 分 · 涨停 %d · 最高 %d 板 · 连板 %d</span></td>%s%s%s</tr>'
                     % (html.escape(p['theme']), p['score'],
                        (th_by_name.get(p['theme']) or {}).get('n', 0),
                        (th_by_name.get(p['theme']) or {}).get('max_lb', 0),
                        (th_by_name.get(p['theme']) or {}).get('lb_cnt', 0),
                        cell_ld(ld), cell_tr(tr), cell_cp(cp)))

    # ---- 主线 / 支线 / 亏钱效应：2026-12-08 从「主线、支线和亏钱效应」整卡并进本表 ----
    # 🚨 合并理由：那张卡与这张表是同一个涨停池、同一批题材家数，单开一张只会让人
    #    以为是两份数据。合并时把重复项也砍了——炸板家数/炸板率、昨涨停今均留在六步
    #    第 4 步，这里不再写第二遍，只补表里没有的两个维度：行业口径支线、打板亏损。
    L = {}
    lf = os.path.join(OUT, date, 'lead.json')
    if os.path.exists(lf):
        try:
            L = (from_json(lf).get('lines') or {})
        except Exception:
            L = {}

    tl_main = ''
    lm = L.get('main') or {}
    if lm:
        ldr = lm.get('leader') or {}
        tl_main = (
            '<div class="tline tl-m"><b>主线</b><span class="tl-n">%s</span>'
            '<span class="tl-x">梯队 %s</span>'
            '<span class="tl-x">龙头 %s %s · %s 封板</span></div>'
            % (html.escape(lm.get('name') or ''), html.escape(lm.get('dist') or ''),
               html.escape(ldr.get('n') or '—'), ldr.get('c') or '',
               html.escape(ldr.get('t') or '')))

    tl_sub = ''
    inds = L.get('inds') or []
    if inds:
        chips = ''.join(
            '<span class="tl-chip"><b>%s</b> %d 家 · 最高 %d 板 · 领涨 %s</span>'
            % (html.escape(x.get('name') or ''), x.get('n') or 0,
               x.get('max_lb') or 0, html.escape(x.get('lead') or '—'))
            for x in inds)
        tl_sub = ('<div class="tline tl-s"><b>支线</b>'
                  '<span class="tl-x">按东财行业口径（概念标签常是同一批股挂多个名字，'
                  '行业分不出重合，能看出钱流向哪个环节）</span>'
                  '<div class="tl-chips">%s</div></div>' % chips)

    tl_loss = ''
    ls = L.get('loss') or {}
    if ls:
        hl = ls.get('hit_loss') or 0
        tl_loss = (
            '<div class="tline tl-l"><b>亏钱效应</b>'
            '<span class="tl-chip">打板均亏 <b style="color:%s">%+.2f</b> 个点</span>'
            '<span class="tl-chip">炸板股均收 <b>%+.2f%%</b></span>'
            '<span class="tl-chip">跌停 <b>%d</b> 家</span>'
            '<span class="tl-x">炸板家数见六步第 4 步，此处不重复</span></div>'
            % ('#F0564F' if hl > 0 else ('#3FD18B' if hl < 0 else DIM), hl,
               ls.get('zb_avg') or 0, ls.get('dt') or 0))

    # 回测
    def bt_block(b):
        if not b:
            return '<div class="dim">样本不足</div>'
        return ('<div class="bt"><div class="btk">%s</div>'
                '<div class="btv">样本 <b>%d</b> 日</div>'
                '<div class="btv">次日涨停中位 <b>%.0f</b> 家</div>'
                '<div class="btv">中位变化 <b style="color:%s">%+.1f%%</b></div>'
                '<div class="btv">缩水占比 <b style="color:%s">%.1f%%</b></div></div>'
                % (b['label'], b['n'], b['next_zt_median'],
                   RED if b['chg_median'] < 0 else GRN, b['chg_median'],
                   '#f0483c', b['shrink_ratio']))

    # 昨日涨停对比
    zt_chg = '—'
    try:
        from common import CACHE
        pp2 = os.path.join(CACHE, 'pool_%s.json' % M['prev'])
        if os.path.exists(pp2):
            pz = from_json(pp2)['zt']['tc']
            ch = (mk['n_zt'] / pz - 1) * 100
            zt_chg = '%+.1f%%（昨日 %d 家）' % (ch, pz)
    except Exception:
        pass

    # 方向判定
    if t >= 70 and bt.get('recent3y') and bt['recent3y']['shrink_ratio'] >= 80:
        direction = '高位过热 · 次日大概率缩水'
        dcol = '#f07a3c'
    elif t >= 70:
        direction = '偏强'
        dcol = GLD
    elif t < 30:
        direction = '冰点'
        dcol = GRN
    else:
        direction = '中性'
        dcol = GLD

    verify_card, auction_card = '', ''   # 已改由 build_site 插在六步之后（见 build_verify）


    return HTML_TPL % {
        'verify_card': verify_card,
        'auction_card': auction_card,
        'DIM': DIM, 'GLD': GLD,
        'date': M['date'], 'prev': M['prev'],
        'temp': '%.1f' % t, 'band': band, 'bcol': bcol, 'dcol': dcol,
        'direction': direction,
        'zt': mk['n_zt'], 'zb': mk['n_zb'], 'zbrate': mk['zb_rate'],
        'lb': mk['lb_cnt'], 'maxlb': mk['max_lb'], 'lbratio': mk['lb_ratio'],
        'adv': mk['adv_ratio'], 'up': mk['up'], 'ntot': mk['n_total'],
        'amt': int(mk['amt_yi']), 'promote': mk['promote'],
        'relay_avg': pp.get('avg', 0), 'relay_win': pp.get('win', 0), 'relay_n': pp.get('n', 0),
        'rows_theme': ''.join(rows_theme), 'rows_hug': ''.join(rows_hug),
        'trows': ''.join(trows),
        'tl_main': tl_main, 'tl_sub': tl_sub, 'tl_loss': tl_loss,
        'bt_all': bt_block(bt.get('all')), 'bt_3y': bt_block(bt.get('recent3y')),
        'band_lo': bt.get('cur', {}).get('band', [0, 0])[0],
        'band_hi': bt.get('cur', {}).get('band', [0, 0])[1],
        'zt_chg': zt_chg,
    }


HTML_TPL = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>盘面结构看板 %(date)s</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
/* 🚨 2026-12-04 全站统一深色（用户定）：body #0C0E12，
   卡片 #141821 + 1px #232833 + 12px 圆角，与 .mn/.ya/.sx/.ld/.sd 同规格。
   中间做过一版浅色，用户看过之后要回深色，所以这里恢复深底，
   但配色是按「语义」统一换的，不是把老模板抄回来——
   老模板卡片是 #12151b、描边是 #1e2430，与新做的块对不齐。 */
body{background:#0C0E12;color:#E6EAEF;font:14px/1.6 "Microsoft YaHei",system-ui,-apple-system,sans-serif;padding:18px 22px 40px}
.top{display:flex;align-items:baseline;gap:16px;flex-wrap:wrap;padding:0 0 11px 11px;margin:6px 0 14px;border-bottom:1px solid #232833;border-left:3px solid #F07A3C}
.top h1{font-size:16px;font-weight:600;letter-spacing:0;color:#E6EAEF}
.top h1 b{color:%(bcol)s;font-size:19px}
.kv{font-size:12.5px;color:#8D97A6}
.kv b{color:#E6EAEF;font-weight:600}
/* 12-08：原来左窄右宽两栏，题材表落在 38%% 的窄栏里被压成一行一个词。
   现在只剩「题材与三层核心」「回测」两张卡，改单栏堆叠，表格才有足够宽度。 */
.wrap{display:grid;grid-template-columns:1fr;gap:16px;margin-top:14px}
@media(max-width:1100px){.wrap{grid-template-columns:1fr}}
.card{background:#141821;border:1px solid #232833;border-radius:12px;padding:13px 15px 14px;margin-bottom:16px}
.card h2{font-size:15px;font-weight:600;color:#E6EAEF;letter-spacing:0;margin:0 0 11px;padding-bottom:9px;border-bottom:1px solid #232833}
.card h2 em{font-style:normal;color:%(dcol)s;margin-left:8px;font-size:12px}
.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.m{background:#171C24;border:1px solid #232833;border-radius:8px;padding:8px 10px}
.m .k{font-size:11.5px;color:#7C8798}
.m .v{font-size:16px;font-weight:600;margin-top:1px;color:#E6EAEF}
.m .s{font-size:11px;color:#7C8798}
.trow{display:grid;grid-template-columns:22px 92px 1fr 56px;gap:6px;align-items:center;padding:5px 0;border-bottom:1px dashed #232833;font-size:12.5px}
.trow:last-child{border:0}
.tno{color:#78839A;text-align:center}
.tname{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#E6EAEF}
.tbar{height:6px;background:#242B36;border-radius:3px;overflow:hidden}
.tbar i{display:block;height:100%%;background:linear-gradient(90deg,#f07a3c,#f0483c)}
.tsc{text-align:right;color:#E8B44A;font-weight:600}
.tmeta{grid-column:2/5;font-size:11px;color:#7C8798;margin-top:-3px}
.hrow{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px dashed #232833;font-size:12.5px;flex-wrap:wrap}
.hrow:last-child{border:0}
.hugsec{padding:0 15px}
.ld .hugsec{padding:0}
.hugdet>summary{cursor:pointer;list-style:none;padding:9px 0;font-size:12px;color:#A9B3C1;border-top:1px solid #232833}
.hugdet>summary::-webkit-details-marker{display:none}
.hugbody{padding:2px 0 10px}
.vmore{margin-top:10px;border-top:1px dashed #232833;padding-top:8px}
.vmore>summary{cursor:pointer;list-style:none;font-size:11.5px;color:#A9B3C1}
.vmore>summary::-webkit-details-marker{display:none}
.btnote{margin-top:8px;font-size:11px;color:#7C8798}
.hno{width:16px;color:#78839A;text-align:center}
.hname{font-weight:600;min-width:60px;color:#E6EAEF}
.hcode{color:#7C8798;font-size:11.5px;font-variant-numeric:tabular-nums}
.hpct{min-width:56px;font-variant-numeric:tabular-nums}
.hlb{color:#E8B44A;font-size:11.5px}
.hfund{color:#A9B3C1;font-size:11.5px}
.hdist{color:#8D97A6;font-size:11.5px}
.htag{margin-left:auto;font-size:11px;border:1px solid;border-radius:4px;padding:1px 6px;background:#1E1A12}
table{width:100%%;border-collapse:collapse;font-size:12.5px}
th{text-align:left;font-weight:600;color:#7C8798;font-size:11.5px;padding:0 8px 8px;border-bottom:1px solid #232833}
td{padding:10px 8px;border-bottom:1px solid #1C222C;vertical-align:top;line-height:1.5}
td.th{font-weight:600;color:#E8B44A;width:150px;min-width:150px;white-space:normal}
/* 主线 / 支线 / 亏钱效应：2026-12-08 并进题材表后的三行紧凑带 */
.tline{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:0 0 10px;font-size:12px;color:#A9B3C1}
.tline>b{flex:0 0 auto;font-size:11px;font-weight:600;color:#11141a;background:#E8B44A;
border-radius:4px;padding:2px 7px;letter-spacing:.5px}
.tl-n{font-size:13.5px;font-weight:600;color:#E6EAEF}
.tl-x{color:#8D97A6;font-size:11.5px}
.tl-chips{display:flex;flex-wrap:wrap;gap:6px;flex:1 1 100%%;margin-top:2px}
.tl-chip{background:#171C24;border:1px solid #232833;border-radius:5px;padding:2px 8px;
font-size:11.5px;color:#A9B3C1;white-space:nowrap}
.tl-chip b{color:#E6EAEF;font-weight:600}
.tl-m{border-left:3px solid #E8B44A;padding-left:9px}
.tl-s{border-left:3px solid #4A6FA5;padding-left:9px;margin-top:12px}
.tl-l{border-left:3px solid #F0564F;padding-left:9px;margin-top:14px}
.tl-l>b{background:#F0564F;color:#fff}
.tsc2{font-size:11px;color:#7C8798;font-weight:400}
.cd{color:#78839A;font-size:11px;font-variant-numeric:tabular-nums}
.mini{font-size:11.5px;color:#A9B3C1}
.note{font-size:11px;color:#7C8798}
.dim{color:#6A7688}
.btwrap{display:grid;grid-template-columns:1fr 1fr;gap:0 18px}
.bt{display:grid;grid-template-columns:1fr 1fr;gap:4px 10px;font-size:12px;padding:4px 0}
.btk{grid-column:1/3;color:#E8B44A;font-size:11.5px;margin-bottom:2px}
.btv{color:#A9B3C1}
.btv b{color:#E6EAEF}
.vcard{background:#141821;border:1px solid #232833;border-radius:12px;padding:13px 15px 14px;margin-top:16px}
.vcard h2{font-size:15px;font-weight:600;color:#E6EAEF;letter-spacing:0;margin:0 0 11px;padding-bottom:9px;border-bottom:1px solid #232833}
.vcard h2 em{font-style:normal;color:%(dcol)s;margin-left:8px;font-size:12px}
/* 五条预测长短不一，固定五等分会把「题材延续（前 5 留几个）」挤成一字一行；改成自适应，宽度不够就自动折行 */
.vgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px}
@media(max-width:1100px){.vgrid{grid-template-columns:repeat(2,1fr)}}
.vitem{background:#171C24;border:1px solid #232833;border-left:3px solid #3A4250;border-radius:8px;padding:8px 10px}
.vitem.hit{border-left-color:#21b26b}
.vitem.miss{border-left-color:#e04a52}
.vk{font-size:11px;color:#7C8798}
.vp{font-size:11.5px;color:#A9B3C1;margin-top:2px}
.va{font-size:13.5px;font-weight:600;margin-top:1px;color:#E6EAEF}
.vn{font-size:11px;margin-top:1px}
.vitem.hit .vn{color:#3FD18B}
.vitem.miss .vn{color:#F0564F}
.hitb{color:#3FD18B}.missb{color:#F0564F}
.foot{margin-top:18px;font-size:11px;color:#7C8798;line-height:1.8;border-top:1px solid #232833;padding-top:10px}
.foot b{color:#A9B3C1}

/* ---- 手机端补丁（<=640px）---- */
@media(max-width:640px){
  .wrap>*{min-width:0}
  html,body{overflow-x:hidden;max-width:100%%}
  body{padding:14px 12px 34px}
  .top{gap:8px;padding-bottom:10px;flex-direction:column;align-items:flex-start}
  .top .kv{width:100%%;line-height:1.5}
  .top h1{font-size:15px}
  .top h1 b{font-size:17px}
  .kv{font-size:11.5px}
  .metrics{grid-template-columns:1fr 1fr}
  .vgrid{grid-template-columns:1fr 1fr}
  .btwrap{grid-template-columns:1fr;gap:10px}
  .trow{grid-template-columns:18px 72px 1fr 44px;gap:4px 6px;font-size:11.5px}
  .trow .tmeta{grid-column:2 / -1;font-size:11px;color:#8D97A6}
  .hug{grid-template-columns:1fr;gap:6px}
  .hrow{gap:3px 7px;font-size:11.5px}
  .hrow::before{content:"";flex:1 0 100%%;order:7;height:0}
  .hdist{order:8;padding-left:23px}
  .htag{order:9;margin-left:6px}
  table{display:block;overflow-x:auto;-webkit-overflow-scrolling:touch;max-width:100%%}
  table>thead,table>tbody{display:table;width:100%%;min-width:560px}
  table::before{content:"← 左右滑动看全部 →";display:block;font-size:10.5px;color:#8D97A6;padding:2px 0 6px;white-space:nowrap}
  table th,table td{white-space:nowrap}
  .card{padding:10px 10px 12px}
  .card h2{font-size:13px}
  .card h2 em{display:block;margin-left:0;margin-top:2px;font-size:11px;white-space:normal;line-height:1.5}
  .foot{font-size:10.5px;line-height:1.8;overflow-wrap:anywhere;word-break:break-word;white-space:normal;width:calc(100vw - 24px);max-width:calc(100vw - 24px)}
  .wrap,.wrap>*,body>.card{max-width:calc(100vw - 24px)}
  .card div,.card p{overflow-wrap:anywhere;word-break:break-word}
}
</style></head><body>

<div class="wrap">
<div>

  <div class="card">
    <h2>题材、主线与三层核心<em>题材后面是强度分与涨停家数；龙头＝题材内最高板 ｜ 趋势核心＝红盘多头 ｜ 容量核心＝成交额第一</em></h2>
    %(tl_main)s
    <table>
      <thead><tr><th style="width:150px;min-width:150px">题材 · 强度</th><th>龙头</th><th>趋势核心</th><th>容量核心</th></tr></thead>
      <tbody>%(trows)s</tbody>
    </table>
    %(tl_sub)s%(tl_loss)s
  </div>

</div>
</div>

<div class="foot">
  <b>口径说明</b>：①温度＝涨停密度 25%% ＋ 连板占比 20%% ＋ 封板率 15%% ＋ 上涨占比 15%% ＋ 量能 15%% ＋ 昨涨停接力 10%%，各因子按固定阈值归一化，与外部同类看板口径不同，不可直接比较。②题材为东财精确概念（剔除"昨日涨停""融资融券"等伪概念），一只票可归多个题材，故各题材涨停数之和大于全市场涨停数。③趋势核心要求今日红盘且未接近涨停，与龙头区分。④"距 5 日线"用前复权日 K 自算，与行情软件可能有个位数偏差。<br>
  <b>数据源</b>：涨停池／炸板池＝东财 push2ex；概念归属＝东财 F10 所属板块；个股行情＝腾讯行情；日 K＝新浪财经。生成时间 %(date)s 收盘后。
</div>
</body></html>
"""


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else '20261130'
    M = from_json(os.path.join(OUT, date, 'metrics.json'))
    out = render(M)
    f = os.path.join(OUT, date, 'board.html')
    with open(f, 'w', encoding='utf-8') as fh:
        fh.write(out)
    print('WROTE', f, len(out))


if __name__ == '__main__':
    main()

def verify_html(date):
    """「预测复盘」卡单独渲染（build_site 用之插在六步之后）。缺文件返回空串。"""
    fp = os.path.join(OUT, date, 'metrics.json')
    if not os.path.exists(fp):
        return ''
    try:
        v, a = build_verify(from_json(fp))
        return v + a
    except Exception as e:
        print('[verify] %s 渲染失败：%s' % (date, e))
        return ''
