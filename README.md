# My Trading Lab ｜ 投研与组合实验室

这里按项目保存策略研究、可重复计算的历史样本和交易记录。

## CR18　中国轮动 18 · 趋势版

[在线看板](https://gejin0425.github.io/my-trading-lab/)　·　[进入项目](trading_lab/trend/)　·　[完整规则和验证](trading_lab/trend/docs/strategy.md)

在创业板、科创50 和中证红利之间轮动。红利是底仓，成长走强才上车，市场太颠就减仓。每月底定一次仓位，遇到急涨或刚站满三条均线会提前重算，红利信号每天看。2026 年 12 月 28 日起替代旧版 V3，看板按 A 股收盘自动更新，基准是中证红利和沪深 300 全收益。

[![CR18 看板](trading_lab/trend/docs/dashboard.png)](https://gejin0425.github.io/my-trading-lab/)

## UR30　美国轮动 30

[UR30 在线看板](https://gejin0425.github.io/my-trading-lab/ur30/)　·　[进入项目](trading_lab/ur30/)　·　[策略手册](trading_lab/ur30/docs/strategy.md)

QQQ 按波动率调整倍数，相对伯克希尔偏贵时换入一部分伯克希尔，并按 2 年期利率与联邦基金利率之差调整力度，另有 10% 的 GDE 和 5% 的 DBMF。用 QLD 加杠杆时腾出的钱，也买伯克希尔。当前是 1.2 版。模拟账户从 2026 年 12 月 24 日起步，按美股收盘自动续算。

## GR50　全球轮动 50

[GR50 在线看板](https://gejin0425.github.io/my-trading-lab/gr50/)　·　[进入项目](trading_lab/gr50/)　·　[策略手册](trading_lab/gr50/docs/strategy.md)

给只有人民币的账户用。A 股部分按 CR18 的规则，红利仓买价值100；美股部分买国内的纳指和标普 ETF，拿多少看 UR30 倍数，合计最多一半。模拟账户从 2026 年 12 月 28 日起步，基准是价值100（一直拿着不择时）、中证红利、沪深 300 和标普 500，都含分红。

[![GR50 看板](trading_lab/gr50/docs/dashboard.png)](https://gejin0425.github.io/my-trading-lab/gr50/)

## CR18 V3　旧版

[旧版看板](https://gejin0425.github.io/my-trading-lab/cr18-v3/)　·　[进入项目](trading_lab/cr18/)　·　[策略手册](trading_lab/cr18/docs/strategy.md)　·　[PDF](trading_lab/cr18/docs/CR18-V3.pdf)

原来的主策略。仍按原规则每天更新。

## 研究目录

| 项目 | 入口 |
|---|---|
| 中国市场资产配置 | [CR18 趋势版](trading_lab/trend/) · [旧版 CR18 V3](trading_lab/cr18/) · [历次研究](trading_lab/cr18/archive/CHANGELOG.md) |
| 美国市场轮动 | [UR30 策略与代码](trading_lab/ur30/) |
| 中美一起轮动 | [GR50 策略与代码](trading_lab/gr50/) |
| 美股组合 | [组合说明与跟踪](trading_lab/us_portfolio/) |
| 公司研究 | [按公司浏览分析报告](company_analysis/) |

仓库包含个人研究与组合记录，请保持私有。模拟表现不代表未来收益。
