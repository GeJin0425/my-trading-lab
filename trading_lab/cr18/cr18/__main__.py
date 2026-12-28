"""Run from the project root with python -m cr18."""
import argparse
import math
import tempfile
from pathlib import Path

from .portfolio import FEE, load_inputs, read, replay, require, validate
from .report import write_outputs
from .signals import build_signals

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data"


def verify_plans(reference: Path, generated: Path) -> None:
    """Reference files are read only after the strategy has run."""
    require(read(reference / "states.csv") == read(generated / "states.csv"),
            "每日红利持仓状态与核对表不符")
    old = read(reference / "budgets.csv")
    new = read(generated / "budgets.csv")
    require(len(old) == len(new), "月度信号次数不符")
    for a, b in zip(old, new):
        for col in ("信号日", "执行日"):
            require(a[col] == b[col], f"{col}不符")
        for col in ("成长目标", "红利预算"):
            require(abs(float(a[col]) - float(b[col])) < 1e-10, f"{a['信号日']} {col}不符")


def run(data: Path, out: Path, fee: float, verify: bool) -> dict:
    """Stage all calculations before publishing any files under out."""
    require(not out.resolve().is_relative_to(data.resolve()), "输出目录不能位于输入数据目录内")
    with tempfile.TemporaryDirectory(prefix="cr18-") as folder:
        stage = Path(folder)
        build_signals(data, stage)
        inputs = load_inputs(data, stage)
        result = replay(inputs, fee)
        summary = write_outputs(stage, inputs, result, fee)
        if verify:
            require(fee == FEE, "仅标准费率可核对既有净值")
            verify_plans(data / "reference", stage)
            err = validate(result.daily, data / "reference" / "daily.csv")
            print(f"逐日核对通过，净值最大绝对误差 {err:.3g}")
        out.mkdir(parents=True, exist_ok=True)
        for path in sorted(stage.iterdir()):
            (out / path.name).write_bytes(path.read_bytes())
    return summary


def main():
    parser = argparse.ArgumentParser(description="CR18 V3 · 从行情复算收盘仓位和费后净值")
    parser.add_argument("--output", type=Path, help="生成目录，默认 build/，同名结果会替换")
    parser.add_argument("--no-verify", action="store_true", help="跳过冻结参考表核对，保留输入与会计检查")
    parser.add_argument("--fee-bps", type=float, default=10, help="单边费用，1 个基点 = 0.01%%")
    args = parser.parse_args()
    if not math.isfinite(args.fee_bps) or not 0 <= args.fee_bps < 10000:
        parser.error("费率必须在 [0, 10000) 个基点内")
    baseline = args.fee_bps == 10
    dest = args.output or BASE / ("build" if baseline else f"build-fee-{args.fee_bps:g}")
    if not baseline or args.no_verify:
        print("本次不对照冻结的基准结果。")
    s = run(DATA, dest, args.fee_bps / 10000, baseline and not args.no_verify)
    print(f"{s['first_close']} 至 {s['last_close']} · {s['sessions']} 日 · 单边 {args.fee_bps:g} bp")
    print(f"月度决策 {s['monthly_decisions']} 次 · 成长切换 {s['growth_switches']} 次 · "
          f"红利切换 {s['dividend_switches']} 次")
    for key, name in (("V3", "CR18 V3"), ("H00300", "沪深300全收益")):
        row = s[key]
        print(f"{name}  期末净值 {row['nav']:.6f}  年化 {row['cagr']:.2%}  "
              f"最大回撤 {row['max_drawdown']:.2%}")
    print(f"结果目录 {dest}")


if __name__ == "__main__":
    main()
