# -*- coding: utf-8 -*-
"""render_head.py — 页面最上面的「今日状态条」和分段锚点条。

状态条只摆事实（温度、涨停、晋级、炸板、最高板、成交、主线、明日推演），
判断留给六步卡；锚点条负责让手机上能一键跳到关心的那一段。
"""
import html
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

WD = ['一', '二', '三', '四', '五', '六', '日']

CSS = """
.hd{margin:0 -22px 0;padding:13px 18px 15px;background:#11141a;border-bottom:1px solid #232833;
color:#dfe4ea;font:13px/1.5 "Microsoft YaHei",system-ui,-apple-system,sans-serif}
.hd-t{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.hd-d{font-size:13px;font-weight:600;color:#f07a3c;letter-spacing:.5px}
.hd-k{flex:0 0 auto;font-size:11px;font-weight:600;color:#11141a;background:#f07a3c;
padding:2px 7px;border-radius:4px;letter-spacing:.5px}
.hd-read{flex:1 1 240px;font-size:13px;color:#eef1f5;line-height:1.55}
.hd-n{margin-left:auto;font-size:11px;color:#5f6b7d;font-variant-numeric:tabular-nums}
.hd-g{display:flex;flex-wrap:wrap;gap:6px;margin-top:9px}
.hd-g div{background:#1a1f27;border:1px solid #232833;border-radius:6px;padding:4px 9px;
display:flex;align-items:baseline;gap:5px}
.hd-a{text-decoration:none;display:block}
.hd-a div{border-color:#f07a3c;background:#221a14}
.hd-a b{color:#f07a3c}
.hd-g b{font-size:13px;font-weight:600;color:#fff;font-variant-numeric:tabular-nums}
.hd-g span{font-size:10.5px;color:#7b8595}
.hd-r{margin-top:8px;font-size:12px;color:#c3cad4}
.hd-dim{color:#7C8798;font-size:11px}
.hd-r b{color:#f07a3c;font-weight:600}
.hd-x{margin-top:3px;font-size:11.5px;color:#8a95a6}
.hd-x b{color:#dfe4ea;font-weight:600}

.anc{position:sticky;top:0;z-index:9998;display:flex;gap:6px;overflow-x:auto;
margin:0 -22px 14px;padding:8px 14px;background:#141821;border-bottom:1px solid #232833;
-webkit-overflow-scrolling:touch;scrollbar-width:none;
font:12px/1 "Microsoft YaHei",system-ui,sans-serif}
.anc::-webkit-scrollbar{display:none}
.anc a{flex:0 0 auto;color:#A9B3C1;text-decoration:none;padding:5px 11px;border-radius:14px;
background:#1D222B;white-space:nowrap}
.anc a:active{background:#f07a3c;color:#fff}
@media(max-width:640px){
.hd{margin:0 -12px 0;padding:11px 12px 13px}
 
.hd-n{flex:1 1 100%;margin-left:0;text-align:right}
.hd-g div{padding:3px 7px}
.hd-g b{font-size:12px}
.hd-r{font-size:11.5px}
.anc{margin:0 -12px 12px;padding:7px 10px}
.anc a{padding:5px 10px;font-size:11.5px}
}
.anc a.on{background:#f07a3c;color:#fff}
"""

# 顺序必须跟页面真实顺序一致（2026-12-08 改）：预测复盘已从 body 顶部移到六步之后，
# 题材表与回测在页尾，均线回踩在带队/资金段之后。
ANCHORS = [('my', '我的两只'), ('yao', '抓妖'), ('six', '六步盘面'),
           ('ver', '预测复盘'), ('lead', '谁在带队'), ('sides', '资金段'),
           ('ma', '均线回踩不破'), ('review', '题材与回测')]

JS = """
<script>
document.addEventListener('DOMContentLoaded',function(){
  var map={'我的两只':'my','抓妖':'yao','六步':'six','资金在哪一段':'sides','带队':'lead'};
  var hs=document.querySelectorAll('h2');
  for(var i=0;i<hs.length;i++){
    var t=hs[i].textContent||'';
    for(var k in map){
      if(t.indexOf(k)>=0 && !document.getElementById(map[k])){ hs[i].id=map[k]; break; }
    }
  }
  if(!document.getElementById('ver')){
    // 预测复盘卡（build_site 注入到六步之后），标题以年份开头，故按 class 找
    var vc=document.querySelector('.vcard');
    if(vc) vc.id='ver';
  }
  if(!document.getElementById('review')){
    // 题材表（页尾第一张卡）
    for(var j=0;j<hs.length;j++){
      if((hs[j].textContent||'').indexOf('题材')>=0){ hs[j].id='review'; break; }
    }
  }
  document.querySelectorAll('.anc a').forEach(function(a){
    a.addEventListener('click',function(e){
      var tgt=document.querySelector(this.getAttribute('href'));
      if(!tgt){ e.preventDefault(); return; }
      e.preventDefault();
      tgt.scrollIntoView({behavior:'smooth',block:'start'});
    });
  });
});
</script>
"""


def esc(s):
    return html.escape(str(s if s is not None else ''), quote=False)


def _band(t):
    """温度 -> 档位。阈值与 2026-12-08 重标后的刻度绑定：
    旧刻度常年 0 至 55，70/85 永远打不到；重标后 0 至 100 全段可达，
    实测 7 日为 92.9／72.4／61.9／61.6／47.2／44.3／35.8，梯度正常。"""
    if t is None:
        return '未生成', '#5f6b7d'
    if t >= 85:
        return '过热', '#f0483c'
    if t >= 70:
        return '偏强', '#f07a3c'
    if t >= 50:
        return '中性', '#c9a227'
    if t >= 30:
        return '偏弱', '#21b26b'
    return '冰点', '#21b26b'


def head_html(d, six=None, met=None, prev_n=None, verify=None):
    """d=20261202；six=sixstep.json 内容；met=metrics.json 内容。任一缺失就少一行，不报错。"""
    try:
        import datetime
        dt = datetime.date(int(d[:4]), int(d[4:6]), int(d[6:]))
        dl = '%s-%s 周%s' % (d[4:6], d[6:], WD[dt.weekday()])
    except Exception:
        dl = d

    t = ((met or {}).get('temp') or {}).get('score')
    band, bcol = _band(t)
    mk = (met or {}).get('market') or {}

    pills = []
    pills.append('<div><b>%s</b><span>温度</span></div>'
                 % (('%.1f' % t) if t is not None else '—'))
    if mk.get('n_zt') is not None:
        pills.append('<div><b>%d</b><span>涨停</span></div>' % mk['n_zt'])
    if mk.get('promote') is not None:
        pills.append('<div><b>%s%%</b><span>晋级</span></div>' % mk['promote'])
    if mk.get('zb_rate') is not None:
        pills.append('<div><b>%s%%</b><span>炸板</span></div>' % mk['zb_rate'])
    if mk.get('max_lb') is not None:
        pills.append('<div><b>%d板</b><span>最高</span></div>' % mk['max_lb'])
    if mk.get('up') is not None:
        pills.append('<div><b>%s%%</b><span>上涨占比</span></div>' % mk.get('adv_ratio'))
    if mk.get('amt_yi'):
        pills.append('<div><b>%s万亿</b><span>成交</span></div>'
                     % round(mk['amt_yi'] / 10000.0, 2))

    # 主线取题材强度第一
    main = ''
    tt = (met or {}).get('themes_raw_top') or []
    if tt:
        x = tt[0]
        main = ('<div class="hd-r">主线 <b>%s</b> · 涨停 %d 家 · 最高 %s 板</div>'
                % (esc(x.get('name')), x.get('n') or 0, x.get('max_lb') or '—'))

    nxt = ''
    if six:
        for st in six.get('steps') or []:
            if st.get('k') == '次日推演':
                # 🚨 2026-12-08：状态条只放结论（档位 + 中位家数）。
                #    原来把 note 整句也贴上来，同一句「今日 108 家落在 70至146…
                #    中位 71 家」在页面顶部和六步第 6 行逐字重复两遍。
                nxt = ('<div class="hd-r">明日推演 <b>%s</b> · %s'
                       '<span class="hd-dim">（依据见六步第 6 行）</span></div>'
                       % (esc(st.get('j')), esc(st.get('v'))))
                break

    # 昨日预判对了几条：把复盘结果前置成胶囊，点一下跳到复盘表
    hit = ''
    if verify and verify.get('items'):
        its = verify['items']
        k = sum(1 for x in its if x.get('hit'))
        hit = ('<a class="hd-g hd-a" href="#ver"><div><b>%d/%d</b>'
               '<span>昨日预判命中</span></div></a>' % (k, len(its)))

    delta = ''
    if prev_n and mk.get('n_zt'):
        try:
            r = (mk['n_zt'] / float(prev_n) - 1) * 100
            delta = '<span class="hd-n">涨停较前日 %+.1f%%（%d → %d）</span>' % (
                r, prev_n, mk['n_zt'])
        except Exception:
            delta = ''

    # 温度档位与取数时刻：原本写在下边那张 H1 标题条里，那张条子 12-08 已删
    # （它和状态条重复显示温度/涨停变化），这两条事实挪到这里，不能丢。
    bandline = ('<div class="hd-r">温度档位 <b style="color:%s">%s</b>'
                '<span class="hd-dim">　取数 15:00 收盘 · 判定规则见六步</span></div>'
                % (bcol, band)) if band else ''

    read = (six or {}).get('read') or ''
    head = (
        '<div class="hd">'
        '<div class="hd-t"><span class="hd-k">今日读盘</span>'
        '<span class="hd-read">%s</span>%s</div>'
        '<div class="hd-g">%s%s</div>%s%s%s</div>'
        % (esc(read) if read else '六步规则未生成', delta,
           ''.join(pills), hit, main, nxt, bandline)
    )

    anc = ('<div class="anc">%s</div>'
           % ''.join('<a href="#%s">%s</a>' % (k, v) for k, v in ANCHORS))
    return head + anc + JS


def css():
    return CSS + '\n.anc a{scroll-margin-top:0}\nh2,.vcard,section{scroll-margin-top:96px}\n'
