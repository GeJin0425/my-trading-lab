"""总账户和基准使用相同的自然日区间。所有净值均为收盘值。"""
import json
import math
import statistics
from datetime import date
from pathlib import Path

from .portfolio import OUTPUT, Inputs, Result, require, save


def metrics(dates: list[str], nav: list[float]) -> dict:
    require(len(dates) == len(nav) >= 2, "净值和日期必须对齐")
    days = (date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days
    require(days > 0 and all(math.isfinite(x) and x > 0 for x in nav), "净值序列无效")
    returns = [b/a - 1 for a, b in zip(nav, nav[1:])]
    peak, peak_date = nav[0], dates[0]
    worst, start, bottom = 0.0, dates[0], dates[0]
    for t, v in zip(dates, nav):
        if v > peak:
            peak, peak_date = v, t
        if v/peak - 1 < worst:
            worst, start, bottom = v/peak - 1, peak_date, t
    return {
        "nav": nav[-1], "total_return": nav[-1]/nav[0] - 1,
        "cagr": (nav[-1]/nav[0])**(365.25/days) - 1,
        "annual_volatility": statistics.stdev(returns)*math.sqrt(242) if len(returns)>1 else None,
        "max_drawdown": worst, "peak_date": start, "trough_date": bottom,
        "ending_drawdown": nav[-1]/peak - 1,
    }


def write_outputs(out: Path, inputs: Inputs, result: Result, fee: float) -> dict:
    dates = [row[0] for row in result.daily]
    summary = {
        "first_close": dates[0], "last_close": dates[-1], "sessions": len(dates),
        "fee_one_way": fee, "monthly_decisions": len(result.monthly),
        "growth_switches": sum(row[-1] == "是" for row in result.monthly),
        "dividend_switches": sum(a != b for a,b in zip(inputs.states, inputs.states[1:])),
        "V3": metrics(dates, result.nav), "H00300": metrics(dates, inputs.benchmark),
    }
    save(out / "daily.csv", OUTPUT, result.daily)
    save(out / "monthly.csv", ["月末信号日", "执行日", "全收益比值", "121日分位",
         "成长仓所选标的", "成长目标", "红利预算", "控波现金", "成长标的切换"], result.monthly)
    save(out / "trades.csv", ["执行日", "事件", "调仓前净值", "计费成交额", "费用", "调仓后净值"],
         result.trades)
    save(out / "nav.csv", ["交易日", "V3", "H00300"],
         ([d, f"{s:.12f}", f"{b:.12f}"] for d, s, b in zip(dates, result.nav, inputs.benchmark)))
    # 区间首年和尾年按可观察数据截断。其余年份包含首个交易日收益。
    yearly = []
    for year in sorted(set(t[:4] for t in dates)):
        idx = [i for i, t in enumerate(dates) if t[:4] == year]
        a, b = max(idx[0]-1, 0), idx[-1]
        yearly.append([year, dates[a], dates[b],
                       f"{result.nav[b]/result.nav[a]-1:.6%}",
                       f"{inputs.benchmark[b]/inputs.benchmark[a]-1:.6%}"])
    save(out / "annual.csv", ["年份", "起算收盘", "期末收盘", "V3", "H00300"], yearly)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n",
                                      encoding="utf-8")
    return summary
