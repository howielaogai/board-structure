# -*- coding: utf-8 -*-
"""STEP4 渲染盘面结构看板 HTML（单文件、离线可看）
用法: python step4_render.py 20261130
"""
import sys, os, json, html
from common import OUT, from_json

RED = '#f0483c'
GRN = '#21b26b'
GLD = '#B45309'   # 2026-12-04 浅底改色：原 #e8b44a 在白底上对比度不足，看盘标签发虚
DIM = '#8b95a5'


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

    rows_hug = []
    for i, h in enumerate(hug, 1):
        sc = '#f0483c' if h['state'] == '位置过热' else ('#f07a3c' if h['state'] == '位置偏热' else GLD)
        rows_hug.append(
            '<div class="hrow"><span class="hno">%d</span>'
            '<span class="hname">%s</span><span class="hcode">%s</span>'
            '<span class="hpct">%s</span>'
            '<span class="hlb">%s 板</span>'
            '<span class="hfund">封单 %.2f 亿</span>'
            '<span class="hdist">距 5 日线 %s%%</span>'
            '<span class="htag" style="color:%s;border-color:%s">%s</span></div>'
            % (i, html.escape(h['name']), h['code'], fmt_pct(h['pct']), h['lbc'],
               h['fund_yi'], fmt_num(h['dist5'], 1), sc, sc, h['state']))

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
        trows.append('<tr><td class="th">%s<br><span class="tsc2">%.1f 分</span></td>%s%s%s</tr>'
                     % (html.escape(p['theme']), p['score'], cell_ld(ld), cell_tr(tr), cell_cp(cp)))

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
    af = os.path.join(OUT, date, 'auction.json')
    auction_card = ''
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
            auction_card = (
                '<div class="card"><h2>%s<em style="color:%s">%s</em></h2>'
                '<div style="font-size:12.5px;line-height:1.85">'
                '<div>昨日涨停 %d 只，<b style="color:%s">竞价溢价中位数 %+.2f%%</b></div>'
                '<div>高开占比 <b>%.1f%%</b>　涨 2%% 以上 <b>%.1f%%</b>　低开 <b>%.1f%%</b></div>'
                '<div style="color:#6b7787;font-size:11.5px;margin-top:3px">判据：中位≥2%% 且 高开≥70%% 为开盘高热；取数 %s</div>'
                '<div style="margin-top:8px;font-size:11px;color:#6b7787">竞价最强</div>%s'
                '<div style="margin-top:6px;font-size:11px;color:#6b7787">竞价最弱</div>%s'
                '</div></div>' % (
                    ('竞价确认线' if A.get('session') == 'auction' else '收盘验证线（非竞价数据）'),
                    acol, A['verdict'], A['n'], acol, A['median'],
                    A['up_ratio'], A['up2_ratio'], A['down_ratio'],
                    A['ts'], tl, bl))
        except Exception:
            auction_card = ''
    if not auction_card:
        auction_card = (
            '<div class="card"><h2>次日验证线<em>明早 9:25 可直接判定对错</em></h2>'
            '<div style="font-size:12.5px;line-height:1.9;color:#b8c2d0">'
            '<div>&#183; <b>开盘高热</b>：昨日涨停股今日<b>竞价溢价中位数 ≥ 2%%</b> 且 <b>高开占比 ≥ 70%%</b></div>'
            '<div>&#183; <b>开盘分歧</b>：溢价中位数 0 至 2%%，高开占比 50 至 70%%</div>'
            '<div>&#183; <b>开盘走弱</b>：溢价中位数 &lt; 0，或高开占比 &lt; 50%%</div>'
            '<div style="margin-top:6px;color:#6b7787;font-size:11.5px">今日涨停 %d 家。明早 9:25 自动生成竞价确认页，点上方的「竞价确认线」即可查看。</div>'
            '</div></div>' % (M['market']['n_zt'],))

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
/* 🚨 2026-12-04 全站统一浅色：原来 body 是 #0c0e12 深底，
   上面新做的「我的两只 / 抓妖 / 六步 / 带队 / 资金段」都是白卡，
   页面就成了「深底上一叠白卡」，翻到下半页（复盘与数据）又变回深色块，
   前后两套皮。现在整页浅底，卡片统一白底 + 1px #E3E5EA + 12px 圆角，
   与 .mn/.ya/.sx/.ld/.sd 完全同规格。深色只保留导航条和「今日读盘」状态条。 */
body{background:#F1F3F6;color:#1A1D24;font:14px/1.6 "Microsoft YaHei",system-ui,-apple-system,sans-serif;padding:18px 22px 40px}
.top{display:flex;align-items:baseline;gap:16px;flex-wrap:wrap;padding:0 0 11px 11px;margin:6px 0 14px;border-bottom:1px solid #DFE3EA;border-left:3px solid #F07A3C}
.top h1{font-size:16px;font-weight:600;letter-spacing:0;color:#1A1D24}
.top h1 b{color:%(bcol)s;font-size:19px}
.kv{font-size:12.5px;color:#7C8494}
.kv b{color:#1A1D24;font-weight:600}
.wrap{display:grid;grid-template-columns:minmax(360px,38%%) 1fr;gap:16px;margin-top:14px}
@media(max-width:1100px){.wrap{grid-template-columns:1fr}}
.card{background:#fff;border:1px solid #E3E5EA;border-radius:12px;padding:13px 15px 14px;margin-bottom:16px}
.card h2{font-size:15px;font-weight:600;color:#1A1D24;letter-spacing:0;margin:0 0 11px;padding-bottom:9px;border-bottom:1px solid #EEF0F4}
.card h2 em{font-style:normal;color:%(dcol)s;margin-left:8px;font-size:12px}
.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.m{background:#F7F8FA;border:1px solid #EEF0F4;border-radius:8px;padding:8px 10px}
.m .k{font-size:11.5px;color:#8A909C}
.m .v{font-size:16px;font-weight:600;margin-top:1px;color:#1A1D24}
.m .s{font-size:11px;color:#8A909C}
.trow{display:grid;grid-template-columns:22px 92px 1fr 56px;gap:6px;align-items:center;padding:5px 0;border-bottom:1px dashed #EEF0F4;font-size:12.5px}
.trow:last-child{border:0}
.tno{color:#A0A6B2;text-align:center}
.tname{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#1A1D24}
.tbar{height:6px;background:#EDEFF3;border-radius:3px;overflow:hidden}
.tbar i{display:block;height:100%%;background:linear-gradient(90deg,#f07a3c,#f0483c)}
.tsc{text-align:right;color:#B45309;font-weight:600}
.tmeta{grid-column:2/5;font-size:11px;color:#8A909C;margin-top:-3px}
.hrow{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px dashed #EEF0F4;font-size:12.5px;flex-wrap:wrap}
.hrow:last-child{border:0}
.hno{width:16px;color:#A0A6B2;text-align:center}
.hname{font-weight:600;min-width:60px;color:#1A1D24}
.hcode{color:#8A909C;font-size:11.5px;font-variant-numeric:tabular-nums}
.hpct{min-width:56px;font-variant-numeric:tabular-nums}
.hlb{color:#B45309;font-size:11.5px}
.hfund{color:#5A6270;font-size:11.5px}
.hdist{color:#7C8494;font-size:11.5px}
.htag{margin-left:auto;font-size:11px;border:1px solid;border-radius:4px;padding:1px 6px;background:#FDF7EE}
table{width:100%%;border-collapse:collapse;font-size:12.5px}
th{text-align:left;font-weight:600;color:#8A909C;font-size:11.5px;padding:0 8px 8px;border-bottom:1px solid #E3E5EA}
td{padding:10px 8px;border-bottom:1px solid #F0F2F5;vertical-align:top;line-height:1.5}
td.th{font-weight:600;color:#B45309;width:82px;white-space:nowrap}
.tsc2{font-size:11px;color:#8A909C;font-weight:400}
.cd{color:#A0A6B2;font-size:11px;font-variant-numeric:tabular-nums}
.mini{font-size:11.5px;color:#5A6270}
.note{font-size:11px;color:#8A909C}
.dim{color:#B0B6C0}
.btwrap{display:grid;grid-template-columns:1fr 1fr;gap:0 18px}
.bt{display:grid;grid-template-columns:1fr 1fr;gap:4px 10px;font-size:12px;padding:4px 0}
.btk{grid-column:1/3;color:#B45309;font-size:11.5px;margin-bottom:2px}
.btv{color:#5A6270}
.btv b{color:#1A1D24}
.vcard{background:#fff;border:1px solid #E3E5EA;border-radius:12px;padding:13px 15px 14px;margin-top:16px}
.vcard h2{font-size:15px;font-weight:600;color:#1A1D24;letter-spacing:0;margin:0 0 11px;padding-bottom:9px;border-bottom:1px solid #EEF0F4}
.vcard h2 em{font-style:normal;color:%(dcol)s;margin-left:8px;font-size:12px}
.vgrid{display:grid;grid-template-columns:repeat(5,1fr);gap:8px}
@media(max-width:1100px){.vgrid{grid-template-columns:repeat(2,1fr)}}
.vitem{background:#F7F8FA;border:1px solid #EEF0F4;border-left:3px solid #D6DAE2;border-radius:8px;padding:8px 10px}
.vitem.hit{border-left-color:#21b26b}
.vitem.miss{border-left-color:#e04a52}
.vk{font-size:11px;color:#8A909C}
.vp{font-size:11.5px;color:#5A6270;margin-top:2px}
.va{font-size:13.5px;font-weight:600;margin-top:1px;color:#1A1D24}
.vn{font-size:11px;margin-top:1px}
.vitem.hit .vn{color:#1B8F55}
.vitem.miss .vn{color:#C93B42}
.hitb{color:#1B8F55}.missb{color:#C93B42}
.foot{margin-top:18px;font-size:11px;color:#8A909C;line-height:1.8;border-top:1px solid #E3E5EA;padding-top:10px}
.foot b{color:#5A6270}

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
  .trow .tmeta{grid-column:2 / -1;font-size:11px;color:#8b96a5}
  .hug{grid-template-columns:1fr;gap:6px}
  .hrow{gap:3px 7px;font-size:11.5px}
  .hrow::before{content:"";flex:1 0 100%%;order:7;height:0}
  .hdist{order:8;padding-left:23px}
  .htag{order:9;margin-left:6px}
  table{display:block;overflow-x:auto;-webkit-overflow-scrolling:touch;max-width:100%%}
  table>thead,table>tbody{display:table;width:100%%;min-width:560px}
  table::before{content:"← 左右滑动看全部 →";display:block;font-size:10.5px;color:#6b7787;padding:2px 0 6px;white-space:nowrap}
  table th,table td{white-space:nowrap}
  .card{padding:10px 10px 12px}
  .card h2{font-size:13px}
  .card h2 em{display:block;margin-left:0;margin-top:2px;font-size:11px;white-space:normal;line-height:1.5}
  .foot{font-size:10.5px;line-height:1.8;overflow-wrap:anywhere;word-break:break-word;white-space:normal;width:calc(100vw - 24px);max-width:calc(100vw - 24px)}
  .wrap,.wrap>*,body>.card{max-width:calc(100vw - 24px)}
  .card div,.card p{overflow-wrap:anywhere;word-break:break-word}
}
</style></head><body>

<div class="top">
  <h1>%(date)s 盘面结构 · 温度 <b>%(temp)s</b>/100 <span style="color:%(bcol)s;font-size:14px">%(band)s</span></h1>
  <span class="kv">较昨日涨停 <b style="color:#21b26b">%(zt_chg)s</b></span>
  <span class="kv">取数 <b>15:00 收盘</b></span>
  <span class="kv">判定 <b style="color:%(dcol)s">%(direction)s</b></span>
</div>
%(verify_card)s
<div class="wrap">
<div>

  <div class="card">
    <h2>盘面结构<em>短线接力占优</em></h2>
    <div class="metrics">
      <div class="m"><div class="k">涨停 / 炸板</div><div class="v">%(zt)d <span style="font-size:12px;color:%(DIM)s">/ %(zb)d</span></div><div class="s">炸板率 %(zbrate).1f%%</div></div>
      <div class="m"><div class="k">连板家数</div><div class="v">%(lb)d</div><div class="s">最高 %(maxlb)d 板 · 占比 %(lbratio).1f%%</div></div>
      <div class="m"><div class="k">上涨家数</div><div class="v">%(adv).1f%%</div><div class="s">%(up)d / %(ntot)d</div></div>
      <div class="m"><div class="k">两市成交</div><div class="v">%(amt)d 亿</div><div class="s">昨涨停均幅 %(relay_avg)+.2f%%</div></div>
      <div class="m"><div class="k">连板晋级率</div><div class="v">%(promote).1f%%</div><div class="s">今日连板 / 昨日涨停</div></div>
      <div class="m"><div class="k">昨涨停表现</div><div class="v">%(relay_avg)+.2f%%</div><div class="s">上涨占比 %(relay_win).1f%% · %(relay_n)d 只</div></div>
    </div>
  </div>

  <div class="card">
    <h2>题材强度<em>按封板数·高度·连板占比·封单合成</em></h2>
    %(rows_theme)s
  </div>

  <div class="card">
    <h2>抱团票<em>封单额前列 · 距 5 日线判位置</em></h2>
    %(rows_hug)s
  </div>

</div>

<div>
  <div class="card">
    <h2>核心个股三层<em>龙头 = 题材内最高板 ｜ 趋势核心 = 红盘多头 ｜ 容量核心 = 成交额第一</em></h2>
    <table>
      <thead><tr><th style="width:82px">题材</th><th>龙头</th><th>趋势核心</th><th>容量核心</th></tr></thead>
      <tbody>%(trows)s</tbody>
    </table>
  </div>

  %(auction_card)s

  <div class="card">
    <h2>历史同状态回测<em>涨停数落在 %(band_lo)d 至 %(band_hi)d 家的日子，次日发生了什么</em></h2>
    <div class="btwrap">%(bt_3y)s%(bt_all)s</div>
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
