import json
import math
import unittest

import pandas as pd

from gr50 import live, strategy as S


def replay():
    rows, market = S.load(), S.china.load()
    live.cr.extend(market, [r for r in json.loads((live.TREND / "records.json").read_text()) if r["day"] <= S.BASE])
    sleeve = S.china_sleeve(market, rows, False)
    return rows, {x["day"]: x for x in sleeve["days"]}


ROWS, SLEEVE = replay()


class Rules(unittest.TestCase):
    def test_lever(self):
        self.assertAlmostEqual(S.lever(.36, 0, False), 1)
        self.assertAlmostEqual(S.lever(.10, -1, False), 2)
        self.assertAlmostEqual(S.lever(.36, .5, False), .85)
        self.assertAlmostEqual(S.lever(.36, 3, True), .35)

    def test_split(self):
        for x, goal in ((.5, (.125, .125, .75)), (1, (.25, .25, .5)), (1.5, (.375, .125, .5)), (2, (.5, 0, .5))):
            for a, b in zip(S.split(x), goal):
                self.assertAlmostEqual(a, b)

    def test_growth_scale(self):
        self.assertEqual([S.growth_scale(x) for x in (-1, 0, .5, 1, 2)], [1.5, 1.5, .75, 0, 0])

    def test_reason(self):
        a = dict(vol=.2, spread=.1, bear=False)
        self.assertEqual(S.reason(dict(vol=.36, spread=.1, bear=True), a), "QQQ 跌破 200 日线，QQQ 波动升到 36%")
        self.assertEqual(S.reason(a, a), "仓位随涨跌偏离")


class Ledger(unittest.TestCase):
    def test_frozen_backtest(self):
        out, trades = S.simulate({d: r for d, r in ROWS.items() if d <= S.BASE},
                                 {d: x for d, x in SLEEVE.items() if d <= S.BASE}, S.START)
        self.assertAlmostEqual(out[-1]["nav"], live.FROZEN[0], 6)
        self.assertEqual(len(trades), live.FROZEN[1])
        for x in out:
            self.assertAlmostEqual(math.fsum(x["w"]), 1)

    def test_only_trades_outside_band(self):
        out, trades = S.simulate(ROWS, SLEEVE, S.START)
        for t in trades:
            self.assertGreater(max(abs(a - b) for a, b in zip(t["before"], t["after"])), S.BAND)

    def test_cash_start_buys_next_day(self):
        out, trades = S.simulate(ROWS, SLEEVE, "2026-10-30", cash_start=True)
        self.assertEqual((out[0]["nav"], out[0]["invested"]), (1, False))
        self.assertEqual(trades[0]["why"], "按目标建仓")
        self.assertAlmostEqual(out[1]["nav"], 1 - S.FEE)

    def test_china_rules_unchanged_without_scale(self):
        market = S.china.load()
        a = S.china.replay(market, False)["days"][-1]["nav"]
        b = S.china.replay(market, False, growth_scale=lambda day: 1.0)["days"][-1]["nav"]
        self.assertEqual(a, b)


class Value(unittest.TestCase):
    def setUp(self):
        self.market = S.china.load()
        self.rows = {d: r for d, r in ROWS.items() if d <= self.market.dates[-1]}
        self.swapped = S.with_value(self.market, self.rows)

    def test_only_dividend_changes(self):
        a, b = self.market, self.swapped
        self.assertEqual((a.red, a.raw, a.growth, a.bond), (b.red, b.raw, b.growth, b.bond))
        self.assertNotEqual(a.dividend, b.dividend)
        self.assertEqual(S.china.load().dividend, a.dividend)

    def test_follows_the_index(self):
        i, j = (self.market.dates.index(d) for d in ("2020-01-02", "2026-12-25"))
        want = self.rows["2026-12-25"]["val"] / self.rows["2020-01-02"]["val"]
        self.assertAlmostEqual(self.swapped.dividend[j] / self.swapped.dividend[i], want)

    def test_timing_still_reads_510880(self):
        self.assertEqual([x["state"] for x in S.china_sleeve(self.market, self.rows, False)["signal"]],
                         [x["state"] for x in S.china.replay(self.market, False)["signal"]])


class Feed(unittest.TestCase):
    def test_uses_only_previous_us_close(self):
        idx = pd.to_datetime(["2026-12-24", "2026-12-28", "2026-12-29"])
        sig = pd.DataFrame(dict(vol=[.3, .2, .1], spread=[.7, .6, .5], bear=[True, True, False], spx=[100, 110, 121.]), idx)
        old, live.closes = live.closes, lambda code, start, adjust="": {S.BASE: 10., "2026-12-29": 11.}
        try:
            rows = S.load()
            base = dict(rows[S.BASE])
            live.extend(rows, sig, [dict(day="2026-12-29", indices=dict(H00300=1.))])
        finally:
            live.closes = old
        new = rows["2026-12-29"]
        self.assertEqual((new["vol"], new["spread"], new["bear"]), (.2, .6, True))
        self.assertAlmostEqual(new["nq"], base["nq"] * 1.1)
        self.assertAlmostEqual(new["val"], base["val"] * 1.1)
        self.assertAlmostEqual(new["spx"], base["spx"] * 1.1)

    def test_missing_us_bar_is_filled_from_the_quote(self):
        px = pd.DataFrame(dict(QQQ=[680.], SPY=[740.]), pd.to_datetime(["2026-12-24"]))
        at = lambda text: pd.Timestamp(text, tz="America/New_York")  # noqa: E731
        quote = lambda text, spy=738.: dict(QQQ=(at(text), 678.), SPY=(at(text), spy))  # noqa: E731
        done = live.complete(px, quote("2026-12-28 16:00"), at("2026-12-28 20:00"))
        self.assertEqual((str(done.index[-1].date()), done["QQQ"].iloc[-1], done["SPY"].iloc[-1]), ("2026-12-28", 678, 738))
        self.assertEqual(len(live.complete(px, quote("2026-12-28 11:00"), at("2026-12-28 11:00"))), 1)
        self.assertEqual(len(live.complete(px, quote("2026-12-24 13:00"), at("2026-12-27 12:00"))), 1)
        with self.assertRaises(SystemExit):
            live.complete(px, quote("2026-12-28 16:00", 74.), at("2026-12-28 20:00"))

    def test_published_curve_is_daily(self):
        text = (S.ROOT / "public" / "data.js").read_text(encoding="utf-8")
        shown = [r[0] for r in json.loads(text[len("window.GR50="):-2])["days"]]
        self.assertEqual([d for d in shown if d <= S.BASE], [d for d in SLEEVE if S.START <= d <= S.BASE])

    def test_value_benchmark_is_buy_and_hold(self):
        text = (S.ROOT / "public" / "data.js").read_text(encoding="utf-8")
        shown = {r[0]: r for r in json.loads(text[len("window.GR50="):-2])["days"]}
        for day in (S.START, "2020-01-02", S.BASE):
            self.assertAlmostEqual(shown[day][2], ROWS[day]["val"] / ROWS[S.START]["val"], 4)

    def test_position(self):
        inner, goal, held = (0, 0, .5, .2, .3), (.25, .25, .5), dict(w=(.2, .2, .6))
        for act, first, dividend in ((True, .25, .25), (False, .2, .3)):
            w = live.position(held, goal, inner, act)
            self.assertAlmostEqual(w[0], first)
            self.assertAlmostEqual(w[4], dividend)
            self.assertAlmostEqual(sum(w), 1)

    def test_live_etfs(self):
        self.assertEqual((live.CODES["纳指"], live.CODES["标普"], live.CODES["价值100"]), ("sz159632", "sh513650", "sz159263"))
        self.assertEqual(tuple(live.CODES), S.ASSETS)

    def test_drawdown(self):
        self.assertEqual(live.drawdown([1, 2, 1, 3]), [0, 0, -.5, 0])


if __name__ == "__main__":
    unittest.main()
