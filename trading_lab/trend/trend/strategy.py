"""CR18 趋势版的信号、目标仓位和逐日记账。只用 Python 标准库。

规则（收盘出信号，下一个交易日收盘成交）：
1. 每月最后一个交易日，按 120 日波动给成长和红利分钱，波动大的少拿。
2. 创业板站上 120、200、300 日均线中的几条，成长就拿分到的三分之几，其余给红利。
3. 按 60 日波动估算组合波动，年化超过 18% 就整体按比例减。
4. 红利一半一直拿着，另一半每天看 510880 低买高卖，卖出的钱去防守。
5. 目标变动不到 3 个百分点就不调。
6. 不到月底也提前重算成长和红利的两种情况：创业板急涨，或刚刚站满三条均线。
   急涨指 5 天涨幅超过平时波动的 3 倍，之后 60 个交易日成长按站满三条线算，
   跌回起涨点就作废。
"""

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
START = "2012-01-04"

VOL_DAYS = 120
GATES = (120, 200, 300)
CAP, CAP_DAYS, YEAR = 0.18, 60, 244
ALWAYS = 0.5
BUY, OVERSOLD, SELL, DIV_MA = -0.025, 30, 0.06, 250
REBUY, TRAIL = 0.10, 0.10
BAND = 0.03
SURGE_DAYS, SURGE, SURGE_HOLD = 5, 3.0, 60
FEE = 0.001
BOND_CAP = 0.20
STAR_FROM = "2020-07-31"
STAR_SHARE = 0.5

ASSETS = ("创业板", "科创50", "红利", "国债", "货币")
# 红利信号那一半的状态
OUT, HOLD, REBOUGHT = 0, 1, 2


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass
class Market:
    """每日收盘。red 是含分红的 510880，raw 是未复权价。"""

    dates: list = field(default_factory=list)
    growth: list = field(default_factory=list)
    star: list = field(default_factory=list)
    dividend: list = field(default_factory=list)
    raw: list = field(default_factory=list)
    red: list = field(default_factory=list)
    bond: list = field(default_factory=list)
    money: list = field(default_factory=list)

    def add(self, day, growth, star, dividend, close, cash, bond, money):
        """除息日把价格乘回去，所以历史值不会因为后来的分红而改变。"""
        for x in (growth, dividend, close, bond, money):
            require(math.isfinite(x) and x > 0, f"{day} 点位无效")
        require(not self.dates or day > self.dates[-1], f"{day} 日期没有递增")
        if self.raw:
            require(0 <= cash < self.raw[-1], f"{day} 分红无效")
            factor = self.red[-1] / self.raw[-1] / (1 - cash / self.raw[-1])
        else:
            factor = 1.0
        self.dates.append(day)
        self.growth.append(growth)
        self.star.append(star)
        self.dividend.append(dividend)
        self.raw.append(close)
        self.red.append(close * factor)
        self.bond.append(bond)
        self.money.append(money)


def load(path=DATA / "history.csv"):
    m = Market()
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            star = float(r["000688CNY01"]) if r["000688CNY01"] else None
            m.add(
                r["交易日"], float(r["399606"]), star, float(r["H00922"]), float(r["510880"]),
                float(r["510880分红"]), float(r["511260"]), float(r["511880"]),
            )
    return m


def mean(values):
    return math.fsum(values) / len(values)


def average(series, i, n):
    """含当日的 n 日均线，不足 n 日返回 None。"""
    return mean(series[i - n + 1 : i + 1]) if i + 1 >= n else None


def changes(series, i, n):
    return [series[k] / series[k - 1] - 1 for k in range(i - n + 1, i + 1)]


def covariance(a, b):
    ma, mb = mean(a), mean(b)
    return math.fsum((x - ma) * (y - mb) for x, y in zip(a, b)) / (len(a) - 1)


def dividend_step(state, sold, peak, price, dev, rsi):
    """红利信号走一天，返回 (状态, 上次卖出价, 认错买回后的最高价, 动作)。"""
    if state == OUT:
        if dev < BUY or rsi < OVERSOLD:
            return HOLD, sold, None, "跌到位，买入"
        if sold and price >= sold * (1 + REBUY):
            return REBOUGHT, sold, price, "卖后又涨 10%，认错买回"
        return OUT, sold, None, None
    if state == HOLD:
        if dev >= SELL:
            return OUT, price, None, "涨到位，卖出"
        return HOLD, sold, None, None
    peak = max(peak, price)
    if price < peak * (1 - TRAIL):
        if dev >= BUY:
            return OUT, price, None, "从高点回落 10%，卖出"
        return HOLD, sold, None, None
    return REBOUGHT, sold, peak, None


def dividend_signal(prices):
    """逐日状态。均线不满 250 日时先不买。"""
    state, sold, peak = OUT, None, None
    up = moves = 0.0
    rows = []
    for i, price in enumerate(prices):
        if i:
            step = price - prices[i - 1]
            up = up * 13 / 14 + max(step, 0)
            moves = moves * 13 / 14 + abs(step)
        ma = average(prices, i, DIV_MA)
        if ma is None:
            rows.append(dict(state=OUT, dev=None, rsi=None, ma=None, sold=None, peak=None, why=None))
            continue
        dev, rsi = price / ma - 1, 100 * up / moves if moves else 50.0
        state, sold, peak, why = dividend_step(state, sold, peak, price, dev, rsi)
        rows.append(dict(state=state, dev=dev, rsi=rsi, ma=ma, sold=sold, peak=peak, why=why))
    return rows


def surge_signal(prices):
    """逐日的急涨状态：5 天涨幅、当天的门槛、是否有效。门槛用起涨前 120 天的波动。"""
    rows, until, origin = [], -1, None
    for i, price in enumerate(prices):
        j = i - SURGE_DAYS
        if j < VOL_DAYS:
            rows.append(dict(gain=None, need=None, on=False))
            continue
        past = changes(prices, j, VOL_DAYS)
        need = SURGE * math.sqrt(covariance(past, past) * SURGE_DAYS)
        gain = price / prices[j] - 1
        if gain > need:
            if i > until:
                origin = prices[j]
            until = i + SURGE_HOLD
        on = i <= until and price > origin
        if not on:
            until = -1
        rows.append(dict(gain=gain, need=need, on=on))
    return rows


def lines_above(m, i):
    return [m.growth[i] > average(m.growth, i, n) for n in GATES]


def early_reason(m, i, surge):
    """不到月底也要重算的理由，没有就返回 None。"""
    now, before = lines_above(m, i), lines_above(m, i - 1)
    if all(now):
        return None if all(before) else "刚站满三条线，提前定仓"
    return "急涨，提前定仓" if surge[i]["on"] and not surge[i - 1]["on"] else None


def month_plan(m, i, surge=False, scale=1.0):
    """当天收盘算出的成长和红利预算，红利预算还没有分成两半。急涨有效时按站满算。

    scale 是成长预算再乘的倍数，CR18 固定为 1，只有 GR50 会用别的数。
    """
    a, b = changes(m.growth, i, VOL_DAYS), changes(m.dividend, i, VOL_DAYS)
    va, vb = math.sqrt(covariance(a, a)), math.sqrt(covariance(b, b))
    base = vb / (va + vb)
    above = lines_above(m, i)
    g = min(1.0, base * (1 if surge else sum(above) / len(GATES)) * scale)
    h = 1 - g
    a, b = a[-CAP_DAYS:], b[-CAP_DAYS:]
    variance = g * g * covariance(a, a) + h * h * covariance(b, b) + 2 * g * h * covariance(a, b)
    vol = math.sqrt(variance * YEAR)
    k = min(1.0, CAP / vol)
    return dict(
        signal=m.dates[i], growthVol=va * math.sqrt(YEAR), dividendVol=vb * math.sqrt(YEAR),
        base=base, above=above, surge=surge, vol=vol, k=k, growth=g * k, dividend=h * k,
    )


def allocate(day, growth, dividend):
    """把成长、红利、防守拆成五项资产，合计为 1。"""
    star = STAR_SHARE if day >= STAR_FROM else 0.0
    rest = 1 - growth - dividend
    bond = min(BOND_CAP, rest)
    return [growth * (1 - star), growth * star, dividend, bond, rest - bond]


def replay(m, last_is_month_end, start=START, fee=FEE, growth_scale=None):
    """从头逐日记账。先按收盘估值，再执行上一交易日的指令，最后看当天的新信号。

    growth_scale 给日期返回成长倍数，不传就是 CR18 原规则。
    """
    signal = dividend_signal(m.red)
    surge = surge_signal(m.growth)
    first = next(i for i, d in enumerate(m.dates) if d >= start)
    prices = [m.growth, m.star, m.dividend, m.bond, m.money]
    budget = target = order = None
    units, nav = None, 1.0
    days, plans, trades = [], [], []
    for i in range(max(GATES), len(m.dates)):
        day = m.dates[i]
        price = [s[i] if s[i] is not None else 1.0 for s in prices]
        cost, before = 0.0, None
        if units:
            nav = math.fsum(u * p for u, p in zip(units, price))
            before = [u * p / nav for u, p in zip(units, price)]
        if i >= first and order and (units is None or order["fresh"]):
            weights = order["weights"]
            if units:
                turnover = math.fsum(abs(x - y) for x, y in zip(weights, before))
                cost = fee * turnover
                nav *= 1 - cost
                trades.append(
                    dict(signal=order["signal"], exec=day, why=order["why"], before=before,
                         after=weights, turnover=turnover, nav=nav)
                )
            units = [w * nav / p for w, p in zip(weights, price)]
            before = weights
        if order:
            order["fresh"] = False
        if units:
            days.append(dict(day=day, nav=nav, weights=before, cost=cost, i=i))

        month_end = last_is_month_end if i + 1 == len(m.dates) else m.dates[i + 1][:7] != day[:7]
        why = []
        ahead = early_reason(m, i, surge) if not month_end else None
        if month_end or ahead:
            budget = month_plan(m, i, surge[i]["on"], growth_scale(day) if growth_scale else 1.0)
            budget["why"] = ahead or "月底定仓"
            plans.append(budget)
            why.append(budget["why"])
        if signal[i]["why"]:
            why.append("红利" + signal[i]["why"])
        if not budget or not why:
            continue
        share = ALWAYS + (1 - ALWAYS) * (signal[i]["state"] != OUT)
        wanted = (budget["growth"], budget["dividend"] * share)
        if target and max(abs(x - y) for x, y in zip(wanted, target)) < BAND:
            if month_end or ahead:
                budget["skipped"] = True
            continue
        target = wanted
        order = dict(signal=day, why=why, weights=allocate(day, *wanted), fresh=True)
    pending = order if order and order["fresh"] else None
    return dict(days=days, plans=plans, trades=trades, signal=signal, surge=surge,
                pending=pending, target=target)
