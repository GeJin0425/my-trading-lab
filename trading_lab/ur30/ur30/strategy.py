"""UR30 的信号、目标仓位和逐日记账。规则说明见 docs/strategy.md。

只用当日及以前的收盘价算信号，下一交易日收盘执行。不连接券商，不下单。
"""
import numpy as np
import pandas as pd

CORE = ["QQQM", "QLD", "SGOV", "GLDM", "VGIT"]
HOLD = CORE + ["GDE", "DBMF", "BRK-B"]
SIGNAL = ["QQQ", "GLD", "IEF", "BIL", "BRK-B"]

CORE_SHARE = 0.80       # 核心与伯克希尔合计
SLEEVE = 0.10           # GDE、DBMF 各占
BRK_MAX = 0.40          # 伯克希尔占账户的上限，等于核心的一半
TARGET_VOL = 0.30       # 核心目标波动
MAX_LEVER = 2.0
PCT_YEARS = (3, 4, 5, 6, 7)
CORE_BAND = 0.20        # 核心实际倍数偏离目标的相对幅度
MONTH_BAND = 0.03       # 月初模块偏离目标的百分点
MIN_TRADE = 0.02
COST = 0.0005           # 单边成本，SGOV 不计


def confirmed_bear(close):
    """连续 3 天低于 200 日线进入熊市档，连续 3 天收回才退出。"""
    state, down, up, out = False, 0, 0, []
    for below in close < close.rolling(200).mean():
        down, up = (down + 1, 0) if below else (0, up + 1)
        if not state and down >= 3:
            state = True
        elif state and up >= 3:
            state = False
        out.append(state)
    return np.array(out)


def signals(px):
    q = px["QQQ"]
    vol = np.log(q).diff().rolling(20).std(ddof=1) * np.sqrt(252)
    bear = confirmed_bear(q)
    mom = px[["GLD", "IEF", "BIL"]].pct_change(120, fill_method=None)
    ratio = np.log(q / px["BRK-B"])
    pct = {y: ratio.rolling(252 * y).rank(pct=True) for y in PCT_YEARS}
    score = sum(((p - 0.5) / 0.5).clip(0, 1) for p in pct.values()) / len(pct)
    return pd.DataFrame({
        "vol": vol, "bear": bear,
        "lever": np.minimum(TARGET_VOL / vol, MAX_LEVER) * np.where(bear, 0.5, 1.0),
        "gold_ok": mom["GLD"] > mom["BIL"], "bond_ok": mom["IEF"] > mom["BIL"],
        "score": score, "pct5y": pct[5],
        "gap": np.exp(ratio - ratio.rolling(1260).median()) - 1,
    })


def target(row, brk_max=BRK_MAX):
    """目标权重，合计为 1。brk_max=0 即 VT30 原版。"""
    w = dict.fromkeys(HOLD, 0.0)
    w["GDE"] = w["DBMF"] = SLEEVE
    w["BRK-B"] = brk_max * float(row.score) if brk_max else 0.0
    core, lever = CORE_SHARE - w["BRK-B"], float(row.lever)
    if lever > 1:
        w["QQQM"], w["QLD"] = core * (2 - lever), core * (lever - 1)
        return w
    w["QQQM"] = core * lever
    half = core * (1 - lever) / 2
    w["SGOV"] = half
    winners = [s for s, ok in (("GLDM", row.gold_ok), ("VGIT", row.bond_ok)) if ok] or ["SGOV"]
    for s in winners:
        w[s] += half / len(winners)
    return w


def modules(w):
    return {"core": sum(w[s] for s in CORE), "GDE": w["GDE"], "DBMF": w["DBMF"], "BRK-B": w["BRK-B"]}


def simulate(px, start, brk_max=BRK_MAX, nav=1.0, cost=COST, sig=None):
    """从 start 收盘持现金起步，下一交易日收盘建仓。返回逐日净值、权重和调仓记录。"""
    sig = signals(px) if sig is None else sig
    if brk_max and pd.isna(sig.loc[:start, "score"].iloc[-1]):
        raise ValueError("历史数据不足，算不出 7 年分位")
    ret, days = px[HOLD].pct_change(fill_method=None), px.loc[start:].index
    if ret.loc[days[1:]].isna().any().any():
        bad = ret.loc[days[1:]].isna().any(axis=1).idxmax()
        raise ValueError(f"{bad.date()} 缺少报价")
    w = dict.fromkeys(HOLD, 0.0)
    w["SGOV"] = 1.0
    rows, trades = [{"date": days[0], "nav": nav, **w}], []
    for prev, day in zip(days[:-1], days[1:]):
        r = ret.loc[day]
        grown = {s: w[s] * (1 + r[s]) for s in HOLD}
        total = sum(grown.values())
        nav *= total
        w = {s: v / total for s, v in grown.items()}
        row, first = sig.loc[prev], len(rows) == 1
        tgt = target(row, brk_max)
        now, aim = modules(w), modules(tgt)
        actual = (w["QQQM"] + 2 * w["QLD"]) / now["core"]
        drift = actual == 0 or abs(row.lever / actual - 1) > CORE_BAND
        monthly = day.month != prev.month and max(abs(now[k] - aim[k]) for k in aim) > MONTH_BAND
        if first or drift or monthly:
            if first or monthly:
                new = tgt
            else:
                scale = now["core"] / aim["core"]
                new = {s: tgt[s] * scale if s in CORE else w[s] for s in HOLD}
            change = {s: new[s] - w[s] for s in HOLD if first or abs(new[s] - w[s]) >= MIN_TRADE}
            if any(change.values()):
                raw = {s: w[s] + change.get(s, 0.0) for s in HOLD}
                total = sum(raw.values())
                after = {s: v / total for s, v in raw.items()}
                moved = {s: after[s] - w[s] for s in HOLD}
                nav *= 1 - cost * sum(abs(v) for s, v in moved.items() if s != "SGOV")
                trades.append({"date": day, "reason": "建仓" if first else "月初检查" if monthly else "核心调仓",
                               "moves": {s: v for s, v in moved.items() if abs(v) > 5e-4}})
                w = after
        rows.append({"date": day, "nav": nav, **w})
    return pd.DataFrame(rows).set_index("date"), trades
