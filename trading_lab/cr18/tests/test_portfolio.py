import copy
import json
import tempfile
import unittest
from pathlib import Path

from cr18.__main__ import DATA, run
from cr18.portfolio import choose, defense, load_inputs, read, replay, validate
from cr18.report import metrics
from tools.sync_dashboard import render, series


class PortfolioRules(unittest.TestCase):
    def test_rank_edges_and_ties(self):
        self.assertEqual(choose(list(range(1, 122)))[:2], (1.0, 0.0))
        self.assertEqual(choose(list(range(121, 0, -1)))[:2], (0.0, 1.0))
        self.assertEqual(choose([2.0] * 121)[:2], (0.5, 0.5))
        # 中位数相等但并列不对称。同值按平均名次，而非简单判等。
        self.assertEqual(choose([1]*60 + [3]*58 + [2]*3)[:2], (61/120, 0.0))
        for invalid in ([1]*120, [float("nan")]*121, [0]*121):
            with self.assertRaises(ValueError):
                choose(invalid)

    def test_defense_cap_uses_full_portfolio(self):
        self.assertEqual(defense(5, 100), [5, 0, 0])
        self.assertEqual(defense(70, 100), [20, 25, 25])

    def test_worst_drawdown_not_last_drawdown(self):
        d = metrics(["2025-01-01","2025-02-01","2025-03-01","2025-06-30"], [1, 2, 1, 1.6])
        self.assertAlmostEqual(d["ending_drawdown"], -.2)
        self.assertAlmostEqual(d["max_drawdown"], -.5)
        self.assertEqual((d["peak_date"], d["trough_date"]), ("2025-02-01", "2025-03-01"))


class HistoricalPortfolio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        cls.summary = run(DATA, cls.out, .001, True)
        cls.inputs = load_inputs(DATA, cls.out)
        cls.result = replay(cls.inputs)
        cls.dates = {r[0]: r for r in cls.result.daily}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_reference_and_metrics(self):
        self.assertLess(validate(self.result.daily, DATA / "reference/daily.csv"), 1e-10)
        s = self.summary
        self.assertEqual((s["sessions"], s["monthly_decisions"], s["growth_switches"],
                          s["dividend_switches"]), (1310, 65, 22, 22))
        self.assertAlmostEqual(s["V3"]["nav"], 2.573224038391, places=9)
        self.assertAlmostEqual(s["V3"]["cagr"], .191424248851, places=9)
        self.assertAlmostEqual(s["V3"]["max_drawdown"], -.097777595097, places=9)
        self.assertAlmostEqual(s["H00300"]["nav"], .903158317752, places=9)
        self.assertEqual(s["V3"]["trough_date"], "2022-03-15")

    def test_chart_matches_output(self):
        original = (DATA.parent / "dashboard/snapshot.js").read_text(encoding="utf-8")
        expected = json.loads(original.split("const CR18 = ")[1].strip().removesuffix(";"))
        actual = series(DATA, self.out)
        # 兼容不同 Python 版本浮点统计函数的末位取整。
        self.assertEqual(actual.keys(), expected.keys())
        for key in ("account", "positions", "growth", "dividend"):
            self.assertEqual(actual[key], expected[key], key)
        self.assertEqual(actual["budget"]["days"], expected["budget"]["days"])
        self.assertEqual(len(actual["budget"]["m"]), len(expected["budget"]["m"]))
        self.assertIn("const CR18 = ", render(actual))

    def test_execution_date_is_not_signal_date(self):
        previous = self.dates["2026-11-30"]
        today = self.dates["2026-12-01"]
        self.assertEqual((previous[15], previous[12]), ("科创50", "否"))
        self.assertEqual((today[15], today[12]), ("创业板指", "是"))
        self.assertEqual(today[10], "2026-11-30")
        self.assertEqual(today[4], "11.295161%")
        self.assertEqual(self.dates["2026-12-25"][11], "2026-12-01")
        self.assertEqual(self.dates["2026-12-25"][6], "20.297865%")

    def test_daily_totals_and_monthly_targets(self):
        for row in self.result.daily:
            w = [float(x[:-1]) for x in row[1:10]]
            self.assertTrue(all(x >= 0 for x in w))
            self.assertAlmostEqual(sum(w[:3]), 100)
            self.assertAlmostEqual(sum(w[3:5]), w[0])
            self.assertAlmostEqual(sum(w[5:]), w[2])
            if row[12] == "是":
                self.assertLessEqual(w[5], 20.000001)
            if w[1] > 0:
                self.assertEqual(sum(w[5:8]), 0)

    def test_fees_and_joint_events(self):
        trades = read(self.out / "trades.csv")
        self.assertEqual(len(trades), 83)
        self.assertEqual(sum(t["事件"]=="月调及红利切换" for t in trades), 4)
        for r in trades:
            self.assertAlmostEqual(float(r["调仓前净值"]) - float(r["调仓后净值"]),
                                   .001*float(r["计费成交额"]), places=10)
        self.assertGreater(replay(self.inputs, 0).nav[-1], self.result.nav[-1])
        self.assertLess(replay(self.inputs, .002).nav[-1], self.result.nav[-1])

    def test_midmonth_never_sells_growth(self):
        k = self.inputs.dates[121:].index("2026-08-19")
        before, after = self.result.daily[k-1:k+1]
        def units(i, r):
            return self.result.nav[i] * float(r[4][:-1])/100 / self.inputs.values[i][0]
        self.assertAlmostEqual(units(k-1, before), units(k, after), places=10)
        self.assertEqual(after[2], "0.000000%")

    def test_no_lookahead_from_execution_close(self):
        changed = copy.deepcopy(self.inputs)
        k = changed.dates.index("2026-12-01")
        changed.ratio[k] *= 100
        changed.values[k-121][0] *= 1.1
        rerun = replay(changed)
        self.assertEqual(rerun.monthly, self.result.monthly)
        self.assertEqual(rerun.daily[:k-121], self.result.daily[:k-121])


if __name__ == "__main__":
    unittest.main()
