# 复算、核验与更新

[返回项目](../README.md) · [策略手册](strategy.md) · [信号与数据来源](signals.md) · [看板说明](../dashboard/README.md)

## 取出一个独立副本

已下载项目压缩包时，解压并进入含 `cr18/`、`tests/` 和 `data/` 的目录即可。使用 Git 克隆时，可以只检出本项目。

```bash
git clone --filter=blob:none --sparse https://github.com/GeJin0425/my-trading-lab.git
cd my-trading-lab
git sparse-checkout set trading_lab/cr18
cd trading_lab/cr18
```

以下命令均从这个目录执行。Windows 上可用 `py -3` 替换 `python`。主程序无网络请求，已在 Python 3.12 验证。可直接用近期浏览器打开 `dashboard/index.html`。GitHub 的文件预览显示源码，须保留整个目录在本地打开。

## 常用命令

| 命令 | 目的 |
|---|---|
| `python -m cr18` | 生成信号、执行交易、汇总指标，然后核验冻结结果 |
| `python -m cr18 --output my-run` | 在指定目录输出同一份结果 |
| `python -m cr18 --no-verify` | 脱离核对表运行，保留日期、有效性和会计恒等检查 |
| `python -m cr18 --fee-bps 20` | 单边费用调至 0.20%，结果写入 build-fee-20，避免覆盖标准情景 |
| `python -m cr18.funds --output build/etf_total_returns.csv` | 用 16 次分红重建四只基金的归一净值并核验 |
| `python -m unittest discover -s tests -v` | 全套边界、回归、费用、数据和图表测试 |
| `python tools/sync_dashboard.py --check` | 核对标准输出与交互看板一致 |
| `python dashboard/hero.py --check` | 核对 README 净值与回撤图 |
| `python tools/export_dashboard.py` | 打包单个可离线打开的 build/CR18-V3.html |
| `python tools/handbook.py --figures-only` | 从标准输出重绘手册内的两张图 |

标准运行会替换目标目录下同名的生成文件。使用 `--output` 保留独立试算。若复算未通过，请检查本次运行返回码，避免把旧文件当作新结果。

## 数据怎样进入账户

1. [signals.py](../cr18/signals.py) 读取 `data/signals/`。用成分篮子和复权收盘重算均线宽度，用指数点位重算月度预算，用 510880 收盘与已发生分红重算红利持有状态。
2. [portfolio.py](../cr18/portfolio.py) 读取上一步新生成的两张表及 `data/market.csv`，用全收益点位计算 Q 和分位。先按昨天的份额估值，再按已生效的目标成交。交易日对齐、预算合计、费用守恒或仓位加总未通过时中止。
3. [report.py](../cr18/report.py) 输出持仓、月调、费用、年度收益、净值与回撤。参考表位于 `data/reference/`，只有结果核对才会读取。费率改变时无需与标准净值相等。
4. [funds.py](../cr18/funds.py) 使用 `data/etf/` 独立检查四只基金的总收益序列。510880 的信号价与持仓估值价用途不同。前者用于偏离率和 RSI，后者反映分红再投资。

### 输出字典

| 生成文件 | 一行代表什么 | 单位与关键字段 |
|---|---|---|
| signals.csv | 一个收盘日，含首个信号日 | D 列数值 6 表示 6%，持股状态为 1，下一交易日目标另列 |
| monthly_inputs.csv | 一个预算观察日 | 波动率、宽度和预算均为小数，执行日为空的尾行仅是试算 |
| budgets.csv | 一次生效的月度预算 | 0.10 表示 10%，含信号日和执行日 |
| states.csv | 一个交易日的实际红利状态 | 0 表示防守，1 表示持有 510880 |
| monthly.csv | 一次成长仓决策 | Q、P、选择、预算和切换标记，含首次建仓 |
| daily.csv | 一日收盘 | 三大类及分项都是总账户占比，不可重复相加，明细显示至百万分之一个百分点 |
| trades.csv | 一次月调或红利切换 | 以初始资产为 1，列出调前净值、计费成交额、费用、调后净值 |
| nav.csv | 一个收盘日 | V3 与 H00300 以共同起点归一 |
| annual.csv | 一个自然年内的有效区间 | 含首末两个不完整年度，显示实际起止收盘日 |
| summary.json | 整个区间 | 复合年化、年化波动、最大回撤、峰谷日期等，收益为小数 |

### 核验容差和时间口径

- 标准日终净值与原记录的绝对差须不高于 1e−10。百分数允许约一个显示单位的尾差。份额汇总前按未舍入数值计算，CSV 用最大余数法分配舍入尾差。
- 组合实际年化波动是相邻净值收益率样本标准差乘 √242。预算模型估算的是假设两只股票指数的风险。两者含义不同。
- 高换手会放大摩擦。用 0、10、20、30 个基点进行单边费用试算，年化收益分别约为 20.19%、19.14%、18.10%、17.07%。按月合并净交易，月中按卖出和买入两侧分别计费。
- 成长仓信号和上证红利状态以 T 日信息判断，T+1 指下一交易日收盘。月内仅有红利切换时，成长份额和控波现金维持原值。首日建仓视为已持有，不计费。
- 股票可交易性、申赎清单代理、整手、税务和分红到账等限制可能让实际表现偏离研究快照。

## 怎样延伸数据

仓库是截至 2026-12-25 的研究版本。未配置自动抓取、推送或交易。更新建议在单独分支完成，先保留原快照供回归。

1. 使用[数据来源清单](signals.md)补齐所有缺失交易日。更新 market、indices、dividend_etf、基金原始行情及分红表。检查两处 399606 逐日一致，指数与基金日历相同。
2. 月末用当期申赎名单补充 baskets，并补齐新股的历史行情和已生效的复权因子。禁止把今天的成分名单填入过去。确认月末篮子、完整的 120 日收益及前三个月的宽度来源齐备。
3. 运行 `python -m cr18 --no-verify --output next-run`，逐行比较重叠区间。若差异来自行情源修订，保留原值、修订值、日期与依据，再决定是否更新核对表。不要将新结果直接复制成自己的验收依据。
4. 复核信号日、执行日、成交额和调后权重。缺少下一交易日时只能观察末日信号。特别注意复权价格尺度、分红日和卖出阈值。
5. 看板生成器当前锁定本次区间。扩展时同步调整日期、窗口、分位正好居中时的双持显示、静态说明和测试预期。生成新快照后再更新手册中的日期、指标和历史案例。

## 在线静态看板

[打开 CR18 看板](https://gejin0425.github.io/my-trading-lab/) · [轮动信号](https://gejin0425.github.io/my-trading-lab/#signals) · [调仓明细](https://gejin0425.github.io/my-trading-lab/#ledger) · [收益分析](https://gejin0425.github.io/my-trading-lab/#returns)

网页使用与离线看板相同的 V3 研究快照。它不抓取每日行情，页面数据日期以快照最后一个交易日为准。更新历史样本前，请先完成上节的数据和验收口径复核，再从本项目目录运行以下命令。

```bash
python3 -m cr18
python3 -m cr18.funds
python3 tools/build_public.py
python3 -m unittest discover -s tests -q
python3 tools/build_public.py --check
```

本地打开 [public/index.html](../public/index.html) 即可预览，文件要与同目录的脚本、样式和图标放在一起。旧版 `dashboard/` 仍可独立使用。

- `public/data.js` 只保存聚合模拟结果和规则观察值。生成器逐日复核账户、已执行月度目标、红利状态、交易前后市值与费用。末日试算单列，不作为已执行目标。
- 复盘日控制持仓和信号。上方统计及收益贡献使用所选区间两端的收盘净值。贡献按每日调仓前市值减前一日收盘持仓市值计算，交易费用单列。费用贡献以区间期初净值为分母，逐日费用率以当日调仓前净值为分母。
- [发布工作流](../../../.github/workflows/cr18-pages.yml) 在 `master` 收到本项目或流程文件的变更后运行，也可从 Actions 手动触发。先重放冻结样本、核验数据与脚本，再将九个静态文件单独发布到 GitHub Pages。输入行情、其他项目和构建目录不进入发布包。
- 仅推送工作流或页面改动不会延长数据日期。若公开数据与重新计算的结果不同，部署会中止，需先复核差异。

## 二次发布

在标准复算后，依次运行 `python tools/sync_dashboard.py` 和 `python dashboard/hero.py`。全量快照保存在本地 JS 中，无需服务器。早期比值与预算由 `data/context.json` 提供，只用于展示。

PDF 源文是 [strategy.md](strategy.md)。重排六页 PDF 时额外需要 Pandoc、Playwright、Chromium 与 Noto Sans CJK SC 字体，运行 `python tools/handbook.py`。脚本不联网，生成前会检查页脚间距和图片加载。旧版研究的依赖、输入和结果说明见[历史研究入口](../archive/CHANGELOG.md)。
