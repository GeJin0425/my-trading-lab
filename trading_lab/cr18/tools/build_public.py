"""Export validated aggregate series only. Run python3 -m cr18 before this tool."""

import argparse
import json
import math
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cr18.portfolio import FEE, LOOKBACK, choose, defense, load_inputs, read, require
from tools.sync_dashboard import series, stamp

# Input prices use CP before MM. Public rows and the archived dashboard use MM before CP.
PUBLIC_ORDER = (0, 1, 2, 3, 5, 4, 6)


def check(a, b, label, tol=2e-11):
    require(math.isclose(a, b, abs_tol=tol, rel_tol=0), label)


def quantile(inputs, end):
    """End is an inclusive close. Each window uses the current and 120 preceding values."""
    window = inputs.ratio[end - LOOKBACK + 1 : end + 1]
    pct, weight, side = choose(window)
    return window[-1], pct, median(window), weight, side


def preview(observations, last_close):
    """Last close only. A trial budget has no execution date or binding decision."""
    trials = [row for row in observations if not row["执行日"]]
    if not trials:
        return None
    require(
        len(trials) == 1 and trials[0] == observations[-1] and trials[0]["观察日"] == last_close,
        "仅最后收盘可有未执行的试算",
    )
    row = trials[0]
    return dict(
        date=last_close,
        growth=float(row["成长目标"]),
        vol=float(row["60日组合年化波动率"]),
        cy=float(row["创业板宽度"]),
        div=float(row["中证红利宽度"]),
        adj=float(row["三月宽度调整"]),
        g=float(row["控波前成长比例"]),
        k=float(row["配置系数"]),
    )


def months(inputs, out, budget, observations):
    lookup = {t: i for i, t in enumerate(inputs.dates)}
    plans = [r for r in observations if r["执行日"]]
    decisions = read(out / "monthly.csv")
    result = []
    previous = budget["m"][: len(budget["m"]) - len(plans)]
    gaps = [m[2] - m[3] for m in previous[-2:]]
    require(len(gaps) == 2, "缺少首轮宽度预热")
    for a, order in zip(plans, decisions, strict=True):
        signal, execution = a["观察日"], a["执行日"]
        k = lookup[signal]
        require(
            inputs.dates[k + 1] == execution and signal[:7] != execution[:7],
            "月度信号须在下月首个交易日生效",
        )
        q, p, mid, _, side = quantile(inputs, k)
        require(
            [signal, execution, side]
            == [order["月末信号日"], order["执行日"], order["成长仓所选标的"]],
            signal + " 成长标的或执行时间不符",
        )
        check(p, float(order["121日分位"][:-1]) / 100, signal + " 分位不符", 6e-9)
        cy, div = float(a["创业板宽度"]), float(a["中证红利宽度"])
        gaps.append(cy - div)
        gap = sum(gaps[-3:]) / 3
        adj = float(a["三月宽度调整"])
        check(adj, min(0.15, max(-0.15, gap / 2)), signal + " 宽度修正不符")
        result.append(
            dict(
                signal=signal,
                exec=execution,
                r=float(a["R"]),
                q=q,
                p=p,
                median=mid,
                cy=cy,
                div=div,
                gap=gap,
                base=float(a["逆波动权重"]),
                adj=adj,
                g=float(a["控波前成长比例"]),
                vol=float(a["60日组合年化波动率"]),
                k=float(a["配置系数"]),
                growth=float(a["成长目标"]),
                budget=float(a["红利预算"]),
                cash=float(a["控波现金"]),
                side=side,
            )
        )
    return result


def drift(inputs, out):
    """Drift exact shares, not rounded disclosure weights. Fees use pre-trade NAV."""
    orders = {x["执行日"]: x for x in read(out / "trades.csv")}
    states = inputs.states
    shares = [0.0] * 6 + [1.0]
    for i, price in enumerate(inputs.values):
        k = i + LOOKBACK
        day = inputs.dates[k]
        held = [s * p for s, p in zip(shares, price)]
        gross = sum(held)
        pre = [held[j] / gross for j in PUBLIC_ORDER]
        monthly = day in inputs.budgets
        changed = i > 0 and states[i] != states[i - 1]
        turnover = 0.0
        if monthly:
            # End the rank window at the previous close, even on a joint event.
            mix = quantile(inputs, k - 1)[3]
            g, d = inputs.budgets[day]
            red = d * states[i]
            aim = [g * mix, g * (1 - mix), red, *defense(d - red, 1.0), max(0.0, 1.0 - (g + d))]
            if i:
                turnover = sum(abs(gross * a - v) for a, v in zip(aim[:-1], held[:-1]))
            held = [(gross - turnover * FEE) * a for a in aim]
        elif changed:
            # Only the dividend/defensive sleeve trades. Both sale and purchase incur fees.
            sold = sum(held[2:6])
            bought = sold * (1 - FEE) / (1 + FEE)
            turnover = sold + bought
            held[2:6] = (
                [bought, 0.0, 0.0, 0.0]
                if states[i]
                else [0.0, *defense(bought, gross - sold + bought)]
            )
        nav = sum(held)
        if monthly or changed:
            shares = [a / p for a, p in zip(held, price)]
            order = orders.pop(day)
            for label, amount in zip(
                ("调仓前净值", "计费成交额", "费用", "调仓后净值"),
                (gross, turnover, turnover * FEE, nav),
            ):
                check(float(order[label]), amount, day + " " + label + "不一致")
        check(nav + turnover * FEE, gross, day + " 费用不平")
        yield day, nav, [held[j] / nav for j in PUBLIC_ORDER], turnover / gross, (
            pre if i and (monthly or changed) else None
        )
    require(not orders, "发现未匹配的调仓记录")


def build(data=ROOT / "data", out=ROOT / "build", *, rolling=False):
    inputs = load_inputs(data, out)
    snapshot = series(data, out, rolling=rolling)
    budget = snapshot["budget"]
    require(
        set(budget) == {"m", "days"}
        and all(len(m) == 8 and len(m[7]) == 6 for m in budget["m"])
        and all(len(r) == 2 for r in budget["days"]),
        "背景数据结构异常",
    )
    observations = read(out / "monthly_inputs.csv")
    plans = months(inputs, out, budget, observations)
    signals = read(out / "signals.csv")
    nav = read(out / "nav.csv")
    positions = snapshot["positions"]["v3"]
    days = []
    require(len(signals) == len(nav) + 1, "缺少首个信号日")
    for i, (account, signal, pos, state) in enumerate(
        zip(nav, signals[1:], positions, drift(inputs, out), strict=True)
    ):
        day, total, post, turn, before = state
        require(account["交易日"] == signal["交易日"] == day and pos[0] == stamp(day), "日期不一致")
        check(total, float(account["V3"]), day + " 净值不符")
        check(inputs.benchmark[i], float(account["H00300"]), day + " 基准不符")
        held = int(signal["上证红利状态"])
        require(
            held == inputs.states[i] == int(signals[i]["下一交易日目标状态"]),
            day + " 红利执行滞后不符",
        )
        weights = [v / 1e8 for v in pos[1:]]
        for exact, reported in zip(post, weights, strict=True):
            check(exact, reported, day + " 持仓披露不符", 1.51e-8)
        q, p, *_ = quantile(inputs, LOOKBACK + i)
        days.append(
            [
                day,
                float(account["V3"]),
                float(account["H00300"]),
                *weights,
                float(signal["偏离率百分数"]) / 100,
                float(signal["RSI14"]),
                held,
                float(signal["R"]),
                q,
                p,
                turn,
                turn * FEE,
                before,
            ]
        )
    trial = preview(observations, days[-1][0])
    return dict(days=days, months=plans, context=budget, preview=trial)


def render(payload):
    return (
        "const DATA="
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        + ";\n"
    )


def main():
    parser = argparse.ArgumentParser(description="生成 CR18 对外聚合数据")
    parser.add_argument("--check", action="store_true", help="只核对，不写入")
    args = parser.parse_args()
    if not (ROOT / "build/summary.json").is_file():
        parser.error("请先在 CR18 根目录运行 python3 -m cr18")
    payload = build()
    output = ROOT / "public/data.js"
    content = render(payload)
    if args.check:
        if not output.is_file() or output.read_text(encoding="utf-8") != content:
            raise SystemExit("公开数据需要重新生成")
    else:
        output.parent.mkdir(exist_ok=True)
        output.write_text(content, encoding="utf-8")
    print(f"公开数据核对通过，{len(payload['days'])} 日，{len(payload['months'])} 次月度决策")


if __name__ == "__main__":
    main()
