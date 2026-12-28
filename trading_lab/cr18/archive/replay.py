"""离线复算各代研究。每轮新建运行目录，不覆盖输入或上次结果。"""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT / "studies.json").read_text(encoding="utf-8"))
DEFAULT = ("v1", "v2", "v3")


def verify(name, work):
    """从复算结果核对选定的年化收益、最大回撤。百分数与小数的口径分开处理。"""
    if name == "v1":
        filename = "results/01_三方案与基准.csv"
        expected = {
            "2017年起进取增强": (16.304410, -22.715105),
            "2017年起温和增强": (15.946293, -22.723582),
            "2017年起原五参数": (15.640588, -22.717574),
            "2013年起进取增强": (14.766853, -29.703111),
            "2013年起温和增强": (14.545879, -29.981252),
            "2013年起原五参数": (14.344596, -30.157324),
        }
    elif name == "v2":
        filename = "长债仓位上限测试.csv"
        expected = {"上限20": (17.48107288, -11.75406095), "国债": (17.98038043, -11.32855835)}
    elif name == "v3":
        filename = "主结果.csv"
        expected = {"V2": (16.3919395348, -11.7540609477), "BIN": (19.1424248851, -9.7777595097)}
    else:
        return
    observed = {}
    with (work / filename).open(encoding="utf-8-sig", newline="") as fp:
        for row in csv.DictReader(fp):
            if name == "v1":
                observed[row["样本"] + row["序列"]] = (float(row["年化收益%"]), float(row["最大回撤%"]))
            else:
                observed[row[""]] = (float(row["年化收益"]) * 100, float(row["最大回撤"]) * 100)
    for key, target in expected.items():
        actual = observed[key]
        if any(not math.isclose(x, y, abs_tol=0.000002) for x, y in zip(actual, target)):
            raise ValueError(f"{name} {key} 核对失败，实际 {actual}，预期 {target}")
        print(f"  {key}  年化 {actual[0]:.4f}%  最大回撤 {actual[1]:.4f}%")


def run(name, base):
    spec = MANIFEST[name]
    work = base / name
    shutil.copytree(ROOT / "studies" / name, work, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for relative, source in spec["inputs"].items():
        target = work / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "data" / source, target)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0")
    log = work / "run.log"
    with log.open("wb") as fp:
        for script in spec["run"]:
            print(f"[{name}] {script}", flush=True)
            try:
                subprocess.run([sys.executable, script], cwd=work, check=True,
                               env=env, stdout=fp, stderr=subprocess.STDOUT)
            except subprocess.CalledProcessError:
                print(log.read_text(encoding="utf-8", errors="replace")[-2500:], file=sys.stderr)
                raise
    verify(name, work)
    print(f"  完成 {work.relative_to(ROOT)}", flush=True)


def check_links(base):
    """检查不同研究阶段之间的冻结输入与前一阶段实际输出。"""
    import numpy as np
    import pandas as pd

    def read(path):
        return pd.read_csv(path, index_col=0, parse_dates=[0])

    data = ROOT / "data"
    if (base / "breadth").exists():
        for table in ("breadth.csv", "targets.csv"):
            pd.testing.assert_frame_equal(read(data / table), read(base / "breadth" / table))
        print("宽度、月度目标与原始信号表一致")
    if (base / "v1").exists():
        output = base / "v1" / "results"
        daily = read(data / "v2-series.csv")
        pd.testing.assert_series_equal(read(data / "state.csv").loc[daily.index, "S5"], daily.S5)
        goal = read(output / "05_月末信号与下期目标.csv").dropna(subset=["执行日"]).set_index("执行日")
        goal.index = pd.to_datetime(goal.index)
        monthly = daily[["CY_goal", "HL_goal"]].dropna()
        first = goal.loc[daily.index[0]:, ["进取增强_创业板目标%", "进取增强_红利仓目标%"]]
        pd.testing.assert_index_equal(monthly.index, first.index, check_names=False)
        np.testing.assert_allclose(monthly, first / 100, atol=6e-9, rtol=0)
        dates = read(data / "start.csv")
        for day, initial in dates.iterrows():
            year = "2013" if day.year == 2013 else "2017"
            positions = read(output / f"每日持仓与净值_{year}年起.csv").loc[day]
            fields = [f"进取增强_{n}%" for n in ("创业板", "起始中证红利", "上证红利", "国债", "现金")]
            np.testing.assert_allclose(initial, positions[fields].astype(float) / 100, atol=6e-7, rtol=0)
        print("V1 与 V2 的红利开关、月调仓目标和初始持仓一致")
    if (base / "v2").exists():
        source = read(base / "v2" / "长债仓位上限净值和20上限仓位.csv")
        inputs = read(data / "ref.csv")
        pd.testing.assert_frame_equal(source[inputs.columns], inputs)
        print("V2 与 V3 筛选研究的逐日基准净值及六项仓位一致")
    if (base / "v3").exists():
        signals = read(base / "v3" / "月末信号.csv")
        index = read(data / "indices.csv")
        ratio = (index["399606"] / index["000688CNY01"]).loc["2020-07-23":]
        # 按各月份独立截取历史窗口。并列名次取平均，正好中位则各半。
        position = []
        for date in signals.index:
            x = ratio.loc[:date].tail(121)
            if len(x) != 121 or x.isna().any():
                raise ValueError(f"{date} 缺少完整的 121 日窗口")
            position.append(((x < x.iloc[-1]).sum() + 0.5 * ((x == x.iloc[-1]).sum() - 1)) / 120)
        np.testing.assert_allclose(position, signals["分位121"], atol=1e-10, rtol=0)
        np.testing.assert_array_equal(0.5 - 0.5 * np.sign(np.array(position) - 0.5), signals.BIN)
        print("V3 每月分位与成长选择一致")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("studies", nargs="*", help="空格分隔。可选 " + "、".join(MANIFEST))
    parser.add_argument("--all", action="store_true", help="运行全部研究，默认只运行 v1 v2 v3")
    args = parser.parse_args()
    if args.all and args.studies:
        parser.error("--all 与具体研究名只能选一种")
    names = list(MANIFEST) if args.all else list(dict.fromkeys(args.studies or DEFAULT))
    if set(names) - set(MANIFEST):
        parser.error("研究名无效，可选 " + "、".join(MANIFEST))
    out = ROOT / "_runs"
    out.mkdir(exist_ok=True)
    base = Path(tempfile.mkdtemp(dir=out, prefix="replay-"))
    print(f"结果目录 {base.relative_to(ROOT)}", flush=True)
    for name in names:
        run(name, base)
    check_links(base)


if __name__ == "__main__":
    main()
