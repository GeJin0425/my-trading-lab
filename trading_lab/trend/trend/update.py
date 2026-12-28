"""抓取已收盘行情，重算趋势版，生成看板数据。在 trading_lab/trend 下运行。

行情接口和交易日历沿用 CR18 的 live 包。每天的收盘记录单独存在 records.json，
所以 CR18 的成分宽度取不到时，趋势版照常更新。
"""

import argparse
import csv
import json
import math
import sys
from datetime import datetime
from pathlib import Path

from . import strategy as S
from .strategy import require

ROOT = Path(__file__).resolve().parents[1]
CR18 = ROOT.parent / "cr18"
sys.path.append(str(CR18))

from live.calendar_cn import CN, following, latest, sessions  # noqa: E402

BASE = "2026-12-25"  # history.csv 的最后一天，之后全部来自 records.json
LAUNCH = "2026-12-28"  # 上线日。之前是回测，之后是新数据
CR18_JOIN = "2021-08-02"
INDEX = ("399606", "000688CNY01", "H00922")  # 参与计算
BENCH = "H00300"  # 沪深300全收益，只做基准
CODES = (*INDEX, BENCH)
FUND = ("510880", "511260", "511880")
TWO_DECIMALS = 0.0051  # 腾讯临时点位只有两位小数


def number(x):
    return type(x) in (int, float) and math.isfinite(x) and x > 0


def csi300():
    with (S.DATA / "csi300.csv").open(encoding="utf-8", newline="") as f:
        return {r["交易日"]: float(r[BENCH]) for r in csv.DictReader(f)}


def anchor():
    """BASE 当天的收盘，用来检查第一条新记录。基金价格取自 CR18 的归档。"""
    with (S.DATA / "history.csv").open(encoding="utf-8", newline="") as f:
        last = list(csv.DictReader(f))[-1]
    with (CR18 / "data/etf/prices.csv").open(encoding="utf-8-sig", newline="") as f:
        etf = list(csv.DictReader(f))[-1]
    require(last["交易日"] == etf["交易日"] == BASE, "归档的最后一天变了，需要重新核对")
    require(float(last["510880"]) == float(etf["510880收盘"]), "510880 归档价格不一致")
    return dict(
        day=BASE, origin="cnindex",
        indices={**{c: float(last[c]) for c in INDEX}, BENCH: csi300()[BASE]},
        funds={c: [float(etf[c + "开盘"]), float(etf[c + "收盘"]), 0.0] for c in FUND},
    )


def validate(records, target):
    """不允许缺日、乱序、未收盘，也不允许离谱的涨跌。"""
    days = sessions(BASE, target)
    require(days[-1] == target, "目标日期不是交易日")
    require([r["day"] for r in records] == days[1:], "收盘记录缺日、重复或乱序")
    before = anchor()
    for r in records:
        day = r["day"]
        require(set(r) == set(before), f"{day} 字段不一致")
        require(r["origin"] == "cnindex" or (r["origin"] == "tencent" and day == target),
                f"{day} 缺少国证正式点位")
        require(set(r["indices"]) == set(CODES) and set(r["funds"]) == set(FUND), f"{day} 行情不全")
        for c in CODES:
            x, y = r["indices"][c], before["indices"][c]
            require(number(x) and 0.7 <= x / y <= 1.3, f"{day} {c} 点位异常")
        for c in FUND:
            opening, close, cash = r["funds"][c]
            y = before["funds"][c][1]
            require(
                number(opening) and number(close) and type(cash) in (int, float) and 0 <= cash < y
                and 0.7 <= (close + cash) / y <= 1.3 and 0.7 <= (opening + cash) / y <= 1.3,
                f"{day} {c} 报价或分红异常",
            )
        before = r


def refresh(records, target, indices=None, funds=None):
    """重抓最后一天做核对，再接上新的收盘。旧记录对不上就报错，不覆盖。"""
    if indices is None:
        from live.indices import fetch_with_sources as indices
    if funds is None:
        from live.funds import fetch_funds as funds
    prior = records[-1] if records else anchor()
    validate(records, prior["day"])
    require(target >= prior["day"], "不能退回到更早的日期")
    start = prior["day"]
    if prior["origin"] == "tencent":
        start = records[-2]["day"] if len(records) > 1 else BASE
    days = sessions(start, target)
    quotes, origins = indices(start, target)
    bars = funds(start, target)
    for feed, name in ((quotes, "指数"), (origins, "来源"), (bars, "基金")):
        require(set(feed) == set(days), f"{name}日期和交易所日历不符")
    known = {r["day"]: r for r in [anchor(), *records]}
    result = [r for r in records if r["day"] < start]
    for day in days:
        row = dict(
            day=day, origin=origins[day], indices={c: quotes[day][c] for c in CODES},
            funds={c: list(bars[day][c]) for c in FUND},
        )
        old = known.get(day)
        if old:
            for c in FUND:
                same = all(abs(x - y) <= 1e-8 for x, y in zip(row["funds"][c], old["funds"][c]))
                require(same, f"{day} {c} 和已归档的行情不符")
            for c in CODES:
                rounded = c == "399606" and "tencent" in (old["origin"], row["origin"])
                gap = abs(row["indices"][c] - old["indices"][c])
                require(gap <= (TWO_DECIMALS if rounded else 1e-7), f"{day} {c} 和已归档的点位不符")
            if day == BASE:
                continue
            if old["origin"] == "cnindex" or row["origin"] == "tencent":
                row = old
        result.append(row)
    validate(result, target)
    return result


def extend(market, records):
    """国债 ETF 分红按开盘价再投资，货币 ETF 按收盘价，和 CR18 一致。"""
    before = anchor()["funds"]
    for r in records:
        f, level = r["funds"], {}
        for c, series, slot in (("511260", market.bond, 0), ("511880", market.money, 1)):
            level[c] = series[-1] * f[c][1] / before[c][1] * (1 + f[c][2] / f[c][slot])
        market.add(
            r["day"], *(r["indices"][c] for c in INDEX), f["510880"][1], f["510880"][2],
            level["511260"], level["511880"],
        )
        before = f


def script(path, prefix):
    text = path.read_text(encoding="utf-8").strip()
    require(text.startswith(prefix), f"{path} 格式不对")
    return json.loads(text.removeprefix(prefix).removesuffix(";"))


def cr18_line(path):
    """CR18 原版净值：2021 年 8 月前是按同一套规则往前推的，之后接它自己的记录。"""
    with (S.DATA / "cr18_before_2021.csv").open(encoding="utf-8", newline="") as f:
        nav = {r["交易日"]: float(r["净值"]) for r in csv.DictReader(f)}
    join = nav[CR18_JOIN]
    for row in script(path, "const DATA=")["days"]:
        nav[row[0]] = join * row[1]
    return nav


def check_provisional(market, surge):
    """临时点位只有两位小数，离均线或急涨门槛太近时，等正式点位。"""
    i, price, room = len(market.dates) - 1, market.growth[-1], 2 * TWO_DECIMALS
    for n in S.GATES:
        gap = abs(price - S.average(market.growth, i, n))
        require(gap > room, f"创业板离 {n} 日均线太近，等国证正式点位")
    line = market.growth[i - S.SURGE_DAYS] * (1 + surge[-1]["need"])
    require(abs(price - line) > room, "创业板离急涨门槛太近，等国证正式点位")


def month_close(day):
    """day 所在月的最后一个交易日，已经是最后一天时返回它自己。"""
    while following(day)[:7] == day[:7]:
        day = following(day)
    return day


def r6(x):
    return None if x is None else round(x, 6)


def triggers(market, row):
    """510880 的触发价，换算成未复权价格，和行情软件里看到的一致。"""
    scale = market.raw[-1] / market.red[-1]
    price = {"now": market.raw[-1], "ma": row["ma"] * scale}
    if row["state"] == S.OUT:
        price["buy"] = price["ma"] * (1 + S.BUY)
        price["rebuy"] = row["sold"] * (1 + S.REBUY) * scale if row["sold"] else None
    elif row["state"] == S.HOLD:
        price["sell"] = price["ma"] * (1 + S.SELL)
    else:
        price["trail"] = row["peak"] * (1 - S.TRAIL) * scale
    return {k: r6(v) for k, v in price.items()}


def payload(records, now, cr18):
    target = records[-1]["day"] if records else BASE
    validate(records, target)
    require(target <= latest(now), "行情还没收盘")
    market = S.load()
    require(market.dates[-1] == BASE, "历史行情最后一天不对")
    extend(market, records)
    upcoming = following(target)
    month_end = upcoming[:7] != target[:7]
    origin = records[-1]["origin"] if records else "cnindex"
    result = S.replay(market, month_end)
    before = S.replay(market, month_end, early=False)["days"]
    if origin == "tencent":
        check_provisional(market, result["surge"])
    other = cr18_line(cr18)
    bench = csi300() | {r["day"]: r["indices"][BENCH] for r in records}
    base = result["days"][0]
    d0, last_cr18, rows = market.dividend[base["i"]], None, []
    for x, old in zip(result["days"], before, strict=True):
        i, s, up = x["i"], result["signal"][x["i"]], result["surge"][x["i"]]
        last_cr18 = other.get(x["day"], last_cr18)
        gate = [market.growth[i] / S.average(market.growth, i, n) - 1 for n in S.GATES]
        rows.append([
            x["day"], r6(x["nav"]), r6(market.dividend[i] / d0), r6(last_cr18),
            *(round(w, 6) for w in x["weights"]), r6(s["dev"]), round(s["rsi"], 2), s["state"],
            *(round(g, 5) for g in gate), round(x["cost"], 8),
            r6(bench[x["day"]] / bench[base["day"]]), r6(old["nav"]),
            round(up["gain"], 5), round(up["need"], 5), int(up["on"]),
        ])
    executed = {t["signal"]: t["exec"] for t in result["trades"]}
    months = [
        dict(signal=p["signal"], exec=executed.get(p["signal"]), above=p["above"],
             why=p["why"], surge=p["surge"],
             **{k: r6(p[k]) for k in
                ("growthVol", "dividendVol", "base", "vol", "k", "growth", "dividend")})
        for p in result["plans"] if p["signal"] >= "2011-12-30"
    ]
    trades = [
        dict(signal=t["signal"], exec=t["exec"], why=t["why"], turnover=r6(t["turnover"]),
             before=[r6(w) for w in t["before"]], after=[r6(w) for w in t["after"]])
        for t in result["trades"]
    ]
    pending = result["pending"]
    live = dict(
        asof=target, next=upcoming, launch=LAUNCH, origin=origin, monthEnd=month_end,
        nextMonthEnd=month_close(upcoming),
        updated=now.astimezone(CN).isoformat(timespec="minutes"),
        cr18=max(d for d in other if d <= target),
        pending=pending and dict(why=pending["why"], weights=[r6(w) for w in pending["weights"]]),
        price=triggers(market, result["signal"][-1]),
    )
    return dict(days=rows, months=months, trades=trades, live=live)


def render(data):
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return "const DATA=" + text + ";\n"


def serialize(records):
    if not records:
        return "[]\n"
    lines = (json.dumps(r, separators=(",", ":"), sort_keys=True, allow_nan=False) for r in records)
    return "[\n" + ",\n".join(lines) + "\n]\n"


def main():
    parser = argparse.ArgumentParser(description="更新趋势版收盘数据")
    parser.add_argument("--offline", action="store_true", help="只用已归档的收盘重算，不联网")
    parser.add_argument("--cr18", type=Path, default=CR18 / "public/data.js",
                        help="CR18 看板数据，用来画对比线")
    parser.add_argument("--out", type=Path, default=ROOT / "build")
    args = parser.parse_args()
    now = datetime.now(CN)
    records = json.loads((ROOT / "records.json").read_text(encoding="utf-8"))
    if not args.offline:
        target = latest(now)
        print(f"北京时间 {now:%Y-%m-%d %H:%M} · 应更新到 {target}", flush=True)
        records = refresh(records, target)
    data = payload(records, now, args.cr18)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "records.json").write_text(serialize(records), encoding="utf-8")
    (args.out / "data.js").write_text(render(data), encoding="utf-8")
    last, live = data["days"][-1], data["live"]
    print(f"### 趋势版 · {last[0]} 收盘\n")
    print(f"净值 {last[1]:.4f} · 成长 {last[4] + last[5]:.1%} · 红利 {last[6]:.1%} · "
          f"防守 {last[7] + last[8]:.1%}\n")
    if live["pending"]:
        w = live["pending"]["weights"]
        print(f"{live['next']} 收盘前调仓（{'、'.join(live['pending']['why'])}）：成长 "
              f"{w[0] + w[1]:.1%} · 红利 {w[2]:.1%} · 防守 {w[3] + w[4]:.1%}")
    else:
        print(f"{live['next']} 不用调仓")
    if live["cr18"] != last[0]:
        print(f"\nCR18 对比线只到 {live['cr18']}")


if __name__ == "__main__":
    main()
