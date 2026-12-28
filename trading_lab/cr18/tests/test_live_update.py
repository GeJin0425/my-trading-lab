"""Offline trading calendar, replay, failure, and month-boundary integration tests."""

import copy
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from cr18.portfolio import read
from live.calendar_cn import CN, decode_month, following, latest, sessions
from live.update import BASE, anchor, calculate, extend, refresh, serialize, validate

FIRST = "2026-12-28"
END = "2026-12-31"
NEXT = "2027-01-04"
AFTER = datetime(2027, 1, 4, 19, tzinfo=CN)


def fake(days):
    """Synthetic inputs for tests only. No network or writes to the archive."""
    rows = []
    for stamp in days:
        r = anchor()
        r["day"] = stamp
        r["indices"]["399606"] += 100
        if stamp == END:
            r["widths"] = dict(CY=[19, 99], HL=[77, 100])
        rows.append(r)
    return rows


def inject(rows):
    ix = {r["day"]: r["indices"] for r in rows}
    origins = {r["day"]: r["origin"] for r in rows}
    etfs = {r["day"]: r["funds"] for r in rows}
    widths = {r["day"]: r["widths"] for r in rows if r["widths"]}
    return (lambda *_: (ix, origins)), (lambda *_: etfs), (lambda d: widths[d])


class Calendar(unittest.TestCase):
    def test_cutoff_and_holidays(self):
        self.assertEqual(latest(datetime(2026, 12, 28, 6, 59, tzinfo=timezone.utc)), BASE)
        self.assertEqual(latest(datetime(2026, 12, 28, 7, tzinfo=timezone.utc)), FIRST)
        self.assertEqual(latest(datetime(2026, 12, 29, 0, 30, tzinfo=CN)), FIRST)
        self.assertEqual(latest(datetime(2027, 1, 4, 14, 59, tzinfo=CN)), END)
        self.assertEqual(following("2026-09-30"), "2026-10-08")
        self.assertEqual(following(END), NEXT)
        self.assertEqual(following("2027-02-04"), "2027-02-15")
        self.assertEqual(sessions(BASE, FIRST), [BASE, FIRST])
        with self.assertRaises(ValueError):
            latest(datetime(2026, 12, 28))

    def test_calendar_cannot_invent_closed_days(self):
        days = sessions("2027-01-01", "2027-01-31")
        rows = [
            {"jyrq": f"2027-01-{i:02d}", "jybz": str(int(f"2027-01-{i:02d}" in days))}
            for i in range(1, 32)
        ]
        self.assertEqual(len(decode_month(2027, 1, {"data": rows})), len(days))
        for broken in ([], rows[:-1], rows + rows[:1], [dict(r, jybz="0") for r in rows]):
            with self.assertRaises(ValueError):
                decode_month(2027, 1, {"data": broken})


class Daily(unittest.TestCase):
    def test_catch_up_no_duplicate_and_sunday(self):
        days = sessions(FIRST, NEXT)
        rows = fake(days)
        actual = refresh([], NEXT, *inject([anchor(), *rows]))
        self.assertEqual(actual, rows)
        self.assertEqual(refresh(actual, NEXT, *inject([rows[-1]])), rows)
        self.assertEqual(serialize(actual), serialize(json.loads(serialize(actual))))
        with self.assertRaises(ValueError):
            validate(rows, "2027-01-03")

    def test_provisional_overlap_and_stop_on_conflict(self):
        new = fake([FIRST])[0]
        new["origin"] = "tencent"
        old = refresh([], FIRST, *inject([anchor(), new]))
        official = copy.deepcopy(new)
        official["origin"] = "cnindex"
        official["indices"]["399606"] += 0.0041
        result = refresh(old, FIRST, *inject([anchor(), official]))
        self.assertEqual(result, [official])
        official["indices"]["399606"] += 0.010
        with self.assertRaises(ValueError):
            refresh(old, FIRST, *inject([anchor(), official]))
        self.assertEqual(old, [new])

    def test_block_bad_coverage_and_quotes(self):
        with self.assertRaises(ValueError):
            refresh([], END, *inject([anchor(), *fake([FIRST, END])]))
        corrupt = anchor()
        corrupt["funds"]["511880"][2] = 0.1
        with self.assertRaises(ValueError):
            refresh([], FIRST, *inject([corrupt, *fake([FIRST])]))
        for key, value in (
            ("widths", {"CY": [0, 100]}),
            ("origin", "stale"),
            ("funds", {}),
            ("indices", {}),
        ):
            with self.assertRaises(ValueError):
                validate([dict(fake([FIRST])[0], **{key: value})], FIRST)
        rows = fake(sessions(FIRST, END))
        rows[-1]["widths"] = None
        with self.assertRaises(ValueError):
            validate(rows, END)
        for value in (-1, 0, float("nan"), float("inf")):
            bad = fake([FIRST])
            bad[0]["indices"]["399606"] = value
            with self.assertRaises(ValueError):
                validate(bad, FIRST)

    def test_reinvestment_and_forward_adjustment(self):
        rows = fake([FIRST])
        rows[0]["funds"]["511260"] = [132.0, 133.0, 2.0]
        rows[0]["funds"]["511880"] = [99.0, 100.0, 1.0]
        rows[0]["funds"]["510880"] = [3.2, 3.32, 0.15]
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            extend(root, rows)
            prev, current = read(root / "market.csv")[-2:]
            original = anchor()["funds"]
            for code, price, payout, reinvest in [
                ("511260", 133.0, 2.0, 132.0),
                ("511880", 100.0, 1.0, 100.0),
                ("510880", 3.32, 0.15, 3.32),
            ]:
                self.assertAlmostEqual(
                    float(current[code]) / float(prev[code]),
                    (1 + payout / reinvest) * price / original[code][1],
                    places=11,
                )
            self.assertEqual(read(root / "signals/dividend_etf.csv")[-1]["每份分红"], "0.15")

    def test_month_end_and_dividend_switch_execute_together(self):
        rows = fake(sessions(FIRST, NEXT))
        # Force a dividend entry on the last close, before the New Year holiday.
        for row in rows[-2:]:
            row["funds"]["510880"] = [3.0, 2.95, 0.0]
        end = calculate(rows[:-1], AFTER)
        following_day = calculate(rows, AFTER)
        signal, actual = end["live"], following_day["days"][-1]
        self.assertEqual(signal["next"], NEXT)
        self.assertEqual(signal["pending"]["signal"], END)
        self.assertTrue(signal["changed"])
        self.assertEqual(signal["nextState"], 1)
        self.assertEqual(end["days"][-1][12], 0)
        self.assertEqual(len(end["months"]), 65)
        self.assertEqual(following_day["days"][:-1], end["days"])
        self.assertEqual(len(following_day["months"]), 66)
        self.assertEqual(following_day["months"][-1]["exec"], NEXT)
        self.assertEqual(following_day["months"][-1]["side"], signal["pending"]["side"])
        self.assertEqual(actual[12], 1)
        self.assertAlmostEqual(actual[5], signal["pending"]["budget"], places=7)
        self.assertAlmostEqual(actual[3] + actual[4], signal["pending"]["growth"], places=7)
        self.assertAlmostEqual(actual[17], actual[16] * 0.001)
        self.assertIsNotNone(actual[18])
        self.assertIsNone(following_day["live"]["pending"])

    def test_no_action_and_no_look_ahead(self):
        rows = fake([FIRST])
        with self.assertRaises(ValueError):
            calculate(rows, datetime(2026, 12, 28, 14, tzinfo=CN))
        result = calculate(rows, AFTER)
        self.assertEqual(result["days"][-1][0], FIRST)
        self.assertEqual(result["days"][-1][16:19], [0.0, 0.0, None])
        self.assertEqual(len(result["days"]), 1311)
        self.assertIsNone(result["preview"])
        self.assertFalse(result["live"]["changed"])
        self.assertEqual(result["live"]["next"], "2026-12-29")


if __name__ == "__main__":
    unittest.main()
