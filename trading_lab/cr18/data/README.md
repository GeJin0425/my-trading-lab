# CR18 数据清单

本目录冻结至 2026-12-25，适用于研究复算。外部数据提供方保留各自权利。表格为 UTF-8，代码和 ETF 编号以字符串处理，避免前导零丢失。所有日期按中国市场交易日排列。

| 路径 | 作用 | 边界 |
|---|---|---|
| [market.csv](market.csv) | 创业板指、科创50、沪深300全收益指数与四只基金含息收盘序列 | 指数从 2021-01-29 起，前 121 行预热期不需要基金持仓估值 |
| [signals](signals/) | 两组价格和全收益指数、历史成分代理及股票复权日线、510880 分红与收盘 | 用于独立推导月度预算和日度状态 |
| [etf](etf/) | 基金未复权开收盘、现金分红与再投时点 | 四只基金和 16 次分红，供独立总收益核验 |
| [reference](reference/) | 原研究留存的每日持仓、净值、红利状态和月度预算 | 仅验收使用，移开该目录仍可用 --no-verify 计算 |
| [context.json](context.json) | 2011 年至首个完整组合信号之前的比值与预算历史 | 来自原研究的图表快照，不进入账户回放 |

## 来源和精度

- 价格指数和全收益指数分别取自[国证指数](https://www.cnindex.com.cn/)及[中证指数](https://www.csindex.com.cn/)。对应成长标的是 [399606](https://hq.cnindex.com.cn/market/market/getIndexDailyDataWithDataFormat?indexCode=399606&startDate=2021-01-29&endDate=2026-12-25&frequency=day) 与 [000688CNY01](https://www.csindex.com.cn/csindex-home/perf/index-perf?indexCode=000688CNY01&startDate=20210129&endDate=20261225)，市场基准为 [H00300](https://www.csindex.com.cn/csindex-home/perf/index-perf?indexCode=H00300&startDate=20210129&endDate=20261225)。
- [成分与基金说明](../docs/signals.md)列出 ETF 清单代理、股票行情、分红调整日、价格精度和代码更名。四只基金在 market 中按原研究累计再投价格尺度保存，不能直接当作可成交的每份报价。
- context 中 days 的第二列为 R 乘以一亿并取整。m 的头两列分别指向信号日和执行日的零基索引，其余字段见 [snapshot.js](../dashboard/snapshot.js) 开头的字段说明。
- 2021 年 8 月 2 日以前的资料为预热和历史研究，不能据此宣称完整组合在这些年份取得了等同收益。
