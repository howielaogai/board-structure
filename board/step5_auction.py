# -*- coding: utf-8 -*-
"""第五步：竞价确认线（次日 9:25 集合竞价结束后自动判定）

判据（沿用原图口径）：
  中位数 >= 2% 且 高开占比 >= 70%  -> 确认开盘高热
  中位数 >= 0% 且 高开占比 >= 50%  -> 开盘平稳
  其余                              -> 开盘走弱

用法：
  python step5_auction.py 20261130                          # 当日
  python step5_auction.py 20261130 --date 20261201          # 明早跑，写入 12-01
说明：独立模块，不触碰云端晨报/盘中/盘后三个定时任务。
"""
import sys, os, json, statistics, time, html, datetime
from common import http_get, CACHE, OUT, to_json, from_json, exists

BASE = os.path.dirname(os.path.abspath(__file__))


def tencent_batch(codes, chunk=50):
    """批量取腾讯行情：返回 {code: (name, latest, prev_close, open)}"""
    out = {}
    for i in range(0, len(codes), chunk):
        part = codes[i:i + chunk]
        qs = []
        for c in part:
            c = str(c).zfill(6)
            if c[0] == '6':
                qs.append('sh' + c)
            elif c.startswith('92') or c[0] in ('8', '4'):
                qs.append('bj' + c)
            else:
                qs.append('sz' + c)
        url = 'http://qt.gtimg.cn/q=' + ','.join(qs)
        try:
            txt = http_get(url, timeout=15, encoding='gbk')
        except Exception:
            continue
        for line in txt.split(';'):
            if '~' not in line:
                continue
            p = line.split('~')
            if len(p) < 6:
                continue
            code = (p[2] or '').strip()
            try:
                name = p[1]
                last = float(p[3]) if p[3] else 0.0
                prev = float(p[4]) if p[4] else 0.0
                opn = float(p[5]) if p[5] else 0.0
            except Exception:
                continue
            if not code or prev <= 0:
                continue
            out[code] = (name, last, prev, opn)
        time.sleep(0.12)
    return out


def bucket(g):
    if g < 0:
        return '低开'
    if g < 2:
        return '0 至 2%'
    if g < 5:
        return '2 至 5%'
    if g < 9:
        return '5 至 9%'
    return '9% 以上'


BUCKETS = ['低开', '0 至 2%', '2 至 5%', '5 至 9%', '9% 以上']


def render_html(res, pred_m):
    gaps = [r['gap'] for r in res['rows']]
    cnt = {b: 0 for b in BUCKETS}
    for g in gaps:
        cnt[bucket(g)] += 1
    mx = max(cnt.values()) or 1
    bars = ''.join(
        '<div class="bwrap"><div class="bnum">%d</div>'
        '<div class="bbar">%s</div>'
        '<div class="blab">%s</div></div>'
        % (cnt[b], ('<i style="height:%.0f%%;background:%s"></i>' % (
            cnt[b] / mx * 100,
            '#21b26b' if b == '低开' else ('#e8a33d' if b == '0 至 2%' else '#e04a52')))
            if cnt[b] else '',
           b) for b in BUCKETS)
    bars = bars.replace('___', '%')

    def cell(t, bold=False):
        if not t:
            return ''
        return ('<b style="min-width:64px;display:inline-block">%s</b>'
                '<span style="color:#7C8798;font-size:11.5px;margin-left:2px">%s</span>'
                '<span style="color:%s;font-weight:600;margin-left:8px">%+.2f%%</span>'
                '<span style="color:#E8B44A;font-size:11.5px;margin-left:8px">%s板</span>'
                % (html.escape(t['name']), t['code'],
                   '#e04a52' if t['gap'] >= 0 else '#21b26b', t['gap'], t['lbc']))

    tops = res['rows'][:5]
    bots = res['rows'][-5:][::-1]
    pairs = ''.join('<tr><td>%s</td><td>%s</td></tr>'
                    % (cell(tops[i] if i < len(tops) else None),
                       cell(bots[i] if i < len(bots) else None))
                    for i in range(5))

    col = {'hot': '#e04a52', 'flat': '#e8a33d', 'weak': '#21b26b'}[res['level']]

    predbox = ''
    if pred_m:
        # 🚨 2026-12-08：与 step6_verify / 六步·次日推演共用 pred.json（六因子近邻），
        #    竞价页这里原来读 backtest 档位中位，三处数字会打架，已统一。
        P = pred_m.get('pred') or {}
        nz = P.get('next_zt') or {}
        mid = nz.get('p50')
        sh = P.get('shrink_p')
        if mid is None:
            bt = (pred_m.get('backtest') or {}).get('recent3y') or {}
            mid = bt.get('next_zt_median')
            sh = bt.get('shrink_ratio')
        if mid:
            lo, hi = nz.get('p15'), nz.get('p85')
            rng = ('%d 至 %d 家' % (lo, hi)) if lo and hi else '—'
            predbox = (
                '<div class="card"><h2>昨日看板给出的预测<em>收盘后验收</em></h2>'
                '<div class="pg">'
                '<div class="p"><div class="pk">次日涨停家数</div><div class="pv">中位 %d 家</div></div>'
                '<div class="p"><div class="pk">近邻区间</div><div class="pv">%s</div></div>'
                '<div class="p"><div class="pk">缩水概率</div><div class="pv">%.1f%%</div></div>'
                '<div class="p"><div class="pk">今日涨停基数</div><div class="pv">%d 家</div></div>'
                '</div>'
                '<div class="pn">六因子近邻口径；收盘后跑 step6_verify.py 即可逐条对答案。</div></div>'
                % (int(mid), rng, sh or 0, pred_m['market']['n_zt']))

    tpl = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>竞价确认线 __CUR__</title><style>
*{box-sizing:border-box;margin:0;padding:0}
/* 🚨 2026-12-04 与看板页统一深色：两页共用同一条导航条，
   一深一浅来回切换像两个站。规格照抄 .mn/.ya/.ld/.sd：
   卡片 #141821 + 1px #232833 + 12px 圆角 + 15px 标题 + 标题下细线。 */
body{background:#0C0E12;color:#E6EAEF;font:14px/1.6 "Microsoft YaHei",system-ui,sans-serif;padding:18px 22px 34px}
.top{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;padding:0 0 11px 11px;margin-bottom:14px;border-bottom:1px solid #232833;border-left:3px solid #F07A3C}
.top h1{font-size:16px;font-weight:600;color:#E6EAEF}
.top .kv{font-size:12.5px;color:#8D97A6}
.top .kv b{color:#E6EAEF}
.card{background:#141821;border:1px solid #232833;border-radius:12px;padding:13px 15px 14px;margin-top:16px}
.card h2{font-size:15px;font-weight:600;color:#E6EAEF;letter-spacing:0;margin:0 0 11px;padding-bottom:9px;border-bottom:1px solid #232833}
.card h2 em{font-style:normal;margin-left:8px;font-size:12px;color:__COL__}
.hero{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
@media(max-width:820px){.hero{grid-template-columns:repeat(2,1fr)}}
.h{background:#171C24;border:1px solid #232833;border-radius:8px;padding:10px 12px}
.h .k{font-size:11.5px;color:#7C8798}
.h .v{font-size:22px;font-weight:700;margin-top:1px;font-variant-numeric:tabular-nums;color:#E6EAEF}
.h .s{font-size:11px;color:#7C8798;margin-top:1px}
.bars{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;align-items:end;padding:2px 4px 0}
.bwrap{text-align:center}
.bnum{font-size:12px;color:#C3CBD7;height:17px;line-height:17px}
.bbar{height:104px;display:flex;align-items:flex-end;justify-content:center;border-bottom:1px solid #232833}
.bbar i{display:block;width:58__P__;border-radius:3px 3px 0 0}
.blab{font-size:11px;color:#7C8798;margin-top:4px}
.pt{width:100__P__;border-collapse:collapse;font-size:12.5px;table-layout:fixed}
.pt th{text-align:left;font-size:11px;color:#7C8798;font-weight:400;padding:0 0 6px;border:0}
.pt td{padding:5px 10px 5px 0;border-bottom:1px dashed #232833;white-space:nowrap;width:50__P__}
.pt tr:last-child td{border:0}
@media(max-width:820px){.two{grid-template-columns:1fr}}
.r{display:flex;align-items:center;gap:8px;padding:5px 0;border-bottom:1px dashed #232833;font-size:12.5px;min-height:27px;line-height:17px}
.r:last-child{border:0}
.rn{font-weight:600;min-width:70px;color:#E6EAEF}
.rc{color:#7C8798;font-size:11.5px}
.rp{min-width:58px;font-variant-numeric:tabular-nums;font-weight:600}
.rl{color:#E8B44A;font-size:11.5px;margin-left:auto}
.pg{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.p{background:#171C24;border:1px solid #232833;border-radius:8px;padding:8px 10px}
.pk{font-size:11px;color:#7C8798}
.pv{font-size:15px;font-weight:600;margin-top:2px;color:#E6EAEF}
.pn{font-size:11.5px;color:#6A7688;margin-top:8px}
.foot{margin-top:16px;font-size:11px;color:#7C8798;border-top:1px solid #232833;padding-top:9px;line-height:1.8}
</style></head><body>
<div class="top">
  <h1>__CUR__ 竞价确认线</h1>
  <span class="kv">针对 <b>__PRED__</b> 的 <b>__N__</b> 只涨停股</span>
  <span class="kv">取数 <b>__TS__</b></span>
  <span class="kv">__SESS__</span>
</div>

<div class="card"><h2>判定<em>__VERDICT__</em></h2>
  <div class="hero">
    <div class="h"><div class="k">竞价溢价中位数</div><div class="v" style="color:__COL__">__MED__</div><div class="s">样本 __N__ 只</div></div>
    <div class="h"><div class="k">高开占比</div><div class="v">__UP__</div><div class="s">竞价价 &gt; 昨收</div></div>
    <div class="h"><div class="k">高开 2__P__ 以上</div><div class="v">__UP2__</div><div class="s">强开盘</div></div>
    <div class="h"><div class="k">低开占比</div><div class="v" style="color:#21b26b">__DN__</div><div class="s">弱开盘</div></div>
  </div>
</div>

<div class="card"><h2>竞价分布<em>按溢价幅度分档</em></h2>
  <div class="bars">__BARS__</div>
</div>

<div class="card"><h2>个股两极<em>竞价最强与最弱</em></h2>
  <table class="pt"><thead><tr><th>最强 5 只</th><th>最弱 5 只</th></tr></thead>
    <tbody>__PAIRS__</tbody></table>
</div>
__PREDBOX__

<div class="foot">判据：中位 ≥ 2__P__ 且 高开 ≥ 70__P__ 为开盘高热；中位 0 至 2__P__、高开 50 至 70__P__ 为分歧；其余为走弱。
本页只描述竞价状态，不构成买卖建议。生成 __TS__。</div>
</body></html>"""

    rep = {
        '__CUR__': res['cur_date'], '__PRED__': res['pred_date'],
        '__N__': str(res['n']), '__TS__': res['ts'],
        '__SESS__': '竞价结果（9:25 定盘）' if res.get('session') == 'auction' else '非竞价时点（收盘价）',
        '__VERDICT__': res['verdict'], '__COL__': col,
        '__MED__': '%+.2f%%' % res['median'],
        '__UP__': '%.1f%%' % res['up_ratio'],
        '__UP2__': '%.1f%%' % res['up2_ratio'],
        '__DN__': '%.1f%%' % res['down_ratio'],
        '__BARS__': bars, '__PAIRS__': pairs,
        '__PREDBOX__': predbox, '__P__': '%',
    }
    for k, v in rep.items():
        tpl = tpl.replace(k, v)
    return tpl


def main():
    if len(sys.argv) < 2:
        print('usage: python step5_auction.py <预测日 YYYYMMDD> [--date 验证日]')
        return 2
    if sys.argv[1] == '--auto':
        # 自动模式：pred = 缓存里最近一个有涨停池的交易日；cur = 今天
        import glob, re
        today = datetime.datetime.now().strftime('%Y%m%d')
        cands = sorted(re.findall(r'pool_(\d{8})\.json', ' '.join(
            os.path.basename(x) for x in glob.glob(os.path.join(CACHE, 'pool_*.json')))))
        cands = [c for c in cands if c < today]
        if not cands:
            print('缓存里没有可用的涨停池，请先跑 step1_pool.py')
            return 1
        pred, cur = cands[-1], today
        print('自动模式：预测日 %s → 验证日 %s' % (pred, cur))
    else:
        pred = sys.argv[1]
        cur = pred
        if '--date' in sys.argv:
            cur = sys.argv[sys.argv.index('--date') + 1]

    pf = os.path.join(CACHE, 'pool_%s.json' % pred)
    if not exists(pf):
        print('缺少涨停池缓存 %s，请先跑 step1_pool.py %s' % (pf, pred))
        return 1
    pool = from_json(pf)['zt']['pool']
    codes = [str(x['c']) for x in pool]
    ztmeta = {str(x['c']): x for x in pool}
    print('昨涨停 %d 只，开始取竞价...' % len(codes))

    q = tencent_batch(codes)
    missing = [c for c in codes if c not in q]
    print('取到 %d/%d 只行情' % (len(q), len(codes)))
    if missing:
        print('  未取到（停牌或代码不在沪深）：%s' % '、'.join(missing[:10]))

    rows = []
    for c, (name, last, prev, opn) in q.items():
        # 9:25 后开盘价已确定，优先用今开；未更新则退回最新价
        px = opn if opn > 0 else last
        if px <= 0:
            continue
        gap = (px - prev) / prev * 100.0
        m = ztmeta.get(c, {})
        rows.append({
            'code': c, 'name': name, 'gap': round(gap, 2),
            'open': round(px, 2), 'prev': round(prev, 2),
            'lbc': m.get('lbc'), 'fund': round((m.get('fund') or 0) / 1e8, 2),
        })

    if not rows:
        print('没有拿到有效竞价数据（可能停牌或接口异常）')
        return 1

    gaps = sorted(r['gap'] for r in rows)
    med = statistics.median(gaps)
    up0 = sum(1 for g in gaps if g > 0) / len(gaps) * 100
    up1 = sum(1 for g in gaps if g >= 1) / len(gaps) * 100
    up2 = sum(1 for g in gaps if g >= 2) / len(gaps) * 100
    dn = sum(1 for g in gaps if g < 0) / len(gaps) * 100

    if med >= 2 and up0 >= 70:
        verdict, level = '确认开盘高热', 'hot'
    elif med >= 0 and up0 >= 50:
        verdict, level = '开盘平稳', 'flat'
    else:
        verdict, level = '开盘走弱', 'weak'

    now = datetime.datetime.now()
    # 开盘价 9:25 定盘后当天不再变化，收盘前抓到的都是有效竞价结果
    session = 'auction' if now.hour < 15 else 'close'

    res = {
        'pred_date': pred, 'cur_date': cur, 'session': session,
        'n': len(rows), 'median': round(med, 2),
        'up_ratio': round(up0, 1), 'up1_ratio': round(up1, 1),
        'up2_ratio': round(up2, 1), 'down_ratio': round(dn, 1),
        'verdict': verdict, 'level': level,
        'threshold': '中位>=2% 且 高开>=70%',
        'missing': missing,
        'rows': sorted(rows, key=lambda x: -x['gap']),
        'ts': now.strftime('%Y-%m-%d %H:%M:%S'),
    }
    d = os.path.join(OUT, cur)
    os.makedirs(d, exist_ok=True)
    to_json(os.path.join(d, 'auction.json'), res)

    pred_m = None
    mf = os.path.join(OUT, pred, 'metrics.json')
    if exists(mf):
        try:
            pred_m = from_json(mf)
            # 把预测日的 pred.json 挂在 pred_m 上，render_html 直接用近邻口径
            pf2 = os.path.join(OUT, pred, 'pred.json')
            if exists(pf2):
                pred_m['pred'] = from_json(pf2)
        except Exception:
            pred_m = None
    hp = os.path.join(d, 'auction.html')
    with open(hp, 'w', encoding='utf-8') as f:
        f.write(render_html(res, pred_m))

    print('')
    print('=' * 62)
    print('%s 竞价确认线（针对 %s 的 %d 只涨停股）' % (cur, pred, len(rows)))
    print('  竞价溢价中位数：%+.2f%%' % med)
    print('  高开占比(>0)：%.1f%%   涨1%%以上：%.1f%%   涨2%%以上：%.1f%%   低开：%.1f%%'
          % (up0, up1, up2, dn))
    print('  数据时点：%s' % ('集合竞价（9:25）' if session == 'auction'
                            else '收盘价（非竞价，仅供结构参考）'))
    print('  判定：%s' % verdict)
    print('=' * 62)
    print('  竞价最强 5 只：')
    for r in res['rows'][:5]:
        print('    %s %s %+.2f%%  连板%s' % (r['code'], r['name'], r['gap'], r['lbc']))
    print('  竞价最弱 5 只：')
    for r in res['rows'][-5:]:
        print('    %s %s %+.2f%%  连板%s' % (r['code'], r['name'], r['gap'], r['lbc']))
    print('  已写入 out/%s/auction.json 与 auction.html' % cur)

    # 重建静态站点（网页版）
    try:
        import subprocess as _sp
        r = _sp.run([sys.executable, os.path.join(BASE, 'build_site.py'), '--quiet'], cwd=BASE)
        print('  [站点] build_site 退出码 %d' % r.returncode)
    except Exception as e:
        print('  [站点重建失败] %s' % e)
    return 0


if __name__ == '__main__':
    sys.exit(main())
