"""Checks the aggregate release against a fresh CR18 replay, without editing the site."""

import copy
import json
import math
import tempfile
import unittest
from pathlib import Path
from statistics import median

from cr18.__main__ import DATA, run
from cr18.portfolio import FEE, LOOKBACK, load_inputs, read
from cr18.signals import next_state
from tools.build_public import PUBLIC_ORDER, build, preview, quantile, render


class PublicRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.out = Path(folder.name)
        cls.summary = run(DATA, cls.out, FEE, True)
        cls.inputs = load_inputs(DATA, cls.out)
        cls.payload = build(DATA, cls.out)
        cls.days = cls.payload["days"]
        cls.months = cls.payload["months"]
        cls.byday = {r[0]: r for r in cls.days}

    def test_static_file_schema_and_bounds(self):
        text = (DATA.parent / "public/data.js").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("const DATA=") and text.endswith(";\n"))
        actual = json.loads(text.removeprefix("const DATA=").strip().removesuffix(";"))
        self.assertEqual(set(actual), {"days", "months", "context", "preview"})

        # Allow the last bits of a standard-library stdev to differ across Python releases.
        def compare(a, b):
            if isinstance(b, dict):
                self.assertEqual(a.keys(), b.keys())
                for key in b:
                    compare(a[key], b[key])
            elif isinstance(b, list):
                self.assertEqual(len(a), len(b))
                for x, y in zip(a, b):
                    compare(x, y)
            elif isinstance(b, float):
                self.assertTrue(math.isfinite(a))
                self.assertAlmostEqual(a, b, places=10)
            else:
                self.assertEqual(a, b)

        compare(actual, self.payload)
        self.assertEqual(text, render(actual))
        self.assertEqual(len(self.days), 1310)
        self.assertEqual(len(self.months), 65)
        self.assertEqual(self.days[0][:3], ["2021-08-02", 1.0, 1.0])
        self.assertEqual(self.days[0][16:], [0.0, 0.0, None])
        self.assertEqual(self.days[-1][0], "2026-12-25")
        self.assertAlmostEqual(self.days[-1][1], self.summary["V3"]["nav"], 11)
        self.assertAlmostEqual(self.days[-1][2], self.summary["H00300"]["nav"], 11)
        for r in self.days:
            self.assertEqual(len(r), 19)
            self.assertTrue(all(isinstance(x, (float, int)) and math.isfinite(x) for x in r[1:18]))
            self.assertTrue(all(0 <= w <= 1 for w in r[3:10]))
            self.assertAlmostEqual(sum(r[3:10]), 1.0, 12)
            self.assertTrue(0 <= r[11] <= 100 and r[12] in (0, 1) and 0 <= r[15] <= 1)
            self.assertEqual(bool(r[5]), bool(r[12]))
        for m in self.months:
            self.assertEqual(
                set(m),
                set(
                    "signal exec r q p median cy div gap base adj g vol k growth budget cash side".split()
                ),
            )
            self.assertIn(m["side"], ("创业板指", "科创50"))
        with self.assertRaises(ValueError):
            render({"days": [float("nan")]})

    def test_original_dashboard_and_csv_agree(self):
        text = (DATA.parent / "dashboard/snapshot.js").read_text(encoding="utf-8")
        dashboard = json.loads(text.split("const CR18 = ")[1].strip().removesuffix(";"))
        self.assertEqual(self.payload["context"], dashboard["budget"])
        for row, nav, pos, signal in zip(
            self.days,
            dashboard["account"],
            dashboard["positions"]["v3"],
            dashboard["dividend"],
            strict=True,
        ):
            self.assertEqual(row[0], nav[0])
            self.assertEqual(row[0], signal[0])
            self.assertEqual([round(x, 11) for x in row[1:3]], nav[1:])
            self.assertEqual([round(w * 1e8) for w in row[3:10]], pos[1:])
            self.assertAlmostEqual(row[10] * 100, signal[1], delta=5.1e-6)
            self.assertAlmostEqual(row[11], signal[2], delta=5.1e-6)
            self.assertEqual(row[12], signal[3])
        for prior, today in zip(self.days, self.days[1:]):
            self.assertEqual(next_state(prior[12], 100 * prior[10], prior[11]), today[12])

    def test_monthly_inputs_are_prior_close(self):
        i = self.inputs
        for m in self.months:
            k = i.dates.index(m["signal"])
            self.assertEqual(i.dates[k + 1], m["exec"])
            self.assertNotEqual(m["signal"][:7], m["exec"][:7])
            window = i.ratio[k + 1 - LOOKBACK : k + 1]
            self.assertEqual(window[-1], m["q"])
            self.assertEqual(median(window), m["median"])
            sorted_q = sorted(window)
            self.assertAlmostEqual(m["p"], sorted_q.index(m["q"]) / (LOOKBACK - 1), 12)
            self.assertEqual(m["side"], "创业板指" if m["p"] < 0.5 else "科创50")
            self.assertAlmostEqual(m["growth"], m["k"] * m["g"], 12)
            self.assertAlmostEqual(m["growth"] + m["budget"] + m["cash"], 1.0, 12)
            self.assertAlmostEqual(m["adj"], min(0.15, max(-0.15, m["gap"] / 2)), 12)
            active = self.byday[m["exec"]]
            self.assertAlmostEqual(active[3] + active[4], m["growth"], delta=2e-8)
            self.assertLessEqual(active[6], 0.20000001)
            if m["signal"] in self.byday:
                row = self.byday[m["signal"]]
                self.assertEqual(row[13:16], [m["r"], m["q"], m["p"]])
        self.assertEqual(self.months[-1]["exec"], "2026-12-01")
        self.assertGreater(self.byday["2026-11-30"][4], 0)
        self.assertEqual(self.byday["2026-12-01"][4], 0)
        self.assertNotIn(self.days[-1][0], {m["signal"] for m in self.months})
        self.assertGreater(self.days[-1][6], 0.20)  # cap applies at rebalance only

    def test_preview_never_becomes_a_decision(self):
        trial = self.payload["preview"]
        self.assertEqual(set(trial), set("date growth vol cy div adj g k".split()))
        self.assertEqual(trial["date"], self.days[-1][0])
        self.assertNotIn(trial["date"], {m["exec"] for m in self.months})
        self.assertNotIn(trial["date"], {m["signal"] for m in self.months})
        self.assertAlmostEqual(trial["growth"], trial["g"] * trial["k"], 12)
        self.assertAlmostEqual(trial["growth"], 0.09157398459670618, 12)
        self.assertAlmostEqual(trial["cy"], 0.142857143, 9)
        self.assertAlmostEqual(trial["div"], 0.69, 9)
        self.assertEqual(trial["adj"], -0.15)
        self.assertIsNone(self.days[-1][18])
        inputs = read(self.out / "monthly_inputs.csv")
        self.assertIsNone(preview(inputs[:-1], trial["date"]))
        self.assertIsNone(preview([], trial["date"]))
        with self.assertRaises(ValueError):
            preview(inputs, "2026-12-24")
        with self.assertRaises(ValueError):
            preview(inputs + inputs[-1:], trial["date"])

    def test_rolling_percentile_no_forward_input(self):
        inp = copy.deepcopy(self.inputs)
        end = inp.dates.index("2026-11-30")
        old = quantile(inp, end)
        inp.ratio[end + 1] = 1000.0
        self.assertEqual(quantile(inp, end), old)
        inp.ratio[end - 120 : end + 1] = [1.0] * 121
        self.assertEqual(quantile(inp, end)[1], 0.5)
        inp.ratio[end] = 2.0
        self.assertEqual(quantile(inp, end)[1], 1.0)
        inp.ratio[end] = 0.5
        self.assertEqual(quantile(inp, end)[1], 0.0)

    def test_pretrade_drift_net_orders_and_fees(self):
        trades = {r["执行日"]: r for r in read(self.out / "trades.csv")}
        self.assertEqual(sum(r[18] is not None for r in self.days), 82)
        self.assertEqual(sum(r["事件"] == "月调及红利切换" for r in trades.values()), 4)
        for index, row in enumerate(self.days[1:], 1):
            previous = self.days[index - 1]
            assets = self.inputs.values
            # Independently drift yesterday's published weights to today's close.
            before = [
                w * assets[index][j] / assets[index - 1][j]
                for w, j in zip(previous[3:10], PUBLIC_ORDER)
            ]
            gross_ratio = sum(before)
            before = [w / gross_ratio for w in before]
            turn, cost, pre = row[16:]
            self.assertAlmostEqual(row[1] / previous[1], gross_ratio * (1 - cost), delta=2e-8)
            if row[0] not in trades:
                self.assertEqual((turn, cost, pre), (0.0, 0.0, None))
                continue
            order = trades[row[0]]
            self.assertEqual(len(pre), 7)
            for estimate, true in zip(before, pre):
                self.assertAlmostEqual(estimate, true, delta=3e-8)
            self.assertAlmostEqual(sum(pre), 1.0, 12)
            self.assertAlmostEqual(cost, turn * FEE, 14)
            gross = float(order["调仓前净值"])
            self.assertAlmostEqual(turn, float(order["计费成交额"]) / gross, 10)
            self.assertAlmostEqual(cost, float(order["费用"]) / gross, 10)
            self.assertAlmostEqual(row[1], gross * (1 - cost), 10)
            # Monthly orders use gross targets. Midmonth switches use net proceeds.
            factor = 1 - cost if order["事件"] == "红利切换" else 1
            net = [w * factor - p for w, p in zip(row[3:9], pre[:6])]
            self.assertAlmostEqual(sum(map(abs, net)), turn, delta=6e-8)
            if order["事件"] == "红利切换":
                self.assertLess(abs(net[0]) + abs(net[1]), 3e-8)


if __name__ == "__main__":
    unittest.main()
