"""GR50 的信号、目标仓位和逐日记账。规则说明见 docs/strategy.md。

账户只有人民币。美股部分买国内的纳指和标普 ETF，仓位看 UR30 倍数；
其余按 CR18 的规则放 A 股，但红利仓买的是价值100，成长仓再按美国利差调整。
A 股部分闲着的国债和货币，在 QQQ 走势好的时候换成纳指，叫“闲钱接力”。
不连接券商，不下单。
"""

import copy
import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT.parent / "trend"))

from trend import strategy as china  # noqa: E402

BASE = "2026-12-28"      # history.csv 的最后一天，也是模拟账户的起点
START = "2014-01-15"     # 回测用的 513500 上市日，回测从这里开始

US_SHARE = 0.50          # 美股部分的上限，纳指和标普合计
TARGET_VOL = 0.36        # 倍数 = 36% ÷ QQQ 的 20 日年化波动率
MAX_LEVER = 2.0
SPREAD_CUT = 0.30        # 2 年期高出联邦基金利率 1 个百分点时，倍数打掉的比例
BEAR_CUT = 0.50          # QQQ 在 200 日线下方时，倍数乘这个数
GROWTH_TOP = 1.5         # 利差 0 及以下时，CR18 成长仓乘的倍数；到 1 个百分点降为 0
BAND = 0.08              # 纳指、标普、CR18 任何一项偏离目标超过 8 个百分点才调
FEE = 0.001              # 单边成本
RELAY_PREMIUM = 0.10     # 纳指 ETF 溢价超过 10% 时，闲钱先不进场；已经进场的不动

ASSETS = ("纳指", "标普", "创业板", "科创50", "价值100", "国债", "货币")


def clip(x, lo, hi):
    return max(lo, min(hi, x))


def parts(vol, spread, bear):
    """倍数的三个部分：波动、利差、均线。"""
    return (min(TARGET_VOL / vol, MAX_LEVER), 1 - SPREAD_CUT * clip(spread, 0, 1), BEAR_CUT if bear else 1.0)


def lever(vol, spread, bear):
    return math.prod(parts(vol, spread, bear))


def split(x):
    """倍数对应的 (纳指, 标普, CR18)。1 以下一起减，1 到 2 之间标普逐步换成纳指。"""
    held, tilt = min(x, 1.0), clip(x - 1, 0, 1)
    nq, sp = US_SHARE * (0.5 + 0.5 * tilt) * held, US_SHARE * (0.5 - 0.5 * tilt) * held
    return nq, sp, 1 - nq - sp


def growth_scale(spread):
    return clip(GROWTH_TOP * (1 - spread), 0, GROWTH_TOP)


def load(path=ROOT / "data" / "history.csv"):
    """每个 A 股交易日一行。vol、spread、bear 只用到前一晚的美股收盘。"""
    rows = {}
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            rows[r["day"]] = dict(
                spread=float(r["spread"]), val=float(r["val"]) if r["val"] else None,
                premium=float(r["premium"]) if r["premium"] else None,
                **({k: float(r[k]) for k in ("nq", "sp", "spx", "csi", "vol")} | {"bear": r["bear"] == "1"}
                   if r["nq"] else {}),
            )
    return rows


def with_value(market, rows):
    """红利仓换成价值100全收益（480081）。买卖时点仍看 510880，所以 raw、red 不动。

    480081 从 2013 年才有，之前用中证红利接上，只影响回测开始前的波动计算。
    """
    first = next(d for d in market.dates if d in rows and rows[d]["val"])
    ratio = market.dividend[market.dates.index(first)] / rows[first]["val"]
    m = copy.copy(market)
    m.dividend = [v if d < first else rows[d]["val"] * ratio for d, v in zip(market.dates, market.dividend)]
    return m


def relay_step(was, vol, bear, premium):
    """闲钱该不该在纳指里。QQQ 在 200 日线上方、波动不超过 36% 才进；溢价太高时不新进场。"""
    return not bear and vol <= TARGET_VOL and (was or (premium is not None and premium <= RELAY_PREMIUM))


def relay_days(rows, since=""):
    """每天收盘后，闲钱在不在纳指里。溢价看前一个交易日的，当天的不参与决定。since 以前都算不在。"""
    out, on, premium = {}, False, None
    for day in sorted(rows):
        r = rows[day]
        on = day >= since and "vol" in r and relay_step(on, r["vol"], r["bear"], premium)
        out[day], premium = on, r["premium"]
    return out


def with_relay(market, rows, on):
    """闲钱在纳指里的日子，国债和货币两格按纳指 ETF 记账。进出各付两边成本。"""
    m = copy.copy(market)
    for name in ("bond", "money"):
        own, level, out = getattr(market, name), getattr(market, name)[0], [getattr(market, name)[0]]
        for i in range(1, len(market.dates)):
            a, b = market.dates[i - 1], market.dates[i]
            level *= rows[b]["nq"] / rows[a]["nq"] if on.get(a) else own[i] / own[i - 1]
            if on.get(a, False) != on.get(b, False):
                level *= 1 - 2 * FEE
            out.append(level)
        setattr(m, name, out)
    return m


def china_sleeve(market, rows, last_is_month_end, since=""):
    """A 股部分：CR18 的规则，红利仓买价值100，成长仓随利差变化，闲钱从 since 起接力纳指。"""
    on = relay_days(rows, since)
    m = with_relay(with_value(market, rows), rows, on)
    result = china.replay(m, last_is_month_end, growth_scale=lambda day: growth_scale(rows[day]["spread"]))
    return result | {"relay": on}


def reason(now, before):
    """这次为什么调，和上次调仓时的信号比。"""
    text = []
    if now["bear"] != before["bear"]:
        text.append("QQQ 跌破 200 日线" if now["bear"] else "QQQ 站回 200 日线")
    if abs(now["vol"] / before["vol"] - 1) > 0.10:
        text.append(f"QQQ 波动{'升' if now['vol'] > before['vol'] else '降'}到 {now['vol']:.0%}")
    if abs(clip(now["spread"], 0, 1) - clip(before["spread"], 0, 1)) > 0.15:
        text.append(f"美国利差{'升' if now['spread'] > before['spread'] else '降'}到 {now['spread']:.2f}")
    return "，".join(text) or "仓位随涨跌偏离"


def decide(w, x):
    """A 股开盘前，用上一个交易日收盘的仓位 w 和前一晚的倍数 x 定好当天要不要调。返回目标，不调返回 None。"""
    goal = split(x)
    return goal if max(abs(p - q) for p, q in zip(goal, w)) > BAND else None


def simulate(rows, sleeve, start, cash_start=False, fee=FEE):
    """从 start 收盘开始记账。开盘前定好要不要调、调到多少，当天国内收盘成交。

    成交当天的涨跌不参与决定，所以实盘照着计划做就能对上。

    cash_start 为真时，start 当天全是现金，下一个交易日收盘按目标建仓。
    """
    days = [d for d in sleeve if d >= start]
    before_sig = rows[days[0]]
    w = (0.0, 0.0, 1.0) if cash_start else split(lever(*(before_sig[k] for k in ("vol", "spread", "bear"))))
    invested, nav = not cash_start, 1.0
    out, trades = [dict(day=days[0], nav=nav, w=w, invested=invested)], []
    for prev, day in zip(days, days[1:]):
        a, b = rows[prev], rows[day]
        x = lever(b["vol"], b["spread"], b["bear"])
        goal = decide(w, x) if invested else split(x)
        if invested:
            grown = [w[0] * b["nq"] / a["nq"], w[1] * b["sp"] / a["sp"], w[2] * sleeve[day]["nav"] / sleeve[prev]["nav"]]
            total = math.fsum(grown)
            nav *= total
            w = tuple(x / total for x in grown)
        if goal:
            turnover = math.fsum(abs(p - q) for p, q in zip(goal, w)) if invested else 1.0
            nav *= 1 - fee * turnover
            old = lever(*(before_sig[k] for k in ("vol", "spread", "bear")))
            trades.append(dict(day=day, kind="美股", why=reason(b, before_sig) if invested else "按目标建仓",
                               lever=(old, x), before=w if invested else (0.0, 0.0, 0.0), after=goal))
            w, invested, before_sig = goal, True, b
        out.append(dict(day=day, nav=nav, w=w, invested=invested))
    return out, trades


def look_through(w, inner, relay=False):
    """把 A 股那一份拆成五项资产。闲钱在纳指里时，国债和货币两格并进纳指。"""
    out = [w[0], w[1], *(w[2] * x for x in inner)]
    if relay:
        out[0], out[5], out[6] = out[0] + out[5] + out[6], 0.0, 0.0
    return out


def summary(navs, days):
    """年化、最大回撤。"""
    from datetime import date
    years = (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days / 365.25
    top, worst = navs[0], 0.0
    for v in navs:
        top = max(top, v)
        worst = min(worst, v / top - 1)
    return (navs[-1] / navs[0]) ** (1 / years) - 1, worst
