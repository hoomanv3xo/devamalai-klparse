"""My own tests: one small .kl3 file per rule from FORMAT-SPEC.md."""
from __future__ import annotations

import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from klparse import parse_file
from klparse.checksum import kl3_checksum

GROWERS = {"G0001": "active", "G0002": "left"}


def rline(body: str) -> str:
    """Add the correct checksum to a record body."""
    return f"{body}|{kl3_checksum(body)}"


def header(date: str = "14-11-2026", unit: str = "KG") -> list[str]:
    return ["#KL3 2.1", "#CENTRE C01 TEST", f"#DATE {date}", "#SHIFT M", f"#UNIT {unit}"]


class RuleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def parse(self, lines, encoding="ascii", newline="\n"):
        path = Path(self.tmp.name) / "C01_2026-11-14_M.kl3"
        with open(path, "w", encoding=encoding, newline="") as f:
            f.write(newline.join(lines) + newline)
        return parse_file(path, GROWERS)

    def test_comma_decimals(self):
        r = self.parse(header() + [rline("R|0001|G0001|10:00|12,40|70,5|3,3|C"), "#END 0001"])
        self.assertEqual(len(r.records), 1)
        self.assertEqual(r.records[0].kg, Decimal("12.40"))
        self.assertEqual(r.records[0].flc, Decimal("70.5"))

    def test_lb_file_converted_to_kg(self):
        r = self.parse(header(unit="LB") + [rline("R|0001|G0001|10:00|100.00|70.0|3.0|C"), "#END 0001"])
        self.assertEqual(r.records[0].kg, Decimal("45.36"))

    def test_lb_range_checked_after_conversion(self):
        # 250 lb is 113.40 kg: above 120 as pounds, but inside the range as kg.
        r = self.parse(header(unit="LB") + [rline("R|0001|G0001|10:00|250.00|70.0|3.0|C"), "#END 0001"])
        self.assertEqual(len(r.records), 1)
        self.assertEqual(r.records[0].kg, Decimal("113.40"))

    def test_byte_order_mark_and_crlf(self):
        r = self.parse(header() + [rline("R|0001|G0001|10:00|10.00|70.0|3.0|C"), "#END 0001"],
                       encoding="utf-8-sig", newline="\r\n")
        self.assertEqual(r.centre_id, "C01")
        self.assertEqual(len(r.records), 1)

    def test_old_date_format(self):
        r = self.parse(header(date="2026/11/14") + [rline("R|0001|G0001|10:00|10.00|70.0|3.0|C"), "#END 0001"])
        self.assertEqual(r.date, "2026-11-14")
        self.assertEqual(r.records[0].date, "2026-11-14")

    def test_lower_case_grower_code(self):
        r = self.parse(header() + [rline("R|0001|g0001|10:00|10.00|70.0|3.0|C"), "#END 0001"])
        self.assertEqual(r.records[0].grower_code, "G0001")

    def test_cancelled_bag_moves_to_rejects(self):
        first = rline("R|0001|G0001|10:00|10.00|70.0|3.0|C")
        r = self.parse(header() + [first, "X|0001|WRONG BAG",
                                   rline("R|0002|G0001|10:05|11.00|70.0|3.0|C"), "#END 0002"])
        self.assertEqual([rec.token for rec in r.records], ["0002"])
        self.assertEqual(len(r.rejects), 1)
        self.assertEqual(r.rejects[0].reason, "cancelled")
        self.assertEqual(r.rejects[0].line_no, 6)
        self.assertEqual(r.rejects[0].raw_line, first)

    def test_duplicate_token_keeps_first(self):
        r = self.parse(header() + [rline("R|0001|G0001|10:00|10.00|70.0|3.0|C"),
                                   rline("R|0001|G0001|10:00|10.00|70.0|3.0|C"), "#END 0002"])
        self.assertEqual(len(r.records), 1)
        self.assertEqual(r.records[0].line_no, 6)
        self.assertEqual(r.rejects[0].reason, "duplicate_token")
        self.assertFalse(r.count_mismatch)

    def test_no_end_line_is_truncated(self):
        r = self.parse(header() + [rline("R|0001|G0001|10:00|10.00|70.0|3.0|C")])
        self.assertTrue(r.truncated)
        self.assertEqual(len(r.records), 1)

    def test_flc_end_points_and_seedling_limit(self):
        r = self.parse(header() + [rline("R|0001|G0001|10:00|10.00|95.0|3.0|C"),
                                   rline("R|0002|G0001|10:00|10.00|92.0|3.0|S"), "#END 0002"])
        self.assertEqual([rec.token for rec in r.records], ["0001"])
        self.assertEqual(r.rejects[0].reason, "flc_out_of_range")

    def test_changed_digit_is_bad_checksum(self):
        good = rline("R|0001|G0001|10:00|10.00|70.0|3.0|C")
        bad = good.replace("70.0", "71.0")
        r = self.parse(header() + [bad, "#END 0001"])
        self.assertEqual(r.rejects[0].reason, "bad_checksum")

    def test_inactive_grower(self):
        r = self.parse(header() + [rline("R|0001|G0002|10:00|10.00|70.0|3.0|C"), "#END 0001"])
        self.assertEqual(r.rejects[0].reason, "inactive_grower")


if __name__ == "__main__":
    unittest.main()
