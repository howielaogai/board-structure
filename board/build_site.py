# -*- coding: utf-8 -*-
"""把 board_struct/out/<日期>/ 下的看板与竞价页汇总成一个静态站点。

产物目录：<工作区>/board_site/
    index.html          最新一日的看板（含顶部日期切换条）
    b_YYYYMMDD.html     各日看板
    a_YYYYMMDD.html     各日竞价确认线
用法：python build_site.py [--quiet]
"""
import os
import re
import sys
import json
import glob
import shutil
import subprocess
import datetime
from urllib.parse import quote

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')

# 站点目录要按「代码在哪跑」分开算，否则 CI 会把页面写到仓库外面去：
#   本机  .workbuddy/board_struct/  → ../../board_site（工作区根，给 workbuddy.host 用）
#   CI    board/                    → ../site（仓库根，Pages 的发布目录）
# 判据：仓库布局下 board/.. 含有 .github 目录
_REPO_ROOT = os.path.abspath(os.path.join(BASE, '..'))
if os.path.isdir(os.path.join(_REPO_ROOT, '.github')):
    SITE = os.path.join(_REPO_ROOT, 'site')
else:
    SITE = os.path.abspath(os.path.join(BASE, '..', '..', 'board_site'))

WD = ['一', '二', '三', '四', '五', '六', '日']

NAV_CSS = """<style>
.snav{position:sticky;top:0;z-index:9999;display:flex;align-items:center;gap:12px;flex-wrap:wrap;
margin:-18px -22px 14px;padding:9px 18px;background:#11141a;border-bottom:1px solid #232833;
font:13px/1.4 "Microsoft YaHei",system-ui,-apple-system,sans-serif;
box-shadow:0 2px 10px rgba(0,0,0,.5)}
.snav-t{font-weight:600;color:#f07a3c;letter-spacing:.5px;white-space:nowrap}
.snav-at{margin-left:auto;color:#5f6b7d;font-size:11.5px;font-variant-numeric:tabular-nums;white-space:nowrap}
.snav select{background:#1a1f27;color:#dfe4ea;border:1px solid #2b3140;border-radius:5px;
padding:4px 8px;font-size:12.5px;outline:none;max-width:60vw}
.snav-a{margin-left:auto;display:flex;gap:6px;align-items:center}
.snav-a a{color:#9aa5b4;text-decoration:none;padding:4px 10px;border-radius:5px;font-size:12.5px;white-space:nowrap}
.snav-a a.on{background:#f07a3c;color:#fff}
.snav-a a:hover{background:#232833;color:#dfe4ea}
.snav-a a.on:hover{background:#f07a3c}
.snav-rf{background:#2f6fb5;color:#fff;display:inline-flex;align-items:center;gap:4px}
.snav-rf:hover{background:#3a80cc;color:#fff}
.snav-rf-w{display:none;align-items:center;color:#f0b429;font-size:11.5px;white-space:nowrap}
@media(max-width:640px){
 .snav{gap:6px;padding:7px 10px;margin:-14px -12px 12px;flex-wrap:wrap;max-width:100vw}
 .snav-t{display:none}
 .snav select{flex:1 1 96px;min-width:0;max-width:100%;padding:4px 6px;font-size:12px}
 .snav-a{margin-left:0;width:auto;flex:0 0 auto;flex-wrap:nowrap;justify-content:flex-end}
 .snav-a a{padding:3px 7px;font-size:11.5px}
 .snav-at{flex:1 1 100%;width:auto;text-align:right;margin-left:0;font-size:11px}
}
</style>
<script>
function rfWait(){
  var w=document.getElementById('rfw'); if(w) w.style.display='inline-flex';
  var s=document.getElementById('rfws'), base=null, tries=0;
  function loop(){
    tries++;
    if(tries>36){ if(s) s.textContent=' 暂未检测到更新，请手动刷新'; return; }
    if(s) s.textContent=' 检测中，最多再等 '+(36-tries)*5+' 秒';
    fetch('meta.json?t='+Date.now(),{cache:'no-store'}).then(function(r){
      return r.ok ? r.json() : null;
    }).then(function(j){
      var cur=(j&&j.built_at)||'';
      if(base===null){ base=cur; setTimeout(loop,4000); return; }
      if(cur && cur!==base){ location.href=location.pathname+'?t='+Date.now(); return; }
      setTimeout(loop,5000);
    }).catch(function(){ setTimeout(loop,5000); });
  }
  loop();
}
/* 财联社正文默认折三行，点一下展全文（手机上也够用） */
document.addEventListener('click',function(e){
  var t=e.target;
  while(t && t!==document.body){
    if(t.className && (' '+t.className+' ').indexOf(' clx ')>=0 &&
       (' '+t.className+' ').indexOf(' more ')>=0){
      t.classList.toggle('open'); return;
    }
    t=t.parentNode;
  }
});
/* 只有真的横向溢出才提示滑动，没溢出就不占地方 */
document.addEventListener('DOMContentLoaded',function(){
  document.querySelectorAll('.tw').forEach(function(t){
    if(t.scrollWidth>t.clientWidth+4){
      var d=document.createElement('div');
      d.className='swhint'; d.textContent='← 左右滑动看全部 →';
      t.parentNode.insertBefore(d,t.nextSibling);
    }
  });
});
</script>
"""


def dlabel(d):
    """20261130 -> 11-30 周一"""
    try:
        dt = datetime.date(int(d[:4]), int(d[4:6]), int(d[6:]))
        return '%s-%s 周%s' % (d[4:6], d[6:], WD[dt.weekday()])
    except Exception:
        return d


def read_metrics(d):
    f = os.path.join(OUT, d, 'metrics.json')
    if not os.path.exists(f):
        return {}
    try:
        return json.load(open(f, encoding='utf-8'))
    except Exception:
        return {}


def collect():
    """返回 [(日期, 有看板, 有竞价, 摘要)]，按日期升序"""
    rows = []
    if not os.path.isdir(OUT):
        return rows
    for d in sorted(os.listdir(OUT)):
        if not re.fullmatch(r'\d{8}', d):
            continue
        p = os.path.join(OUT, d)
        hb = os.path.exists(os.path.join(p, 'board.html'))
        ha = os.path.exists(os.path.join(p, 'auction.html'))
        if not (hb or ha):
            continue
        m = read_metrics(d)
        t = (m.get('temp') or {}).get('score')
        n = (m.get('market') or {}).get('n_zt')
        # 导航条上的日期标签只放「涨停家数」：温度和涨停细则放到页面顶部状态条，
        # 两边都写一遍会被手机宽度截断，还容易因为取整出现 18 / 18.5 两个数
        bits = []
        if n is not None:
            bits.append('涨停%s' % n)
        rows.append((d, hb, ha, ' · '.join(bits)))
    return rows


def refresh_btn(kind):
    """「立即更新」按钮：打开一个预填好的 GitHub issue，提交即触发 workflow 重建。

    不需要 token、不需要第三方服务；跑的是 GitHub 服务器，本机开不开机无关。
    """
    mode = 'auction' if kind == 'a' else 'close'
    tip = ('点下方绿色 Submit 提交后，GitHub 会自动重建%s，约 1 分钟后回到页面即可看到最新数据。'
           '（本按钮只在你主动点击时消耗一次运行，不依赖任何定时器）'
           % ('竞价确认线' if mode == 'auction' else '复盘看板'))
    url = ('https://github.com/howielaogai/board-structure/issues/new'
           '?title=refresh-%s&body=%s' % (mode, quote(tip.encode('utf-8'))))
    return ('<a class="snav-rf" href="%s" target="_blank" rel="noopener" '
            'onclick="rfWait()">⟳ 立即更新</a>' % url)


def nav_html(rows, cur, kind, is_index=False):
    """kind: 'b' 看板 / 'a' 竞价
    is_index: 首页（index.html）复用最新看板日的正文，但「竞价确认线」入口
    必须指向**最新竞价日**，否则今天已生成 a_<今日>.html 却仍跳昨天的竞价页。
    """
    hb_map = dict((r[0], r[1]) for r in rows)
    ha_map = dict((r[0], r[2]) for r in rows)
    b_dates = [r[0] for r in rows if r[1]]
    a_dates = [r[0] for r in rows if r[2]]
    opts = []
    for d, hb, ha, summ in sorted(rows, reverse=True):
        exists = hb if kind == 'b' else ha
        if not exists:
            continue
        href = '%s_%s.html' % (kind, d)
        text = dlabel(d) + ('　' + summ if summ and kind == 'b' else '')
        sel = ' selected' if d == cur else ''
        opts.append('<option value="%s"%s>%s</option>' % (href, sel, text))
    if not opts:
        opts = ['<option>暂无</option>']
    # 切换「看板 / 竞价」的连接：只连真实存在的页面，避免 404
    links = []
    if kind == 'b':
        links.append('<a class="on" href="index.html">复盘看板</a>')
        if is_index:
            # 首页优先连最新竞价页（可能是今天，晚于最新看板日）
            a_target = a_dates[-1] if a_dates else None
        else:
            a_target = cur if ha_map.get(cur) else (a_dates[-1] if a_dates else None)
        if a_target:
            links.append('<a href="a_%s.html">竞价确认线</a>' % a_target)
    else:
        b_target = cur if hb_map.get(cur) else (b_dates[-1] if b_dates else None)
        if b_target:
            links.append('<a href="b_%s.html">复盘看板</a>' % b_target)
        links.append('<a class="on" href="javascript:;">竞价确认线</a>')
    # 数据生成时点：直接看产物文件的修改时间，一眼判断今天有没有更新
    at = ''
    try:
        f_m = os.path.join(OUT, cur, 'metrics.json')
        if os.path.exists(f_m):
            # 优先用脚本自己写下的生成时间（checkout 不会改它），能真实反映数据新旧
            at = (json.load(open(f_m, encoding='utf-8')).get('generated_at') or '')[5:16]
        if not at:
            f_at = os.path.join(OUT, cur, 'board.html' if kind == 'b' else 'auction.html')
            if os.path.exists(f_at):
                at = datetime.datetime.fromtimestamp(
                    os.path.getmtime(f_at)).strftime('%m-%d %H:%M')
    except Exception:
        pass
    if not at:
        # 兜底用构建时刻：checkout 会刷新 mtime，本机重建也一样，都不可靠
        at = datetime.datetime.now().strftime('%m-%d %H:%M')
    # 显示成「数据 12-01 · 抓取于 12-02 08:10」：
    # 数据日＝这份盘面属于哪个交易日；抓取时刻＝页面什么时候重建的（点按钮后能一眼确认生效）
    # 🚨 原来写「数据 12-01 · 08:10 刷新」，容易被读成「12-01 08:10」，跨日时会误判新旧
    day = '%s-%s' % (cur[4:6], cur[6:])
    _now = datetime.datetime.now()
    _today = _now.strftime('%m-%d')
    at_txt = (_now.strftime('%H:%M') if day == _today
              else _now.strftime('%m-%d %H:%M'))
    stamp = '<span class="snav-at">数据 %s · 抓取于 %s</span>' % (day, at_txt)
    rf = refresh_btn(kind)
    wait = ('<span class="snav-rf-w" id="rfw">已打开 GitHub，点绿色 Submit 提交后'
            '<span id="rfws"> 等待更新… 80 秒后自动刷新</span></span>')
    return ('<div class="snav"><span class="snav-t">盘面结构看板</span>'
            '<select onchange="if(this.value)location.href=this.value">%s</select>'
            '<span class="snav-a">%s%s</span>%s%s</div>'
            % (''.join(opts), ''.join(dict.fromkeys(links)), rf, wait, stamp))


def inject(src, nav, brief='', extra_css=''):
    if not os.path.exists(src):
        return None
    html = open(src, encoding='utf-8').read()
    if '</head>' in html:
        # 🚨 NAV_CSS 自带 <style>…</style>，额外 CSS 必须自己包一层 <style>，
        # 否则裸 CSS 落在 head 里会被浏览器整段忽略（12-02 线上无样式事故）
        block = ('<style>%s</style>' % extra_css) if extra_css else ''
        html = html.replace('</head>', block + NAV_CSS + '</head>', 1)
    m = re.search(r'<body[^>]*>', html)
    if m:
        i = m.end()
        html = html[:i] + nav + html[i:]
    else:
        html = NAV_CSS + nav + html
    # 今日结论区块插在导航条之后、盘面标题之前：
    # 用户打开就要先看到盘前/盘中/盘后，而不是先翻完昨天的盘面结构
    if brief:
        if nav and nav in html:
            html = html.replace(nav, nav + brief, 1)
        elif '<div class="wrap">' in html:
            html = html.replace('<div class="wrap">', brief + '<div class="wrap">', 1)
        else:
            m2 = re.search(r'<body[^>]*>', html)
            k = m2.end() if m2 else 0
            html = html[:k] + brief + html[k:]
    return html


BRIEF_DIR = os.path.join(BASE, 'data', 'sanping')
CLS_DIR = os.path.join(BASE, 'data', 'cls')
CLS_TTL = 900  # 秒：15 分钟内复用缓存，避免同一次构建重复抓

# 2026-12-02 决定：三屏不进网页。默认关闭，WITH_BRIEF=1 可恢复。
WITH_BRIEF = os.environ.get('WITH_BRIEF', '0').strip() == '1'


def ensure_cls(d, fresh=False):
    """财联社优先（子进程 + 75 秒硬超时），拿不到就用东财快讯兜底。
    海外 runner 访问 cls.cn 会挂住，超时必须能 kill 掉，否则整个 CI 卡死。
    fresh=True 时不复用缓存（「立即更新」按钮要的是当下最新消息）。
    """
    os.makedirs(CLS_DIR, exist_ok=True)
    ds = '%s-%s-%s' % (d[:4], d[4:6], d[6:])
    f = os.path.join(CLS_DIR, ds + '.json')
    if os.path.exists(f) and not fresh:
        try:
            old = json.load(open(f, encoding='utf-8'))
            ts = old.get('fetched_at') or ''
            age = (datetime.datetime.now()
                   - datetime.datetime.strptime(ts, '%Y-%m-%d %H:%M:%S')).total_seconds()
            if 0 <= age < CLS_TTL and old.get('items'):
                return old
        except Exception:
            pass

    def _save(data):
        # 抓空绝不能覆盖已有数据：财联社偶尔抽风返回 0 条，一旦写下去，
        # 昨天辛苦攒的 651 条消息就全没了（2026-12-02 08:13 真实踩过一次）
        try:
            if not (data.get('items')) and os.path.exists(f):
                old = json.load(open(f, encoding='utf-8'))
                if old.get('items'):
                    print('[cls] 本次抓到 0 条，保留已有 %d 条不覆盖'
                          % len(old['items']))
                    return old
        except Exception:
            pass
        try:
            json.dump(data, open(f, 'w', encoding='utf-8'), ensure_ascii=False)
        except Exception:
            pass
        return data

    # 1) 财联社
    tmp = os.path.join(CLS_DIR, '_cls_tmp.json')
    try:
        bud = float(os.environ.get('CLS_BUDGET', '75'))
        r = subprocess.run([sys.executable, os.path.join(BASE, 'cls_news.py'), '--out', tmp, ds],
                           timeout=bud + 25, capture_output=True, cwd=BASE)
        if r.returncode == 0 and os.path.exists(tmp):
            data = json.load(open(tmp, encoding='utf-8'))
            # 同一天两份数据：谁覆盖到更早的时刻留谁。
            # 深夜重跑时翻页窗口后移，会把上午的条目挤出去，不能让它盖掉更全的旧数据。
            if data.get('items') and os.path.exists(f):
                try:
                    old_d = json.load(open(f, encoding='utf-8'))
                    a = min([x['ts'] for x in data['items'] if x.get('ts')] or [0])
                    b = min([x['ts'] for x in (old_d.get('items') or []) if x.get('ts')] or [0])
                    if b and (not a or b < a):
                        print('[cls] 已有数据覆盖更早（%d 条），保留旧档不覆盖'
                              % len(old_d.get('items') or []))
                        return old_d
                except Exception:
                    pass
            if data.get('items'):
                print('[cls] %s 抓 %d 条，A/B 级 %d 条'
                      % (ds, data['count'], len(data.get('important') or [])))
                return _save(data)
        print('[cls] 无数据（退出码 %s），转东财快讯' % r.returncode)
    except subprocess.TimeoutExpired:
        print('[cls] 75 秒未完成，已终止，转东财快讯')
    except Exception as e:
        print('[cls] 失败：%s，转东财快讯' % e)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass

    # 2) 东财兜底
    try:
        sys.path.insert(0, BASE)
        import em_news
        data = em_news.prepare(day=ds)
        print('[em] %s 兜底抓 %d 条，重要 %d 条'
              % (ds, data['count'], len(data.get('important') or [])))
        return _save(data)
    except Exception as e:
        print('[em] 兜底也失败（不影响看板）：%s' % e)
        if os.path.exists(f):
            try:
                return json.load(open(f, encoding='utf-8'))
            except Exception:
                pass
        return None


def latest_brief():
    """data/sanping 里最新一天的三屏日期。
    盘中时段今天还没有收盘看板，但晨报/盘中已经产出，首页必须能显示，
    所以三屏的日期不再跟着「收盘看板」走。"""
    fs = sorted(glob.glob(os.path.join(BRIEF_DIR, '*.json')))
    if not fs:
        return ''
    return os.path.basename(fs[-1])[:10].replace('-', '')


def sixstep_data(d):
    f = os.path.join(OUT, d, 'sixstep.json')
    if not os.path.exists(f):
        return None
    try:
        return json.load(open(f, encoding='utf-8'))
    except Exception:
        return None


def sixstep_for(d):
    """六步盘面检查卡片（step8_sixstep.py 产出）。整天缺文件就返回空串。"""
    data = sixstep_data(d)
    if not data:
        return ''
    try:
        sys.path.insert(0, BASE)
        from render_sixstep import sixstep_html
        return sixstep_html(data)
    except Exception as e:
        print('[sixstep] %s 渲染失败：%s' % (d, e))
        return ''


def verify_for(d):
    """预测复盘卡（verify.json + auction.json）。2026-12-08 用户定：放到六步之后，
    复盘时不用翻到页底找。"""
    try:
        sys.path.insert(0, BASE)
        from step4_render import verify_html
        return verify_html(d)
    except Exception as e:
        print('[verify] %s 渲染失败：%s' % (d, e))
        return ''


def mine_for(d, latest=False):
    """我的两只：右侧信号与加仓位（step11_mine.py 产出）。
    首页要显示「当下」的信号，而首页的盘面可能还停在上一交易日，
    所以首页取 out/ 下最新一份 mine.json，历史页只取当天那份。"""
    f = None
    if latest:
        fs = sorted(glob.glob(os.path.join(OUT, '*', 'mine.json')))
        f = fs[-1] if fs else None
    else:
        p = os.path.join(OUT, d, 'mine.json')
        f = p if os.path.exists(p) else None
    if not f:
        return ('', '')
    try:
        sys.path.insert(0, BASE)
        from render_mine import mine_html, css as mine_css
        return (mine_html(json.load(open(f, encoding='utf-8'))), mine_css())
    except Exception as e:
        print('[mine] %s 渲染失败：%s' % (f, e))
        return ('', '')


def yao_for(d, latest=False):
    """抓妖板块（step12_yao.py 产出）。与 mine 同理：首页取最新一份。"""
    f = None
    if latest:
        fs = sorted(glob.glob(os.path.join(OUT, '*', 'yao.json')))
        f = fs[-1] if fs else None
    else:
        p = os.path.join(OUT, d, 'yao.json')
        f = p if os.path.exists(p) else None
    if not f:
        return ('', '')
    try:
        sys.path.insert(0, BASE)
        from render_yao import yao_html, css as yao_css
        return (yao_html(json.load(open(f, encoding='utf-8'))), yao_css())
    except Exception as e:
        print('[yao] %s 渲染失败：%s' % (f, e))
        return ('', '')


def head_for(d, six, met, prev_n=None):
    try:
        sys.path.insert(0, BASE)
        from render_head import head_html, css as head_css
        vf = os.path.join(OUT, d, 'verify.json')
        verify = None
        if os.path.exists(vf):
            try:
                verify = json.load(open(vf, encoding='utf-8'))
            except Exception:
                verify = None
        return (head_html(d, six, met, prev_n, verify), head_css())
    except Exception as e:
        print('[head] %s 渲染失败：%s' % (d, e))
        return ('', '')


def ma_for(d):
    """均线回踩池（step13_ma.py 产出）。首页取最新一份，历史页取当天那份。"""
    f = os.path.join(OUT, d, 'ma.json')
    if not os.path.exists(f):
        return ('', '')
    try:
        sys.path.insert(0, BASE)
        from render_ma import ma_html, css as ma_css
        return (ma_html(json.load(open(f, encoding='utf-8'))), ma_css())
    except Exception as e:
        print('[ma] %s 渲染失败：%s' % (d, e))
        return ('', '')


def lead_for(d):
    """日内带队三卡 + 三路归类卡。任一缺文件都不影响其余。"""
    f = os.path.join(OUT, d, 'lead.json')
    fs = os.path.join(OUT, d, 'sides.json')
    if not os.path.exists(f) and not os.path.exists(fs):
        return ('', '')
    try:
        sys.path.insert(0, BASE)
        from render_lead import lead_html, css as lead_css
        mid, mid_css = '', ''
        if os.path.exists(fs):
            try:
                from render_sides import sides_html, css as sides_css
                mid = sides_html(json.load(open(fs, encoding='utf-8')))
                mid_css = sides_css()
            except Exception as e2:
                print('[sides] %s 渲染失败：%s' % (d, e2))
        # 抱团票条并进带队卡（2026-12-08）：同一批封单数字不再发两遍
        hug = ''
        try:
            from step4_render import hug_html
            mf = os.path.join(OUT, d, 'metrics.json')
            if os.path.exists(mf):
                hug = hug_html(json.load(open(mf, encoding='utf-8')))
        except Exception as e3:
            print('[hug] %s 抱团条渲染失败：%s' % (d, e3))
        data = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else None
        return (lead_html(data, mid, hug), lead_css() + mid_css)
    except Exception as e:
        print('[lead] %s 渲染失败：%s' % (d, e))
        return ('', '')


def brief_for(d, cls=None, board_day=None):
    """读取 data/sanping/<YYYY-MM-DD>.json 并渲染；没有就返回空串

    2026-12-02 用户决定：三屏不再进网页（网页只放盘面结构、竞价、快讯，
    全部由 GitHub Actions 云端生成，不依赖本机）。
    代码保留，用环境变量 WITH_BRIEF=1 可临时恢复。"""
    if not WITH_BRIEF:
        return ''
    f = os.path.join(BRIEF_DIR, '%s-%s-%s.json' % (d[:4], d[4:6], d[6:]))
    if not os.path.exists(f):
        return ''
    try:
        sys.path.insert(0, BASE)
        from render_brief import brief_html
        data = json.load(open(f, encoding='utf-8'))
        if data.get('date') != '%s-%s-%s' % (d[:4], d[4:6], d[6:]):
            return ''
        return brief_html(data, cls, board_day=board_day)
    except Exception as e:
        print('[brief] %s 渲染失败：%s' % (d, e))
        return ''


def main():
    quiet = '--quiet' in sys.argv
    fresh = '--fresh' in sys.argv
    rows = collect()
    if not rows:
        print('!! out/ 下没有任何看板产物，先跑 run_all.py')
        return 1

    os.makedirs(SITE, exist_ok=True)
    # 清掉旧的页面文件（保留其他资源）
    for f in glob.glob(os.path.join(SITE, '[ba]_*.html')):
        try:
            os.remove(f)
        except OSError:
            pass

    # index.html 应指向「最近一个真正有看板的日子」；今天可能只有竞价页
    b_dates = [r[0] for r in rows if r[1]]
    latest = b_dates[-1] if b_dates else rows[-1][0]
    # 三屏单独取最新一天：盘中今天已有晨报/盘中提示，但收盘看板还没生成
    brief_day = (latest_brief() or latest) if WITH_BRIEF else latest
    cls_data = ensure_cls(max(latest, brief_day), fresh)
    written = []
    for i, (d, hb, ha, summ) in enumerate(rows):
        if hb:
            lead_h, lead_c = lead_for(d)
            mine_h, mine_c = mine_for(d, latest=(d == latest))
            yao_h, yao_c = yao_for(d, latest=(d == latest))
            met = read_metrics(d) or {}
            prev_n = None
            if i > 0:
                prev_n = ((read_metrics(rows[i - 1][0]) or {}).get('market') or {}).get('n_zt')
            head_h, head_c = head_for(d, sixstep_data(d), met, prev_n)
            ma_h, ma_c = ma_for(d)
            six_h = sixstep_for(d)
            ver_h = verify_for(d)
            h = inject(os.path.join(OUT, d, 'board.html'), nav_html(rows, d, 'b'),
                       brief_for(d, cls_data if d == latest else None,
                                 board_day=d) + head_h + mine_h + yao_h
                       + six_h + ver_h + lead_h + ma_h,
                       lead_c + mine_c + yao_c + head_c + ma_c)
            if h:
                p = os.path.join(SITE, 'b_%s.html' % d)
                open(p, 'w', encoding='utf-8').write(h)
                written.append(os.path.basename(p))
                if d == latest:
                    # 首页单独生成一次：竞价入口要指向最新竞价日（今天可能只有竞价页）
                    hi = inject(os.path.join(OUT, d, 'board.html'),
                                nav_html(rows, d, 'b', is_index=True),
                                brief_for(brief_day, cls_data, board_day=d)
                                + head_h + mine_h + yao_h + six_h + ver_h + lead_h + ma_h,
                                lead_c + mine_c + yao_c + head_c + ma_c)
                    open(os.path.join(SITE, 'index.html'), 'w',
                         encoding='utf-8').write(hi or h)
                    written.append('index.html')
        if ha:
            h = inject(os.path.join(OUT, d, 'auction.html'), nav_html(rows, d, 'a'))
            if h:
                p = os.path.join(SITE, 'a_%s.html' % d)
                open(p, 'w', encoding='utf-8').write(h)
                written.append(os.path.basename(p))

    # 供「立即更新」按钮轮询：判断数据是否已重新生成
    try:
        json.dump({'latest': latest,
                   'generated_at': (read_metrics(latest) or {}).get('generated_at') or '',
                   'built_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')},
                  open(os.path.join(SITE, 'meta.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False)
    except Exception as e:
        print('[meta] 写入失败：%s' % e)

    # 顺便把高清图也复制过去（若有）
    for d, hb, ha, summ in rows:
        for name in ('board_hd.png', 'auction_hd.png'):
            src = os.path.join(OUT, d, name)
            if os.path.exists(src):
                try:
                    shutil.copy2(src, os.path.join(SITE, '%s_%s' % (
                        'p' if name.startswith('board') else 'q', d + '.png')))
                except Exception:
                    pass

    if not quiet:
        print('站点目录: %s' % SITE)
        print('日期数: %d | 最新: %s' % (len(rows), dlabel(latest)))
        for w in written:
            print('  + %s' % w)
    return 0


if __name__ == '__main__':
    sys.exit(main())
