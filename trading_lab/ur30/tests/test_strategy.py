import unittest
from types import SimpleNamespace

import numpy as np
import pandas as pd

from ur30 import strategy as m
from ur30.live import history


def fake(n=2300, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2018-01-01", periods=n)
    vol = {"QQQ": .014, "BRK-B": .01, "GLD": .009, "IEF": .004, "BIL": .00001, "GDE": .013, "DBMF": .006}
    px = pd.DataFrame({k: 100 * np.exp(np.cumsum(rng.normal(.0003, v, n))) for k, v in vol.items()}, index=idx)
    px["QQQM"], px["GLDM"], px["VGIT"], px["SGOV"] = px["QQQ"], px["GLD"], px["IEF"], px["BIL"]
    px["QLD"] = 100 * (1 + 2 * px["QQQ"].pct_change().fillna(0)).cumprod()
    return px


class Rules(unittest.TestCase):
    def test_target_weights(self):
        for lever in (.3, 1, 1.7, 2):
            for score in (0, .4, 1):
                w = m.target(SimpleNamespace(lever=lever, score=score, gold_ok=True, bond_ok=False))
                self.assertAlmostEqual(sum(w.values()), 1)
                self.assertGreaterEqual(min(w.values()), -1e-12)
                self.assertAlmostEqual(w["GDE"], .10)
                self.assertAlmostEqual(w["DBMF"], .10)
                self.assertAlmostEqual(w["BRK-B"], .4 * score)
                self.assertAlmostEqual(w["QQQM"] + 2 * w["QLD"], (.8 - .4 * score) * lever)

    def test_bear_needs_three_days(self):
        px = pd.Series([100.0] * 200 + [90, 90, 90, 120, 120, 120])
        self.assertEqual(list(m.confirmed_bear(px)[-6:]), [False, False, True, True, True, False])

    def test_no_look_ahead(self):
        px = fake()
        pd.testing.assert_frame_equal(m.signals(px).iloc[:-50], m.signals(px.iloc[:-50]))

    def test_account_is_consistent(self):
        px = fake()
        book, trades = m.simulate(px, px.index[1900])
        self.assertTrue(np.allclose(book[m.HOLD].sum(axis=1), 1))
        self.assertEqual(trades[0]["date"], book.index[1])
        self.assertTrue(any(t["reason"] == "月初检查" for t in trades))

    def test_zero_berkshire_never_holds_it(self):
        px = fake()
        book, _ = m.simulate(px, px.index[1900], brk_max=0.0)
        self.assertEqual(book["BRK-B"].abs().max(), 0)

    def test_bad_data_stops(self):
        px = fake()
        px.iloc[2000, px.columns.get_loc("GDE")] = np.nan
        with self.assertRaises(ValueError):
            m.simulate(px, px.index[1900])
        with self.assertRaises(ValueError):
            m.simulate(fake(1000), fake(1000).index[900])

    def test_frozen_backtest(self):
        rows = history()
        self.assertEqual((rows[0][0], rows[-1][0]), ("2000-09-01", "2026-12-24"))
        self.assertEqual([r[0] for r in rows], sorted({r[0] for r in rows}))
        self.assertAlmostEqual(rows[-1][1], 50.94, 1)
        self.assertAlmostEqual(rows[-1][2], 38.01, 1)
        for r in rows:
            self.assertAlmostEqual(sum(r[7:13]), 1, 2)


if __name__ == "__main__":
    unittest.main()
