# GR50　全球轮动 50

[在线看板](https://gejin0425.github.io/my-trading-lab/gr50/)　·　[策略手册](docs/strategy.md)

当前版本 1.0。给只有人民币的账户用：A 股部分是 CR18，美股部分买国内的纳指和标普 ETF，拿多少看 UR30 倍数。名字里的 50 是中美各一半起步，不是波动率。

![GR50 看板](docs/dashboard.png)

| 2014-01-15 至 2026-12-28 | GR50 | 沪深300全收益 | 标普500全收益（人民币） |
|---|---:|---:|---:|
| 年化收益 | 19.6% | 6.9% | 14.1% |
| 最大回撤 | −18.6% | −46.1% | −32.8% |

以上是回测，按 ETF 场内价格算，单边成本 0.1%。期末价格含当时的高溢价，按基金净值算年化约 19.4%。规则是看着这段历史定的，实际效果应打折。

## 运行

```bash
cd trading_lab/gr50
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests     # 核对规则和冻结的回测
python3 -m gr50.live                      # 下载收盘价和利率，打印目标仓位
python3 -m gr50.live --site public        # 同时更新看板数据
```

模拟账户从 2026-12-28 收盘持现金起步，下一个交易日收盘建仓。每次运行都从起点重算，不存中间状态。程序不连接券商，也不下单。

## 目录

| 路径 | 内容 |
|---|---|
| `gr50/strategy.py` | 倍数、目标仓位、逐日记账。A 股部分调用 `../trend` |
| `gr50/live.py` | 下载行情和利率，更新模拟账户和看板数据 |
| `data/history.csv` | 冻结的历史，每个 A 股交易日一行 |
| `data/frozen.json` | 回测期末净值和调仓次数，每次更新都会核对 |
| `public/` | 看板 |
| `tests/` | 测试 |

看板和另外几个共用一个发布流程（`.github/workflows/cr18-pages.yml`），工作日自动更新三次。GR50 取数失败时沿用上一版数据，不影响其他看板。`../trend` 的规则一旦改变，这里的核对会报错，需要同时重做回测。
