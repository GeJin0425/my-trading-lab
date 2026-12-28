# UR30　美国轮动 30

[在线看板](https://gejin0425.github.io/my-trading-lab/ur30/)　·　[策略手册](docs/strategy.md)

UR30 用 QQQ 做核心，按波动率调整倍数；当 QQQ 相对伯克希尔偏贵时，把一部分核心换成伯克希尔。它在 VT30 v1.0.0 上只加了伯克希尔这一层，其余规则不变。

![UR30、VT30 和 QQQ 的净值与回撤](docs/nav.png)

| 2000-09-01 至 2026-12-24 | UR30 | VT30 | QQQ |
|---|---:|---:|---:|
| 年化收益 | 16.1% | 14.8% | 8.2% |
| 最大回撤 | −36% | −39% | −80% |
| 夏普比率 | 0.77 | 0.64 | 0.36 |
| 期末净值（起点为 1） | 50.9 | 38.0 | 7.9 |

以上是回测，含分红，单边成本 0.05%，未计税。规则经过反复比较后选定，实际效果应打折。

## 运行

```bash
cd trading_lab/ur30
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests     # 核对规则和冻结的回测
python3 -m ur30.live                      # 下载收盘价，打印持仓和目标
python3 -m ur30.live --site public        # 同时更新看板数据
```

模拟账户从 2026-12-24 收盘持现金起步，下一交易日收盘建仓。每次运行都从起点重算，不存中间状态。程序不连接券商，也不下单。

## 目录

| 路径 | 内容 |
|---|---|
| `ur30/strategy.py` | 信号、目标仓位、逐日记账 |
| `ur30/live.py` | 下载行情，更新模拟账户和看板数据 |
| `data/backtest.csv` | 冻结的回测，每周一行：净值、回撤、仓位、差距 |
| `public/` | 看板 |
| `tests/` | 测试 |

看板和 CR18、旧版 CR18 V3 共用一个发布流程（`.github/workflows/cr18-pages.yml`），工作日自动更新三次。UR30 取数失败时沿用上一版数据，不影响另外两个。
