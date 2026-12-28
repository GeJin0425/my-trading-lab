"""下载收盘价，从固定起点重算模拟账户，写出网页用的数据。

python -m ur30.live                 打印当前状态
python -m ur30.live --site 目录     另外写出 目录/data.js
"""
import argparse
import csv
import json
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from .strategy import BRK_MAX, HOLD, SIGNAL, signals, simulate, target

ROOT = Path(__file__).resolve().parents[1]
START = "2026-12-24"
GROUPS = {"QLD": ["QLD"], "QQQM": ["QQQM"], "BRK-B": ["BRK-B"],
          "现金类": ["SGOV", "GLDM", "VGIT"], "GDE": ["GDE"], "DBMF": ["DBMF"]}


def load():
    import yfinance as yf
    first = (pd.Timestamp.now() - pd.DateOffset(years=9)).strftime("%Y-%m-%d")
    px = yf.download(sorted(set(HOLD + SIGNAL)), start=first, progress=False, auto_adjust=True)["Close"]
    if px.empty:
        raise SystemExit("没有下载到行情")
    now = datetime.now(ZoneInfo("America/New_York"))
    if px.index[-1].date() == now.date() and (now.hour, now.minute) < (16, 15):
        px = px.iloc[:-1]  # 当天还没收盘
    missing = px[HOLD + SIGNAL].iloc[-1].isna()
    if missing.any():
        raise SystemExit(f"{px.index[-1].date()} 缺少报价：{sorted(set(missing[missing].index))}")
    return px.dropna(subset=SIGNAL)


def grouped(w):
    return [round(sum(float(w[s]) for s in names), 4) for names in GROUPS.values()]


def snapshot(px):
    sig = signals(px)
    ur, trades = simulate(px, START, sig=sig)
    vt, _ = simulate(px, START, brk_max=0.0, sig=sig)
    qqq = px["QQQ"].loc[START:]
    last = sig.iloc[-1]
    clean = lambda w: {s: round(float(v), 4) for s, v in w.items() if v > 5e-4}
    return {
        "asof": str(px.index[-1].date()), "start": START,
        "signal": {"lever": round(float(last.lever), 3), "vol": round(float(last.vol), 4), "bear": bool(last.bear),
                   "score": round(float(last.score), 4), "pct5y": round(float(last.pct5y), 4),
                   "gap": round(float(last.gap), 4)},
        "holding": clean(ur.iloc[-1].drop("nav")), "target": clean(target(last, BRK_MAX)),
        "trades": [{"date": str(t["date"].date()), "reason": t["reason"],
                    "moves": {s: round(float(v), 4) for s, v in t["moves"].items()}} for t in trades],
        "days": [[str(d.date()), round(float(ur.nav[d]), 6), round(float(vt.nav[d]), 6),
                  round(float(qqq[d] / qqq.iloc[0]), 6), *grouped(ur.loc[d]), round(float(sig.gap[d]), 4)] for d in ur.index],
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
    data = {"groups": list(GROUPS), "history": history(), "live": live}
    check(data)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    Path(folder, "data.js").write_text(f"window.UR30={text};\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", metavar="目录")
    a = ap.parse_args()
    live = snapshot(load())
    if a.site:
        write_site(live, a.site)
    _, ur, vt, qqq = live["days"][-1][:4]
    s = live["signal"]
    print(f"UR30 {live['asof']}：累计 {ur - 1:+.2%}，VT30 {vt - 1:+.2%}，QQQ {qqq - 1:+.2%}")
    print(f"核心目标 {s['lever']:.2f} 倍，熊市档 {'是' if s['bear'] else '否'}，伯克希尔评分 {s['score']:.2f}")
    print("持仓", live["holding"])
    print("目标", live["target"])


if __name__ == "__main__":
    main()
