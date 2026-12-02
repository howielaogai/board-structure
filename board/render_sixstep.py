# -*- coding: utf-8 -*-
"""把 step8_sixstep.py 产出的 sixstep.json 渲染成看板顶部的一张卡片。

只负责排版，不做任何判断；文字全部照抄 JSON，避免渲染层二次加工出错。
"""
import html

TONE = {
    'good': ('#B42318', '#FEF0EC', '强'),
    'mid': ('#185FA5', '#E9F2FB', '中'),
    'warn': ('#B45309', '#FEF4E6', '弱'),
    'bad': ('#0F6E56', '#E6F5EF', '差'),
}

CSS = """
.sx{margin:14px 0 18px;border:1px solid #E3E5EA;border-radius:12px;background:#fff;overflow:hidden}
.sx-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:13px 15px 10px;border-bottom:1px solid #EEF0F4}
.sx-h h2{margin:0;font-size:15px;font-weight:600;color:#1A1D24}
.sx-h span{font-size:12px;color:#8A909C}
.sx-read{margin:0;padding:11px 15px;font-size:13px;line-height:1.65;color:#3A4150;background:#FAFBFC;border-bottom:1px solid #EEF0F4}
.sx-l{margin:0;padding:6px 0;list-style:none}
.sx-i{display:flex;gap:11px;padding:10px 15px;align-items:flex-start}
.sx-i+.sx-i{border-top:1px solid #F3F4F7}
.sx-n{flex:0 0 20px;height:20px;border-radius:50%;font-size:11px;font-weight:600;line-height:20px;text-align:center;color:#fff;background:#8A909C;margin-top:1px}
.sx-b{flex:1 1 auto;min-width:0}
.sx-t{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}
.sx-t b{font-size:13px;font-weight:600;color:#1A1D24}
.sx-t em{font-style:normal;font-size:11px;font-weight:600;padding:1px 7px;border-radius:4px;white-space:nowrap}
.sx-v{margin-top:3px;font-size:13px;color:#2A2F3A;word-break:break-word}
.sx-note{margin-top:2px;font-size:11.5px;line-height:1.55;color:#8A909C;word-break:break-word}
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
        out.append('<span class="sx-n" style="background:%s">%s</span>' % (
            color, s.get('no', '')))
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
