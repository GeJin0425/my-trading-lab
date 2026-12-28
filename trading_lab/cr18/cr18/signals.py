"""CR18 月度风险预算与 510880 日度持仓信号。全部输入均为本地行情或当期样本。"""

import csv
import gzip
import math
from collections import defaultdict, deque
from datetime import date
from pathlib import Path
from statistics import stdev


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _calendar(rows):
    days = [row["交易日"] for row in rows]
    if not days or days != sorted(set(days)) or any(
        date.fromisoformat(day).isoformat() != day for day in days
    ):
        raise ValueError("交易日须为 YYYY-MM-DD，严格递增且唯一")
    return days


def _save(path, headings, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(headings)
        writer.writerows(rows)


def _positive(text):
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"价格或指数点位无效 {text!r}")
    return value


def breadth(signals_dir: Path):
    """读逐日行情与逐期名单。返回每个日期两组 (站上均线家数, 有效家数)。"""
    baskets = defaultdict(lambda: {"CY": set(), "HL": set()})
    for row in _read(signals_dir / "baskets.csv"):
        day, group, ticker = row["交易日"], row["指数"], row["行情代码"]
        members = baskets[day][group]
        if ticker in members:
            raise ValueError(f"{day} {group} 成分重复 {ticker}")
        members.add(ticker)

    result = {}
    with gzip.open(signals_dir / "closes.csv.gz", "rt", encoding="utf-8-sig", newline="") as src:
        reader = csv.reader(src)
        header = next(reader)
        if header[0] != "交易日" or len(header) != len(set(header)):
            raise ValueError("日行情表缺少交易日或股票代码重复")
        columns = {ticker: i for i, ticker in enumerate(header[1:])}
        windows = [deque(maxlen=200) for _ in columns]
        last_day = ""
        for day, *values in reader:
            if len(values) != len(columns) or day <= last_day:
                raise ValueError(f"{day} 日行情维度或日期错误")
            last_day = day
            for series, value in zip(windows, values):
                if value:
                    series.append(_positive(value))
            if day not in baskets:
                continue
            result[day] = {}
            for group, members in baskets[day].items():
                above = valid = 0
                for ticker in members:
                    if ticker not in columns:
                        raise ValueError(f"{day} {group} 未找到 {ticker} 的行情列")
                    j = columns[ticker]
                    window = windows[j]
                    if values[j] and len(window) == 200:
                        valid += 1
                        above += window[-1] > math.fsum(window) / 200
                if not valid:
                    raise ValueError(f"{day} {group} 无有效 200 日均线")
                result[day][group] = above, valid
    if missing := set(baskets).difference(result):
        raise ValueError(f"缺少股票行情日期 {min(missing)}")
    return result


def next_state(held: int, deviation: float, rsi: float) -> int:
    """今日收盘信号决定次交易日收盘状态，偏离与 RSI 均以百分数表示。"""
    if held:
        return int(deviation < 6)
    return int(deviation < -2.5 or rsi < 30)


def _smooth(gain, move, change):
    return gain * (13 / 14) + max(change, 0), move * (13 / 14) + abs(change)


def etf_signals(rows):
    """逐日只纳入已经发生的除息，价格先前复权至当日、再取整到厘。"""
    adjusted = []
    prices = []
    gain = move = 0.0
    held = 0
    for row in rows:
        day = row["交易日"]
        close = _positive(row["510880"])
        cash = float(row["每份分红"])
        if cash:
            if not adjusted or not 0 < cash < adjusted[-1]:
                raise ValueError(f"{day} 现金分红无效")
            # 除息日更新此前价格尺度，重算平滑值，不回改此前的交易决定。
            factor = 1 - cash / adjusted[-1]
            adjusted = [p * factor for p in adjusted]
            prices = [round(p * 1000) for p in adjusted]
            gain = move = 0.0
            for previous, current in zip(prices, prices[1:]):
                gain, move = _smooth(gain, move, current - previous)
        adjusted.append(close)
        price = round(close * 1000)
        if prices:
            gain, move = _smooth(gain, move, price - prices[-1])
        prices.append(price)
        if len(prices) < 250:
            continue
        total = sum(prices[-250:])
        ma = total / 250_000
        deviation = 100 * (250 * price - total) / total
        rsi = 100 * gain / move if move else 50.0
        upcoming = next_state(held, deviation, rsi)
        yield day, (close, ma, deviation, rsi, held, upcoming)
        held = upcoming


def _clip(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def growth_share(ratio: float, inverse: float, adjustment: float) -> float:
    """控波前的成长预算。低位时以 60% 覆盖宽度调整。"""
    if ratio < 0.35:
        return 0.60
    base = inverse - (0.20 if ratio > 0.70 else 0)
    return _clip(_clip(base) + adjustment)


def _budget(ratio, gaps, returns):
    cy, hl = zip(*returns)
    sigma_cy, sigma_hl = stdev(cy), stdev(hl)
    if sigma_cy + sigma_hl == 0:
        raise ValueError("两个指数的历史波动率同时为零")
    inverse = sigma_hl / (sigma_cy + sigma_hl)
    change = _clip(sum(gaps) / 6, -0.15, 0.15)
    weight = growth_share(ratio, inverse, change)
    mix = [weight * a + (1 - weight) * b for a, b in returns[-60:]]
    vol = stdev(mix) * math.sqrt(242)
    size = min(1.0, 0.18 / vol) if vol else 1.0
    return (
        sigma_cy, sigma_hl, inverse, change, weight, vol, size,
        weight * size, (1 - weight) * size, 1 - size,
    )


def build_signals(data_dir: Path, output_dir: Path, *, extra_widths=None) -> None:
    """从 data/signals 生成可回放的月预算、每日执行状态和两份诊断表。"""
    source = data_dir / "signals"
    indices = _read(source / "indices.csv")
    days = _calendar(indices)
    funds = _read(source / "dividend_etf.csv")
    fund_days = _calendar(funds)
    if fund_days[-len(days):] != days:
        raise ValueError("指数与 510880 交易日不匹配")
    if len(days) < 122 or days[120][:7] == days[121][:7]:
        raise ValueError("指数需从首个信号往前 120 个收益日开始，且首笔须在次月执行")
    daily = dict(etf_signals(funds))
    widths = breadth(source)
    # Only new month ends are supplied by the live PCF/MA200 collector.
    for day, samples in (extra_widths or {}).items():
        if day in widths or day not in days:
            raise ValueError(f"{day} 不能覆盖归档或添加未知日期的宽度")
        widths[day] = samples
    returns = []
    gaps = deque(maxlen=3)
    plans, states, signals, months = [], [], [], []
    previous = None
    for i, (day, row) in enumerate(zip(days, indices)):
        ratio = _positive(row["399006"]) / _positive(row["000922"])
        levels = _positive(row["399606"]), _positive(row["H00922"])
        if previous:
            returns.append(tuple(a / b - 1 for a, b in zip(levels, previous)))
        previous = levels
        if i >= 120:
            close, ma, deviation, rsi, held, upcoming = daily[day]
            signals.append((day, ratio, close, ma, deviation, rsi, held, upcoming))
            if i > 120:
                states.append((day, held))

        # 唯有观察到下一交易日已跨月，才产生执行日。数据尾行只能试算。
        execution = days[i + 1] if i + 1 < len(days) else ""
        if execution and day[:7] == execution[:7]:
            continue
        if day not in widths:
            if execution and i >= 120:
                raise ValueError(f"{day} 缺少成分篮子")
            continue
        a, n = widths[day]["CY"]
        b, m = widths[day]["HL"]
        # 研究快照的宽度中间表保留九位小数。
        c, h = round(a / n, 9), round(b / m, 9)
        gaps.append(c - h)
        if i < 120:
            continue
        if len(gaps) < 3:
            raise ValueError(f"{day} 宽度不足三个月")
        result = _budget(ratio, gaps, returns[-120:])
        months.append((day, execution, ratio, a, n, c, b, m, h, *result))
        if execution:
            plans.append((day, execution, result[-3], result[-2]))

    output_dir.mkdir(parents=True, exist_ok=True)
    _save(output_dir / "budgets.csv", ["信号日", "执行日", "成长目标", "红利预算"], plans)
    _save(output_dir / "states.csv", ["交易日", "上证红利状态"], states)
    _save(output_dir / "signals.csv", [
        "交易日", "R", "510880收盘", "MA250", "偏离率百分数", "RSI14",
        "上证红利状态", "下一交易日目标状态",
    ], signals)
    _save(output_dir / "monthly_inputs.csv", [
        "观察日", "执行日", "R", "创业板站上", "创业板有效", "创业板宽度", "中证红利站上",
        "中证红利有效", "中证红利宽度", "创业板120日标准差", "中证红利120日标准差", "逆波动权重",
        "三月宽度调整", "控波前成长比例", "60日组合年化波动率", "配置系数", "成长目标",
        "红利预算", "控波现金",
    ], months)
