"""除息回归：既不漏掉分配，也不重复计入。"""
import unittest

import pandas as pd

from ur30.live import reconcile


class DistributionTest(unittest.TestCase):
    @staticmethod
    def bars(factor=1, symbol="DBMF", div=0, gain=0):
        return pd.DataFrame({
            ("Close", symbol): [32.15, 30.5, 30.73],
            ("Adj Close", symbol): [32.15 * factor, 30.5, 30.73],
            ("Dividends", symbol): [0, div, 0],
            ("Capital Gains", symbol): [0, gain, 0],
        }, index=pd.to_datetime(["2026-12-29", "2026-12-30", "2026-12-31"]))

    def test_missing_partial_full_and_duplicate(self):
        for amount in (0, 0.3477, 0.7192, 1.0467, 1.7659, 3.5318):
            with self.subTest(amount=amount):
                data = self.bars(1 - amount / 32.15, div=amount)
                adjusted = reconcile(data)
                self.assertAlmostEqual(adjusted.DBMF.iloc[0], 32.15 - 1.7659)
                self.assertEqual(adjusted.DBMF.iloc[1:].tolist(), [30.5, 30.73])
                data["Adj Close", "DBMF"] = adjusted.DBMF
                pd.testing.assert_frame_equal(adjusted, reconcile(data))

    def test_fund_cash_and_gain(self):
        data = self.bars(symbol="GDE", div=0.2, gain=0.3)
        self.assertAlmostEqual(reconcile(data).GDE.iloc[0], 31.65)

    def test_other_fund_without_gains(self):
        data = self.bars(symbol="QQQ", div=0.5).drop(columns=[("Capital Gains", "QQQ")])
        self.assertAlmostEqual(reconcile(data).QQQ.iloc[0], 31.65)

    def test_refuse_missing_close_and_conflict(self):
        data = self.bars()
        data.iloc[1, 1] = float("nan")
        with self.assertRaises(ValueError):
            reconcile(data)
        with self.assertRaises(ValueError):
            reconcile(self.bars(0.9, symbol="GDE"))

    def test_invalid_anchor(self):
        data = self.bars()
        data.iloc[0, 0] = 33.0
        with self.assertRaises(ValueError):
            reconcile(data)
        with self.assertRaises(ValueError):
            reconcile(self.bars().iloc[[0, 2]])
