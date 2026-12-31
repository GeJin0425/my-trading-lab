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

from .strategy import (CORE, PRIOR, SIGNAL, SPARE, TICKERS, VERSION, align_rates, merged, signals, simulate,
                       target)

ROOT = Path(__file__).resolve().parents[1]
START = "2026-12-24"
SWITCH = "2026-12-30"  # 这天收盘的信号起用 1.2，更早的持仓保持当时按 1.1 走的样子
GROUPS = {"QLD": ["QLD"], "QQQM": ["QQQM"], "BRK-B": ["BRK-B", SPARE],
          "现金类": ["SGOV", "GLDM", "VGIT"], "GDE": ["GDE"], "DBMF": ["DBMF"]}


def load():
    import yfinance as yf
    first = (pd.Timestamp.now() - pd.DateOffset(years=9)).strftime("%Y-%m-%d")
    px = yf.download(sorted(set(TICKERS + SIGNAL)), start=first, progress=False, auto_adjust=True)["Close"]
    if px.empty:
        raise SystemExit("没有下载到行情")
    now = datetime.now(ZoneInfo("America/New_York"))
    if px.index[-1].date() == now.date() and (now.hour, now.minute) < (16, 15):
        px = px.iloc[:-1]  # 当天还没收盘
    missing = px[TICKERS + SIGNAL].iloc[-1].isna()
    if missing.any():
        raise SystemExit(f"{px.index[-1].date()} 缺少报价：{sorted(set(missing[missing].index))}")
    return px.dropna(subset=SIGNAL)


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
    return align_rates(index, y2, ff)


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


if __name__ == "__main__":
    main()
