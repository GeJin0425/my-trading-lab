"""Rebuild the five dashboard series from the validated CR18 run."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[1]
HEADER = """// 2026-12-25 研究快照。每个键内按日期升序，字段的比例以 1 为 100%，另有说明的除外。
// account    日期，组合净值，沪深300全收益归一净值。
// positions  v3 中含收盘日和 7 项仓位（整数除以 1e8，展示时按总和归一）。
//            顺序为创业板指、科创50、上证红利、国债、银华日利、短融、控波现金。
//            months 和 switches 分别是调仓与成长仓换边的执行日。
// growth     信号日，执行日，全收益比值 Q，121 日中位数，是否配创业板，成长仓目标百分数。
// budget     days 为交易日与价格比 R（整数除以 1e8）。
//            m 为信号日及生效日在 days 的零基索引，两指数宽度、三月平均差、逆波动起点、调整项，
//            内层数组依次为控波前成长仓、估计波动率、配置系数、成长仓目标、红利预算、控波现金。
// dividend   交易日，250 日均线偏离百分数，14 日 RSI，收盘红利状态，信号编号。
//            编号 0 无触发，1 高偏离，2 两项同时低，3 仅偏离低，4 仅 RSI 低。
"""


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))[1:]


def stamp(iso):
    return int(iso.replace("-", ""))


def series(data, out, *, rolling=False):
    info = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    if rolling:
        if (info["first_close"] != "2021-08-02" or info["fee_one_way"] != 0.001
                or info["last_close"] < "2026-12-25"):
            raise ValueError("日更不能变更起点、费率或回退到归档之前")
    elif (info["first_close"], info["last_close"], info["fee_one_way"]) != (
        "2021-08-02", "2026-12-25", 0.001
    ):
        raise ValueError("发布前请同步更新静态看板的区间、费率和标签")
    account = [[t, round(float(v), 11), round(float(b), 11)] for t, v, b in rows(out / "nav.csv")]
    daily = rows(out / "daily.csv")
    positions = {"v3": [], "months": [], "switches": []}
    for r in daily:
        weights = [round(float(r[j][:-1])*1e6) for j in (4, 5, 2, 6, 7, 8, 9)]
        assert sum(weights) == 100_000_000
        positions["v3"].append([stamp(r[0]), *weights])
        if r[12] == "是":
            positions["months"].append(stamp(r[0]))
        if r[16] == "是":
            positions["switches"].append(stamp(r[0]))
    quotes = rows(data / "market.csv")
    q = [float(r[1])/float(r[2]) for r in quotes]
    lookup = {r[0]: i for i,r in enumerate(quotes)}
    growth = []
    for t, e, _, _, name, g, *_ in rows(out / "monthly.csv"):
        k = lookup[t]
        if name not in ("创业板指", "科创50") and not (rolling and name == "创业板指与科创50各半"):
            raise ValueError("新增各半信号时需同步扩展看板色带")
        growth.append([t, e, round(q[k], 4), round(median(q[k-120:k+1]), 4),
                       (.5 if name == "创业板指与科创50各半" else int(name == "创业板指")), round(float(g[:-1]), 2)])
    # 仅图表使用早期背景。完整账户运行不读取 context.json。
    budget = json.loads((data / "context.json").read_text(encoding="utf-8"))
    daily_signals = rows(out / "signals.csv")
    dividend = []
    for t, r, _, _, deviation, rsi, held, _ in daily_signals:
        budget["days"].append([stamp(t), round(float(r)*1e8)])
        if t < info["first_close"]:
            continue
        d, x = float(deviation), float(rsi)
        code = 1 if d >= 6 else (2 if x < 30 else 3) if d < -2.5 else 4 if x < 30 else 0
        dividend.append([t, round(d, 5), round(x, 5), int(held), code])
    idx = {t: i for i, (t, _) in enumerate(budget["days"])}
    gaps = [r[2]-r[3] for r in budget["m"][-2:]]
    for r in rows(out / "monthly_inputs.csv"):
        t, e = r[:2]
        if not e:
            continue
        c, h = float(r[5]), float(r[8])
        gaps.append(c-h)
        budget["m"].append([
            idx[stamp(t)], idx[stamp(e)], c, h, round(sum(gaps[-3:])/3, 9),
            round(float(r[11]), 9), round(float(r[12]), 9),
            [round(float(a), 10) for a in r[13:19]],
        ])
    if rolling:
        if not (len(account) == len(positions["v3"]) == len(dividend) == info["sessions"]
                and len(growth) == len(positions["months"]) == info["monthly_decisions"]
                and len(budget["m"]) == 115 + len(growth)):
            raise ValueError("日更交易日和月调次数未对齐")
    elif not (len(account) == len(positions["v3"]) == len(dividend) == 1310
            and len(growth) == len(positions["months"]) == 65 and len(budget["m"]) == 180):
        raise ValueError("快照范围不一致")
    return dict(account=account, positions=positions, growth=growth, budget=budget, dividend=dividend)


def render(s):
    # 存为普通脚本，允许浏览器双击本地 HTML 后直接读取，无需 HTTP 服务。
    def encode(a):
        if isinstance(a, dict):
            return "{\n"+",\n".join(json.dumps(k)+": "+encode(v) for k,v in a.items())+"\n}"
        if isinstance(a, list) and a and isinstance(a[0], list):
            return "[\n"+",\n".join(encode(v) for v in a)+"\n]"
        return json.dumps(a, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return HEADER + "const CR18 = " + encode(s) + ";\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="同步看板。先在项目根目录运行 python -m cr18")
    parser.add_argument("--check", action="store_true", help="只核对，不写入")
    args = parser.parse_args()
    target = ROOT / "dashboard" / "snapshot.js"
    output = render(series(ROOT / "data", ROOT / "build"))
    if args.check:
        if target.read_text(encoding="utf-8") != output:
            raise SystemExit("看板快照需要更新")
        print("看板与复算结果一致")
    else:
        target.write_text(output, encoding="utf-8")
