"""CR18 V3 进取。按每日收盘价复算组合，仅需 Python 标准库。"""
import csv
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path

FEE = 0.001
LONG_CAP = 0.20
LOOKBACK = 121
INDEX = ["399606", "000688CNY01"]
FUND = ["510880", "511260", "511360", "511880"]
OUTPUT = [
    "交易日（收盘）", "成长仓占总资产", "上证红利ETF（510880）占总资产", "现金等价物占总资产",
    "成长明细·创业板指", "成长明细·科创50", "现金等价物明细·国债ETF（511260）",
    "现金等价物明细·银华日利（511880）", "现金等价物明细·短融ETF（511360）",
    "现金等价物明细·控波现金", "适用月末信号日", "信号执行日", "当日是否月调仓",
    "信号日全收益比值（创业板指÷科创50）", "信号日121个交易日分位", "成长仓所选标的",
    "当日成长标的切换", "V3进取净值", "V3进取回撤",
]


def read(path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(path, headings, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(headings)
        writer.writerows(rows)


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass
class Inputs:
    dates: list[str]  # 含 Q 的预热期
    ratio: list[float]
    values: list[list[float]]
    states: list[int]
    budgets: dict[str, tuple[float, float]]
    benchmark: list[float]


def load_inputs(data_dir: Path, signal_dir: Path) -> Inputs:
    quotes = read(data_dir / "market.csv")
    states = read(signal_dir / "states.csv")
    plans = read(signal_dir / "budgets.csv")
    dates = [r["交易日"] for r in quotes]
    require(len(dates) > LOOKBACK + 1, "回测期不足")
    for t in dates:
        require(date.fromisoformat(t).isoformat() == t, "日期不符合 YYYY-MM-DD")
    require(dates == sorted(set(dates)), "交易日必须递增且唯一")
    require([r["交易日"] for r in states] == dates[LOOKBACK:], "预热期或状态日期不符")
    require(all(r["上证红利状态"] in ["0", "1"] for r in states), "上证红利状态应为 0 或 1")
    expected = [(dates[k-1], dates[k]) for k in range(LOOKBACK, len(dates))
                if dates[k-1][:7] != dates[k][:7]]
    require([(r["信号日"], r["执行日"]) for r in plans] == expected, "月末信号没有对齐次交易日")
    require(plans and plans[0]["执行日"] == dates[LOOKBACK], "首日须为调仓日")
    budgets = {r["执行日"]: (float(r["成长目标"]), float(r["红利预算"])) for r in plans}
    for t, (growth, dividend) in budgets.items():
        require(min(growth, dividend) >= 0 and growth + dividend <= 1+1e-10, t+" 预算异常")
    for row in quotes:
        for code in INDEX + ["H00300"]:
            p = float(row[code])
            require(math.isfinite(p) and p > 0, f"{row['交易日']} {code} 点位无效")
    ratio = [float(r[INDEX[0]]) / float(r[INDEX[1]]) for r in quotes]
    values = [[float(r[key]) for key in INDEX + FUND] + [1.0] for r in quotes[LOOKBACK:]]
    require(all(math.isfinite(p) and p > 0 for row in values for p in row), "行情无效")
    benchmark = [float(row["H00300"]) for row in quotes[LOOKBACK:]]
    benchmark = [p / benchmark[0] for p in benchmark]
    return Inputs(dates, ratio, values, [int(r["上证红利状态"]) for r in states],
                  budgets, benchmark)


def choose(ratios):
    """取信号日和此前 120 日的全收益比值，按升序、并列平均名次求分位。"""
    require(len(ratios) == LOOKBACK, "预热不足")
    require(all(math.isfinite(r) and r > 0 for r in ratios), "Q 必须为正的有限数")
    current = ratios[-1]
    below = sum(v < current for v in ratios)
    tied = sum(v == current for v in ratios)
    percentile = (below + (tied - 1) / 2) / (LOOKBACK - 1)
    if percentile < 0.5:
        return percentile, 1.0, "创业板指"
    if percentile > 0.5:
        return percentile, 0.0, "科创50"
    return percentile, 0.5, "创业板指与科创50各半"


def defense(available, net):
    """国债以账户总净值为分母，余款由短融与银华平分。"""
    gov = min(LONG_CAP * net, available)
    left = (available - gov) / 2
    return [gov, left, left]


def allocate(values, units):
    """按最大余数法把显示尾差分给相应分项，保留百分数小数点后六位。"""
    exact = [max(0.0, v) * 100_000_000 for v in values]
    out = [math.floor(v) for v in exact]
    remainder = units - sum(out)
    require(0 <= remainder <= len(values), "资产权重加总异常")
    order = sorted(range(len(out)), key=lambda i: out[i]-exact[i])
    for k in order[:remainder]:
        out[k] += 1
    return out


def display(w):
    # 展示时先把日终权重保留至小数点后 12 位，与原始记录精度一致。
    cy, kc, sh, gov, cp, mm, cash = [round(v, 12) for v in w]
    liquid = [gov, mm, cp, cash]
    group = allocate([cy+kc, sh, sum(liquid)], 100_000_000)
    parts = allocate([cy, kc], group[0]) + allocate(liquid, group[2])
    return [f"{v / 1_000_000:.6f}%" for v in group + parts]


@dataclass
class Result:
    daily: list[list[str]]
    monthly: list[list[str]]
    nav: list[float]
    trades: list[list[str]]


def replay(inputs: Inputs, fee: float = FEE) -> Result:
    """收盘先估值，再按已生效信号成交。fee 是单边交易费率。"""
    require(0 <= fee < 1, "费率必须在 [0,1) 之间")
    dates, ratio, quotes = inputs.dates, inputs.ratio, inputs.values
    states, budgets = inputs.states, inputs.budgets
    trades = []
    daily, monthly, navs = [], [], []
    shares = [0.0] * 6 + [1.0]
    label, high = "", 1.0
    for i, price in enumerate(quotes):
        k = LOOKBACK + i
        t = dates[k]
        # 先用昨日收盘后的份额计算今日收盘市值。
        held = [q * p for q, p in zip(shares, price)]
        gross = sum(held)
        turnover = 0.0
        switched = "否"
        new_month = t in budgets
        if new_month:
            signal, executed = dates[k-1], t
            current = round(ratio[k-1], 12)  # 展示沿用归档精度，排名用完整比值。
            prior = label
            pct, w, label = choose(ratio[k-LOOKBACK:k])
            switched = "初始建仓" if i == 0 else ("是" if prior != label else "否")
            growth, dividend = budgets[t]
            sh = dividend * states[i]
            target = [growth*w, growth*(1-w), sh, *defense(dividend-sh, 1.0),
                      max(0.0, 1.0-(growth+dividend))]
            # 月度调仓合并当日红利切换。各可交易资产按净变动收取费用。
            if i:
                turnover = sum(abs(gross * a - b) for a, b in zip(target[:-1], held[:-1]))
            held = [(gross - fee * turnover) * a for a in target]
            monthly.append([signal, t, f"{current:.10f}", f"{pct:.6%}", label,
                            f"{growth:.6%}", f"{dividend:.6%}", f"{target[-1]:.6%}", switched])
        elif states[i] != states[i-1]:
            # 月中只在上证红利与三只防守基金间换仓，买卖两侧均计费。
            sold = sum(held[2:6])
            bought = sold * (1-fee) / (1+fee)
            turnover = sold + bought
            if states[i] == 1:
                held[2:6] = [bought, 0.0, 0.0, 0.0]
            else:
                held[2:6] = [0.0, *defense(bought, gross-sold+bought)]
        if new_month or turnover:
            shares = [v/p for v, p in zip(held, price)]
        nav = sum(held)
        require(math.isclose(nav + fee*turnover, gross, rel_tol=1e-10), t+" 交易费用核对失败")
        weights = [v/nav for v in held]
        require(min(weights) >= 0 and abs(sum(weights)-1.0) < 1e-11, t+" 持仓核对失败")
        red_changed = i > 0 and states[i] != states[i-1]
        if new_month or red_changed:
            event = ("初始建仓" if i == 0 else "月调及红利切换" if new_month and red_changed
                     else "月调" if new_month else "红利切换")
            trades.append([t, event, f"{gross:.12f}", f"{turnover:.12f}",
                           f"{fee * turnover:.12f}", f"{nav:.12f}"])
        navs.append(nav)
        high = max(high, nav)
        daily.append([t, *display(weights), signal, executed, "是" if new_month else "否",
                      f"{current:.10f}", f"{pct:.6%}", label, switched, f"{nav:.12f}",
                      f"{nav/high-1:.6%}"])
    return Result(daily, monthly, navs, trades)


def validate(daily, path: Path) -> float:
    """参考表只参与结果核对，不进入信号计算和持仓递推。"""
    reference = read(path)
    require(len(reference) == len(daily), "参考表行数不符")
    largest = 0.0
    for row, expected in zip(daily, reference):
        for key, val in zip(OUTPUT, row):
            other = expected[key]
            if key == "V3进取净值":
                err = abs(float(val) - float(other))
                largest = max(largest, err)
                ok = err <= 1e-10
            elif val.endswith("%"):
                ok = abs(float(val[:-1]) - float(other[:-1])) <= 0.00000101
            else:
                ok = val == other
            require(ok, f"{row[0]} {key} 与参考表不符")
    return largest
