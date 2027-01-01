import unittest

import numpy as np
import pandas as pd

from ur30 import strategy as m
from ur30.live import history, next_session, rates_due


def fake(n=2300, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2018-01-01", periods=n)
    vol = {"QQQ": .014, "BRK-B": .01, "GLD": .009, "IEF": .004, "BIL": .00001, "GDE": .013, "DBMF": .006}
    px = pd.DataFrame({k: 100 * np.exp(np.cumsum(rng.normal(.0003, v, n))) for k, v in vol.items()}, index=idx)
    px["QQQM"], px["GLDM"], px["VGIT"], px["SGOV"] = px["QQQ"], px["GLD"], px["IEF"], px["BIL"]
    px["QLD"] = 100 * (1 + 2 * px["QQQ"].pct_change().fillna(0)).cumprod()
    ff = pd.Series(3 + np.cumsum(rng.normal(0, .02, n)), idx)
    return px, m.align_rates(idx, ff + np.cumsum(rng.normal(0, .03, n)), ff)


def row(lever, brk, gold=True, bond=False):
    return {"lever": lever, "brk": brk, "gold_ok": gold, "bond_ok": bond}


class Rules(unittest.TestCase):
    def test_target_weights(self):
        for lever in (.3, 1, 1.7, 2):
            for brk in (0, .16, .4):
                for version, dbmf in (("1.2", .05), ("1.1", .10)):
                    w = m.target(row(lever, brk), version)
                    self.assertAlmostEqual(sum(w.values()), 1)
                    self.assertGreaterEqual(min(w.values()), -1e-12)
                    self.assertAlmostEqual(w["GDE"], .10)
                    self.assertAlmostEqual(w["DBMF"], dbmf)
                    self.assertAlmostEqual(w["BRK-B"], brk)
                    self.assertAlmostEqual(w["QQQM"] + 2 * w["QLD"], (.9 - dbmf - brk) * lever)

    def test_spare_cash_buys_berkshire(self):
        w = m.target(row(1.5, .15))
        self.assertAlmostEqual(w["QLD"], .525)
        self.assertAlmostEqual(w[m.SPARE], .175)
        self.assertEqual((w["QQQM"], w["SGOV"]), (0, 0))
        self.assertAlmostEqual(m.merged(w)["BRK-B"], .325)
        self.assertEqual(set(m.merged(w)), set(m.TICKERS))
        self.assertEqual(m.target(row(1, .15))[m.SPARE], 0)
        self.assertEqual(m.target(row(1.5, .15), "1.1")[m.SPARE], 0)

    def test_rate_rules(self):
        px, _ = fake()
        for y2, ff0, ff1, tight, cut in ((3.5, 3, 3, False, .85), (3.51, 3, 3, True, .847), (3.2, 3, 3.2, False, 1),
                                         (3, 3, 3.25, False, 1), (3, 3, 3.26, True, 1), (5, 3, 3, True, .7)):
            ff = pd.Series(np.where(np.arange(len(px)) < len(px) - 100, ff0, ff1), px.index, dtype=float)
            s = m.signals(px, m.align_rates(px.index, pd.Series(float(y2), px.index), ff)).iloc[-1]
            self.assertEqual(bool(s["tight"]), tight)
            self.assertAlmostEqual(s["cut"], cut)
            gear = .5 if s["bear"] else 1
            self.assertAlmostEqual(s["lever"], min(.36 / s["vol"], 2) * cut * gear)
            self.assertAlmostEqual(s["brk"], min(.4, .4 * s["score"] * (1.5 if tight else .5)))

    def test_fed_funds_used_one_day_late(self):
        idx = pd.bdate_range("2026-01-05", periods=4)
        r = m.align_rates(idx, pd.Series([1., 2.], idx[[0, 2]]), pd.Series([1., 2., 3., 4.], idx))
        self.assertEqual(r["y2"].tolist(), [1, 1, 2, 2])
        self.assertEqual(r["ff"].tolist()[1:], [1, 2, 3])

    def test_bear_needs_three_days(self):
        px = pd.Series([100.0] * 200 + [90, 90, 90, 120, 120, 120])
        self.assertEqual(list(m.confirmed_bear(px)[-6:]), [False, False, True, True, True, False])

    def test_no_look_ahead(self):
        px, rates = fake()
        pd.testing.assert_frame_equal(m.signals(px, rates).iloc[:-50], m.signals(px.iloc[:-50], rates.iloc[:-50]))

    def test_account_is_consistent(self):
        px, rates = fake()
        for version in m.VERSIONS:
            book, trades = m.simulate(px, m.signals(px, rates), px.index[1900], version)
            self.assertTrue(np.allclose(book[m.HOLD].sum(axis=1), 1))
            self.assertEqual(trades[0]["date"], book.index[1])
            self.assertTrue(any(t["reason"] == "月初检查" for t in trades))
            self.assertFalse(any(m.SPARE in t["moves"] for t in trades))

    def test_fill_day_prices_do_not_change_the_plan(self):
        px, rates = fake()
        start, sig = px.index[1900], m.signals(px, rates)
        day = next(t["date"] for t in m.simulate(px, sig, start)[1] if t["date"] > px.index[2000])
        hit = px.copy()
        hit.loc[day, ["QQQM", "QLD"]] *= .9
        a, b = (m.simulate(p.loc[:day], sig.loc[:day], start) for p in (px, hit))
        self.assertEqual([t["date"] for t in a[1]], [t["date"] for t in b[1]])
        # 提前一晚就能算出同一个决定
        prev = px.index[px.index.get_loc(day) - 1]
        book, _ = m.simulate(px.loc[:prev], sig.loc[:prev], start)
        plan, why = m.decide(book.iloc[-1], sig.loc[prev], m.target(sig.loc[prev]), day.month != prev.month)
        self.assertEqual(why, a[1][-1]["reason"])
        self.assertAlmostEqual(sum(plan.values()), 1)
        for s, v in m.merged(plan).items():
            self.assertAlmostEqual(v, a[0].iloc[-1][s] + (a[0].iloc[-1][m.SPARE] if s == "BRK-B" else 0), 2)

    def test_next_session_and_rate_days(self):
        for day, then in (("2026-12-31", "2027-01-04"), ("2027-03-25", "2027-03-29"), ("2026-11-25", "2026-11-27"),
                          ("2027-12-31", "2028-01-03"), ("2027-07-02", "2027-07-06"), ("2026-12-24", "2026-12-28")):
            self.assertEqual(str(next_session(pd.Timestamp(day)).date()), then)
        self.assertEqual([rates_due(pd.Timestamp(d)) for d in ("2026-10-12", "2026-11-11", "2026-12-31")], [False, False, True])

    def test_switch_keeps_earlier_positions(self):
        px, rates = fake()
        sig, start, day = m.signals(px, rates), px.index[1900], px.index[2100]
        new, trades = m.simulate(px, sig, start, switch=str(day.date()))
        old, before = m.simulate(px, sig, start, m.PRIOR)
        pd.testing.assert_frame_equal(new.loc[:day], old.loc[:day])
        self.assertFalse(np.allclose(new.iloc[-1], old.iloc[-1]))
        self.assertEqual([t for t in trades if t["date"] <= day], [t for t in before if t["date"] <= day])

    def test_bad_data_stops(self):
        px, rates = fake()
        sig = m.signals(px, rates)
        px.iloc[2000, px.columns.get_loc("GDE")] = np.nan
        with self.assertRaises(ValueError):
            m.simulate(px, sig, px.index[1900])
        px, rates = fake(1000)
        with self.assertRaises(ValueError):
            m.simulate(px, m.signals(px, rates), px.index[900])

    def test_frozen_backtest(self):
        rows = history()
        self.assertEqual((rows[0][0], rows[-1][0]), ("1993-01-04", "2026-12-24"))
        self.assertEqual([r[0] for r in rows], sorted({r[0] for r in rows}))
        self.assertEqual(len(rows), 8554)
        # 1993 年的部分是后来接上的，2000-09 以后的收益必须和原来公布的一样
        join = next(r for r in rows if r[0] == "2000-09-01")
        self.assertAlmostEqual(rows[-1][1] / join[1], 106.517, 3)
        self.assertAlmostEqual(rows[-1][2] / join[2], 7.89518, 4)
        self.assertAlmostEqual(rows[-1][4] / join[4], 76.5537, 3)
        self.assertAlmostEqual(join[1], 7.606, 2)
        for r in rows:
            self.assertEqual(len(r), 13)
            self.assertAlmostEqual(sum(r[5:11]), 1, 2)


if __name__ == "__main__":
    unittest.main()
