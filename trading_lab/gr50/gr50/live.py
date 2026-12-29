"""下载收盘价和利率，续算 GR50 模拟账户，写出网页用的数据。在 trading_lab/gr50 下运行。

A 股部分用 CR18 归档的收盘（trading_lab/trend），这里另外抓价值100 和两只美股 ETF、QQQ、标普和利率。

python -m gr50.live                 打印当前状态
python -m gr50.live --site 目录     另外写出 目录/data.js
"""

import argparse
import json
import math
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import strategy as S

sys.path.append(str(S.ROOT.parent / "ur30"))

import trend.update as cr  # noqa: E402
from ur30.live import fetch_csv  # noqa: E402
from ur30.strategy import align_rates, confirmed_bear  # noqa: E402

VERSION = "1.1"
FORMAT = 6  # data.js 的内容格式有变化就加一，发布流程据此判断旧数据还能不能用
TREND = S.ROOT.parent / "trend"
# 回测用 513100、513500 和价值100全收益指数，因为它们历史最长；模拟账户从建仓起用下面这三只。
CODES = {"纳指": "sz159632", "标普": "sh513650", "创业板": "sz159915", "科创50": "sh588000",
         "价值100": "sz159263", "国债": "sh511260", "货币": "sh511880"}


def fail(message):
    raise SystemExit(message)


def closes(code, start, adjust=""):
    """腾讯日线收盘。adjust 为 hfq 时是后复权。"""
    url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={code},day,{start},2050-01-01,640,{adjust}"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://gu.qq.com/"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)["data"][code]
            rows = data.get(adjust + "day") or data.get("day")
            return {x[0]: float(x[2]) for x in rows}
        except Exception as e:  # noqa: BLE001
            error = e
            time.sleep(3 * (attempt + 1))
    fail(f"{code} 行情取不到：{error}")


def last_quote(ticker):
    """最近一次常规交易的时间和价格。日线还没出来时，报价里已经有收盘价。"""
    import yfinance as yf
    t = yf.Ticker(ticker)
    t.history(period="5d")
    meta = t.history_metadata
    at = meta["regularMarketTime"]  # 有的版本给秒数，有的给时间
    at = at if isinstance(at, pd.Timestamp) else pd.Timestamp(at, unit="s", tz="UTC")
    return at.tz_convert("America/New_York"), float(meta["regularMarketPrice"])


def complete(px, quotes, now):
    """Yahoo 晚上会把当天的日线临时清空。用收盘报价补上，补不了就报错，不能悄悄退回前一天。"""
    days = {t.date() for t, _ in quotes.values()}
    if len(days) != 1:
        fail("QQQ 和 SPY 的最新报价不是同一天")
    day = pd.Timestamp(days.pop())
    if day <= px.index[-1]:
        return px
    if day.date() == now.date() and (now.hour, now.minute) < (16, 15):
        return px  # 还没收盘
    for name, (_, price) in quotes.items():
        if not 0.8 <= price / px[name].iloc[-1] <= 1.2:
            fail(f"{name} 收盘报价异常")
    return pd.concat([px, pd.DataFrame({k: [v[1]] for k, v in quotes.items()}, index=[day])[list(px.columns)]])


def us_market():
    """QQQ、SPY 的复权收盘和美元兑人民币，只留已经收盘的交易日。"""
    import yfinance as yf
    first = (pd.Timestamp.now() - pd.DateOffset(years=4)).strftime("%Y-%m-%d")
    px = yf.download(["QQQ", "SPY", "CNY=X"], start=first, progress=False, auto_adjust=True)["Close"]
    if px.empty:
        fail("没有下载到美股行情")
    fx = px["CNY=X"].dropna()
    px = px[["QQQ", "SPY"]].dropna()
    now = datetime.now(ZoneInfo("America/New_York"))
    if px.index[-1].date() == now.date() and (now.hour, now.minute) < (16, 15):
        px = px.iloc[:-1]
    px = complete(px, {t: last_quote(t) for t in px.columns}, now)
    if px.index.max() > fx.index.max() + pd.Timedelta(days=5):
        fail("汇率过旧")
    px["fx"] = fx.reindex(fx.index.union(px.index)).ffill().reindex(px.index)
    return px


def rates(index):
    """美国财政部的 2 年期收益率和纽约联储的有效联邦基金利率。"""
    first, last = index[0].year - 1, index[-1]
    tables = [fetch_csv(
        "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
        f"{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&_format=csv") for y in range(first, last.year + 1)]
    t = pd.concat([x for x in tables if "2 Yr" in x])
    y2 = pd.Series(pd.to_numeric(t["2 Yr"], errors="coerce").values, pd.to_datetime(t["Date"])).sort_index()
    e = fetch_csv("https://markets.newyorkfed.org/api/rates/unsecured/effr/search.csv"
                  f"?startDate={first}-01-01&endDate={last.date()}")
    day = pd.to_datetime(e["Effective Date"], format="%m/%d/%Y", errors="coerce")
    ff = pd.Series(pd.to_numeric(e["Rate (%)"], errors="coerce").values, day)[day.notna().values].sort_index()
    for name, x in (("2 年期", y2), ("联邦基金", ff)):
        x = x.dropna()
        if x.empty or (last - x.index[-1]).days > 7 or not x.between(-1, 25).all():
            fail(f"{name}利率缺失、过旧或异常")
    return align_rates(index, y2, ff)


def signals(px, r):
    """每个美股交易日收盘后的信号。"""
    import numpy as np
    q = px["QQQ"]
    out = pd.DataFrame({
        "vol": np.log(q).diff().rolling(20).std(ddof=1) * np.sqrt(252), "bear": confirmed_bear(q),
        "close": q, "ma200": q.rolling(200).mean(), "y2": r["y2"], "ff": r["ff"], "spread": r["y2"] - r["ff"],
        "spx": px["SPY"] * px["fx"],
    }).dropna()
    side = (out["close"] < out["ma200"]).tolist()
    run = 1
    while run < len(side) and side[-run - 1] == side[-1]:
        run += 1
    out.attrs["below"], out.attrs["run"] = bool(side[-1]), run
    return out


def extend(rows, sig, records):
    """把 BASE 之后的交易日接到历史后面。每天只用前一晚及更早的美股收盘。"""
    days = [r["day"] for r in records if r["day"] > S.BASE]
    if not days:
        return
    def before(day):
        x = sig[sig.index < pd.Timestamp(day)]
        if x.empty or (pd.Timestamp(day) - x.index[-1]).days > 7:
            fail(f"{day} 之前没有可用的美股收盘")
        return x.iloc[-1]
    base, anchor = rows[S.BASE], before(S.BASE)
    etf = {k: closes(CODES[n], S.BASE, "hfq") for k, n in (("nq", "纳指"), ("sp", "标普"), ("val", "价值100"))}
    index = {r["day"]: r["indices"]["H00300"] for r in records}
    for day in days:
        x = before(day)
        for k in etf:
            if day not in etf[k] or S.BASE not in etf[k]:
                fail(f"{day} 缺少 {k} 的收盘")
        rows[day] = dict(
            **{k: base[k] * etf[k][day] / etf[k][S.BASE] for k in etf},
            spx=base["spx"] * x["spx"] / anchor["spx"], csi=index[day],
            vol=float(x["vol"]), spread=float(x["spread"]), bear=bool(x["bear"]),
        )


def drawdown(values):
    top, out = values[0], []
    for v in values:
        top = max(top, v)
        out.append(v / top - 1)
    return out


def china_trades(sleeve, account):
    """A 股部分内部的调仓，换算成占整个账户的比例。"""
    share = {x["day"]: x["w"][2] for x in account if x["invested"]}
    return [dict(day=t["exec"], kind="A 股", why="，".join(t["why"]).replace("红利", "红利信号"), before=[0, 0, *(share[t["exec"]] * x for x in t["before"])],
                 after=[0, 0, *(share[t["exec"]] * x for x in t["after"])])
            for t in sleeve["trades"] if t["exec"] in share and t["before"]]


def records_file():
    built = TREND / "build" / "records.json"
    return built if built.exists() else TREND / "records.json"


def payload(records, sig, prices):
    now = datetime.now(cr.CN)
    rows = S.load()
    market = S.china.load()
    cr.extend(market, records)
    extend(rows, sig, records)
    asof = records[-1]["day"]
    upcoming = cr.following(asof)
    result = S.china_sleeve(market, rows, upcoming[:7] != asof[:7])
    sleeve = {x["day"]: x for x in result["days"]}
    past, past_trades = S.simulate({d: r for d, r in rows.items() if d <= S.BASE},
                                   {d: x for d, x in sleeve.items() if d <= S.BASE}, S.START)
    account, live_trades = S.simulate(rows, sleeve, S.BASE, cash_start=True)
    if (abs(past[-1]["nav"] / FROZEN[0] - 1) > 1e-6) or len(past_trades) != FROZEN[1]:
        fail("回测和冻结结果不一致")

    # 每个 A 股交易日一行，模拟账户的净值接在回测后面。
    joined = past + [dict(x, nav=x["nav"] * past[-1]["nav"]) for x in account[1:]]
    first = rows[S.START]
    dividend = dict(zip(market.dates, market.dividend))
    # 顺序和网页的 LINES 一致：GR50、价值100、中证红利、沪深300、标普500。价值100 是一直拿着不择时，正式运行后用 159263 的价格。
    held = lambda k: [rows[x["day"]][k] / first[k] for x in joined]  # noqa: E731
    series = [[x["nav"] for x in joined], held("val"), [dividend[x["day"]] / dividend[S.START] for x in joined], held("csi"), held("spx")]
    falls = [drawdown(s) for s in series]
    out = []
    for i, x in enumerate(joined):
        day, r = x["day"], rows[x["day"]]
        out.append([day, *(round(s[i], 4) for s in series), *(round(f[i], 4) for f in falls),
                    *(round(v, 4) for v in S.look_through(x["w"], sleeve[day]["weights"])),
                    round(S.lever(r["vol"], r["spread"], r["bear"]), 3)])

    s = sig.iloc[-1]
    piece = S.parts(s["vol"], s["spread"], s["bear"])
    x = math.prod(piece)
    # 下一个交易日的 CR18 部分：有待执行的指令就用指令，没有就按现有比例。
    pending = result["pending"]
    inner = pending["weights"] if pending else sleeve[asof]["weights"]
    goal = S.split(x)
    flipped = S.lever(s["vol"], s["spread"], not s["bear"])
    mine = account[-1]
    act = not mine["invested"] or max(abs(p - q) for p, q in zip(goal, mine["w"])) > S.BAND
    trades = [dict(t, before=S.look_through(t["before"], sleeve[t["day"]]["weights"]) if sum(t["before"]) else [0] * 7,
                   after=S.look_through(t["after"], sleeve[t["day"]]["weights"])) for t in past_trades + live_trades]
    trades += china_trades(result, past[1:]) + china_trades(result, account[1:])
    trades.sort(key=lambda t: (t["day"], t["kind"]))
    gates = [market.growth[-1] / S.china.average(market.growth, len(market.dates) - 1, n) - 1 for n in S.china.GATES]
    years = {}
    for i, j in enumerate(joined):
        years[j["day"][:4]] = i
    marks = [0, *years.values()]
    r4 = lambda v: round(float(v), 4)  # noqa: E731
    return {
        "format": FORMAT, "version": VERSION, "base": S.BASE, "asof": asof, "next": upcoming, "usAsof": str(sig.index[-1].date()),
        "updated": now.isoformat(timespec="minutes"), "assets": list(S.ASSETS), "days": out,
        "years": [[y, *(r4(q[b] / q[a] - 1) for q in series)] for y, a, b in zip(years, marks, marks[1:])],
        "backtest": [[r4(v) for v in S.summary(q[:len(past)], [p["day"] for p in past])] for q in series],
        "account": {"nav": r4(mine["nav"]), "invested": mine["invested"],
                    "val": r4(rows[asof]["val"] / rows[S.BASE]["val"]), "div": r4(dividend[asof] / dividend[S.BASE]),
                    "csi": r4(rows[asof]["csi"] / rows[S.BASE]["csi"]), "spx": r4(rows[asof]["spx"] / rows[S.BASE]["spx"])},
        "signal": {"lever": r4(x), "parts": [r4(v) for v in piece], "vol": r4(s["vol"]), "spread": r4(s["spread"]),
                   "y2": r4(s["y2"]), "ff": r4(s["ff"]), "bear": bool(s["bear"]), "close": r4(s["close"]),
                   "ma200": r4(s["ma200"]), "below": sig.attrs["below"], "run": sig.attrs["run"], "flipped": r4(flipped),
                   "flippedGoal": [r4(v) for v in S.split(flipped)]},
        "position": {"weights": [r4(v) for v in position(mine, goal, inner, act)], "changed": bool(act or pending),
                     "before": [r4(v) for v in S.look_through(mine["w"], sleeve[asof]["weights"])] if mine["invested"] else None,
                     "gap": 0 if act else r4(max(abs(p - q) for p, q in zip(goal, mine["w"])))},
        "china": {"gates": [r4(v) for v in gates], "scale": r4(S.growth_scale(s["spread"])),
                  "price": cr.triggers(market, result["signal"][-1]), "state": result["signal"][-1]["state"],
                  "monthEnd": cr.month_close(upcoming)},
        "codes": {k: v[2:] for k, v in CODES.items()}, "prices": prices,
        "trades": [[t["day"], t["kind"], t["why"], [round(v, 3) for v in t["before"]], [round(v, 3) for v in t["after"]],
                    [round(v, 2) for v in t["lever"]] if "lever" in t else None] for t in trades],
    }


FROZEN = tuple(json.loads((S.ROOT / "data" / "frozen.json").read_text())[k] for k in ("nav", "trades"))


def latest_prices(asof):
    """七只 ETF 的最新收盘，只用来换算份数。取不到就不显示份数。"""
    out = {}
    for name, code in CODES.items():
        try:
            out[name] = closes(code, asof)[asof]
        except (SystemExit, KeyError):
            print(f"::warning::{code} 没有 {asof} 的收盘，不显示份数")
            return None
    return out


def position(account, goal, inner, act):
    """该拿的仓位。要调就是新目标，不用调就是模拟账户现在的比例。"""
    return S.look_through(goal if act else account["w"], inner)


def render(data):
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return f"window.GR50={text};\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", metavar="目录")
    a = ap.parse_args()
    records = json.loads(records_file().read_text(encoding="utf-8"))
    px = us_market()
    data = payload(records, signals(px, rates(px.index)), latest_prices(records[-1]["day"]))
    if a.site:
        Path(a.site, "data.js").write_text(render(data), encoding="utf-8")
    s, t = data["signal"], data["position"]
    print(f"### GR50 {VERSION} · A 股 {data['asof']} 收盘，美股 {data['usAsof']} 收盘\n")
    print(f"倍数 {s['lever']:.2f} · 模拟账户 {data['account']['nav'] - 1:+.2%}\n")
    print(f"{data['next']} 的仓位{'（有调整）' if t['changed'] else ''}："
          + " · ".join(f"{n} {w:.1%}" for n, w in zip(data["assets"], t["weights"])))


if __name__ == "__main__":
    main()
