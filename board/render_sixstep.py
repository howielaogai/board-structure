# -*- coding: utf-8 -*-
"""把 step8_sixstep.py 产出的 sixstep.json 渲染成看板顶部的一张卡片。

只负责排版，不做任何判断；文字全部照抄 JSON，避免渲染层二次加工出错。
"""
import html

TONE = {
    'good': ('#F0564F', '#2E1A1C', '强'),
    'mid': ('#6FA8DC', '#182635', '中'),
    'warn': ('#E8B44A', '#2B2216', '弱'),
    'bad': ('#3FD18B', '#16281F', '差'),
}

CSS = """
.sx{margin:14px 0 18px;border:1px solid #232833;border-radius:12px;background:#141821;overflow:hidden}
.sx-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:13px 15px 10px;border-bottom:1px solid #232833}
.sx-h h2{margin:0;font-size:15px;font-weight:600;color:#E6EAEF}
.sx-h span{font-size:12px;color:#7C8798}
.sx-read{margin:0;padding:11px 15px;font-size:13px;line-height:1.65;color:#C3CBD7;background:#151A22;border-bottom:1px solid #232833}
.sx-l{margin:0;padding:6px 0;list-style:none}
.sx-i{display:flex;gap:11px;padding:10px 15px;align-items:flex-start}
.sx-i+.sx-i{border-top:1px solid #1F242E}
.sx-n{flex:0 0 20px;height:20px;border-radius:50%;font-size:11px;font-weight:600;line-height:20px;text-align:center;color:#A9B3C1;background:#1D222B;margin-top:1px}
.sx-b{flex:1 1 auto;min-width:0}
.sx-t{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}
.sx-t b{font-size:13px;font-weight:600;color:#E6EAEF}
.sx-t em{font-style:normal;font-size:11px;font-weight:600;padding:1px 7px;border-radius:4px;white-space:nowrap}
.sx-v{margin-top:3px;font-size:13px;color:#D5DCE5;word-break:break-word}
.sx-note{margin-top:2px;font-size:11.5px;line-height:1.55;color:#7C8798;word-break:break-word}
@media(max-width:640px){
.sx-h h2{font-size:14px}
.sx-read{font-size:12.5px;padding:10px 12px}
.sx-i{padding:9px 12px;gap:9px}
.sx-v{font-size:12.5px}
.sx-note{font-size:11px}
}
"""


def four(s):
    """四选一：优先取末尾括号里的关键量，没有就用原值。"""
    return s.get('v') or ''


def sixstep_html(data):
    if not data or not data.get('steps'):
        return ''
    d = data.get('date') or ''
    label = '%s-%s' % (d[4:6], d[6:8]) if len(d) == 8 else d
    out = ['<style>%s</style>' % CSS,
           '<section class="sx">',
           '<div class="sx-h"><h2>六步盘面检查</h2>',
           '<span>%s 收盘 · 规则判定，非投资建议</span></div>' % label]
    read = data.get('read')
    if read:
        out.append('<p class="sx-read">%s</p>' % html.escape(read))
    out.append('<ol class="sx-l">')
    for s in data['steps']:
        color, bg, _ = TONE.get(s.get('tone'), TONE['mid'])
        out.append('<li class="sx-i">')
        # 🚨 深色下圆形序号不能再用「亮色底 + 白字」：TONE 前半是强调色（浅底那版当过
        #    圆底用），直接拿来当底色会出现白字压亮绿/亮琥珀，对比度只有 1.9。
        #    现在圆底用同族深色、字用强调色，跟标签一致。
        out.append('<span class="sx-n" style="background:%s;color:%s">%s</span>' % (
            bg, color, s.get('no', '')))
        out.append('<div class="sx-b"><div class="sx-t">')
        out.append('<b>%s</b>' % html.escape(s.get('k', '')))
        out.append('<em style="color:%s;background:%s">%s</em>' % (
            color, bg, html.escape(s.get('j', ''))))
        out.append('</div><div class="sx-v">%s</div>' % html.escape(four(s)))
        if s.get('note'):
            out.append('<div class="sx-note">%s</div>' % html.escape(s['note']))
        out.append('</div></li>')
    out.append('</ol></section>')
    return ''.join(out)
