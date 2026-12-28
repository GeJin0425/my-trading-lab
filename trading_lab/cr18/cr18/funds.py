"""按 ETF 原始场内报价与已发生分红重建总收益，独立核对市场输入。"""

import argparse
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
CODES = ("510880", "511260", "511360", "511880")
TOLERANCE = Decimal("1e-10")


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def _positive(text):
    value = Decimal(text)
    if not value.is_finite() or value <= 0:
        raise ValueError(f"行情或分红无效 {text!r}")
    return value


def _dates(quotes):
    days = [row["交易日"] for row in quotes]
    if not days or days != sorted(set(days)) or any(
        date.fromisoformat(d).isoformat() != d for d in days
    ):
        raise ValueError("行情日期必须唯一且递增")
    return days


def _distributions(rows, days):
    schedule = {}
    calendar = dict(zip(days, days[1:]))
    for row in rows:
        code, day = row["代码"], row["场内调整日"]
        record = row["权益登记日"]
        if code not in CODES or day not in days[1:] or record not in days:
            raise ValueError(f"{day} {code} 未匹配到分红行情")
        if (day, code) in schedule:
            raise ValueError(f"{day} {code} 分红重复")
        # 银华日利的基金除息日与二级市场的实际价格调整日可能不同。
        expected = calendar.get(record) if code == "511880" else row["基金除息日"]
        if expected != day or not record <= day <= row["发放日"]:
            raise ValueError(f"{day} {code} 场内调整日与分红资料不符")
        cash = _positive(row["基金每10份分红"]) / 10
        if cash != _positive(row["场内每份除息额"]):
            raise ValueError(f"{day} {code} 每份分红与行情除息额不符")
        schedule[day, code] = cash
    return schedule


def reconstruct(etf_dir: Path) -> dict[str, dict[str, Decimal]]:
    """每只基金首日收盘投入一元。仅据原价和除息事件递推份额。"""
    prices = _read(etf_dir / "prices.csv")
    cash = _distributions(_read(etf_dir / "distributions.csv"), _dates(prices))
    shares = {}
    result = {}
    for row in prices:
        day = row["交易日"]
        result[day] = {}
        for code in CODES:
            opening = _positive(row[code + "开盘"])
            closing = _positive(row[code + "收盘"])
            if code not in shares:
                shares[code] = 1 / closing
                result[day][code] = Decimal(1)
                continue
            if (day, code) in cash:
                reinvest = opening if code == "511260" else closing
                shares[code] += shares[code] * cash[day, code] / reinvest
            result[day][code] = shares[code] * closing
    return result


def verify(levels, market_file: Path):
    """按首个共同收盘点归一，逐个核对总收益和相邻日期收益。"""
    market = _read(market_file)
    _dates(market)
    active = [row for row in market if any(row[k] for k in CODES)]
    if [row["交易日"] for row in active] != list(levels) or market[-len(active):] != active:
        raise ValueError("ETF 原价与总收益的回放交易日不一致")
    errors = {}
    for code in CODES:
        initial = _positive(active[0][code])
        previous = reference = Decimal(1)
        largest_level = largest_return = Decimal(0)
        for row in active:
            day = row["交易日"]
            actual = levels[day][code]
            expected = _positive(row[code]) / initial
            delta = abs(actual - expected)
            daily_delta = abs(actual / previous - expected / reference)
            if max(delta, daily_delta) > TOLERANCE:
                raise ValueError(f"{day} {code} 总收益偏差 {delta:.3g}，日收益偏差 {daily_delta:.3g}")
            largest_level = max(delta, largest_level)
            largest_return = max(daily_delta, largest_return)
            previous, reference = actual, expected
        errors[code] = largest_level, largest_return
    return errors


def export(levels, output: Path):
    """另存归一总收益，不覆盖策略输入。"""
    if output.resolve().is_relative_to(DATA.resolve()):
        raise ValueError("请选择 data 目录以外的导出位置")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(["交易日", *CODES])
        for day, values in levels.items():
            writer.writerow([day, *(f"{values[code]:.15f}" for code in CODES)])


def main():
    parser = argparse.ArgumentParser(description="从场内原价独立核验四只 ETF 的含分红总收益")
    parser.add_argument("--output", type=Path, help="核验通过后另存首日等于 1 的 CSV")
    args = parser.parse_args()
    levels = reconstruct(DATA / "etf")
    errors = verify(levels, DATA / "market.csv")
    print(f"{next(iter(levels))} 至 {next(reversed(levels))}，每只基金 {len(levels)} 个收盘点")
    for code, (delta, daily_delta) in errors.items():
        print(f"{code}  期末 {levels[next(reversed(levels))][code]:.8f}  "
              f"总收益最大偏差 {delta:.3g}  日收益最大偏差 {daily_delta:.3g}")
    if args.output:
        export(levels, args.output)
        print(f"已导出 {args.output}")


if __name__ == "__main__":
    main()
