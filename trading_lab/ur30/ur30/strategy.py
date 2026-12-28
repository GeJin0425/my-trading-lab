"""UR30 1.1 的信号、目标仓位和逐日记账。规则说明见 docs/strategy.md。

1.0 的参数保留在 VERSIONS 里，只用来画对照线。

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
TIGHT_SPREAD = 0.50     # 2 年期高出联邦基金利率多少个百分点算偏紧
TIGHT_HIKE = 0.25       # 联邦基金利率一年内上升多少个百分点算偏紧
VERSIONS = {
    # vol：核心目标波动；cut：利差到 1 个百分点时，核心倍数打掉的比例
    # loose、tight：不紧和偏紧时，伯克希尔目标乘的倍数
    "1.1": {"vol": 0.36, "cut": 0.30, "loose": 0.5, "tight": 1.5},
    "1.0": {"vol": 0.30, "cut": 0.0, "loose": 1.0, "tight": 1.0},
}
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


def align_rates(index, y2, ff):
    """把利率对齐到交易日。联邦基金利率次日早上才公布，所以推迟一天用。"""
    def fill(x):
        x = x.dropna()
        return x.reindex(x.index.union(index)).ffill().reindex(index)
    return pd.DataFrame({"y2": fill(y2), "ff": fill(ff).shift(1)})


def signals(px, rates):
    q = px["QQQ"]
    vol = np.log(q).diff().rolling(20).std(ddof=1) * np.sqrt(252)
    bear = confirmed_bear(q)
    mom = px[["GLD", "IEF", "BIL"]].pct_change(120, fill_method=None)
    ratio = np.log(q / px["BRK-B"])
    pct = {y: ratio.rolling(252 * y).rank(pct=True) for y in PCT_YEARS}
    spread, hike = rates["y2"] - rates["ff"], rates["ff"].diff(252)
    out = pd.DataFrame({
        "vol": vol, "bear": bear,
        "gold_ok": mom["GLD"] > mom["BIL"], "bond_ok": mom["IEF"] > mom["BIL"],
        "score": sum(((p - 0.5) / 0.5).clip(0, 1) for p in pct.values()) / len(pct),
        "pct5y": pct[5], "gap": np.exp(ratio - ratio.rolling(1260).median()) - 1,
        "y2": rates["y2"], "ff": rates["ff"], "spread": spread, "hike": hike,
        "tight": (spread > TIGHT_SPREAD) | (hike.round(6) > TIGHT_HIKE),
    })
    for name, v in VERSIONS.items():
        cut = 1 - v["cut"] * spread.clip(0, 1)
        out[f"cut_{name}"] = cut
        out[f"lever_{name}"] = np.minimum(v["vol"] / vol, MAX_LEVER) * cut * np.where(bear, 0.5, 1.0)
        times = np.where(out["tight"], v["tight"], v["loose"])
        out[f"brk_{name}"] = BRK_MAX * (out["score"] * times).clip(upper=1)
    return out


def target(row, version="1.1"):
    """目标权重，合计为 1。"""
    w = dict.fromkeys(HOLD, 0.0)
    w["GDE"] = w["DBMF"] = SLEEVE
    w["BRK-B"], lever = float(row[f"brk_{version}"]), float(row[f"lever_{version}"])
    core = CORE_SHARE - w["BRK-B"]
    if lever > 1:
        w["QQQM"], w["QLD"] = core * (2 - lever), core * (lever - 1)
        return w
    w["QQQM"] = core * lever
    half = core * (1 - lever) / 2
    w["SGOV"] = half
    winners = [s for s, ok in (("GLDM", row["gold_ok"]), ("VGIT", row["bond_ok"])) if ok] or ["SGOV"]
    for s in winners:
        w[s] += half / len(winners)
    return w


def modules(w):
    return {"core": sum(w[s] for s in CORE), "GDE": w["GDE"], "DBMF": w["DBMF"], "BRK-B": w["BRK-B"]}


def simulate(px, sig, start, version="1.1", nav=1.0, cost=COST):
    """从 start 收盘持现金起步，下一交易日收盘建仓。返回逐日净值、权重和调仓记录。"""
    need = ["score", "spread", "hike"]
    if sig.loc[start:, need].isna().any().any():
        raise ValueError("历史数据不足：需要 7 年价格和 1 年利率")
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
        tgt = target(row, version)
        now, aim = modules(w), modules(tgt)
        actual = (w["QQQM"] + 2 * w["QLD"]) / now["core"]
        drift = actual == 0 or abs(row[f"lever_{version}"] / actual - 1) > CORE_BAND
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
