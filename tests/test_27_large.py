"""Adversarial tests of strict projected compact rows and independent controls."""
import csv
import io
import unittest
from unittest.mock import patch

from benchmarks.v060 import challenge as dialect
from benchmarks.v070 import challenge as report
from rebatecheck import changes, inputs
from benchmarks.v0100 import history, study


def result(raw, mapping, other, other_mapping, **kw):
    try:
        return changes.changed_csv_keys(raw, mapping, other, other_mapping, **kw)
    except ValueError as exc:
        return str(exc)


class Large(unittest.TestCase):
    def test_archived_audit(self):
        self.assertIn("Verified audit", history.run("-m", "benchmarks.v090"))

    def test_controls_and_mapped_dialects(self):
        for i in range(12):
            a, ma, b, mb, truth = dialect.dialect("development-27/tests/" + str(i), 96, cosmetic=i%3==0)
            ca, cb = dialect.controls(a, ma), dialect.controls(b, mb)
            self.assertEqual(report.oracle(a, ma, b, mb), truth)
            self.assertEqual(result(a, ma, b, mb, reference_controls=ca, controls=cb), truth)
            with patch.object(inputs, "_native", None):
                self.assertEqual(result(a, ma, b, mb, reference_controls=ca, controls=cb), truth)

    def test_duplicate_and_error_precedence(self):
        a, ma, b, mb, _ = dialect.dialect("development-27/duplicates", 96)
        for table in inputs.FIELDS:
            rows = list(csv.reader(io.StringIO(b[table].decode("utf-8-sig"), newline="")))
            rows = [row for row in rows if row]
            out = io.StringIO(newline="")
            csv.writer(out).writerows(rows + [rows[1]])
            invalid = dict(b, **{table: out.getvalue().encode()})
            actual = result(a, ma, invalid, mb)
            self.assertIn("repeated identifier", actual)
            with patch.object(inputs, "_native", None):
                self.assertEqual(result(a, ma, invalid, mb), actual)
            corrupt = dict(a, claims=a["claims"] + b"\xff")
            self.assertIn("must be UTF-8", result(corrupt, ma, invalid, mb))

    def test_compact_control_mismatch(self):
        a, ma, b, mb, _ = report.storm("development-27/controls", 96)
        ca = dialect.controls(a, ma)
        cb = dialect.controls(b, mb)
        for control in (ca, cb):
            control["claims"]["usd"] = "0.00"
            actual = result(a, ma, b, mb, reference_controls=ca, controls=cb)
            self.assertIn("amount control expected", actual)
            with patch.object(inputs, "_native", None):
                self.assertEqual(result(a, ma, b, mb, reference_controls=ca, controls=cb), actual)

    def test_empty_claims(self):
        a, ma, b, mb, _ = report.storm("development-27/empty", 96)
        empty = dict(b, claims=b["claims"].splitlines()[0]+b"\n")
        actual = result(a, ma, empty, mb)
        self.assertIn("at least one claim", actual)
        with patch.object(inputs, "_native", None):
            self.assertEqual(result(a, ma, empty, mb), actual)

    def test_custom_field_limit_and_quoted_fallback(self):
        a, ma, b, mb, _ = dialect.dialect("development-27/limit", 96)
        original = csv.field_size_limit()
        try:
            csv.field_size_limit(22)
            actual = result(a, ma, b, mb)
            with patch.object(inputs, "_native", None):
                self.assertEqual(result(a, ma, b, mb), actual)
        finally:
            csv.field_size_limit(original)

    def test_raw_money_and_documented_order(self):
        a, ma, b, mb, _ = report.storm("development-27/amounts", 96)
        for raw in ("0000000000001.0", "9999999999999.99", "1", "0", "1.000", '1"2', "1２"):
            rows=list(csv.reader(io.StringIO(b["claims"].decode("utf-8-sig"), newline="")))
            col=rows[0].index("requested_usd")
            rows[1][col]=raw
            out=io.StringIO(newline="")
            csv.writer(out,quoting=csv.QUOTE_ALL).writerows(rows)
            candidate=dict(b,claims=out.getvalue().encode("utf-8"))
            actual=result(a,ma,candidate,mb)
            with patch.object(inputs,"_native",None):
                self.assertEqual(result(a,ma,candidate,mb),actual)

    def test_study_order(self):
        for name in study.METHODS:
            self.assertEqual(sorted(sum(study.order(i)[pos]==name for i in range(15))
                                    for pos in range(4)), [3,4,4,4])
        self.assertEqual(study.paired([90]*15,[100]*15)["time"],"win")
