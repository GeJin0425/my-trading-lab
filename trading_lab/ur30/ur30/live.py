"""下载收盘价和利率，从固定起点重算模拟账户，写出网页用的数据。

利率用美国财政部的 2 年期收益率和纽约联储的有效联邦基金利率。

python -m ur30.live                 打印当前状态
python -m ur30.live --site 目录     另外写出 目录/data.js
"""
import argparse
import csv
import io
import json
import math
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from pandas.tseries import holiday as hd

from .strategy import (CORE, PRIOR, SIGNAL, SPARE, TICKERS, VERSION, align_rates, decide, merged, signals, simulate,
                       target)

ROOT = Path(__file__).resolve().parents[1]
START = "2026-12-24"
SWITCH = "2026-12-30"  # 这天收盘的信号起用 1.2，更早的持仓保持当时按 1.1 走的样子
GROUPS = {"QLD": ["QLD"], "QQQM": ["QQQM"], "BRK-B": ["BRK-B", SPARE],
          "现金类": ["SGOV", "GLDM", "VGIT"], "GDE": ["GDE"], "DBMF": ["DBMF"]}


# 已核实的除息事件：交易代码、纽约除息日 -> 前收及逐项现金分配（每股美元）。
# 普通分配及长短期资本利得可在同一天，绝不能再按支付日计一次。
# 仅记录经发行人或券商公司行动明细交叉核对的例外，不能用价格跳变猜金额。
VERIFIED = {
    # 券商公司行动三项，资本利得另见 OCC 60721；支付日 12/31。
    ("DBMF", "2026-12-30"): (32.15, (0.3477, 0.3715, 1.0467)),
}


def reconcile(data, verified=VERIFIED):
    """对模拟期每只基金核对相邻两个交易日的复权因子，保留既有复权历史。

    当原始收盘 C 已按拆股处理，除息 D 对前半段序列的目标因子是 1-D/C。
    用目标除以已含因子，既能补缺项，也能在源补齐后自动停止。只认除息日。
    """
    raw, px = data["Close"], data["Adj Close"].copy()
    if not raw.index.is_unique or not raw.index.is_monotonic_increasing:
        raise ValueError("行情日期重复或无序")
    live = px.loc[START:]
    if live.empty or not ((live > 0) & (live < math.inf)).all().all():
        raise ValueError("模拟期复权行情缺失或异常")
    if not (raw.loc[START:] > 0).all().all() or not (raw.loc[START:] < math.inf).all().all():
        raise ValueError("模拟期原始行情缺失或异常")
    for symbol in px:
        prev = raw[symbol].shift()
        cash = data["Dividends"][symbol].fillna(0).astype(float)
        if ("Capital Gains", symbol) in data:
            cash += data["Capital Gains"][symbol].fillna(0)
        # 已验证总额代替（而不是叠加）行情商可能迟到或不完整的事件。
        for (ticker, ex), (prior, amounts) in verified.items():
            day = pd.Timestamp(ex)
            if ticker != symbol or day > px.index[-1] or day < live.index[0]:
                continue
            if day not in px.index or not math.isclose(prev.at[day], prior, abs_tol=0.0001):
                raise ValueError(f"{symbol} {ex} 除息日期或前收不一致，需核查拆股及分配")
            if not amounts or not all(math.isfinite(x) and x > 0 for x in amounts):
                raise ValueError(f"{symbol} {ex} 分配明细异常")
            cash.at[day] = math.fsum(amounts)
        factor = px[symbol] / raw[symbol]
        implied = factor.shift() / factor
        for day, amount in cash.loc[START:].items():
            if day == px.index[0] and amount == 0:
                continue
            ratio = implied.at[day]
            if not (0 < ratio < math.inf and 0 <= amount < prev.at[day]):
                raise ValueError(f"{symbol} {day.date()} 分配或前收异常")
            expected = 1 - amount / prev.at[day]
            if abs(ratio - expected) <= 0.000002:
                continue
            # 未核实的冲突不反向剔除已有复权；无现金事件的小误差也不重算。
            known = (symbol, str(day.date())) in verified
            if not known and (not amount or ratio < expected or ratio > 1.000002):
                raise ValueError(f"{symbol} {day.date()} 复权与分配冲突，需核实公司行动")
            px.loc[px.index < day, symbol] *= expected / ratio
            print(f"{symbol} {day.date()} 校正分配 {amount:.6f}，原因子 {ratio:.8f} → {expected:.8f}")
    return px


class NYSE(hd.AbstractHolidayCalendar):
    """纽交所的固定假日。临时休市排不进来，遇到时计划日期会晚一天更正。"""
    rules = [hd.Holiday("New Year", month=1, day=1, observance=hd.sunday_to_monday), hd.USMartinLutherKingJr,
             hd.USPresidentsDay, hd.GoodFriday, hd.USMemorialDay,
             hd.Holiday("Juneteenth", month=6, day=19, observance=hd.nearest_workday),
             hd.Holiday("Independence Day", month=7, day=4, observance=hd.nearest_workday), hd.USLaborDay,
             hd.USThanksgivingDay, hd.Holiday("Christmas", month=12, day=25, observance=hd.nearest_workday)]


def next_session(day):
    days = pd.bdate_range(day + pd.Timedelta(days=1), periods=10)
    return days.difference(NYSE().holidays(days[0], days[-1]))[0]


def rates_due(day):
    """这天的 2 年期利率会不会公布。哥伦布日和退伍军人节股市开、债市休。"""
    return not any(len(r.dates(day, day)) for r in (hd.USColumbusDay, hd.Holiday("V", month=11, day=11, observance=hd.sunday_to_monday)))


def load():
    import yfinance as yf
    first = (pd.Timestamp.now() - pd.DateOffset(years=9)).strftime("%Y-%m-%d")
    quotes = yf.download(sorted(set(TICKERS + SIGNAL)), start=first, progress=False,
                         auto_adjust=False, actions=True)
    px = quotes["Adj Close"]
    if px.empty:
        raise SystemExit("没有下载到行情")
    now = datetime.now(ZoneInfo("America/New_York"))
    if px.index[-1].date() == now.date() and (now.hour, now.minute) < (16, 15):
        px = px.iloc[:-1]  # 当天还没收盘
    missing = px[TICKERS + SIGNAL].iloc[-1].isna()
    if missing.any():
        raise SystemExit(f"{px.index[-1].date()} 缺少报价：{sorted(set(missing[missing].index))}")
    return reconcile(quotes.loc[:px.index[-1]]).dropna(subset=SIGNAL)


def fetch_csv(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return pd.read_csv(io.StringIO(r.read().decode("utf-8-sig")))


def load_rates(index):
    first, last = pd.Timestamp(START).year - 2, index[-1]
    tables = [fetch_csv(
        "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
        f"{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&_format=csv")
        for y in range(first, last.year + 1)]
    t = pd.concat([x for x in tables if "2 Yr" in x])
    y2 = pd.Series(pd.to_numeric(t["2 Yr"], errors="coerce").values, pd.to_datetime(t["Date"])).sort_index()
    e = fetch_csv("https://markets.newyorkfed.org/api/rates/unsecured/effr/search.csv"
                  f"?startDate={first}-01-01&endDate={last.date()}")
    day = pd.to_datetime(e["Effective Date"], format="%m/%d/%Y", errors="coerce")
    ff = pd.Series(pd.to_numeric(e["Rate (%)"], errors="coerce").values, day)[day.notna().values].sort_index()
    for name, x in (("2 年期", y2), ("联邦基金", ff)):
        x = x.dropna()
        if x.empty or (last - x.index[-1]).days > 7 or not x.between(-1, 25).all():
            raise SystemExit(f"{name}利率缺失、过旧或异常")
    out = align_rates(index, y2, ff)
    out.attrs["y2"] = y2.dropna().index[-1]
    return out


def grouped(w):
    return [round(sum(float(w[s]) for s in names), 4) for names in GROUPS.values()]


def snapshot(px, rates):
    sig = signals(px, rates)
    ur, trades = simulate(px, sig, START, switch=SWITCH)
    old, _ = simulate(px, sig, START, version=PRIOR)
    qqq, brk = px["QQQ"].loc[START:], px["BRK-B"].loc[START:]
    ma = px["QQQ"].rolling(200).mean()
    side = (px["QQQ"] < ma).tolist()  # 连续几天在均线的同一侧
    run = next((i for i, x in enumerate(reversed(side)) if x != side[-1]), len(side))
    last, held, aim = sig.iloc[-1], ur.iloc[-1], target(sig.iloc[-1])
    core = sum(held[s] for s in CORE)
    day = next_session(px.index[-1])
    plan = decide(held, last, aim, day.month != px.index[-1].month)
    was, to = merged(held), merged(plan[0]) if plan else {}
    clean = lambda w: {s: round(v, 4) for s, v in merged(w).items() if v > 5e-4}
    num = lambda k: round(float(last[k]), 4)
    return {
        "asof": str(px.index[-1].date()), "start": START,
        "signal": {"lever": num("lever"), "cut": num("cut"), "vol": num("vol"), "bear": bool(last["bear"]),
                   "score": num("score"), "brk": num("brk"), "pct5y": num("pct5y"), "gap": num("gap"),
                   "y2": num("y2"), "ff": num("ff"), "spread": num("spread"), "hike": num("hike"),
                   "tight": bool(last["tight"]), "close": round(float(qqq.iloc[-1]), 2),
                   "ma200": round(float(ma.iloc[-1]), 2), "below": side[-1], "run": run},
        # actual：核心现在的实际倍数。spare：目标里用 QLD 腾出来买伯克希尔的部分，已经算进 target 的 BRK-B
        "holding": clean(held), "target": clean(aim),
        "actual": round(float((held["QQQM"] + 2 * held["QLD"]) / core), 4), "spare": round(aim[SPARE], 4),
        # 下一个交易日收盘要做的买卖。不到 0.5 个百分点的变化只是凑整，不用单独下单
        "next": {"date": str(day.date()), "reason": plan and plan[1],
                 "early": rates.attrs.get("y2", px.index[-1]) < px.index[-1] and rates_due(px.index[-1]),
                 "moves": [[s, round(was[s], 4), round(to[s], 4)] for s in to if abs(to[s] - was[s]) >= 0.005]},
        "trades": [{"date": str(t["date"].date()), "reason": t["reason"],
                    "moves": {s: round(float(v), 4) for s, v in t["moves"].items()}} for t in trades],
        "days": [[str(d.date()), round(float(ur.nav[d]), 6), round(float(qqq[d] / qqq.iloc[0]), 6),
                  round(float(brk[d] / brk.iloc[0]), 6), round(float(old.nav[d]), 6), *grouped(ur.loc[d]),
                  round(float(sig.gap[d]), 4), round(float(sig.spread[d]), 4)] for d in ur.index],
    }


def history():
    with (ROOT / "data" / "backtest.csv").open(encoding="utf-8") as f:
        rows = list(csv.reader(f))
    return [[r[0], *map(float, r[1:])] for r in rows[1:]]


def write_site(live, folder):
    def check(x):
        if isinstance(x, float) and not math.isfinite(x):
            raise SystemExit("数据里有无效数字")
        for y in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
            check(y)
    data = {"version": VERSION, "format": 4, "groups": list(GROUPS), "history": history(), "live": live}
    check(data)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    Path(folder, "data.js").write_text(f"window.UR30={text};\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", metavar="目录")
    a = ap.parse_args()
    px = load()
    live = snapshot(px, load_rates(px.index))
    if a.site:
        write_site(live, a.site)
    _, ur, qqq, _, old = live["days"][-1][:5]
    s = live["signal"]
    print(f"UR30 {VERSION} {live['asof']}：累计 {ur - 1:+.2%}，上一版 {old - 1:+.2%}，QQQ {qqq - 1:+.2%}")
    print(f"核心目标 {s['lever']:.2f} 倍，熊市档 {'是' if s['bear'] else '否'}，伯克希尔评分 {s['score']:.2f}")
    print(f"2 年期 {s['y2']:.2f}%，联邦基金 {s['ff']:.2f}%，利差 {s['spread']:+.2f}，{'偏紧' if s['tight'] else '不紧'}")
    print("持仓", live["holding"])
    print("目标", live["target"])
    n = live["next"]
    print(n["date"], "收盘", n["reason"] or "不用动", "，".join(f"{s} {a:.1%} → {b:.1%}" for s, a, b in n["moves"]))


if __name__ == "__main__":
    main()
