import csv
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from cr18.funds import CODES, DATA, export, reconstruct, verify


class FundAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = reconstruct(DATA / "etf")

    def test_all_market_observations(self):
        errors = verify(self.levels, DATA / "market.csv")
        self.assertEqual(len(self.levels), 1310)
        self.assertEqual(set(errors), set(CODES))
        self.assertEqual(set(self.levels["2021-08-02"].values()), {Decimal(1)})
        for code in CODES:
            with self.subTest(code=code):
                self.assertLess(max(errors[code]), Decimal("1e-11"))

    def test_reinvestment_dates_and_prices(self):
        cases = [
            ("511260", "2026-12-21", "2026-12-22", 134.905 * (1 + 2.0381 / 134.859) / 136.784),
            ("510880", "2026-01-20", "2026-01-21", (3.057 + .143) / 3.217),
            ("511880", "2025-12-30", "2025-12-31", (100.075 + 1.1553) / 101.192),
            ("511360", "2025-12-30", "2025-12-31", 112.835 / 112.800),
        ]
        for code, before, after, expected in cases:
            with self.subTest(code=code):
                ratio = self.levels[after][code] / self.levels[before][code]
                self.assertAlmostEqual(float(ratio), expected, places=13)

    def test_missing_or_inconsistent_observations_fail(self):
        damaged = self.levels.copy()
        damaged.pop("2026-12-22")
        with self.assertRaisesRegex(ValueError, "交易日不一致"):
            verify(damaged, DATA / "market.csv")
        damaged = self.levels.copy()
        damaged["2026-12-22"] = dict.fromkeys(CODES, Decimal(1))
        with self.assertRaisesRegex(ValueError, "2026-12-22"):
            verify(damaged, DATA / "market.csv")

    def test_export_is_separate_from_inputs(self):
        with self.assertRaisesRegex(ValueError, "导出位置"):
            export(self.levels, DATA / "etf" / "invalid_output.csv")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "total_returns.csv"
            export(self.levels, path)
            with path.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([r["交易日"] for r in rows], list(self.levels))
            self.assertEqual(Decimal(rows[0]["511260"]), 1)


if __name__ == "__main__":
    unittest.main()
