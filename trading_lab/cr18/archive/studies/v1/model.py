"""从价格、全收益、宽度及 ETF 复权行情复算三组配置，所有信号至少延迟一个交易日。"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
LABEL = {"L60": "进取增强", "LOWmild": "温和增强", "S5": "原五参数"}
BENCH = ["沪深300全收益", "创业板全收益", "中证红利全收益"]
START = {"live": "2017-08-31", "long": "2013-03-07"}
FIRST_BOND = pd.Timestamp("2017-08-24")
SUSPENSION = pd.Timestamp("2018-08-17")
COST = 0.001

def load(label):
    return pd.read_csv(ROOT / "inputs" / (label + ".csv"), index_col=0, parse_dates=[0])

quotes = load("series")
calendar = quotes.index
ratio = quotes.CY / quotes.HL
bench = pd.concat([load("CSI300").H00300, quotes.CYTR, quotes.HLTR], axis=1)
bench.columns = BENCH
monthly = load("targets")
months = monthly.index
execution = pd.to_datetime(monthly.execution.dropna())
assert execution.tolist() == list(calendar[calendar.get_indexer(execution.index) + 1])
by_day = pd.Series(execution.index, index=execution.values)
R = ratio.loc[months]

# 以两条全收益指数的过去收益估计波动，价格比值仅用于选档。
ret = quotes[["CYTR", "HLTR"]].pct_change()
risk = ret.rolling(120).std().loc[months]
inv = risk.HLTR / (risk.CYTR + risk.HLTR)
spread = (monthly.cy200 - monthly.hl200).rolling(3).mean()
adjustment = (0.5 * spread.fillna(0)).clip(-0.15, 0.15)
base = (inv + np.select([R < .35, R > .70], [.20, -.20], 0.)).clip(0, 1)
original = (base + adjustment).clip(0, 1)
w = {
    "L60": original.mask(R < .35, .60),
    "LOWmild": (base + adjustment.where(R >= .35, adjustment / 2)).clip(0, 1),
    "S5": original,
}
covar = ret.rolling(60).cov().loc[months].values.reshape(len(months), 2, 2) * 242
plans = {}
for code, budget in w.items():
    mix = np.column_stack([budget, 1 - budget])
    vol = np.sqrt(np.einsum("ij,ijk,ik->i", mix, covar, mix))
    size = np.minimum(1., .18 / vol)
    plans[code] = pd.DataFrame(dict(budget=budget, vol=vol, cy=budget*size,
                                     hl=(1-budget)*size, cash=1-size), index=months)
np.testing.assert_allclose(plans["S5"][["cy", "hl", "cash"]].values,
                           monthly[["cy_weight", "hl_weight", "cash"]].values, atol=2e-8)

# 红利子仓独立择时。510880 三位前复权价格用于产生信号，另用含分红行情结算。
price = load("qfq").qfq_close.round(3)
change = price.diff().fillna(0)
strength = 100 * change.clip(lower=0).ewm(alpha=1/14).mean() / change.abs().ewm(alpha=1/14).mean()
deviation = 100 * (price / price.rolling(250).mean() - 1)
state = np.zeros(len(calendar), dtype=int)
for i in range(calendar.get_loc("2013-02-20"), len(calendar)-1):
    if calendar[i+1] == SUSPENSION:
        state[i+1] = state[i]
    elif state[i]:
        state[i+1] = int(deviation.iloc[i] < 6)
    else:
        state[i+1] = int(deviation.iloc[i] < -2.5 or strength.iloc[i] < 30)
state = pd.Series(state, index=calendar)
pd.testing.assert_series_equal(state, load("state").S5, check_names=False)

bond = load("b").close.reindex(calendar)
assert list(bond.loc[FIRST_BOND:].dropna().index.symmetric_difference(calendar[calendar >= FIRST_BOND])) == [SUSPENSION]
bond = bond.ffill()
proxy = load("bond_index").H11077
assert proxy.index[-1] == FIRST_BOND
linked = pd.concat([proxy, bond.loc[FIRST_BOND:].iloc[1:] * proxy.iloc[-1] / bond.loc[FIRST_BOND]])
returns_index = pd.concat([quotes.CYTR, quotes.HLTR, load("px").tr, linked], axis=1)

def initial(day):
    """在每个区间起点，先沿用同一组已有的持仓。"""
    last = by_day.loc[:day].index[-1]
    row = monthly.loc[by_day[last]]
    capital = np.array([row.cy_weight, row.hl_weight, 0., 0., row.cash])
    capital[:2] *= returns_index.loc[day].values[:2] / returns_index.loc[last].values[:2]
    return capital / capital.sum()

def simulate(span, revert=()):
    """每列一个方案。revert 中的执行日改用原五参数配置，保留所有行情与费用。"""
    dates = calendar[calendar >= START[span]]
    level = returns_index.loc[dates]
    assert level.notna().all().all()
    growth = 1 + level.pct_change().fillna(0).to_numpy()
    on = state.loc[dates].to_numpy()
    capital = np.repeat(initial(dates[0])[:, None], len(LABEL), axis=1)
    # 轴顺序为日期、指标、策略。前五项依次为创业板、起始中证红利、510880、国债和现金。
    out = np.zeros((len(dates), 7, len(LABEL)))
    out[0, :5] = capital
    out[0, 5] = 1
    for j, day in enumerate(dates[1:], 1):
        capital[:4] *= growth[j, :, None]
        value = capital.sum(axis=0)
        turnover = 0.
        if day in by_day.index:
            obs = by_day[day]
            names = ["S5"] * len(LABEL) if day in revert else list(LABEL)
            target = np.zeros_like(capital)
            target[0] = [plans[k].at[obs, "cy"] for k in names]
            target[2 if on[j] else 3] = [plans[k].at[obs, "hl"] for k in names]
            target[4] = np.maximum(0., 1-target[:4].sum(axis=0))
            turnover = np.abs(capital[:4]/value - target[:4]).sum(axis=0)
            capital = target * value * (1 - COST*turnover)
        elif on[j] != on[j-1]:
            old, new = (3, 2) if on[j] else (2, 3)
            purchase = capital[old] * (1-COST)/(1+COST)
            turnover = (capital[old] + purchase)/value
            capital[old] = 0.
            capital[new] += purchase
        if day == FIRST_BOND and not on[j] and not on[j-1]:
            amount = capital[3]*(1-COST)/(1+COST)
            turnover = turnover + (amount + capital[3])/capital.sum(axis=0)
            capital[3] = amount
        if day == SUSPENSION:
            assert not np.any(turnover)
        out[j, 5] = capital.sum(axis=0)
        out[j, :5] = capital / out[j, 5]
        out[j, 6] = turnover
    np.testing.assert_allclose(out[:, :5].sum(axis=1), 1., atol=1e-9)
    assert out.min() > -1e-10
    return pd.DataFrame(out[:, 5], index=dates, columns=list(LABEL)), out
