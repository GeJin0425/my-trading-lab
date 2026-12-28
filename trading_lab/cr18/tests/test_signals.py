import csv
import gzip
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from cr18.signals import breadth, build_signals, etf_signals, growth_share, next_state


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class Rules(unittest.TestCase):
    def test_growth_boundaries_and_clipping_order(self):
        self.assertEqual(growth_share(.349999, .1, -.15), .6)
        self.assertAlmostEqual(growth_share(.35, .4, .1), .5)
        self.assertAlmostEqual(growth_share(.70, .4, .1), .5)
        self.assertAlmostEqual(growth_share(.700001, .4, .1), .3)
        self.assertEqual(growth_share(.71, .12, .1), .1)
        self.assertEqual(growth_share(.5, .9, .15), 1)

    def test_etf_thresholds_depend_on_current_position(self):
        self.assertEqual(next_state(0, -2.5, 30), 0)
        self.assertEqual(next_state(0, -2.501, 50), 1)
        self.assertEqual(next_state(0, 0, 29.99), 1)
        self.assertEqual(next_state(1, 5.999, 60), 1)
        self.assertEqual(next_state(1, 6, 60), 0)

    def test_ex_dividend_does_not_create_a_dip_or_rewrite_prior_signals(self):
        rows = [{"交易日": str(i), "510880": "3", "每份分红": "0"} for i in range(260)]
        prior = list(etf_signals(rows))
        rows.append({"交易日": "260", "510880": "2.8", "每份分红": "0.2"})
        results = list(etf_signals(rows))
        self.assertEqual(results[:-1], prior)
        self.assertEqual(results[-1][1], (2.8, 2.8, 0.0, 50.0, 0, 0))

    def test_breadth_uses_effective_prices_and_current_members(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            days = [str(date(2024, 1, 1) + timedelta(days=i)) for i in range(201)]
            with (root / "baskets.csv").open("w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["交易日", "指数", "行情代码"])
                for key in "ABCDE":
                    writer.writerow([days[-1], "CY" if key != "E" else "HL", key])
            with gzip.open(root / "closes.csv.gz", "wt", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["交易日", "A", "B", "C", "D", "E"])
                for i, day in enumerate(days):
                    # A 缺过一次但仍有 200 笔。B 持平。C 当日停牌。D 只有 199 笔。
                    writer.writerow([
                        day, "" if i == 10 else i + 1, 2,
                        "" if i == 200 else i + 1, "" if i < 2 else i + 1, 300 - i,
                    ])
            self.assertEqual(breadth(root)[days[-1]], {"CY": (1, 2), "HL": (0, 1)})


class HistoricalSignals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "result"
            build_signals(ROOT / "data", target)
            cls.months = read(target / "monthly_inputs.csv")
            cls.budgets = read(target / "budgets.csv")
            cls.states = read(target / "states.csv")
            cls.daily = read(target / "signals.csv")

    def test_against_frozen_reference(self):
        reference = ROOT / "data" / "reference"
        self.assertEqual(self.states, read(reference / "states.csv"))
        expected = read(reference / "budgets.csv")
        self.assertEqual(len(expected), len(self.budgets))
        for plan, row in zip(self.budgets, expected):
            self.assertEqual(plan["信号日"], row["信号日"])
            self.assertEqual(plan["执行日"], row["执行日"])
            for key in ("成长目标", "红利预算"):
                self.assertAlmostEqual(float(plan[key]), float(row[key]), delta=1e-12)

    def test_execution_timing(self):
        self.assertEqual(len(self.states), 1310)
        self.assertEqual(len(self.budgets), 65)
        self.assertEqual(self.daily[0]["交易日"], "2021-07-30")
        self.assertEqual(self.states[-1]["交易日"], "2026-12-25")
        pairs = [(a["交易日"], b["交易日"]) for a, b in zip(self.daily, self.daily[1:])
                 if a["交易日"][:7] != b["交易日"][:7]]
        self.assertEqual(pairs, [(p["信号日"], p["执行日"]) for p in self.budgets])
        self.assertEqual(self.months[-1]["执行日"], "")
        self.assertEqual(self.budgets[-1]["执行日"], "2026-12-01")
        self.assertEqual([s["上证红利状态"] for s in self.states],
                         [s["下一交易日目标状态"] for s in self.daily[:-1]])

    def test_breadth_and_risk_control(self):
        first = self.months[0]
        self.assertEqual((first["创业板站上"], first["创业板有效"]), ("46", "99"))
        self.assertAlmostEqual(float(first["成长目标"]), .14155383322119, places=12)
        months = {r["观察日"]: r for r in self.months}
        self.assertEqual(float(months["2024-08-30"]["成长目标"]), .6)
        self.assertAlmostEqual(float(months["2024-09-30"]["控波现金"]), .27734122475846, places=12)
        self.assertAlmostEqual(float(months["2026-11-30"]["成长目标"]), .11295161380291, places=12)
        for row in self.months:
            growth, dividend, cash = map(float, (row["成长目标"], row["红利预算"], row["控波现金"]))
            vol = float(row["60日组合年化波动率"])
            self.assertAlmostEqual(growth + dividend + cash, 1)
            self.assertAlmostEqual((growth + dividend) * vol, min(.18, vol))
            self.assertGreaterEqual(min(growth, dividend, cash), 0)

    def test_etf_history(self):
        days = {s["交易日"]: s for s in self.daily}
        self.assertEqual(sum(s["上证红利状态"] != s["下一交易日目标状态"]
                             for s in self.daily[1:-1]), 22)
        self.assertAlmostEqual(float(days["2026-08-18"]["偏离率百分数"]), 6.0318806754)
        self.assertEqual(days["2026-08-18"]["上证红利状态"], "1")
        self.assertEqual(days["2026-08-19"]["上证红利状态"], "0")
        self.assertAlmostEqual(float(days["2026-12-25"]["RSI14"]), 57.98149889)
        self.assertAlmostEqual(float(days["2026-12-25"]["R"]), .3922194912)


if __name__ == "__main__":
    unittest.main()
