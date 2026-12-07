# -*- coding: utf-8 -*-
"""盘面结构看板 · 一键运行
用法: python run_all.py 20261130 [前一交易日]
说明: 独立模块，不触碰云端晨报/盘中/盘后三个定时任务。
"""
import sys, subprocess, os, time

BASE = os.path.dirname(os.path.abspath(__file__))


def run(script, *args):
    t0 = time.time()
    print('\n>>> %s %s' % (script, ' '.join(args)))
    try:
        sys.stdout.flush()
    except Exception:
        pass
    # 显式把父进程的输出流交给子进程。计划任务用 pythonw 启动时没有控制台，
    # 只靠句柄继承会让孙进程拿到无效 stdout，第一条 print 就静默崩溃（退出码 1、无输出）。
    kw = {'stdin': subprocess.DEVNULL}
    if sys.stdout is not None:
        kw['stdout'] = sys.stdout
        kw['stderr'] = sys.stderr if sys.stderr is not None else subprocess.STDOUT
    r = subprocess.run([sys.executable, os.path.join(BASE, script)] + list(args),
                       cwd=BASE, **kw)
    print('<<< %s 用时 %.1fs 退出码 %d' % (script, time.time() - t0, r.returncode))
    return r.returncode


def auto_dates():
    """自动推断：date=今天；prev=缓存里最近更早的涨停池日期；has_today=今天是否已有涨停池

    「立即更新」按钮可能在任意时刻被点：
      · 盘中/盘后（09:15 之后）→ 正常抓今天
      · 凌晨、周末、开盘前 → 今天不可能有数据，改走「只重建最近交易日的页面」，
        这样财联社深夜/周末的新消息也能刷进来，且不白等 90 秒重试
    """
    import glob, re, datetime
    now = datetime.datetime.now()
    today = now.strftime('%Y%m%d')
    cache = os.path.join(BASE, 'cache')
    have = sorted(set(re.findall(r'pool_(\d{8})\.json',
                                 ' '.join(os.listdir(cache)))))
    earlier = [x for x in have if x < today]
    prev = earlier[-1] if earlier else ''
    # 今天该不该抓数据，只能按「时段」判断，不能按「cache 里有没有文件」判断：
    # 15:10 收盘那次是当天第一次跑，cache 里当然还没有 pool_<今天>.json，
    # 若用「有没有文件」当判据，会把收盘任务误判成非交易时段而跳过抓取。
    has_today = True
    if now.weekday() >= 5:
        has_today = False                    # 周六日
    elif now.hour < 9 or (now.hour == 9 and now.minute < 15):
        has_today = False                    # 开盘前，集合竞价都没开始
    return today, prev, has_today


def rebuild_only(date):
    """只重渲染页面并重建站点（重新抓消息面），不重跑涨停池抓取。"""
    if run('step4_render.py', date) != 0:
        print('!! step4_render.py 失败')
        return 1
    run('build_site.py', '--quiet', '--fresh')
    print('\n完成（仅重建）: out/%s/board.html' % date)
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--auto':
        date, prev, has_today = auto_dates()
        print('自动模式：%s（前一交易日 %s，今日已有涨停池=%s）'
              % (date, prev or '未知', has_today))
        # 非交易时段（凌晨/周末/开盘前）：今天不会有数据，只重建最近交易日的页面
        if not has_today and prev:
            print('非交易时段，改为只重建 %s 的页面（不重跑涨停池抓取）' % prev)
            return rebuild_only(prev)
        if not prev:
            print('!! 找不到前一交易日的涨停池，先手工指定：python run_all.py 20261201 20261130')
            return 1
    else:
        date = sys.argv[1] if len(sys.argv) > 1 else '20261130'
        prev = sys.argv[2] if len(sys.argv) > 2 else '20261127'
    steps = [
        ('step1_pool.py', date, '--force'),
        ('step2_concept.py', date, '--force'),
        ('step3_calc.py', date, prev),
        ('step3b_trend.py', date),
        ('step3c_backtest.py', date),
    ]
    for s, *a in steps:
        rc = run(s, *a)
        if rc != 0:
            # step1 的 2 = 当日无涨停池（休市/接口未更新），属于「正常跳过」不是失败
            if s == 'step1_pool.py' and rc == 2:
                print('!! 当日无涨停池数据，按跳过处理（不部署）')
                return 2
            print('!! %s 失败，中止' % s)
            return 1

    # 复盘打分：昨日看板的预测 vs 今日实际（缺昨日 metrics 就跳过，不中断）
    mf = os.path.join(BASE, 'out', prev, 'metrics.json')
    if os.path.exists(mf):
        run('step6_verify.py', prev, date)
    else:
        print('\n[跳过复盘] 没有 %s 的看板数据（out/%s/metrics.json）' % (prev, prev))

    # 次日预判：必须在 step3c 之后（用得到回测表）、step4 之前（要进页面）
    if run('step7_predict.py', date, '--eval') != 0:
        print('!! step7_predict.py 失败')

    # 六步盘面检查：要读 metrics，必须在 step3 之后；页面由 build_site 注入
    if run('step8_sixstep.py', date) != 0:
        print('!! step8_sixstep.py 失败（不阻断，页面少一块）')

    # 日内带队分析：要读涨停池/炸板池/metrics/pred，必须在 step7 之后
    if run('step9_lead.py', date) != 0:
        print('!! step9_lead.py 失败（不阻断，页面少一块）')

    # 个股三路归类（老周期/新周期/超跌）：要读涨停池+概念+快讯，需联网取 20 日跌幅
    if run('step10_sides.py', date) != 0:
        print('!! step10_sides.py 失败（不阻断，页面少一块）')

    # 持仓两只的右侧信号与加仓位：只依赖日 K，跟当日盘面无关，单独兜一层
    if run('step11_mine.py', date) != 0:
        print('!! step11_mine.py 失败（不阻断，页面少一块）')

    # 抓妖筛选：多隆 12-03 九条，要读涨停池+炸板池+概念+逐只日 K
    if run('step12_yao.py', date) != 0:
        print('!! step12_yao.py 失败（不阻断，页面少一块）')

    # 均线回踩池：全市场 500 天日 K 扫五条均线（20/30/60/120/365），
    # 一次要拉 5,500 只，约 4 至 6 分钟；当天有效缓存会复用，重跑不再等
    if run('step13_ma.py', date) != 0:
        print('!! step13_ma.py 失败（不阻断，页面少一块）')

    # 最后渲染，这样复盘卡与竞价卡都会进页面
    if run('step4_render.py', date) != 0:
        print('!! step4_render.py 失败')
        return 1

    # 同步一份到工作区根目录的 boards/，方便直接找
    try:
        import shutil
        dst_dir = os.path.abspath(os.path.join(BASE, '..', '..', 'boards'))
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, '盘面结构看板-%s.html' % date)
        shutil.copy2(os.path.join(BASE, 'out', date, 'board.html'), dst)
        print('副本: %s' % dst)
    except Exception as e:
        print('[副本复制失败] %s' % e)

    # 重建静态站点（网页版）
    try:
        import subprocess as _sp
        r = _sp.run([sys.executable, os.path.join(BASE, 'build_site.py'), '--quiet'], cwd=BASE)
        print('[站点] build_site 退出码 %d' % r.returncode)
    except Exception as e:
        print('[站点重建失败] %s' % e)

    print('\n完成: out/%s/board.html' % date)
    return 0


if __name__ == '__main__':
    sys.exit(main())
