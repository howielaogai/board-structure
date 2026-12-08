# -*- coding: utf-8 -*-
"""第六步：次日复盘打分 —— 把昨天的预测逐条对答案

用法：
  python step6_verify.py 20261130 20261201
说明：独立模块，不触碰云端晨报/盘中/盘后三个定时任务。
"""
import sys, os, json
from common import OUT, CACHE, to_json, from_json, exists


def load(path, default=None):
    if exists(path):
        try:
            return from_json(path)
        except Exception:
            return default
    return default


def main():
    if len(sys.argv) < 3:
        print('usage: python step6_verify.py <预测日> <验证日>')
        return 2
    pred, cur = sys.argv[1], sys.argv[2]

    m_prev = load(os.path.join(OUT, pred, 'metrics.json'))
    m_cur = load(os.path.join(OUT, cur, 'metrics.json'))
    if not m_prev or not m_cur:
        print('缺少 metrics：pred=%s cur=%s' % (bool(m_prev), bool(m_cur)))
        return 1

    a = load(os.path.join(OUT, cur, 'auction.json'))
    # 🚨 2026-12-08 改：涨停家数与缩水概率统一从 pred.json 取（六因子近邻），
    #    不再用 backtest.recent3y 的「同档位中位」——那是单因子切法，
    #    12-07 当日 51 家落在 33至69 档、档内中位 51 家，次日实际 108 家直接打穿。
    #    页面「六步·次日推演」「竞价页·昨日预测」也读同一份 pred.json，三处必须一致。
    P = load(os.path.join(OUT, pred, 'pred.json')) or {}

    pz = m_prev['backtest']['recent3y']
    pa = m_prev['backtest']['all']
    prev_zt = m_prev['market']['n_zt']
    cur_zt = m_cur['market']['n_zt']
    cur_zb = m_cur['market']['n_zb']
    cur_lb = m_cur['market']['lb_cnt']
    cur_max = m_cur['market']['max_lb']
    prev_max = m_prev['market']['max_lb']
    cur_adv = m_cur['market']['adv_ratio']

    items = []

    # ① 涨停家数：近邻中位与 p15/p85 区间（pred.json 为准，缺失才退回旧档位表）
    nz = P.get('next_zt') or {}
    if nz.get('p50') is not None:
        mid = nz['p50']
        lo, hi = nz.get('p15') or int(mid * 0.7), nz.get('p85') or int(mid * 1.35)
        src = '近邻中位'
    else:
        mid = int(pz['next_zt_median'])
        lo, hi = int(mid * 0.7), int(mid * 1.35)
        src = '档位中位'
    items.append({
        'name': '次日涨停家数',
        'pred': '%s %d 家（区间 %d 至 %d）' % (src, mid, lo, hi),
        'actual': '%d 家' % cur_zt,
        'hit': lo <= cur_zt <= hi,
        'note': '较前日 %d 家 %+.1f%%' % (prev_zt, (cur_zt / prev_zt - 1) * 100),
    })

    # ② 缩水方向
    shrink_pred = P.get('shrink_p')
    if shrink_pred is None:
        shrink_pred = pz['shrink_ratio']
    actual_shrink = cur_zt < prev_zt
    items.append({
        'name': '涨停缩水方向',
        'pred': '缩水概率 %.1f%%' % shrink_pred,
        'actual': '缩水' if actual_shrink else '未缩水',
        'hit': (shrink_pred >= 50) == actual_shrink,
        'note': '%d → %d 家' % (prev_zt, cur_zt),
    })

    # ③ 最高连板
    items.append({
        'name': '最高连板',
        'pred': '从 %d 板起降档' % prev_max,
        'actual': '%d 板' % cur_max,
        'hit': cur_max <= prev_max,
        'note': '连板家数 %d' % cur_lb,
    })

    # ④ 竞价确认线（若当日 9:25 跑过）
    if a:
        lvl = a['level']
        # 可证伪：竞价档位 -> 当日上涨占比落点
        ok = ((lvl == 'hot' and cur_adv >= 60) or
              (lvl == 'flat' and 45 <= cur_adv < 60) or
              (lvl == 'weak' and cur_adv < 45))
        items.append({
            'name': '竞价档位兑现',
            'pred': '%s（中位 %+.2f%%·高开 %.1f%%）→ 当日上涨≥%s' % (
                a['verdict'], a['median'], a['up_ratio'],
                '60%' if lvl == 'hot' else ('45%' if lvl == 'flat' else '<45%')),
            'actual': '当日上涨 %.1f%%' % cur_adv,
            'hit': ok,
            'note': '竞价只测开盘情绪，不等于全天走强',
        })

    # ⑤ 题材延续：昨日前 5 题材今日是否仍在前 5
    # 🚨 2026-12-08 修：原来取 themes_main_top（按行业/主概念家数排），
    #    而页面上「题材强度」取 themes_raw_top（概念综合分排）——两套榜不同源，
    #    结果页面上写「留下的是：汽车电子」，可题材强度榜里根本找不到汽车电子，
    #    用户一眼看成数据错了。统一到综合分那套，与页面上看到的榜一致。
    prev_th = [t['name'] for t in (m_prev.get('themes_raw_top') or [])[:5]]
    cur_th = [t['name'] for t in (m_cur.get('themes_raw_top') or [])[:5]]
    keep = [t for t in prev_th if t in cur_th]
    items.append({
        'name': '题材延续（前 5 留几个）',
        'pred': '历史仅 6.2%（随机 3.9%）→ 多数不延续',
        'actual': '%d/5 留下' % len(keep),
        'hit': len(keep) <= 2,
        'note': '留下的是：%s' % ('、'.join(keep) if keep else '无'),
    })

    hit_n = sum(1 for x in items if x['hit'])
    res = {
        'pred_date': pred, 'cur_date': cur,
        'items': items,
        'score': {'hit': hit_n, 'total': len(items)},
        'prev_theme5': prev_th, 'cur_theme5': cur_th,
        'cur_stats': {'zt': cur_zt, 'zb': cur_zb, 'lb': cur_lb,
                      'max_lb': cur_max, 'adv': cur_adv,
                      'amt_yi': m_cur['market']['amt_yi'],
                      'temp': m_cur['temp']['score']},
    }
    d = os.path.join(OUT, cur)
    os.makedirs(d, exist_ok=True)
    to_json(os.path.join(d, 'verify.json'), res)

    print('')
    print('=' * 68)
    print('%s 对 %s 的预测复盘：%d/%d 命中' % (cur, pred, hit_n, len(items)))
    print('=' * 68)
    for x in items:
        print('%s %-18s 预测 %-28s 实际 %-24s %s' %
              ('✓' if x['hit'] else '✗', x['name'], x['pred'], x['actual'], x['note']))
    print('=' * 68)
    return 0


if __name__ == '__main__':
    sys.exit(main())
