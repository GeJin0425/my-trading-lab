import json
import re
import unittest
from unittest.mock import patch

from cr18.funds import CODES
from live.funds import fetch_funds


def _fund_html(code, events):
    rows = (
        "".join(
            f"<tr><td>{record[:4]}年</td><td>{record}</td><td>{ex}</td>"
            f"<td>每10份派现金{amount}元</td><td>{pay}</td></tr>"
            for record, ex, amount, pay in events
        )
        or "<tr><td colspan='5'>暂无分红信息!</td></tr>"
    )
    return (
        f"<title>ETF({code})基金分红送配</title><table><thead><tr>"
        "<th>权益登记日</th><th>除息日</th><th>每10份分红</th>"
        f"</tr></thead><tbody>{rows}</tbody></table>"
    )


def _hfq(code, events):
    rows = [
        {"d": day, "f": "1", "s": "1.0", "u": amount}
        for day, amount in events + [("1900-01-01", "0")]
    ]
    return f"var sh{code}hfq=" + json.dumps({"total": len(rows), "data": rows}) + "; /* */"


class LiveFundTests(unittest.TestCase):
    def setUp(self):
        self.bars = {
            c: [
                ["2026-12-24", 101, 101, 101, 101, 10],
                ["2026-12-25", 101, 101, 101, 101, 10],
                ["2026-12-28", 101, 101, 101, 101, 10],
            ]
            for c in CODES
        }
        self.funds = {c: _fund_html(c, []) for c in CODES}
        self.hfq = {c: _hfq(c, []) for c in CODES}
        self.quote = {}
        self.bar_type = "day"
        self.funds["511880"] = _fund_html(
            "511880",
            [
                ("2026-12-28", "2026-12-29", "10.5620", "2027-01-04"),
                ("2025-12-30", "2025-12-30", "11.5530", "2026-01-07"),
            ],
        )
        self.hfq["511880"] = _hfq("511880", [("2025-12-31", "33.2674"), ("2024-12-31", "32.1121")])
        mock = patch("live.funds._get", side_effect=self.source)
        mock.start()
        self.addCleanup(mock.stop)

    def source(self, url):
        code = re.search(r"(?:sh|fhsp_)(51\d{4})", url)[1]
        if "eastmoney" in url:
            return self.funds[code]
        if "hfq.js" in url:
            return self.hfq[code]
        if "fqkline" in url:
            symbol = "sh" + code
            return json.dumps(
                {
                    "code": 0,
                    "data": {
                        symbol: {
                            self.bar_type: self.bars[code],
                            "qt": {symbol: self.quote.get(code)},
                        }
                    },
                }
            )
        raise AssertionError(url)

    def test_inclusive_weekend_and_announced_future_payment(self):
        prices = fetch_funds("2026-12-25", "2026-12-28")
        self.assertEqual(list(prices), ["2026-12-25", "2026-12-28"])
        self.assertEqual(list(prices["2026-12-28"]), list(CODES))
        self.assertEqual(prices["2026-12-28"]["511880"], (101, 101, 0))

    def test_registration_is_not_exchange_adjustment(self):
        # 登记日也是基金除息日，场内调整在下一交易日，恰好是所查起点。
        self.funds["511880"] = _fund_html(
            "511880", [("2026-12-25", "2026-12-25", "10.5620", "2027-01-04")]
        )
        self.hfq["511880"] = _hfq("511880", [("2026-12-28", "34.3236"), ("2025-12-31", "33.2674")])
        self.quote["511880"] = (
            ["1", "", "511880", 101, 99.944, 101] + [""] * 24 + ["20261228161451"]
        )
        actual = fetch_funds("2026-12-28", "2026-12-28")
        self.assertEqual(actual["2026-12-28"]["511880"], (101, 101, 1.0562))

    def test_announced_cash_needs_confirmation_on_next_exchange_day(self):
        for rows in self.bars.values():
            rows.append(["2026-12-29", 100, 100, 100, 100, 10])
        with self.assertRaisesRegex(ValueError, "除息有差异"):
            fetch_funds("2026-12-28", "2026-12-29")
        self.hfq["511880"] = _hfq("511880", [("2026-12-29", "34.3236"), ("2025-12-31", "33.2674")])
        prices = fetch_funds("2026-12-28", "2026-12-29")
        self.assertEqual(prices["2026-12-28"]["511880"][2], 0)
        self.assertEqual(prices["2026-12-29"]["511880"][2], 1.0562)

    def test_bond_uses_fund_ex_date_and_per_share_cash(self):
        self.funds["511260"] = _fund_html(
            "511260", [("2026-12-25", "2026-12-25", "20.3810", "2026-12-28")]
        )
        self.hfq["511260"] = _hfq("511260", [("2026-12-25", "7.4455"), ("2026-09-18", "5.4074")])
        p = fetch_funds("2026-12-25", "2026-12-28")
        self.assertEqual(p["2026-12-25"]["511260"][2], 2.0381)
        self.assertEqual(p["2026-12-28"]["511260"][2], 0)
        self.hfq["511260"] = _hfq("511260", [("2026-09-18", "5.4074")])
        with self.assertRaisesRegex(ValueError, "除息有差异"):
            fetch_funds("2026-12-25", "2026-12-28")

    def test_no_dividend_must_be_explicit_and_consistent(self):
        self.hfq["510880"] = _hfq("510880", [("2026-12-28", "0.143")])
        with self.assertRaisesRegex(ValueError, "除息有差异"):
            fetch_funds("2026-12-25", "2026-12-28")
        self.funds["510880"] = _fund_html("510880", []).replace("暂无分红信息!", "服务暂不可用")
        with self.assertRaisesRegex(ValueError, "无法解析"):
            fetch_funds("2026-12-25", "2026-12-28")

    def test_reject_adjusted_only_stale_and_missing_bars(self):
        self.bar_type = "qfqday"
        with self.assertRaisesRegex(ValueError, "未复权"):
            fetch_funds("2026-12-25", "2026-12-28")
        self.bar_type = "day"
        self.bars["511360"].pop()
        with self.assertRaisesRegex(ValueError, "端点"):
            fetch_funds("2026-12-25", "2026-12-28")

    def test_mismatched_previous_close_and_intraday_quote(self):
        qt = ["1", "", "511880", 101, 100, 101] + [""] * 24 + ["20261228161451"]
        self.quote["511880"] = qt
        with self.assertRaisesRegex(ValueError, "前收盘不符"):
            fetch_funds("2026-12-25", "2026-12-28")
        qt[30] = "20261228145200"
        with self.assertRaisesRegex(ValueError, "尚未收盘"):
            fetch_funds("2026-12-25", "2026-12-28")


if __name__ == "__main__":
    unittest.main()
