"""UR30 1.2 的信号、目标仓位和逐日记账。规则说明见 docs/strategy.md。

1.1 的参数保留在 VERSIONS 里：画对照线，也用来重算换版以前的模拟账户。

每天收盘后定好下一个交易日的买卖，到那天收盘成交。不连接券商，不下单。
"""
import numpy as np
import pandas as pd

TICKERS = ["QQQM", "QLD", "SGOV", "GLDM", "VGIT", "GDE", "DBMF", "BRK-B"]
# 用 QLD 腾出的钱买的伯克希尔，跟核心一起调，所以和轮动那份分开记账。对外合并成一个 BRK-B。
SPARE = "BRK-B 腾"
CORE = ["QQQM", "QLD", "SGOV", "GLDM", "VGIT", SPARE]
HOLD = CORE + ["GDE", "DBMF", "BRK-B"]
SIGNAL = ["QQQ", "GLD", "IEF", "BIL", "BRK-B"]

GDE = 0.10
BRK_MAX = 0.40          # 轮动那份伯克希尔占账户的上限
TIGHT_SPREAD = 0.50     # 2 年期高出联邦基金利率多少个百分点算偏紧
TIGHT_HIKE = 0.25       # 联邦基金利率一年内上升多少个百分点算偏紧
VOL, CUT = 0.36, 0.30     # 核心目标波动；利差到 1 个百分点时，核心倍数打掉的比例
LOOSE, TIGHT = 0.5, 1.5   # 不紧和偏紧时，伯克希尔目标乘的倍数
VERSIONS = {
    # dbmf：管理期货占比；spare：倍数超过 1 时全用 QLD，腾出的钱买伯克希尔
    "1.2": {"dbmf": 0.05, "spare": True},
    "1.1": {"dbmf": 0.10, "spare": False},
}
VERSION, PRIOR = "1.2", "1.1"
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
    out["cut"] = 1 - CUT * spread.clip(0, 1)
    out["lever"] = np.minimum(VOL / vol, MAX_LEVER) * out["cut"] * np.where(bear, 0.5, 1.0)
    out["brk"] = BRK_MAX * (out["score"] * np.where(out["tight"], TIGHT, LOOSE)).clip(upper=1)
    return out


def target(row, version=VERSION):
    """目标权重，合计为 1。"""
    v, w = VERSIONS[version], dict.fromkeys(HOLD, 0.0)
    w["GDE"], w["DBMF"] = GDE, v["dbmf"]
    w["BRK-B"], lever = float(row["brk"]), float(row["lever"])
    core = 1 - w["GDE"] - w["DBMF"] - w["BRK-B"]
    if lever > 1:
        if v["spare"]:
            w["QLD"] = core * lever / 2
            w[SPARE] = core - w["QLD"]
        else:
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


def merged(w):
    """两份伯克希尔合成一个，得到真正要持有的代码。"""
    out = {s: float(w[s]) for s in TICKERS}
    out["BRK-B"] += float(w[SPARE])
    return out


def decide(w, row, tgt, new_month, first=False):
    """收盘后，用当时的仓位和信号定好下一个交易日要不要调。返回调后的权重和原因，不调就返回 None。"""
    now, aim = modules(w), modules(tgt)
    actual = (w["QQQM"] + 2 * w["QLD"]) / now["core"]
    drift = actual == 0 or abs(row["lever"] / actual - 1) > CORE_BAND
    monthly = new_month and max(abs(now[k] - aim[k]) for k in aim) > MONTH_BAND
    if not (first or drift or monthly):
        return None
    new = tgt
    if not (first or monthly):
        scale = now["core"] / aim["core"]
        new = {s: tgt[s] * scale if s in CORE else w[s] for s in HOLD}
    raw = {s: new[s] if first or abs(new[s] - w[s]) >= MIN_TRADE else w[s] for s in HOLD}
    if raw == {s: w[s] for s in HOLD}:
        return None
    total = sum(raw.values())
    return {s: v / total for s, v in raw.items()}, "建仓" if first else "月初检查" if monthly else "核心调仓"


def simulate(px, sig, start, version=VERSION, nav=1.0, cost=COST, switch=None):
    """从 start 收盘持现金起步。每天收盘后定好下一个交易日要不要调、各调到多少，到那天收盘调到位。

    成交当天的价格不参与决定，所以实盘照着做就能对上。返回逐日净值、权重和调仓记录。
    switch：这一天收盘的信号起才用 version，更早的信号仍按 PRIOR。
    """
    px = px.assign(**{SPARE: px["BRK-B"]})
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
        row = sig.loc[prev]
        tgt = target(row, PRIOR if switch is not None and prev < pd.Timestamp(switch) else version)
        plan = decide(w, row, tgt, day.month != prev.month, len(rows) == 1)
        grown = {s: w[s] * (1 + ret.at[day, s]) for s in HOLD}
        total = sum(grown.values())
        nav *= total
        w = {s: v / total for s, v in grown.items()}
        if plan:
            old, w = merged(w), plan[0]
            new = merged(w)
            moved = {s: new[s] - old[s] for s in TICKERS}
            nav *= 1 - cost * sum(abs(v) for s, v in moved.items() if s != "SGOV")
            trades.append({"date": day, "reason": plan[1],
                           "moves": {s: v for s, v in moved.items() if abs(v) > 5e-4}})
        rows.append({"date": day, "nav": nav, **w})
    return pd.DataFrame(rows).set_index("date"), trades
