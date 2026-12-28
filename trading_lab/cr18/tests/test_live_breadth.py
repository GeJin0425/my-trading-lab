"""No network. Exercise PCF integrity, point-in-time adjustment and archive matching."""

from datetime import date, timedelta
from unittest import TestCase, main
from unittest.mock import patch
import json
from live import breadth as width


def bars(length=201):
    first = date(2023, 1, 1)
    return [
        dict(day=(first + timedelta(days=i)).isoformat(), close="10", volume="100")
        for i in range(length)
    ]


def pcf(day="2026-11-30", fund="159915"):
    return [
        dict(
            C_STOCKCODE=str(300000 + i),
            C_EXCHANGE="102",
            C_FUNDID=fund,
            BUSI_DATE=day.replace("-", ""),
            D_TRADINGDAY=day + " 00:00:00",
        )
        for i in range(100)
    ]


def factors(*rows):
    return (
        "var sz300750hfq="
        + json.dumps(dict(total=len(rows), data=[dict(d=d, f=f) for d, f in rows]))
        + "; /* footer */"
    )


class BreadthInputs(TestCase):
    def test_historical_snapshot_has_exact_denominators(self):
        with patch.object(width, "_fetch", side_effect=AssertionError("must not need network")):
            self.assertEqual(width.counts("2026-11-30"), {"CY": (19, 100), "HL": (46, 100)})
            self.assertEqual(width.breadth("2026-11-30"), (0.19, 0.46))
        # This date used a non-PCF CY proxy in the snapshot. The live method needs both PCFs.
        with patch.object(width, "_measure", return_value=[(14, 98), (69, 100)]) as live:
            self.assertEqual(width.breadth("2026-12-25"), (0.142857143, 0.69))
            live.assert_called_once_with("2026-12-25")

    def test_pcf_exact_day_fund_exchange_and_alias(self):
        def get(rows):
            with patch.object(width, "_fetch", return_value=json.dumps(dict(status=1, data=rows))):
                return width._pcf("159915", "2026-11-30")

        rows = pcf()
        rows[0].update(C_STOCKCODE="300114")
        rows[1].update(C_EXCHANGE="106", C_STOCKCODE="834599")
        self.assertEqual(get(rows)[:2], ["sz302132", "bj920599"])
        for bad in (
            rows[1:],
            rows + [rows[0]],
            rows[:-1] + [rows[0]],
            pcf(day="2026-11-27"),
            pcf(fund="515180"),
            rows[:-1] + [dict(rows[-1], C_EXCHANGE="??")],
        ):
            with self.assertRaises(width.BreadthError):
                get(bad)

    def test_positive_volume_and_signal_close_required(self):
        rows = bars()
        day = rows[-1]["day"]
        rows[1]["volume"] = "0"
        self.assertEqual(len(width._valid_closes(rows, day)), 200)
        rows[-1]["volume"] = "0"
        self.assertEqual(width._valid_closes(rows, day), [])
        rows[-1]["volume"] = "100"
        rows[-1]["close"] = "NaN"
        with self.assertRaises(width.BreadthError):
            width._valid_closes(rows, day)
        with self.assertRaisesRegex(width.BreadthError, "行情缺失"):
            width._valid_closes(rows[:-1], day)
        with self.assertRaisesRegex(width.BreadthError, "行情缺失"):
            width._valid_closes(rows[:-2] + [rows[-1]], rows[-2]["day"])
        with self.assertRaisesRegex(width.BreadthError, "重复"):
            width._valid_closes(rows[:2] + rows[1:], day)

    def test_only_adjustments_in_force_and_strict_inequality(self):
        rows = bars()
        day = rows[-2]["day"]
        past = width._valid_closes(rows, day)
        self.assertEqual(past[-1][0], day)
        self.assertFalse(width._above(past, factors(("1900-01-01", "1")), "sz300750"))
        rows[-2]["close"] = "6"
        past = width._valid_closes(rows, day)
        js = factors((rows[-1]["day"], "8"), (day, "2"), ("1900-01-01", "1"))
        self.assertTrue(width._above(past, js, "sz300750"))
        self.assertFalse(
            width._above(past, factors((rows[-1]["day"], "8"), ("1900-01-01", "1")), "sz300750")
        )
        for bad in (
            factors((day, "2")),
            factors(("1900-01-01", 0)),
            factors((day, "1"), (day, "2")),
            js.replace("sz300750", "sh600000"),
        ):
            with self.assertRaises(width.BreadthError):
                width._above(past, bad, "sz300750")

    def test_ipo_requires_matching_start_date(self):
        rows = bars(170)
        js = factors(("1900-01-01", "1"), (rows[0]["day"], "1"))
        with patch.object(width, "_fetch", side_effect=[json.dumps(rows), js]):
            self.assertIsNone(width._stock("sz300750", rows[-1]["day"]))
        with patch.object(width, "_fetch", side_effect=[json.dumps(rows[1:]), js]):
            with self.assertRaisesRegex(width.BreadthError, "上市首日"):
                width._stock("sz300750", rows[-1]["day"])
        rows[-1]["volume"] = "0"
        with patch.object(width, "_fetch", side_effect=[json.dumps(rows)]):
            self.assertIsNone(width._stock("sz300750", rows[-1]["day"]))

    def test_one_bad_source_stops_both_funds(self):
        with patch.object(width, "_pcf", side_effect=[["a", "b"], ["a", "c"]]), patch.object(
            width, "_stock", side_effect=lambda code, day: {"a": True, "b": False}[code]
        ):
            with self.assertRaisesRegex(width.BreadthError, "核验失败 1 只"):
                width._measure("2026-11-30")
        with patch.object(width, "_pcf", side_effect=[["a", "b"], ["a", "c"]]), patch.object(
            width, "_stock", side_effect=lambda code, day: {"a": True, "b": False, "c": None}[code]
        ):
            self.assertEqual(width._measure("2026-11-30"), [(1, 2), (1, 1)])

    def test_reject_future_without_network(self):
        with patch.object(width, "_fetch", side_effect=AssertionError("unexpected network")):
            with self.assertRaises(width.BreadthError):
                width.counts("2099-12-31")


if __name__ == "__main__":
    main()
