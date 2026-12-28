"""Roll the frozen research portfolio forward and produce a checked Pages payload.

Run from trading_lab/cr18. All intermediate prices, reports and weights live in a
temporary directory. Only a validated, append-only set of daily observations and
the release payload are returned to the workflow, never the source files.
"""

import argparse
import csv
import json
import math
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from cr18.__main__ import DATA
from cr18.portfolio import FEE, FUND, choose, load_inputs, read, replay, require
from cr18.report import write_outputs
from cr18.signals import build_signals, next_state
from tools.build_public import build, quantile, render
from .calendar_cn import CN, following, latest, sessions

ROOT = DATA.parent
RECORDS = ROOT / "live/records.json"
BASE = "2026-12-25"
CODES = ("399006", "000922", "399606", "H00922", "000688CNY01", "H00300")
CN_INDEX = ("399006", "399606")


def number(x):
    return type(x) in (float, int) and math.isfinite(x) and x > 0


def anchor():
    market = read(DATA / "market.csv")[-1]
    ix = read(DATA / "signals/indices.csv")[-1]
    etf = read(DATA / "etf/prices.csv")[-1]
    require(all(x["交易日"] == BASE for x in (market, ix, etf)), "归档结束日改变，需重新核验")
    return dict(
        day=BASE,
        origin="cnindex",
        indices={c: float((ix | market)[c]) for c in CODES},
        funds={c: [float(etf[c + "开盘"]), float(etf[c + "收盘"]), 0.0] for c in FUND},
        widths=None,
    )


def validate(records, target):
    """No trading gaps, fallback in the middle of a series, or missing month-end breadth."""
    dates = sessions(BASE, target)
    require(dates[-1] == target, "目标日期不是交易日")
    require([r["day"] for r in records] == dates[1:], "行情缺交易日、乱序、重复或超出收盘范围")
    previous = anchor()
    for r in records:
        day, ix, funds, widths = r["day"], r["indices"], r["funds"], r["widths"]
        require(set(r) == set(previous), "日更记录字段不一致")
        require(
            r["origin"] == "cnindex" or (day == target and r["origin"] == "tencent"),
            f"{day} 国证历史点位缺失",
        )
        require(set(ix) == set(CODES) and all(number(x) for x in ix.values()), f"{day} 指数不完整")
        for code in CODES:
            require(
                0.70 <= ix[code] / previous["indices"][code] <= 1.30,
                f"{day} {code} 指数单位或涨跌异常",
            )
        require(set(funds) == set(FUND), f"{day} 基金缺失")
        for code in FUND:
            opening, closing, cash = funds[code]
            prev = previous["funds"][code][1]
            require(
                number(opening)
                and number(closing)
                and type(cash) in (int, float)
                and 0 <= cash < prev
                and 0.7 <= (closing + cash) / prev <= 1.3
                and 0.7 <= (opening + cash) / prev <= 1.3,
                f"{day} {code} 报价或分红异常",
            )
        if following(day)[:7] != day[:7]:
            require(
                isinstance(widths, dict) and set(widths) == {"CY", "HL"}, f"{day} 缺少月末宽度"
            )
            for above, total in widths.values():
                require(
                    type(above) is int
                    and type(total) is int
                    and 0 <= above <= total <= 100
                    and total > 0,
                    f"{day} 成分计数错误",
                )
        else:
            require(widths is None, f"{day} 非月末不能写入月度样本")
        previous = r


def refresh(records, target, indices=None, funds=None, measure=None):
    """Overlap with a known close. A two-decimal provisional close can be finalized once."""
    if indices is None:
        from .indices import fetch_with_sources as indices
    if funds is None:
        from .funds import fetch_funds as funds
    if measure is None:
        from .breadth import counts as measure
    prior = records[-1] if records else anchor()
    validate(records, prior["day"])
    # For a provisional last day, include one additional official anchor.
    start = prior["day"]
    if prior["origin"] == "tencent":
        start = records[-2]["day"] if len(records) > 1 else BASE
    days = sessions(start, target)
    require(target >= prior["day"] and days[-1] == target, "不允许回退到旧数据")
    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(indices, start, target)
        b = pool.submit(funds, start, target)
        quotes, sources = a.result()
        bars = b.result()
    for feed, name in [(quotes, "指数"), (sources, "来源"), (bars, "基金")]:
        require(set(feed) == set(days), f"{name}日期与交易所不符 {sorted(set(feed) ^ set(days))}")
    old = {r["day"]: r for r in [anchor(), *records]}
    result = [r for r in records if r["day"] < start]
    for day in days:
        ix = {c: quotes[day][c] for c in CODES}
        etf = {c: list(bars[day][c]) for c in FUND}
        origin = sources[day]
        if day in old:
            before = old[day]
            for code in FUND:
                require(
                    all(
                        math.isclose(x, y, rel_tol=0, abs_tol=1e-8)
                        for x, y in zip(etf[code], before["funds"][code], strict=True)
                    ),
                    f"{day} {code} 与已核验的行情或分红不符",
                )
            for code in CODES:
                tol = (
                    0.0051
                    if code in CN_INDEX and "tencent" in (before["origin"], origin)
                    else 1e-7
                )
                require(
                    abs(ix[code] - before["indices"][code]) <= tol, f"{day} {code} 指数修订超差"
                )
            if day == BASE:
                continue
            if before["origin"] == "cnindex" or origin == "tencent":
                result.append(before)
                continue
            # Accept only a precision upgrade for a previously rounded daily observation.
            print(f"{day} 国证正式点位已核对，替换临时两位小数")
            widths = before["widths"]
        else:
            widths = measure(day) if following(day)[:7] != day[:7] else None
        result.append(dict(day=day, origin=origin, indices=ix, funds=etf, widths=widths))
    validate(result, target)
    return result


def extend(data, records):
    """Reproduce the original reinvestment conventions on actual adjustment dates."""
    shutil.copytree(DATA / "signals", data / "signals")
    for name in ("market.csv", "context.json"):
        shutil.copyfile(DATA / name, data / name)
    previous = anchor()["funds"]
    market = read(DATA / "market.csv")[-1]
    levels = {c: float(market[c]) for c in FUND}
    with (data / "market.csv").open("a", encoding="utf-8", newline="") as m, (
        data / "signals/indices.csv"
    ).open("a", encoding="utf-8", newline="") as ix, (data / "signals/dividend_etf.csv").open(
        "a", encoding="utf-8", newline=""
    ) as sh:
        for row in records:
            day, obs, funds = row["day"], row["indices"], row["funds"]
            for code in FUND:
                opening, close, cash = funds[code]
                reinvest = opening if code == "511260" else close
                levels[code] *= close / previous[code][1] * (1 + cash / reinvest)
            previous = funds
            csv.writer(m).writerow(
                [day, obs["399606"], obs["000688CNY01"], *(levels[c] for c in FUND), obs["H00300"]]
            )
            csv.writer(ix).writerow([day, *(obs[c] for c in CODES[:4])])
            csv.writer(sh).writerow([day, *funds["510880"][1:]])


def live_status(payload, inputs, out, origin, now):
    """Keep tomorrow's instruction out of the list of executed orders."""
    row = payload["days"][-1]
    day, held = row[0], row[12]
    execute = following(day)
    decision = read(out / "signals.csv")[-1]
    state = int(decision["下一交易日目标状态"])
    require(next_state(held, row[10] * 100, row[11]) == state, "红利信号未对齐")
    pending = None
    if execute[:7] != day[:7]:
        trial = payload["preview"]
        require(trial and trial["date"] == day, "月末必须有当日宽度与预算")
        q, p, mid, _, side = quantile(inputs, len(inputs.ratio) - 1)
        if origin == "tencent":
            # Don't infer a rotation or price threshold from rounded observations.
            base = inputs.ratio[-121:-1]
            levels = inputs.values[-1]
            for error in (-0.0051, 0.0051):
                possible = (levels[0] + error) / levels[1]
                require(choose([*base, possible])[2] == side, "国证精度不足以确认月末轮动")
            require(
                min(abs(row[13] - x) for x in (0.35, 0.70)) > 0.00001, "R 过于接近阈值，等正式点位"
            )
        pending = dict(
            signal=day,
            exec=execute,
            side=side,
            p=p,
            q=q,
            median=mid,
            growth=trial["growth"],
            cash=1 - trial["k"],
            budget=trial["k"] - trial["growth"],
        )
    elif day > BASE:
        require(payload["preview"] is None, "非月末试算日期错误")
    return dict(
        asof=day,
        next=execute,
        nextState=state,
        pending=pending,
        updated=now.astimezone(CN).isoformat(timespec="minutes"),
        origin=origin,
        changed=bool(held != state or pending),
    )


def calculate(records, now):
    target = records[-1]["day"] if records else BASE
    validate(records, target)
    require(target <= latest(now), "禁止提前使用未收盘的行情")
    with tempfile.TemporaryDirectory(prefix="cr18-live-") as tmp:
        root = Path(tmp)
        data, out = root / "data", root / "out"
        extend(data, records)
        widths = {r["day"]: r["widths"] for r in records if r["widths"]}
        build_signals(data, out, extra_widths=widths)
        inputs = load_inputs(data, out)
        report = replay(inputs)
        write_outputs(out, inputs, report, FEE)
        payload = build(data, out, rolling=True)
        original = json.loads(
            (ROOT / "public/data.js")
            .read_text(encoding="utf-8")
            .removeprefix("const DATA=")
            .strip()
            .removesuffix(";")
        )
        for k in ("days", "months"):
            require(payload[k][: len(original[k])] == original[k], f"已归档 {k} 发生变化")
        require(payload["days"][-1][0] == target, "最后收盘日不匹配")
        require(len(payload["days"]) == len(original["days"]) + len(records), "收盘记录数异常")
        origin = records[-1]["origin"] if records else "cnindex"
        payload["live"] = live_status(payload, inputs, out, origin, now)
        return payload


def serialize(records):
    # One row per session. A new close produces a small, inspectable diff.
    if not records:
        return "[]\n"
    return (
        "[\n"
        + ",\n".join(
            json.dumps(r, separators=(",", ":"), allow_nan=False, sort_keys=True) for r in records
        )
        + "\n]\n"
    )


def main():
    parser = argparse.ArgumentParser(description="更新 CR18 收盘数据，保留冻结研究样本")
    parser.add_argument("--offline", action="store_true", help="只复算已经归档的交易日，不联网")
    parser.add_argument("--out", type=Path, default=ROOT / "build/live")
    args = parser.parse_args()
    out = args.out.resolve()
    require(out.is_relative_to((ROOT / "build").resolve()), "输出必须位于 build/ 下")
    now = datetime.now(CN)
    records = json.loads(RECORDS.read_text(encoding="utf-8"))
    if not args.offline:
        target = latest(now)
        print(f"北京时间 {now.isoformat(timespec='minutes')} · 应更新到 {target}", flush=True)
        records = refresh(records, target)
    payload = calculate(records, now)
    live = payload["live"]
    last = payload["days"][-1]
    print(f"{live['asof']} 净值 {last[1]:.6f}，成长 {last[3]+last[4]:.4%}，红利 {last[5]:.4%}")
    print(f"下个交易日 {live['next']}，红利状态 {live['nextState']}，月调 {live['pending']}")
    print("国证点位来源", live["origin"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "records.json").write_text(serialize(records), encoding="utf-8")
    (out / "data.js").write_text(render(payload), encoding="utf-8")


if __name__ == "__main__":
    main()
