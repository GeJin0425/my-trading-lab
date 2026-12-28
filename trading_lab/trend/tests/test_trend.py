"""规则、记账、冻结回测和收盘记录的检查。运行：python3 -m unittest discover -s tests"""

import copy
import json
import math
import random
import unittest
from datetime import datetime
from pathlib import Path
from statistics import stdev

from trend import strategy as S
from trend import update as U

ROOT = Path(__file__).resolve().parents[1]


class Frozen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.market = S.load()
        cls.result = S.replay(cls.market, False)
        cls.days = cls.result["days"]

    def test_backtest_matches_the_published_numbers(self):
        self.assertEqual((self.days[0]["day"], self.days[-1]["day"]), ("2012-01-04", U.BASE))
        self.assertAlmostEqual(self.days[-1]["nav"], 11.353143266767, 9)
        self.assertEqual(len(self.result["trades"]), 154)
        nav, peak, worst = [d["nav"] for d in self.days], 0, 0
        for x in nav:
            peak = max(peak, x)
            worst = min(worst, x / peak - 1)
        self.assertAlmostEqual(worst, -0.2715, 4)
        old = S.replay(self.market, False, early=False)
        self.assertAlmostEqual(old["days"][-1]["nav"], 9.315961881945, 9)
        self.assertEqual(len(old["trades"]), 145)

    def test_weights_add_up_and_respect_limits(self):
        for d in self.days:
            self.assertAlmostEqual(math.fsum(d["weights"]), 1, 12)
            self.assertGreaterEqual(min(d["weights"]), -1e-12)
            if d["day"] <= S.STAR_FROM:
                self.assertEqual(d["weights"][1], 0)
        for t in self.result["trades"]:
            self.assertLessEqual(t["after"][3], S.BOND_CAP + 1e-12)
            self.assertLess(t["signal"], t["exec"])
            self.assertAlmostEqual(t["after"][0] if t["signal"] >= S.STAR_FROM else 0, t["after"][1])

    def test_past_does_not_change_when_later_data_is_removed(self):
        for cut in ("2015-06-15", "2019-04-30", "2024-09-20"):
            n = self.market.dates.index(cut) + 1
            short = S.Market(**{k: v[:n] for k, v in vars(self.market).items()})
            ended = self.market.dates[n][:7] != cut[:7]
            again = S.replay(short, ended)["days"]
            for x, y in zip(again, self.days):
                self.assertEqual((x["day"], x["nav"], x["weights"]), (y["day"], y["nav"], y["weights"]))

    def test_nav_follows_from_weights_prices_and_fees(self):
        m, by_exec = self.market, {t["exec"]: t for t in self.result["trades"]}
        series = [m.growth, m.star, m.dividend, m.bond, m.money]
        for x, y in zip(self.days, self.days[1:]):
            grown = 1.0
            for w, s in zip(x["weights"], series):
                if w:
                    grown += w * (s[y["i"]] / s[x["i"]] - 1)
            t = by_exec.get(y["day"])
            fee = S.FEE * t["turnover"] if t else 0
            self.assertAlmostEqual(y["nav"], x["nav"] * grown * (1 - fee), 10)

    def test_both_early_rules_in_september_2024(self):
        early = [(t["signal"], t["exec"], t["why"][0], round(sum(t["after"][:2]), 3))
                 for t in self.result["trades"] if "2024-09-20" <= t["signal"] <= "2024-09-30"]
        self.assertEqual([x[:3] for x in early], [
            ("2024-09-26", "2024-09-27", "急涨，提前定仓"),
            ("2024-09-27", "2024-09-30", "刚站满三条线，提前定仓"),
            ("2024-09-30", "2024-10-08", "月底定仓"),
        ])
        self.assertTrue(0.40 < early[0][3] < 0.42 and 0.33 < early[1][3] < 0.35)

    def test_early_orders_only_come_from_the_two_rules(self):
        m, surge = self.market, self.result["surge"]
        for p in self.result["plans"]:
            i = m.dates.index(p["signal"])
            if p["why"].startswith("急涨"):
                self.assertTrue(surge[i]["on"] and not surge[i - 1]["on"])
            elif p["why"].startswith("刚站满"):
                self.assertTrue(all(S.lines_above(m, i)) and not all(S.lines_above(m, i - 1)))
            else:
                self.assertNotEqual(m.dates[i][:7], m.dates[i + 1][:7])

    def test_month_plan_uses_plain_statistics(self):
        i = self.market.dates.index("2025-06-30")
        plan = S.month_plan(self.market, i)
        a, b = S.changes(self.market.growth, i, 120), S.changes(self.market.dividend, i, 120)
        self.assertAlmostEqual(plan["base"], stdev(b) / (stdev(a) + stdev(b)), 12)
        g = plan["base"] * sum(plan["above"]) / 3
        mixed = [g * x + (1 - g) * y for x, y in zip(a[-60:], b[-60:])]
        self.assertAlmostEqual(plan["vol"], stdev(mixed) * math.sqrt(244), 12)
        self.assertAlmostEqual(plan["k"], min(1, 0.18 / plan["vol"]), 12)

    def test_small_changes_are_skipped(self):
        targets = [(sum(t["after"][:2]), t["after"][2]) for t in self.result["trades"]]
        for x, y in zip(targets, targets[1:]):
            self.assertGreaterEqual(max(abs(p - q) for p, q in zip(x, y)), S.BAND - 1e-12)


class SurgeRule(unittest.TestCase):
    def prices(self, *tail):
        flat = [100 * (1.01 if k % 2 else 1) for k in range(140)]
        return flat + [100 * x for x in tail]

    def test_starts_above_three_times_normal_and_ends_at_the_origin(self):
        need = S.surge_signal(self.prices())[-1]["need"]
        self.assertAlmostEqual(need, 3 * 0.00999 * math.sqrt(5), 3)
        self.assertFalse(S.surge_signal(self.prices(1 + need * 0.9))[-1]["on"])
        self.assertTrue(S.surge_signal(self.prices(1.09))[-1]["on"])
        self.assertTrue(S.surge_signal(self.prices(1.09, 1.03))[-1]["on"])
        self.assertFalse(S.surge_signal(self.prices(1.09, 0.99))[-1]["on"])
        self.assertFalse(S.surge_signal(self.prices(1.09, 0.99, 1.03))[-1]["on"])

    def test_expires_after_sixty_sessions(self):
        rows = S.surge_signal(self.prices(*[1.09] * 80))
        on = [i for i, r in enumerate(rows) if r["on"]]
        last_jump = max(i for i, r in enumerate(rows) if r["gain"] and r["gain"] > r["need"])
        self.assertEqual((on[0], on[-1]), (140, last_jump + S.SURGE_HOLD))


class DividendRule(unittest.TestCase):
    def step(self, state, price, dev, rsi=50, sold=None, peak=None):
        return S.dividend_step(state, sold, peak, price, dev, rsi)[0]

    def test_buy_and_sell_lines(self):
        self.assertEqual(self.step(S.OUT, 1, -0.025), S.OUT)
        self.assertEqual(self.step(S.OUT, 1, -0.0251), S.HOLD)
        self.assertEqual(self.step(S.OUT, 1, 0.03, rsi=30), S.OUT)
        self.assertEqual(self.step(S.OUT, 1, 0.03, rsi=29.9), S.HOLD)
        self.assertEqual(self.step(S.HOLD, 1, 0.0599), S.HOLD)
        self.assertEqual(self.step(S.HOLD, 1, 0.06), S.OUT)

    def test_admit_a_wrong_sale_then_trail(self):
        self.assertEqual(self.step(S.OUT, 1.0999, 0.1, sold=1), S.OUT)
        self.assertEqual(self.step(S.OUT, 1.1, 0.1, sold=1), S.REBOUGHT)
        self.assertEqual(self.step(S.REBOUGHT, 1.8, 0.3, sold=1, peak=2), S.REBOUGHT)
        self.assertEqual(self.step(S.REBOUGHT, 1.79, 0.3, sold=1, peak=2), S.OUT)
        self.assertEqual(self.step(S.REBOUGHT, 1.79, -0.03, sold=1, peak=2), S.HOLD)

    def test_dividends_do_not_look_like_losses(self):
        m = S.Market()
        m.add("2026-01-05", 1, 1, 1, 3.0, 0, 1, 1)
        m.add("2026-01-06", 1, 1, 1, 2.9, 0.1, 1, 1)
        m.add("2026-01-07", 1, 1, 1, 2.9, 0, 1, 1)
        self.assertAlmostEqual(m.red[1], m.red[0])
        self.assertAlmostEqual(m.red[2], m.red[1])


class Closes(unittest.TestCase):
    def setUp(self):
        base = U.anchor()
        self.rows = {base["day"]: base}
        rng, before = random.Random(5), base
        for day in U.sessions("2026-12-28", "2027-01-08"):
            move = 1 + rng.uniform(-0.01, 0.01)
            before = dict(
                day=day, origin="cnindex",
                indices={c: round(v * move, 4) for c, v in before["indices"].items()},
                funds={c: [round(v[1] * move, 3), round(v[1] * move, 3), 0.0]
                       for c, v in before["funds"].items()},
            )
            self.rows[day] = before
        self.records = [r for d, r in self.rows.items() if d != base["day"]]

    def feeds(self, last="cnindex"):
        def indices(start, end):
            days = U.sessions(start, end)
            origin = {d: "cnindex" for d in days}
            origin[days[-1]] = last
            return {d: dict(self.rows[d]["indices"]) for d in days}, origin

        def funds(start, end):
            return {d: {c: tuple(v) for c, v in self.rows[d]["funds"].items()}
                    for d in U.sessions(start, end)}

        return dict(indices=indices, funds=funds)

    def test_append_and_upgrade_a_provisional_close(self):
        first = U.refresh([], "2026-12-29", **self.feeds("tencent"))
        self.assertEqual([r["origin"] for r in first], ["cnindex", "tencent"])
        later = U.refresh(first, "2026-12-30", **self.feeds())
        self.assertEqual([r["origin"] for r in later], ["cnindex"] * 3)

    def test_refuse_changed_missing_or_absurd_data(self):
        good = U.refresh([], "2026-12-29", **self.feeds())
        changed = copy.deepcopy(good)
        changed[-1]["funds"]["510880"][1] += 0.001
        with self.assertRaises(ValueError):
            U.refresh(changed, "2026-12-30", **self.feeds())
        with self.assertRaises(ValueError):
            U.validate(good[1:], "2026-12-29")
        bad = copy.deepcopy(good)
        bad[-1]["indices"]["399606"] *= 2
        with self.assertRaises(ValueError):
            U.validate(bad, "2026-12-29")

    def test_month_end_order_waits_for_the_next_session(self):
        now = datetime(2027, 1, 8, 20, tzinfo=U.CN)
        until = [r for r in self.records if r["day"] <= "2026-12-31"]
        data = U.payload(until, now, U.CR18 / "public/data.js")
        self.assertTrue(data["live"]["monthEnd"])
        self.assertEqual(data["live"]["next"], "2027-01-04")
        self.assertEqual(data["months"][-1]["signal"], "2026-12-31")
        self.assertFalse(any(t["exec"] > "2026-12-31" for t in data["trades"]))
        more = U.payload(self.records, now, U.CR18 / "public/data.js")
        n = len(data["days"])
        self.assertEqual([d[:3] + d[4:] for d in more["days"][:n]],
                         [d[:3] + d[4:] for d in data["days"]])
        self.assertEqual(more["live"]["cr18"], U.BASE)

    def test_an_unfinished_session_is_refused(self):
        with self.assertRaises(ValueError):
            U.payload(self.records, datetime(2027, 1, 8, 14, tzinfo=U.CN), U.CR18 / "public/data.js")


class Site(unittest.TestCase):
    def test_published_data_starts_with_the_frozen_backtest(self):
        data = U.script(ROOT / "public/data.js", "const DATA=")
        days = S.replay(S.load(), False)["days"]
        old = S.replay(S.load(), False, early=False)["days"]
        for row, d, before in zip(data["days"], days, old):
            self.assertEqual(row[0], d["day"])
            self.assertAlmostEqual(row[17], before["nav"], 5)
            self.assertAlmostEqual(row[1], d["nav"], 5)
            self.assertEqual(len(row), 21)
        self.assertEqual(set(data), {"days", "months", "trades", "live"})
        self.assertGreaterEqual(data["days"][-1][0], U.BASE)

    def test_both_benchmarks_match_their_own_index(self):
        rows = {r[0]: r for r in U.script(ROOT / "public/data.js", "const DATA=")["days"]}
        m, broad = S.load(), U.csi300()
        self.assertEqual(list(broad), [d for d in m.dates if d >= S.START])
        level = dict(zip(m.dates, m.dividend))
        for day in ("2015-06-12", "2018-12-28", U.BASE):
            self.assertAlmostEqual(rows[day][2], level[day] / level[S.START], 5)
            self.assertAlmostEqual(rows[day][16], broad[day] / broad[S.START], 5)

    def test_page_only_loads_its_own_files(self):
        page = (ROOT / "public/index.html").read_text(encoding="utf-8")
        for name in ("data.js", "charts.js", "views.js", "app.js", "style.css", "mark.svg"):
            self.assertIn(f'"{name}"', page)
            self.assertTrue((ROOT / "public" / name).is_file())
        for path in (ROOT / "public").iterdir():
            if path.name not in ("data.js", "mark.svg"):
                self.assertNotIn("http", path.read_text(encoding="utf-8"), path.name)

    def test_archived_closes_are_valid(self):
        records = json.loads((ROOT / "records.json").read_text(encoding="utf-8"))
        U.validate(records, records[-1]["day"] if records else U.BASE)


if __name__ == "__main__":
    unittest.main()
