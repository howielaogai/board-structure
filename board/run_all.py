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
    """自动推断：date=今天；prev=缓存里最近更早的涨停池日期"""
    import glob, re, datetime
    today = datetime.datetime.now().strftime('%Y%m%d')
    cache = os.path.join(BASE, 'cache')
    have = sorted(set(re.findall(r'pool_(\d{8})\.json',
                                 ' '.join(os.listdir(cache)))))
    earlier = [x for x in have if x < today]
    prev = earlier[-1] if earlier else ''
    return today, prev


def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--auto':
        date, prev = auto_dates()
        print('自动模式：%s（前一交易日 %s）' % (date, prev or '未知'))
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
        if run(s, *a) != 0:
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
