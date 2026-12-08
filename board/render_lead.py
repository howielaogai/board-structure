# -*- coding: utf-8 -*-
"""render_lead.py — 把 step9_lead.py 的 lead.json 渲染成三张卡。

只管排版，不做判断；所有文字照抄 JSON，避免渲染层二次加工出错。
手机端用弹性行，不用宽表格（沿用 12-02 表头错位事故后的定案）。
"""
import html

TONE = {
    'good': ('#F0564F', '#2E1A1C'),
    'mid': ('#6FA8DC', '#182635'),
    'warn': ('#E8B44A', '#2B2216'),
    'bad': ('#3FD18B', '#16281F'),
}

CSS = """
.ld{margin:0 0 16px;border:1px solid #232833;border-radius:12px;background:#141821;overflow:hidden}
.ld-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:13px 15px 10px;border-bottom:1px solid #232833}
.ld-h h2{margin:0;font-size:15px;font-weight:600;color:#E6EAEF}
.ld-h span{font-size:12px;color:#7C8798}
.ld-seg{padding:0}
.ld-seg+.ld-seg{border-top:1px solid #1C222C}
.ld-seg>summary{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:12px 15px;cursor:pointer;list-style:none;-webkit-tap-highlight-color:transparent;transition:background .12s}
.ld-seg>summary::-webkit-details-marker{display:none}
.ld-seg>summary:hover{background:#171C25}
.ld-seg[open]>summary{border-bottom:1px solid #1C222C}
.ld-caret{flex:0 0 auto;margin-left:auto;font-size:10px;line-height:1;color:#7C8798;transform:rotate(-90deg);transition:transform .15s}
.ld-seg[open] .ld-caret{transform:rotate(0)}
.ld-body{padding:3px 15px 13px}
.ld-all{flex:0 0 auto;margin-left:auto;font-family:inherit;font-size:11px;line-height:1;padding:4px 9px;border-radius:5px;background:#1D222B;color:#A9B3C1;border:1px solid #2A303C;cursor:pointer;-webkit-tap-highlight-color:transparent}
.ld-all:hover{background:#232833;color:#E6EAEF}
.ld-sort{flex:1 0 100%;display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:3px}
.ld-sort i{font-style:normal;font-size:11px;color:#6A7688}
.ld-s{font-family:inherit;font-size:11px;line-height:1;padding:4px 9px;border-radius:999px;background:#1B2029;color:#8D97A6;border:1px solid #262C37;cursor:pointer;-webkit-tap-highlight-color:transparent;transition:color .12s,border-color .12s}
.ld-s:hover{color:#C3CBD7;border-color:#333A47}
.ld-s.on{background:#2E1A1C;color:#F0564F;border-color:#4A2523}
.ld-sh b{font-size:13px;font-weight:600;color:#E6EAEF}
.ld-sh i{font-style:normal;font-size:11px;padding:1px 6px;border-radius:4px;background:#1D222B;color:#A9B3C1}
.ld-sh em{font-style:normal;font-size:11.5px;color:#78839A}
.ld-row{display:flex;flex-wrap:wrap;align-items:baseline;gap:5px 8px;padding:7px 0 7px 9px;border-left:3px solid #232833}
.ld-row+.ld-row{margin-top:3px}
.ld-nm{font-size:13px;font-weight:600;color:#E6EAEF}
.ld-cd{font-size:11px;color:#78839A;font-variant-numeric:tabular-nums}
.ld-lb{font-size:11px;font-weight:600;padding:1px 6px;border-radius:4px;background:#2E1A1C;color:#F0564F;white-space:nowrap}
.ld-tag{font-size:11px;padding:1px 6px;border-radius:4px;background:#1D222B;color:#A9B3C1;white-space:nowrap}
.ld-tag.z{background:#16281F;color:#3FD18B}
/* 🚨 2026-12-07 用户定：带队名单要像截图那样——名字 代码 N板 板块 概念 排一行。
   板块用蓝底、概念用灰底，跟「三路归类」卡保持同一套视觉，两处不用来回适应。 */
.ld-sind{font-size:11px;padding:1px 6px;border-radius:4px;background:#1A2431;color:#7FA8CF;white-space:nowrap;max-width:11em;overflow:hidden;text-overflow:ellipsis}
.ld-sth{font-size:11px;padding:1px 6px;border-radius:4px;background:#1D222B;color:#A9B3C1;white-space:nowrap;max-width:12em;overflow:hidden;text-overflow:ellipsis}
.ld-meta{font-size:11.5px;color:#8D97A6;font-variant-numeric:tabular-nums}
.ld-read{margin:9px 0 0;padding:8px 11px;font-size:12.5px;line-height:1.65;color:#C3CBD7;background:#151A22;border-radius:7px}
.ld-sub{padding:12px 15px}
.ld-sub+.ld-sub{border-top:1px solid #1C222C}
.ld-k{font-size:12px;font-weight:600;color:#7C8798;margin-bottom:7px;letter-spacing:.3px}
.ld-main{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 9px}
.ld-main b{font-size:14px;font-weight:600;color:#F0564F}
.ld-main span{font-size:12px;color:#A9B3C1}
.ld-ind{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 9px;padding:6px 0 6px 9px;border-left:3px solid #232833}
.ld-ind+.ld-ind{margin-top:2px}
.ld-ind b{font-size:12.5px;font-weight:600;color:#E6EAEF;min-width:66px}
.ld-ind span{font-size:11.5px;color:#8D97A6;font-variant-numeric:tabular-nums}
.ld-nums{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-bottom:8px}
.ld-num{padding:8px 10px;border-radius:8px;background:#151A22;border:1px solid #232833;min-width:0}
.ld-num i{display:block;font-style:normal;font-size:11px;color:#7C8798;margin-bottom:2px;line-height:1.4}
.ld-num b{font-size:15px;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}
.ld-num em{display:block;font-style:normal;font-size:11px;color:#7C8798;margin-top:1px;font-variant-numeric:tabular-nums}
.ld-i{display:flex;gap:9px;align-items:flex-start;padding:9px 0}
.ld-i+.ld-i{border-top:1px solid #1F242E}
.ld-ik{flex:0 0 auto;font-size:11px;font-weight:600;padding:2px 7px;border-radius:4px;white-space:nowrap;margin-top:1px}
.ld-ib{flex:1 1 auto;min-width:0}
.ld-iv{font-size:12.5px;font-weight:600;color:#E6EAEF;line-height:1.5;word-break:break-word}
.ld-in{margin-top:2px;font-size:11.5px;line-height:1.55;color:#7C8798;word-break:break-word}
.ld-f{margin:0;padding:9px 15px 11px;font-size:11px;line-height:1.6;color:#78839A;background:#0F1219;border-top:1px solid #1C222C}
@media(max-width:640px){
.ld-h h2{font-size:14px}
.ld-seg>summary{padding:11px 12px}
.ld-body{padding:3px 12px 11px}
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


# 与 render_sides.ind_name 同一张补全表：东财 hybk 限 4 字，「计算机设备」存成「计算机设」。
IND_FIX = {
    '计算机设': '计算机设备',
    '光学光电': '光学光电子',
    '房地产开': '房地产开发',
    '农产品加': '农产品加工',
    '汽车零部': '汽车零部件',
}


def ind_name(s):
    t = (s or '').strip()
    if not t:
        return '板块未知'
    t = IND_FIX.get(t, t)
    for suf in ('Ⅱ', 'Ⅲ'):
        if t.endswith(suf) and len(t) > len(suf):
            t = t[:-len(suf)]
    return t


def row_html(r):
    zcls = ' z' if r.get('zbc', 0) >= 1 else ''
    # 🚨 12-07：历史日期的 lead.json 是这次改版前生成的，没有 theme 字段。
    #    缺就不渲染这个标签，不要补一个「概念未知」——一屏十几个「概念未知」比没有更糟。
    th = r.get('theme') or ''
    th_html = ('<span class="ld-sth">%s</span>' % esc(th)) if th else ''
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
        '<div class="ld-row" data-t="%s" data-l="%d" data-a="%.2f" data-f="%.2f" data-s="%.2f">'
        '<span class="ld-nm">%s</span>'
        '<span class="ld-cd">%s</span>'
        '<span class="ld-lb">%d板</span>'
        '<span class="ld-sind">%s</span>'
        '%s'
        '<span class="ld-tag%s">%s</span>'
        '<span class="ld-meta">%s 封 · 额%.1f亿 · 封单%.1f亿(%.2f%%) · %s</span>'
        '</div>'
        % (esc(r.get('t')), int(r.get('lb') or 1),
           float(r.get('amt') or 0), float(r.get('fund') or 0),
           float(r.get('str') or 0),
           esc(r.get('n')), esc(r.get('c')), int(r.get('lb') or 1),
           esc(ind_name(r.get('ind'))), th_html,
           zcls, esc(r.get('tag')), esc(r.get('t')),
           float(r.get('amt') or 0), float(r.get('fund') or 0),
           float(r.get('str') or 0), esc(strength))
    )


CARD_JS = """
<script>
(function(){
  var cards=document.querySelectorAll('.ld');
  for(var n=0;n<cards.length;n++){
    (function(card){
      if(card.getAttribute('data-armed'))return;
      var ds=card.querySelectorAll('details.ld-seg');
      if(!ds.length)return;
      card.setAttribute('data-armed','1');
      var btn=card.querySelector('.ld-all');
      var chips=card.querySelectorAll('.ld-s');
      function sync(){
        if(!btn)return;
        var open=0;
        for(var i=0;i<ds.length;i++){if(ds[i].open)open++;}
        btn.textContent=(open===ds.length?'全部收起':'全部展开');
      }
      if(btn){
        btn.addEventListener('click',function(){
          var anyClosed=false;
          for(var i=0;i<ds.length;i++){if(!ds[i].open)anyClosed=true;}
          for(var j=0;j<ds.length;j++){ds[j].open=anyClosed;}
          sync();
        });
        for(var k=0;k<ds.length;k++){ds[k].addEventListener('toggle',sync);}
        sync();
      }
      function sortBy(key){
        for(var i=0;i<ds.length;i++){
          var body=ds[i].querySelector('.ld-body');
          if(!body)continue;
          var read=body.querySelector('.ld-read');
          var rows=[],all=body.querySelectorAll('.ld-row');
          for(var j=0;j<all.length;j++){if(all[j].hasAttribute('data-t'))rows.push(all[j]);}
          if(rows.length<2)continue;
          rows.sort(function(x,y){
            var a=x.getAttribute('data-'+key)||'',b=y.getAttribute('data-'+key)||'';
            var la=parseInt(x.getAttribute('data-l')||'0',10)||0;
            var lc=parseInt(y.getAttribute('data-l')||'0',10)||0;
            if(key==='t'){
              if(a!==b)return a<b?-1:1;
              return lc-la;
            }
            var d=(parseFloat(b)||0)-(parseFloat(a)||0);
            if(d!==0)return d;
            return lc-la;
          });
          for(var m=0;m<rows.length;m++){body.insertBefore(rows[m],read);}
        }
        for(var p=0;p<chips.length;p++){
          chips[p].className=(chips[p].getAttribute('data-k')===key?'ld-s on':'ld-s');
        }
      }
      for(var q=0;q<chips.length;q++){
        chips[q].addEventListener('click',function(){sortBy(this.getAttribute('data-k'));});
      }
    })(cards[n]);
  }
})();
</script>
"""


def timeline_html(data, extra=''):
    segs = data.get('timeline') or []
    if not segs:
        return ''
    body = []
    for idx, s in enumerate(segs):
        # 🚨 12-05 用户定：段内默认按「首次封板时间」排（谁先表态谁在前），
        #    同一时刻按连板数降序。step9 里的 (-lb,-fund) 只用来确定 JSON 的落盘顺序，
        #    展示顺序一律在这里定，保证与排序按钮的高亮状态一致。
        show = sorted((s.get('rows') or []),
                      key=lambda r: (r.get('t') or '', -int(r.get('lb') or 1)))
        rows = ''.join(row_html(r) for r in show)
        if not rows:
            rows = '<div class="ld-row"><span class="ld-meta">本段无封板</span></div>'
        body.append(
            '<details class="ld-seg"%s>'
            '<summary class="ld-sh"><b>%s</b><i>封板 %d 只</i><i>最高 %d 板</i>'
            '<em>%s</em><span class="ld-caret" aria-hidden="true">▼</span></summary>'
            '<div class="ld-body">%s<p class="ld-read">%s</p></div>'
            '</details>'
            % (' open' if idx == 0 else '',
               esc(s.get('seg')), int(s.get('n') or 0), int(s.get('maxlb') or 0),
               esc(s.get('hint')), rows, esc(s.get('read')))
        )
    return (
        '<div class="ld">'
        '<div class="ld-h"><h2>日内谁在带队</h2>'
        '<span>按首次封板时间分三段</span>'
        '<button type="button" class="ld-all">全部展开</button>'
        '<div class="ld-sort"><i>段内排序</i>'
        '<button type="button" class="ld-s on" data-k="t" title="按首次封板时间，早的在前">封板时间</button>'
        '<button type="button" class="ld-s" data-k="f" title="按封单金额，大的在前">封单金额</button>'
        '<button type="button" class="ld-s" data-k="s" title="按封单额占流通市值，高的在前">封单强度</button>'
        '</div></div>'
        '%s%s</div>%s' % (''.join(body), extra or '', CARD_JS)
    )


def lines_html(data):
    """🚨 2026-12-08 停用：主线／支线／亏钱效应已并进「题材、主线与三层核心」表
    （step4_render.render 的 tl_main / tl_sub / tl_loss 三段）。
    同一个涨停池、同一批题材家数，再单开一张卡只会让人以为是两份数据。
    函数留作口径参考，不再被 lead_html 调用。"""
    return ''


def _lines_html_legacy(data):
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
            '<span>家数／最高板见页尾「题材与三层核心」，这里只看梯队与龙头</span></div>'
            '<div class="ld-ind"><b>梯队</b><span>%s</span></div>'
            '<div class="ld-ind"><b>龙头</b><span>%s（%s）· %s 封板</span></div>'
            '<p class="ld-read">%s</p>'
            '</div>'
            % (esc(m.get('name')),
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
                return '#F0564F' if float(v) > 0 else ('#3FD18B' if float(v) < 0 else '#A9B3C1')
            except Exception:
                return '#A9B3C1'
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
        '炸板池、跌停池、昨日涨停今日表现、题材强度；次日档位来自 step7 六因子近邻预判。'
        '所有数值为当日收盘实抓，判断规则写死在 step9_lead.py，不随时间与情绪变动。</p>'
        '</div>' % ''.join(rows)
    )


def lead_html(data, mid='', hug=''):
    """mid：插在「日内谁在带队」之后的额外一块（三路归类卡）
    hug：抱团票条（2026-12-08 从独立卡并进来——同一个涨停池、同一批封单数字，
         再单开一张卡只会让人以为那是另一份数据）
    """
    if not data or not data.get('timeline'):
        return (hug or '') + (mid or '')
    # 🚨 lines_html 已停用（主线/支线/亏钱效应并进题材表），这里只留带队与明早两段
    return (timeline_html(data, hug or '') + (mid or '')
            + tomorrow_html(data))


def css():
    return CSS
