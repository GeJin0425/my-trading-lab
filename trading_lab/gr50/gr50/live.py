"""下载收盘价和利率，续算 GR50 模拟账户，写出网页用的数据。在 trading_lab/gr50 下运行。

A 股部分用 CR18 归档的收盘（trading_lab/trend），这里另外抓价值100、同指数的美股 ETF（价格、净值、成交额）、QQQ、标普和利率。

python -m gr50.live                 打印当前状态
python -m gr50.live --site 目录     另外写出 目录/data.js
"""

import argparse
import json
import math
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import etf
from . import strategy as S

sys.path.append(str(S.ROOT.parent / "ur30"))

import trend.update as cr  # noqa: E402
from ur30.live import fetch_csv, next_session  # noqa: E402
from ur30.strategy import align_rates, confirmed_bear  # noqa: E402

FORMAT = 8  # data.js 的内容格式有变化就加一，发布流程据此判断旧数据还能不能用
TREND = S.ROOT.parent / "trend"
# 回测用 513100、513500 和价值100全收益指数，因为它们历史最长；模拟账户从建仓起用下面这几只。
# 纳指和标普是建仓时的选择，之后同指数里有便宜 3 个百分点以上的就换，见 etf.py。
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


def amounts(code, start):
    """每天的成交额，元。腾讯给的是手，按收盘价折算，只用来看够不够活跃。"""
    url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={code},day,{start},2050-01-01,640,"
    raw = {}
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://gu.qq.com/"})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = {x[0]: float(x[5]) * 100 * float(x[2]) for x in json.load(r)["data"][code]["day"]}
            return raw
        except Exception as e:  # noqa: BLE001
            error = e
            time.sleep(3 * (attempt + 1))
    fail(f"{code} 成交额取不到：{error}")


def net_values(code):
    """天天基金公布的单位净值。"""
    url = f"https://fund.eastmoney.com/pingzhongdata/{code[2:]}.js"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://fund.eastmoney.com/"})
            with urllib.request.urlopen(req, timeout=30) as r:
                text = r.read().decode("utf-8-sig")
            table = json.loads(re.search(r"Data_netWorthTrend = (\[.*?\]);", text)[1])
            return {str(datetime.fromtimestamp(x["x"] / 1000, cr.CN).date()): float(x["y"]) for x in table}
        except Exception as e:  # noqa: BLE001
            error = e
            time.sleep(3 * (attempt + 1))
    fail(f"{code} 净值取不到：{error}")


def pick_funds(px, days):
    """从建仓那天起，纳指和标普各拿哪一只、溢价多少、什么时候换过。每次都从头算，结果不会变。"""
    first = (pd.Timestamp(days[0]) - pd.Timedelta(days=60)).strftime("%Y-%m-%d")
    out = {}
    for key, name, group, ticker in (("nq", "纳指", etf.NASDAQ, "QQQ"), ("sp", "标普", etf.SP500, "SPY")):
        index = {str(d.date()): float(v) for d, v in (px[ticker] * px["fx"]).items()}
        funds = {}
        for code in group:
            adjusted, raw, amount = closes(code, first, "hfq"), closes(code, first), amounts(code, first)
            calendar = sorted(raw)
            if any(d not in adjusted for d in days):
                if code == CODES[name]:
                    fail(f"{code} 缺少收盘")
                continue  # 停牌的先不考虑
            funds[code] = adjusted, etf.premium(raw, {d: v for d, v in net_values(code).items() if d >= first}, index, calendar), amount
            if code == CODES[name]:
                lead = [d for d in calendar if d < days[0]]
        out[key] = etf.path(CODES[name], funds, days, S.FEE, lead)
        out[key + "_all"] = {c: p.get(days[-1]) for c, (_, p, _) in funds.items()}
    return out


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


def extend(rows, sig, records, funds):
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
    value = closes(CODES["价值100"], S.BASE, "hfq")
    index = {r["day"]: r["indices"]["H00300"] for r in records}
    for day in days:
        x = before(day)
        if day not in value or S.BASE not in value:
            fail(f"{day} 缺少价值100 的收盘")
        rows[day] = dict(
            **{k: base[k] * funds[k][0][day][0] for k in ("nq", "sp")}, premium=funds["nq"][0][day][2],
            val=base["val"] * value[day] / value[S.BASE],
            spx=base["spx"] * x["spx"] / anchor["spx"], csi=index[day],
            vol=float(x["vol"]), spread=float(x["spread"]), bear=bool(x["bear"]),
        )


def planned(before, after, funds, codes, asof):
    """下一个交易日每只 ETF 从多少调到多少，先卖后买。不到 0.5 个百分点的只是凑整，不列。"""
    moves = []
    for i, name in enumerate(S.ASSETS):
        swap = {"纳指": funds["nq"][2], "标普": funds["sp"][2]}.get(name)
        legs = [(codes[name], before[i], 0), (swap[0], 0, after[i])] if swap else [(codes[name], before[i], after[i])]
        moves += [(name, code, a, b) for code, a, b in legs if abs(b - a) >= 0.005]
    out = []
    for name, code, a, b in sorted(moves, key=lambda x: x[3] > x[2]):
        try:
            price = closes(code, asof)[asof]
        except (SystemExit, KeyError):
            price = None
        out.append([name, code[2:], round(float(a), 4), round(float(b), 4), price])
    return out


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


def relay_trades(joined, sleeve, rows, on):
    """闲钱进出纳指的日子。金额太小的不记。"""
    out = []
    for a, b in zip(joined, joined[1:]):
        day, idle = b["day"], b["w"][2] * sum(sleeve[b["day"]]["weights"][3:])
        if on[a["day"]] == on[day] or idle < 0.005:
            continue
        r, p = rows[day], rows[a["day"]]
        if on[day]:
            why = "QQQ 站回 200 日线" if p["bear"] else "QQQ 波动回到 36% 以下" if p["vol"] > S.TARGET_VOL else "纳指 ETF 溢价回到 10% 以下"
        else:
            why = "QQQ 跌破 200 日线" if r["bear"] else "QQQ 波动超过 36%"
        out.append(dict(day=day, kind="闲钱", why=f"{why}，{'国债和货币换成纳指' if on[day] else '退出纳指'}", before=[idle], after=[idle]))
    return out


def fund_trades(funds):
    """换 ETF 的日子。"""
    past = [dict(day=d, kind="换 ETF", why=f"{a} 换成 {b}，便宜 {gap * 100:.1f} 个百分点", before=[], after=[]) for d, a, b, gap in SWITCHES]
    live = [dict(day=d, kind="换 ETF", why=f"{a[2:]} 换成 {b[2:]}，便宜 {gap * 100:.1f} 个百分点", before=[], after=[])
            for k in ("nq", "sp") for d, a, b, gap in funds[k][1]]
    return past + live


def records_file():
    built = TREND / "build" / "records.json"
    return built if built.exists() else TREND / "records.json"


def payload(records, sig, funds, prices):
    now = datetime.now(cr.CN)
    rows = S.load()
    market = S.china.load()
    cr.extend(market, records)
    extend(rows, sig, records, funds)
    asof = records[-1]["day"]
    upcoming = cr.following(asof)
    # 回测里闲钱一直按规则接力。模拟账户上线时是按原来的仓位建的，所以只从上线那天起接力。
    old = S.china_sleeve(market, rows, upcoming[:7] != asof[:7])
    result = S.china_sleeve(market, rows, upcoming[:7] != asof[:7], S.BASE)
    before, sleeve = ({x["day"]: x for x in r["days"]} for r in (old, result))
    on = {**old["relay"], **{d: v for d, v in result["relay"].items() if d >= S.BASE}}
    past, past_trades = S.simulate({d: r for d, r in rows.items() if d <= S.BASE},
                                   {d: x for d, x in before.items() if d <= S.BASE}, S.START)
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
    inside = {**{d: x for d, x in before.items() if d <= S.BASE}, **{d: x for d, x in sleeve.items() if d > S.BASE}}
    for i, x in enumerate(joined):
        day, r = x["day"], rows[x["day"]]
        out.append([day, *(round(s[i], 4) for s in series), *(round(f[i], 4) for f in falls),
                    *(round(v, 4) for v in S.look_through(x["w"], inside[day]["weights"], on[day])),
                    round(S.lever(r["vol"], r["spread"], r["bear"]), 3),
                    round(x["w"][2] * sum(inside[day]["weights"][3:]), 4) if on[day] else 0])

    s = sig.iloc[-1]
    piece = S.parts(s["vol"], s["spread"], s["bear"])
    x = math.prod(piece)
    # 下一个交易日的 CR18 部分：有待执行的指令就用指令，没有就按现有比例。
    pending = result["pending"]
    inner = pending["weights"] if pending else sleeve[asof]["weights"]
    goal = S.split(x)
    flipped = S.lever(s["vol"], s["spread"], not s["bear"])
    mine = account[-1]
    act = not mine["invested"] or S.decide(mine["w"], x) is not None
    # 下一个交易日闲钱在不在纳指里。溢价用最近一次收盘的。
    rich, was = rows[asof]["premium"], on[asof]
    relay = S.relay_step(was, s["vol"], s["bear"], rich)
    turned = S.relay_step(was, s["vol"], not s["bear"], rich)
    idle = goal[2] * sum(inner[3:])
    # 计划：定下来以后，成交当天的涨跌不会再改。next 之前的最后一个美股交易日收盘了，才算全部定好。
    weights = position(mine, goal, inner, act, relay)
    was_held = S.look_through(mine["w"], sleeve[asof]["weights"], was) if mine["invested"] else [0.0] * len(S.ASSETS)
    due = act or pending or (relay != was and idle >= 0.005) or funds["nq"][2] or funds["sp"][2]
    plan = {"date": upcoming, "locked": bool(next_session(sig.index[-1]) >= pd.Timestamp(upcoming)),
            "moves": planned(was_held, weights, funds, holding(funds, asof), asof) if due else [],
            "why": plan_reasons(rows, s, live_trades, act, pending, relay, was, idle, funds)}
    trades = [dict(t, before=[], after=[]) for t in past_trades + live_trades]
    trades += relay_trades(past, before, rows, on) + relay_trades(account, sleeve, rows, on) + fund_trades(funds)
    trades += china_trades(old, past[1:]) + china_trades(result, account[1:])
    trades.sort(key=lambda t: (t["day"], t["kind"]))
    gates = [market.growth[-1] / S.china.average(market.growth, len(market.dates) - 1, n) - 1 for n in S.china.GATES]
    years = {}
    for i, j in enumerate(joined):
        years[j["day"][:4]] = i
    marks = [0, *years.values()]
    r4 = lambda v: round(float(v), 4)  # noqa: E731
    return {
        "format": FORMAT, "base": S.BASE, "asof": asof, "next": upcoming, "plan": plan, "usAsof": str(sig.index[-1].date()),
        "updated": now.isoformat(timespec="minutes"), "assets": list(S.ASSETS), "days": out,
        "years": [[y, *(r4(q[b] / q[a] - 1) for q in series)] for y, a, b in zip(years, marks, marks[1:])],
        "backtest": [[r4(v) for v in S.summary(q[:len(past)], [p["day"] for p in past])] for q in series],
        "account": {"nav": r4(mine["nav"]), "invested": mine["invested"],
                    "val": r4(rows[asof]["val"] / rows[S.BASE]["val"]), "div": r4(dividend[asof] / dividend[S.BASE]),
                    "csi": r4(rows[asof]["csi"] / rows[S.BASE]["csi"]), "spx": r4(rows[asof]["spx"] / rows[S.BASE]["spx"])},
        "signal": {"lever": r4(x), "parts": [r4(v) for v in piece], "vol": r4(s["vol"]), "spread": r4(s["spread"]),
                   "y2": r4(s["y2"]), "ff": r4(s["ff"]), "bear": bool(s["bear"]), "close": r4(s["close"]),
                   "ma200": r4(s["ma200"]), "below": sig.attrs["below"], "run": sig.attrs["run"], "flipped": r4(flipped),
                   "flippedGoal": [r4(v) for v in S.look_through(S.split(flipped), inner, turned)]},
        "relay": {"on": bool(relay), "above": not s["bear"], "calm": bool(s["vol"] <= S.TARGET_VOL), "premium": None if rich is None else r4(rich),
                  "cheap": bool(was or (rich is not None and rich <= S.RELAY_PREMIUM)), "limit": S.RELAY_PREMIUM, "idle": r4(idle),
                  "flipped": bool(turned)},
        "funds": {n: {"code": funds[k][0][asof][1][2:], "premium": r4(funds[k][0][asof][2] or 0),
                      "least": min(([r4(p), c[2:]] for c, p in funds[k + "_all"].items() if p is not None), default=None)}
                  for k, n in (("nq", "纳指"), ("sp", "标普"))},
        "position": {"weights": [r4(v) for v in weights], "changed": bool(act or pending or (relay != was and idle >= 0.005)),
                     "before": [r4(v) for v in was_held] if mine["invested"] else None,
                     "gap": 0 if act else r4(max(abs(p - q) for p, q in zip(goal, mine["w"])))},
        "china": {"gates": [r4(v) for v in gates], "scale": r4(S.growth_scale(s["spread"])),
                  "price": cr.triggers(market, result["signal"][-1]), "state": result["signal"][-1]["state"],
                  "monthEnd": cr.month_close(upcoming)},
        "codes": {k: v[2:] for k, v in holding(funds, asof).items()}, "prices": prices,
        "trades": [[t["day"], t["kind"], t["why"], [round(v, 2) for v in t["lever"]] if "lever" in t else None] for t in trades],
    }


def plan_reasons(rows, s, live_trades, act, pending, relay, was, idle, funds):
    """计划里每一类调整的原因，写法和调仓记录一致。"""
    out = []
    if act:
        out.append(["美股", S.reason(s, rows[live_trades[-1]["day"]]) if live_trades else "按目标建仓"])
    if relay != was and idle >= 0.005:
        out.append(["闲钱", "国债和货币换成纳指" if relay else "退出纳指"])
    if pending:
        out.append(["A 股", "，".join(pending["why"]).replace("红利", "红利信号")])
    for k in ("nq", "sp"):
        if funds[k][2]:
            code, gap = funds[k][2]
            out.append(["换 ETF", f"换成 {code[2:]}，便宜 {gap * 100:.1f} 个百分点"])
    return out


FROZEN = tuple(json.loads((S.ROOT / "data" / "frozen.json").read_text())[k] for k in ("nav", "trades"))
SWITCHES = json.loads((S.ROOT / "data" / "frozen.json").read_text())["switches"]


def holding(funds, asof):
    """现在七项各拿哪一只。"""
    return CODES | {"纳指": funds["nq"][0][asof][1], "标普": funds["sp"][0][asof][1]}


def latest_prices(asof, codes):
    """七只 ETF 的最新收盘，只用来换算份数。取不到就不显示份数。"""
    out = {}
    for name, code in codes.items():
        try:
            out[name] = closes(code, asof)[asof]
        except (SystemExit, KeyError):
            print(f"::warning::{code} 没有 {asof} 的收盘，不显示份数")
            return None
    return out


def position(account, goal, inner, act, relay=False):
    """该拿的仓位。要调就是新目标，不用调就是模拟账户现在的比例。"""
    return S.look_through(goal if act else account["w"], inner, relay)


def render(data):
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return f"window.GR50={text};\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", metavar="目录")
    a = ap.parse_args()
    records = json.loads(records_file().read_text(encoding="utf-8"))
    px = us_market()
    asof = records[-1]["day"]
    funds = pick_funds(px, [S.BASE] + [r["day"] for r in records if r["day"] > S.BASE])
    data = payload(records, signals(px, rates(px.index)), funds, latest_prices(asof, holding(funds, asof)))
    if a.site:
        Path(a.site, "data.js").write_text(render(data), encoding="utf-8")
    s, t = data["signal"], data["position"]
    print(f"### GR50 · A 股 {data['asof']} 收盘，美股 {data['usAsof']} 收盘\n")
    print(f"倍数 {s['lever']:.2f} · 模拟账户 {data['account']['nav'] - 1:+.2%}\n")
    print(f"计划{'已锁定' if data['plan']['locked'] else '还要等美股收盘'}："
          + ("；".join(f"{n} {c} {a:.1%} → {b:.1%}" for n, c, a, b, _ in data["plan"]["moves"]) or "不用调仓") + "\n")
    print(f"{data['next']} 的仓位{'（有调整）' if t['changed'] else ''}："
          + " · ".join(f"{n} {w:.1%}" for n, w in zip(data["assets"], t["weights"])))


if __name__ == "__main__":
    main()
