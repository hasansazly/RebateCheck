"""Independent export totals must prevent a misleading clean report."""
import copy
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.protocol import raw_files
from rebatecheck.engine import reconcile
from rebatecheck.inputs import parse
from rebatecheck.reports import export
from tests.test_03_inputs import base, sample
from tests import test_06_cli
from tests.webclient import LocalSession

cli_call = test_06_cli.CLI.call

EXPECTED = {"claims": {"rows": 5, "usd": "3300.00"},
            "responses": {"rows": 5, "usd": "2350.00"},
            "postings": {"rows": 3, "usd": "2150.00"}}


class Controls(unittest.TestCase):
    def test_matching_independent_totals(self):
        normal = reconcile(parse(sample()))
        checked = reconcile(parse(sample(), controls=EXPECTED))
        self.assertEqual(checked.pop("controls"), EXPECTED)
        self.assertEqual(checked, normal)
        self.assertEqual(json.loads(Path("examples/controls.json").read_text()), EXPECTED)

    def test_balanced_omission_or_substitution(self):
        batch = parse(raw_files(base()))
        self.assertEqual(reconcile(batch)["result"], "NO_DIFFERENCE_FOUND")
        for item in ({"rows": 2, "usd": "2.00"}, {"rows": 1, "usd": "2.01"}):
            with self.assertRaisesRegex(ValueError, "claims.csv.*control"):
                parse(raw_files(base()), controls={name: item for name in EXPECTED})

    def test_invalid_control_shapes_and_values(self):
        for bad in [[], {}, {"rows": 5}, {"rows": True, "usd": "3300.00"},
                    {"rows": 5.0, "usd": "3300.00"}, {"rows": 5, "usd": 3300.0},
                    {"rows": 5, "usd": "3.3e3"}, {"rows": 5, "usd": "3300.000"},
                    {"rows": 5, "usd": "3300.00", "ignored": False}]:
            with self.subTest(value=bad), self.assertRaises(ValueError):
                parse(sample(), controls={**EXPECTED, "claims": bad})
        for bad in ([], {}, {**EXPECTED, "extra": 1}):
            with self.assertRaises(ValueError):
                parse(sample(), controls=bad)

    def test_header_only_and_large_control(self):
        data = base()
        data["responses"] = data["postings"] = []
        data["claims"] = [["S","B","1",str(i),"X","9999999999999.99"] for i in range(3)]
        totals = {name: {"rows": 0, "usd": "0.00"} for name in data}
        totals["claims"] = {"rows": 3, "usd": "29999999999999.97"}
        parsed = parse(raw_files(data), controls=totals)
        totals["claims"]["rows"] = 0
        self.assertEqual(reconcile(parsed)["controls"]["claims"]["rows"], 3)

    def test_cli_and_exports(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "control.json"
            wrong = copy.deepcopy(EXPECTED)
            wrong["postings"]["usd"] = "2150.01"
            path.write_text(json.dumps(wrong))
            code, out, err = cli_call(self, sample(), "--controls", str(path))
            self.assertEqual((code, out), (2, ""))
            self.assertIn("postings.csv", json.loads(err)["reason"])
            path.write_text(json.dumps(EXPECTED))
            code, out, err = cli_call(self, sample(), "--controls", str(path))
            self.assertEqual((code, err), (1, ""))
            report = json.loads(out)
            self.assertEqual(report["controls"], EXPECTED)
            self.assertIn(b"Control totals matched", export(report, "html"))
            self.assertTrue(all(json.loads(r["controls"]) == EXPECTED for r in
                                csv.DictReader(io.StringIO(export(report, "csv").decode()))))


class WebControls(LocalSession):
    def test_controls_require_success_and_reset(self):
        self.assertIn(b'name="controls"', self.home)
        mapping = self.upload(sample(), controls=json.dumps(EXPECTED).encode())
        page = self.form("/review", mapping)
        self.assertIn(b"Control totals matched", page)
        self.assertEqual(json.loads(self.download(page, "review.json"))["controls"], EXPECTED)
        home = self.form("/reset", page)
        self.assertIsNone(self.server.state.controls)
        self.assertNotIn(b"Control totals matched", self.form("/demo", home))

    def test_wrong_or_empty_control_blocks_review(self):
        wrong = {**EXPECTED, "responses": {"rows": 4, "usd": "2350.00"}}
        mapping = self.upload(sample(), controls=json.dumps(wrong).encode())
        failure = self.form("/review", mapping, 422)
        self.assertIn(b"responses.csv", failure)
        self.assertIsNone(self.server.state.report)
        self.assertNotIn(b"/download/", failure)
        home = self.form("/reset", failure)
        self.upload(sample(), page=home, controls=b"", expected=422)
