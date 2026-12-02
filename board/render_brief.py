# -*- coding: utf-8 -*-
"""把 parse_sanping.py 产出的 JSON 渲染成看板顶部的「今日结论」区块。

用法：from render_brief import brief_html; html = brief_html(json_dict)
"""
import html as H
import re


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
 padding:5px 8px;border-bottom:1px solid var(--bd);white-space:nowrap;
 background:rgba(255,255,255,.035)}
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
/* 三时段状态条：已产出＝橙边实心，未产出＝灰边空心 */
.brief .hbs{display:flex;gap:7px;flex-wrap:wrap;margin:0 0 11px}
.brief .hb{font-size:11.5px;padding:3px 10px;border-radius:11px;border:1px solid var(--bd);
 color:#6c7688;background:#10141c;white-space:nowrap}
.brief .hb.on{color:#f3d3bf;border-color:rgba(240,122,60,.5);background:rgba(240,122,60,.12)}
/* 键值行（市场快照等），窄屏也不会挤成两行 */
.brief .kvr{display:flex;gap:9px;padding:5px 0;border-bottom:1px solid #1c212b;
 align-items:flex-start;font-size:12.8px}
.brief .kvr:last-child{border-bottom:0}
.brief .kvr .k{flex:0 0 78px;color:var(--mu);font-size:12px;white-space:nowrap}
.brief .kvr .v{flex:1;min-width:0;overflow-wrap:anywhere}
.brief .bnote{font-size:11.8px;color:#d8c19a;background:rgba(224,163,62,.1);
 border:1px solid rgba(224,163,62,.35);border-radius:7px;padding:7px 11px;margin:0 0 10px;
 line-height:1.55}
.brief .bnote b{color:#f0c987}
/* 长文本项：两行布局，手机不横滑也不会被裁 */
.brief .elist{margin:2px 0 0}
.brief .eitem{padding:7px 0;border-bottom:1px solid #1c212b}
.brief .eitem:last-child{border-bottom:0}
.brief .e1{display:flex;gap:8px;flex-wrap:wrap;align-items:baseline;font-size:12.8px}
.brief .e1 b{color:#fff;font-weight:600}
.brief .e2{color:#b9c2cf;font-size:12px;margin-top:3px;line-height:1.62;
 overflow-wrap:anywhere}
.brief .p12{margin-left:auto;font-variant-numeric:tabular-nums;color:#dfe4ea;
 font-size:12.5px;white-space:nowrap}
.brief .tw{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:0}
.brief .tw::-webkit-scrollbar{height:4px}
.brief .tw::-webkit-scrollbar-thumb{background:#2b3140;border-radius:2px}
.brief .swipe{display:none}
.brief .swhint{font-size:10.5px;color:#6b7787;padding:3px 0 0;text-align:right}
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
.brief .clx{flex:1;min-width:0;color:#c9d1dd;word-break:break-word;
 white-space:normal;overflow-wrap:anywhere}
.brief .cf{color:#6c7688;font-size:11px;margin-left:6px;font-weight:400;letter-spacing:0}
/* 块一：事件埋伏布局窗口（弹性行，不依赖表格宽度计算，窄屏不会错位/被裁） */
.brief .wlist{margin:2px 0 0}
.brief .wrow{display:flex;gap:10px;align-items:flex-start;position:relative;
 padding:7px 0 7px 10px;border-bottom:1px solid #1c212b}
.brief .wrow:last-child{border-bottom:0}
.brief .wrow::before{content:"";position:absolute;left:0;top:9px;bottom:9px;
 width:2.5px;border-radius:2px;background:#3d4553}
.brief .w-over::before{background:#6c7688}
.brief .w-due::before{background:#e0a33e}
.brief .w-open::before{background:#5f9ee0}
.brief .wl{flex:1 1 auto;min-width:0}
.brief .wh{font-size:12.8px;color:#e8edf5;line-height:1.5;overflow-wrap:anywhere}
.brief .wh b{color:#fff;font-weight:600}
.brief .ww{font-size:11.5px;color:#8b95a7;margin-top:2px;line-height:1.5;overflow-wrap:anywhere}
.brief .wr{flex:0 0 92px;text-align:right}
.brief .wd{font-size:12px;color:#c8d0dc;font-variant-numeric:tabular-nums;white-space:nowrap}
.brief .wa{font-size:11.5px;margin-top:2px;line-height:1.4}
/* 块二：事件催化相关情绪个股 */
.brief .elist{margin:2px 0 0}
.brief .erow{padding:6px 0;border-bottom:1px solid #1c212b}
.brief .erow:last-child{border-bottom:0}
.brief .etop{display:flex;justify-content:space-between;gap:10px;align-items:baseline}
.brief .enm{flex:1 1 auto;min-width:0;font-size:12.8px;overflow-wrap:anywhere}
.brief .enm b{color:#fff;font-weight:600}
.brief .epct{flex:0 0 auto;white-space:nowrap;font-variant-numeric:tabular-nums;
 font-size:12.5px}
.brief .evd{font-size:11.5px;margin-top:2px;line-height:1.45;overflow-wrap:anywhere}
.brief .grp{margin:0 0 9px}
.brief .grp:last-child{margin-bottom:0}
.brief .gh{font-size:12px;color:#c8d0dc;margin:0 0 4px;padding-left:2px}
.brief .gh b{color:#fff}
.brief .note.nh{border-left:2px solid #f07a3c;padding-left:7px;margin-top:6px;
 display:block;color:#c9d1dd}
.brief .note.nh b{color:#fff}
.brief tr.w-over td:first-child{box-shadow:inset 3px 0 0 #6c7688}
.brief tr.w-due td:first-child{box-shadow:inset 3px 0 0 #e0a33e}
.brief tr.w-open td:first-child{box-shadow:inset 3px 0 0 #5f9ee0}
@media(max-width:640px){
 .brief{font-size:13px}
 .brief .card{padding:10px 11px}
 .brief .ct{flex-wrap:wrap;align-items:flex-start;line-height:1.5}
 .brief .ct .sm{flex:1 1 100%;margin-left:10px;font-size:11px}
 .brief .tone .big{font-size:15.5px;padding:4px 9px;line-height:1.45}
 .brief table{font-size:12px;min-width:440px;
  /* 主看板那条全局规则（table{display:block} + thead/tbody 各自 display:table）
     会让表头和表体各算一套列宽，表头就此错位；这里按整表单列宽改回来 */
  display:table;overflow:visible;max-width:100%}
 .brief table>thead{display:table-header-group;min-width:0}
 .brief table>tbody{display:table-row-group;min-width:0}
 .brief table::before{content:none;display:none}
 .brief table th,.brief table td{white-space:normal;word-break:break-word}
 .brief table .num{white-space:nowrap}
 .brief table.fx{table-layout:fixed}
 .brief table th,.brief table td{padding:5px 6px}
 .brief .swipe{display:none}
.brief .swhint{font-size:10.5px;color:#6b7787;padding:3px 0 0;text-align:right}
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


def tbl(head, rows, cols=None):
    """统一表格出口。cols 给列宽（如 ['36%','72px']），表头带底色，
    列宽显式声明后表头与数据不会再各走一套宽度。"""
    cg = ''
    if cols:
        cg = '<colgroup>%s</colgroup>' % ''.join('<col style="width:%s">' % c for c in cols)
    return ('<table class="fx">%s<thead><tr>%s</tr></thead><tbody>%s</tbody></table>'
            % (cg, ''.join('<th>%s</th>' % h for h in head), ''.join(rows)))


def _split_cat(sc):
    """'航空装备｜12-07 航展' → ('航空装备', '12-07', '航展')
    没有日期的那种（'自动化设备｜无直接催化'）日期返回空串，不硬编。"""
    m = re.match(r'^(.*?)｜\s*(\d{2}-\d{2})?\s*(.*)$', sc or '')
    if not m:
        return ((sc or '').strip(), '', '')
    return (m.group(1).strip(), m.group(2) or '', m.group(3).strip())


def block_windows(wins, ev):
    """块一：事件埋伏布局窗口 —— 回答「什么时候下手、现在还能不能下手」"""
    if not wins:
        return ''
    # 每个事件关联几只票：优先按事件日对，其次按事件名出现在板块串里
    cnt = {}
    names = {}
    for e in (ev or []):
        sec, day, evname = _split_cat(e.get('sectorCat'))
        cnt[day] = cnt.get(day, 0) + 1
        if day:
            names.setdefault(day, sec)
    rows = []
    for w in wins:
        day = w.get('date') or ''
        tn = esc(w.get('tn') or '')
        # T−N 上色：已过窗/兑现 → 灰或绿，窗内 → 可埋伏
        win_txt = esc(w.get('window') or '')
        act = esc(w.get('action') or '')
        if '已过' in (w.get('window') or ''):
            act_html = '<span class="v-flat">%s</span>' % (act or '只卖不买')
            state = 'over'
        elif '兑现' in (w.get('window') or '') or w.get('tn') == 'T−0':
            act_html = '<span class="v-mid">%s</span>' % (act or '只登记')
            state = 'due'
        else:
            act_html = '<span class="v-ok">%s</span>' % (act or '窗内可埋伏')
            state = 'open'
        n = cnt.get(day, 0)
        rel = ('<span class="cf">%d 只</span>' % n) if n else ''
        sec = names.get(day, '')
        ev_txt = '<b>%s</b>%s%s' % (esc(w.get('event')),
                                    ('<span class="cf">%s</span>' % esc(sec)) if sec else '',
                                    rel)
        rows.append('<div class="wrow w-%s"><div class="wl">'
                    '<div class="wh">%s</div><div class="ww">%s</div></div>'
                    '<div class="wr"><div class="wd">%s<span class="cf">%s</span></div>'
                    '<div class="wa">%s</div></div></div>'
                    % (state, ev_txt, win_txt, esc(day), tn, act_html))
    return '<div class="wlist">%s</div>' % ''.join(rows)


def block_event_groups(ev):
    """块二：事件催化相关情绪个股 —— 按事件分组，每只票跟在自己的事件下面"""
    if not ev:
        return ''
    groups = []
    idx = {}
    for e in ev:
        cat = e.get('sectorCat') or ''
        key = cat
        if key not in idx:
            idx[key] = len(groups)
            groups.append((cat, []))
        groups[idx[key]][1].append(e)
    out = []
    for cat, items in groups:
        sec, day, evname = _split_cat(cat)
        head = '<b>%s</b>' % esc(evname or cat)
        tail = ' '.join(x for x in [
            ('<span class="cf">%s</span>' % esc(sec)) if sec else '',
            ('<span class="cf">%s</span>' % esc(day)) if day else '',
            '<span class="cf">%d 只</span>' % len(items),
        ] if x)
        rows = []
        for e in items:
            rows.append('<div class="erow">'
                        '<div class="etop"><span class="enm"><b>%s</b> %s</span>'
                        '<span class="epct %s">%s</span></div>'
                        '<div class="evd %s">%s</div></div>'
                        % (esc(e['code']), esc(e['name']),
                           pct_color(e.get('close')), esc(e.get('close')),
                           cls_verdict(e.get('verdict')), esc(e.get('verdict'))))
        out.append('<div class="grp"><div class="gh">%s %s</div>'
                   '<div class="elist">%s</div></div>'
                   % (head, tail, ''.join(rows)))
    return ''.join(out)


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


def row_cls(items, n=None):
    """财联社电报列表。正文一律全文输出（n 仅作兼容保留），
    超长由 CSS 折三行、点一下展全，避免「…」把关键处截掉。"""
    if not items:
        return ''
    out = []
    for it in items:
        lv = it.get('level') or 'C'
        cls, tag = LV_STYLE.get(lv, ('lvC', 'C'))
        sec = (it.get('sectors') or [''])[0]
        txt = (it.get('text') or '').replace('\n', ' ').strip()
        long = len(txt) > 60
        out.append(
            '<div class="cli"><span class="clt">%s</span>'
            '<span class="cllv %s">%s</span>'
            '%s<span class="clx%s"%s>%s</span></div>'
            % (esc(it.get('time')), cls, tag,
               '<span class="clsec">%s</span>' % esc(sec) if sec else '',
               ' more' if long else '',
               ' title="全文"',
               esc(txt)))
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
            txt = (it.get('text') or '').replace('\n', ' ').strip()
            out += ('<div class="note nh"><b>%s</b> '
                    '<span class="clt">%s</span><span class="cllv %s">%s</span>'
                    '<span class="clx more" title="点一下展开全文">%s</span></div>'
                    % (esc(nm), esc(it.get('time')), lvc, lvt, esc(txt)))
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
    return ('<div class="sub">消息面 · %s A/B 级 %d 条 / 当日 %d 条 · 抓取 %s'
            '<span class="cf">　正文原文照录，未做改写</span></div>%s'
            % (esc(name), len(c.get('important') or []), total, esc(at), row_cls(imp)))


def hour_bar(d):
    """三时段状态条：哪个时段的内容已经进页面，一眼可见。"""
    have = {'pre': 'pre' in d, 'mid': 'mid' in d, 'post': 'post' in d}
    items = [('盘前', '05:30 晨报', 'pre'),
             ('盘中', '11:15 提示', 'mid'),
             ('盘后', '18:00 复盘', 'post')]
    out = []
    for name, t, k in items:
        on = have[k]
        out.append('<span class="hb%s">%s · %s</span>'
                   % (' on' if on else '', esc(name), esc(t if on else '待生成')))
    return '<div class="hbs">%s</div>' % ''.join(out)


def row_picks_lines(picks):
    """候选卡两行版：手机上不横滑、不裁列。盘前卡用这个，盘后仍用表格。"""
    if not picks:
        return '<div class="note">今日无候选</div>'
    out = ['<div class="elist">']
    for p in picks:
        out.append(
            '<div class="eitem"><div class="e1"><b>%s %s</b>'
            '<span class="p12">%s</span></div>'
            '<div class="e2">%s<span class="cf">　%s</span></div></div>'
            % (esc(p.get('code')), esc(p.get('name')), esc(p.get('p1p2')),
               esc(p.get('sectorCat')), esc(p.get('level'))))
    out.append('</div>')
    return ''.join(out)


def card_pre(pre):
    """盘前卡（晨报 05:30）：今日基调、双勾选、昨日复核、候选卡、隔夜发现"""
    if not pre:
        return ''
    o = pre.get('outlook') or {}
    chips = []
    if o.get('range'):
        chips.append('<span class="chip">创指区间 <b>%s</b></span>' % esc(o['range']))
    if o.get('confidence'):
        chips.append('<span class="chip">置信度 <b>%s</b></span>' % esc(o['confidence']))

    body = ('<div class="tone"><span class="big">%s</span></div><div class="chips">%s</div>'
            % (esc(o.get('tone') or '未取到'), ''.join(chips)))

    fl = pre.get('flags') or []
    if fl:
        body += '<div class="sub">置顶双勾选 · 见底锚是否成立</div>'
        body += ''.join('<div class="kvr"><span class="k">%s</span>'
                        '<span class="v" style="text-align:right;font-size:15px">%s</span></div>'
                        % (esc(f.get('item')), esc(f.get('state'))) for f in fl)

    rv = pre.get('reviewPrev') or []
    if rv:
        body += '<div class="sub">昨日预测复核 · 维持／下修／作废</div><div class="elist">'
        for r in rv:
            body += ('<div class="eitem"><div class="e1"><b>%s</b>'
                     '<span class="evd %s">%s</span></div>'
                     '<div class="e2">%s</div></div>'
                     % (esc(r.get('forecast')), cls_verdict(r.get('verdict')),
                        esc(r.get('verdict')), esc(r.get('actual'))))
        body += '</div>'

    pks = pre.get('picks') or []
    if pks:
        body += ('<div class="sub">今日候选卡 · %d 只</div>%s'
                 % (len(pks), row_picks_lines(pks)))

    ov = pre.get('overnight') or []
    if ov:
        body += ('<div class="sub">隔夜发现</div>'
                 + ''.join('<div class="note">%s</div>' % esc(x) for x in ov))

    return ('<div class="card"><div class="ct">盘前 · 晨报 05:30'
            '<span class="sm">开盘前定的规矩，全天不因盘中拉抬而改</span></div>%s</div>' % body)


def card_mid(mid):
    """盘中卡（11:15）：市场快照、下午动作推演、盘中新发"""
    if not mid:
        return ''
    body = ''
    sn = mid.get('snapshot') or []
    if sn:
        body += '<div class="sub">市场快照 · 11:15 现核</div>'
        body += ''.join('<div class="kvr"><span class="k">%s</span><span class="v">%s</span></div>'
                        % (esc(i.get('k')), esc(i.get('v'))) for i in sn)

    nm = mid.get('newMid') or []
    if nm:
        body += '<div class="sub">盘中新发 · 只登记不参与</div>'
        body += ''.join('<div class="kvr"><span class="k">%s</span><span class="v">%s</span></div>'
                        % (esc(i.get('kind')), esc(i.get('content'))) for i in nm)

    ac = mid.get('actions') or []
    if ac:
        body += '<div class="sub">下午可触发 · 全部未授权，只列不执行</div><div class="elist">'
        for a in ac:
            body += ('<div class="eitem"><div class="e1"><b>%s</b>'
                     '<span class="cf">%s</span></div>'
                     '<div class="e2">%s</div></div>'
                     % (esc(a.get('name')), esc(a.get('event')), esc(a.get('action'))))
        body += '</div>'

    if mid.get('notes'):
        body += ''.join('<div class="note">%s</div>' % esc(x) for x in mid['notes'][:3])

    return ('<div class="card"><div class="ct">盘中 · 11:15 提示'
            '<span class="sm">只监控前两环兑现，不重新推荐、不开新票</span></div>%s</div>' % body)


def brief_html(d, cls=None, board_day=None):
    """d = parse_sanping 输出；board_day = 下方盘面结构所属交易日（YYYYMMDD）"""
    if not d:
        return ''
    p = d.get('post') or {}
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
        '<span class="bt">云端三屏</span>'
        '<span class="bs">盘前／盘中／盘后分区，与下方盘面结构同源核对</span></div>'
        % (esc(d.get('md')), esc(d.get('weekday'))))

    # 三时段状态条 + 盘前卡 + 盘中卡（有什么显示什么，不等盘后）
    parts.append(hour_bar(d))
    if board_day and board_day != (d.get('date') or '').replace('-', ''):
        parts.append(
            '<div class="bnote">上面是 <b>%s</b> 的盘前三屏与盘中提示；'
            '下方盘面结构仍是 <b>%s-%s</b> 收盘数据，今日收盘看板 15:10 更新。</div>'
            % (esc(d.get('date')), esc(board_day[4:6]), esc(board_day[6:])))
    parts.append(card_pre(d.get('pre')))
    parts.append(card_mid(d.get('mid')))
    if p:
        parts.append('<div class="bh" style="margin:4px 0 9px"><h2 style="font-size:15px">'
                     '盘后复盘 · 18:00</h2><span class="bs">今日结算＋明日候选</span></div>')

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
    if p:
        parts.append('<div class="card"><div class="ct">明日基调与三档剧本<span class="sm">'
                     '三条触发明日收盘逐条可验</span></div>'
                     '<div class="tone"><span class="big">%s</span></div>'
                     '<div class="chips">%s</div>%s</div>'
                     % (tone, ''.join(chips), row_scenarios(p.get('scenarios'))))

    # 2. 持仓（顺带挂出当日与持仓相关的消息，消息源＝财联社）
    news_html = row_news(hits, p.get('holdings') or [])
    if cls and not news_html and p:
        news_html = ('<div class="note" style="margin-top:6px">消息面：当日快讯中'
                     '没有与持仓直接相关的条目。</div>')
    if p:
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

    # 6. 消息面 · 事件跟踪（折叠）
    #    ① 事件埋伏布局窗口（什么时候下手）  ② 事件催化相关情绪个股（谁在里面）
    #    ③ 消息面＝财联社，只作为消息来源出现，不单独占板块
    cls_html = cls_block(cls) if cls else ''
    wins = p.get('eventWindows') or []
    if not wins:
        # 兜底：老数据里没有结构化窗口，就从那段「事件日＋T−N」文字现场拆
        try:
            from parse_sanping import parse_windows
            wins = parse_windows(p.get('eventNotes') or [])
        except Exception:
            wins = []
    evs = p.get('events') or []
    if evs or wins or cls_html:
        inner = ''
        cnt = []
        if wins:
            inner += ('<div class="sub">① 事件埋伏布局窗口 · 何时下手、现在还能不能下手</div>%s'
                      % block_windows(wins, evs))
            nxt = [w for w in wins if '已过' not in (w.get('window') or '')
                   and w.get('tn') != 'T−0']
            if nxt:
                w0 = nxt[0]
                inner += ('<div class="note">最近一个可埋伏窗口：<b>%s</b>　%s　%s'
                          '<span class="cf">（%s · %s）</span></div>'
                          % (esc(w0.get('event')), esc(w0.get('date')),
                             esc(w0.get('window')), esc(w0.get('tn')),
                             esc(w0.get('etype'))))
            cnt.append('窗口 %d 个' % len(wins))
        if evs:
            inner += ('<div class="sub">② 事件催化相关情绪个股 · 按事件分组逐只核对（%d 只）</div>%s'
                      % (len(evs), block_event_groups(evs)))
            cnt.append('点名 %d 只' % len(evs))
        if evs:
            rest = [n for n in (p.get('eventNotes') or [])[1:]]
            if rest:
                inner += ''.join('<div class="note">%s</div>' % esc(n)
                                 for n in rest[:3])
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

    # 8. 盘中速记已在「盘中 · 11:15 提示」卡里分区展示，此处不再重复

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
    out = out.replace('<table class="fx">', '<div class="tw"><table class="fx">').replace(
        '<table>', '<div class="tw"><table>')
    out = out.replace('</table>', '</table></div>')
    return out
