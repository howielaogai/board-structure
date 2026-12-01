# -*- coding: utf-8 -*-
"""把当天三屏 Markdown 同步成看板的「今日结论」并重建站点。

用法：
    python sync_brief.py <三屏.md> [YYYY-MM-DD]
说明：
  · 不给日期时按今天算
  · 解析出的盘后块日期与目标日期不一致 → 不落盘、返回 3（防云端盘后还没写完时把昨天当今天）
  · 成功后自动重建 board_site/，随后由调用方部署
"""
import io
import json
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'data', 'sanping')


def main():
    if len(sys.argv) < 2:
        print('usage: python sync_brief.py <三屏.md> [YYYY-MM-DD]')
        return 2
    md = sys.argv[1]
    if not os.path.exists(md):
        print('找不到文件：%s' % md)
        return 2
    import datetime
    date = sys.argv[2] if len(sys.argv) > 2 else datetime.datetime.now().strftime('%Y-%m-%d')
    if len(date) == 8:
        date = '%s-%s-%s' % (date[:4], date[4:6], date[6:])

    tmp = os.path.join(BASE, '..', 'tmp', 'brief_parsed.json')
    os.makedirs(os.path.dirname(os.path.abspath(tmp)), exist_ok=True)
    r = subprocess.run([sys.executable, os.path.join(BASE, 'parse_sanping.py'), md, tmp],
                       cwd=BASE)
    if r.returncode != 0:
        print('解析失败')
        return 1

    d = json.load(io.open(tmp, encoding='utf-8'))
    if d.get('date') != date:
        print('!! 三屏里最新的盘后块是 %s，与目标日 %s 不一致（云端盘后可能还没写完）'
              % (d.get('date'), date))
        print('   本次不落盘，保持现有页面不变')
        return 3

    os.makedirs(DATA, exist_ok=True)
    dst = os.path.join(DATA, '%s.json' % date)
    io.open(dst, 'w', encoding='utf-8').write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print('已写入 %s' % dst)

    p = d['post']
    print('  明日基调：%s' % (p.get('outlook') or {}).get('tone', '未取到'))
    print('  持仓：%s' % '、'.join('%s %s' % (h['name'], h['verdict'])
                                 for h in (p.get('holdings') or [])))
    print('  预测卡：%d 只 | 事件跟踪：%d 只'
          % (len((p.get('pickCard') or {}).get('picks') or []), len(p.get('events') or [])))

    r = subprocess.run([sys.executable, os.path.join(BASE, 'build_site.py')], cwd=BASE)
    if r.returncode != 0:
        print('站点重建失败')
        return 1
    print('完成，可以部署 board_site/')
    return 0


if __name__ == '__main__':
    sys.exit(main())
