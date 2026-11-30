# 盘面结构看板（云端自动版）

A 股每日盘面结构看板：涨停密度、连板梯队、封板率、题材聚合、三层个股、抱团票、
历史同状态回测、次日竞价确认线。

**全部逻辑跑在 GitHub 服务器上，不需要本机开机、不需要 WorkBuddy 客户端。**

## 每天自动做什么

| 北京时间 | 任务 | 产物 |
|---|---|---|
| 09:26 | 竞价确认线：昨日涨停股今开溢价中位数、高开占比、强弱判定 | `a_YYYYMMDD.html` |
| 15:20 | 收盘看板：温度、涨停/炸板/连板、题材、三层个股、抱团、回测；顺带给昨日预测打分 | `b_YYYYMMDD.html` |

跑完自动把当天页面发布到 GitHub Pages，手机浏览器直接看。

## 目录

```
board/                 抓取与渲染脚本（纯 Python 标准库，无第三方依赖）
  step1_pool.py        三池 + 全市场快照
  step2_concept.py     涨停股题材标签
  step3_calc.py        温度、题材打分、连板
  step3b_trend.py      三层个股、抱团票
  step3c_backtest.py   历史同状态回测
  step4_render.py      看板 HTML
  step5_auction.py     竞价确认线
  step6_verify.py      昨日预测复盘打分
  run_all.py           一键跑收盘全流程
  build_site.py        汇总成静态站点
  cache/               每日原始数据缓存（回写仓库，用于算「昨涨停」「前一交易日」）
  out/                 每日产物
sentiment/data/        回测与全市场股票池所需的两份基础数据
site/                  GitHub Pages 根目录（自动生成，勿手改）
```

## 手动跑一次

仓库页 → Actions → 盘面结构看板 → Run workflow → 选 close 或 auction。

本地跑：

```bash
python board/run_all.py --auto        # 收盘看板
python board/step5_auction.py --auto  # 竞价确认线
```

## 首次启用（只做一次）

1. Settings → Pages → Build and deployment → Source 选 **GitHub Actions** → Save。
2. Settings → Actions → General → Workflow permissions 选 **Read and write permissions** → Save。
   （否则每天回写数据那步会 403）

之后每次 workflow 跑完会自动发布，地址形如 `https://<用户名>.github.io/<仓库名>/`。

## 注意

- 休市日涨停池为 0，脚本会自动跳过、不生成空页面。
- GitHub 的定时任务高峰可能延迟几分钟，不影响结果：开盘价 9:25 定盘后当天不变。
- 数据回写仓库需要 workflow 的 `contents: write` 权限（已配置）。
