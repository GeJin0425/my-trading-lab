"""Offline contract fixtures for the three CR18 index feeds."""

import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from live import indices


THU, FRI, MON = "2026-12-24", "2026-12-25", "2026-12-28"
LEVELS = {
    "399006": (2238.0433, 2189.3339, 2194.40),
    "399606": (2503.1069, 2448.6285, 2454.30),
    "000922": (5561.79, 5581.91, 5600.04),
    "H00922": (12152.73, 12203.80, 12243.44),
    "000688CNY01": (1305.29, 1275.91, 1252.60),
    "H00300": (5928.32, 5888.24, 5883.89),
}


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.bars = {k: list(zip((THU, FRI, MON), v)) for k, v in LEVELS.items()}
        self.qq = {
            k: [[d, "9999", f"{v:.2f}"] for d, v in self.bars[k][1:]] for k in indices.CHINEXT
        }
        self.uses = []
        mocked = patch.object(indices, "_get", side_effect=self.feed)
        mocked.start()
        self.addCleanup(mocked.stop)

    def feed(self, url, referer):
        query = parse_qs(urlsplit(url).query)
        if url.startswith(indices.QQ_URL):
            symbol, freq, start, end, count, adj = query["param"][0].split(",")
            self.assertEqual((freq, start, end, adj), ("day", FRI, MON, ""))
            self.uses.append(symbol)
            return {"code": 0, "data": {symbol: {"day": self.qq[symbol[2:]]}}}
        code = query["indexCode"][0]
        start, end = query["startDate"][0], query["endDate"][0]
        if url.startswith(indices.CN_URL):
            self.assertEqual(query["frequency"], ["day"])
            rows = [[d, 9999, v] for d, v in reversed(self.bars[code]) if start <= d <= end]
            return {
                "code": 200,
                "total": len(rows),
                "data": {
                    "indexCode": code,
                    "item": ["timestamp", "current", "close"],
                    "data": rows,
                },
            }
        self.assertTrue(url.startswith(indices.CSI_URL))
        rows = [
            {"tradeDate": d.replace("-", ""), "indexCode": code, "close": v}
            for d, v in self.bars[code]
            if start <= d.replace("-", "") <= end
        ]
        return {"code": "200", "success": True, "data": rows}

    def test_official_range(self):
        rows, sources = indices.fetch_with_sources(THU, FRI)
        self.assertEqual(list(rows), [THU, FRI])
        self.assertEqual(sources, {THU: "cnindex", FRI: "cnindex"})
        self.assertEqual(rows[FRI], {k: v[1] for k, v in LEVELS.items()})
        self.assertEqual(indices.fetch_indices(FRI, FRI), {FRI: rows[FRI]})
        self.assertFalse(self.uses)

    def test_last_day_only(self):
        for code in indices.CHINEXT:
            self.bars[code].pop()
        rows, sources = indices.fetch_with_sources(THU, MON)
        self.assertCountEqual(self.uses, ["sz399006", "sz399606"])
        self.assertEqual(sources, {THU: "cnindex", FRI: "cnindex", MON: "tencent"})
        self.assertEqual(rows[MON], {k: v[2] for k, v in LEVELS.items()})
        self.assertEqual(rows[FRI]["399606"], 2448.6285)
        self.assertEqual(indices.fetch_indices(MON, MON), {MON: rows[MON]})

    def test_only_missing_code_is_provisional(self):
        self.bars["399606"].pop()
        self.bars["399006"][-1] = (MON, 2194.4011)
        rows, sources = indices.fetch_with_sources(FRI, MON)
        self.assertEqual(self.uses, ["sz399606"])
        self.assertEqual(rows[MON]["399006"], 2194.4011)
        self.assertEqual(sources[MON], "tencent")

    def test_bad_prior_or_stale_tencent(self):
        self.bars["399606"].pop()
        self.qq["399606"][0][2] = "2448.62"
        with self.assertRaises(ValueError):
            indices.fetch_indices(FRI, MON)
        self.qq["399606"][0][2] = "2448.63"
        self.qq["399606"].pop()
        with self.assertRaises(ValueError):
            indices.fetch_indices(FRI, MON)

    def test_no_imputation(self):
        for code in LEVELS:
            with self.subTest(code=code):
                self.bars[code].pop(1)
                with self.assertRaises(ValueError):
                    indices.fetch_indices(THU, MON)
                self.bars[code].insert(1, (FRI, LEVELS[code][1]))
        self.bars["000688CNY01"].pop()
        with self.assertRaises(ValueError):
            indices.fetch_indices(THU, MON)
        self.assertFalse(self.uses)

    def test_duplicate_or_invalid_close(self):
        for code in ("399606", "H00300"):
            self.bars[code].append(self.bars[code][0])
            with self.assertRaises(ValueError):
                indices.fetch_indices(THU, MON)
            self.bars[code].pop()
            for bad in (None, "", True, 0, -1, "nan", "inf", LEVELS[code][2] * 100):
                with self.subTest(code=code, close=bad):
                    self.bars[code][-1] = (MON, bad)
                    with self.assertRaises(ValueError):
                        indices.fetch_indices(THU, MON)
            self.bars[code][-1] = (MON, LEVELS[code][2])

    def test_non_trading_or_reversed_range(self):
        for start, end in ((FRI, THU), (THU, "2026-12-26"), ("2026-12-27", MON)):
            with self.assertRaises(ValueError):
                indices.fetch_indices(start, end)
