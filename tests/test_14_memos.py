"""The two-export comparison must never be mistaken for a claims review."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from benchmarks import protocol
from rebatecheck import engine, inputs
from tests.test_03_inputs import base, sample


def two(raw):
    return {name: raw[name] for name in ("responses", "postings")}


def memos(data):
    return inputs.parse_memos(two(protocol.raw_files(data)))


class MemoTests(unittest.TestCase):
    def test_claims_are_out_of_scope(self):
        raw = sample()
        batch = inputs.parse_memos(two(raw))
        report = engine.check_memos(batch)
        self.assertEqual(report["scope"], "issued_vs_posted")
        self.assertEqual(report["totals_usd"], {"issued": "2350.00", "posted": "2150.00"})
        self.assertEqual(report["exceptions"], engine.reconcile(inputs.parse(raw))["exceptions"][-1:])
        self.assertEqual(report["rows"], {"responses": 5, "postings": 3})
        self.assertEqual(engine.memo_deltas(batch), {("M1", "SW", "CR02"): 20000})
        self.assertEqual(set(report["input_sha256"]), {"responses.csv", "postings.csv"})

    def test_split_and_cross_branch(self):
        data = base()
        data["responses"][0][-2] = "1.25"
        data["responses"].append(["S","A","2","02","Y","F","ISSUED","M","0.75",""])
        data["postings"] = [["S","A","M","P","1.00"], ["S","A","M","Q","1.00"]]
        self.assertEqual(engine.memo_deltas(memos(data)), {})
        data["postings"][1][1] = "B"
        data["postings"].append(["T","A","M","P","0.99"])
        batch = memos(data)
        self.assertEqual(engine.memo_deltas(batch), {
            ("S","A","M"): 100, ("S","B","M"): -100, ("T","A","M"): -99})
        findings = engine.check_memos(batch)["exceptions"]
        self.assertEqual(findings[0]["source_records"],
                         ["responses.csv record 1","responses.csv record 2","postings.csv record 1"])
        self.assertEqual([item["flags"][0] for item in findings],
                         ["posted_below_memo","no_supplier_memo","no_supplier_memo"])

    def test_exact_cents_above_signed_64_bit_total(self):
        data = base()
        data["responses"] = [["S","B","1","01","X",str(i),"ISSUED","M","9999999999999.99",""]
                             for i in range(9300)]
        data["postings"] = [["S","B","M",str(i),"9999999999999.99"] for i in range(9300)]
        data["postings"][0][-1] = "9999999999999.98"
        self.assertEqual(engine.memo_deltas(memos(data)), {("S","B","M"): 1})

    def test_one_empty_side_and_no_issued(self):
        data = base()
        data["responses"][0][6:] = ["HOLD","","0.00","check"]
        self.assertEqual(engine.memo_deltas(memos(data)), {("S","A","M"): -200})
        data["postings"] = []
        with self.assertRaisesRegex(ValueError, "No issued"):
            engine.check_memos(memos(data))
        data = base()
        data["postings"] = []
        self.assertEqual(engine.memo_deltas(memos(data)), {("S","A","M"): 200})

    def test_strict_identity_controls_and_mapping(self):
        data = base()
        data["responses"].append(data["responses"][0])
        with self.assertRaisesRegex(ValueError, "repeated"):
            memos(data)
        with self.assertRaises(ValueError):
            inputs.parse(two(sample()))
        raw = two(sample())
        raw["postings"] = raw["postings"].replace(b"posted_usd", b"Amount")
        mapping = {t: {k:k for k in inputs.FIELDS[t]} for t in raw}
        mapping["postings"]["posted_usd"] = "Amount"
        expected = {"responses":{"rows":5,"usd":"2350.00"},"postings":{"rows":3,"usd":"2150.00"}}
        self.assertEqual(engine.check_memos(inputs.parse_memos(raw, mapping, controls=expected))["controls"], expected)
        with self.assertRaisesRegex(ValueError, "control"):
            inputs.parse_memos(raw, mapping, controls={})

    def test_command_returns_scoped_json(self):
        with tempfile.TemporaryDirectory() as parent:
            folder = Path(parent)
            def call():
                return subprocess.run([sys.executable, "-m", "rebatecheck", "memos", parent],
                                      capture_output=True, timeout=10)
            for files, status in [(two(sample()), 1), (two(protocol.raw_files(base())), 0)]:
                for name, blob in files.items():
                    (folder / (name + ".csv")).write_bytes(blob)
                proc = call()
                self.assertEqual(proc.returncode, status, proc.stderr)
                report = json.loads(proc.stdout)
                self.assertEqual(report["scope"], "issued_vs_posted")
                self.assertIn("claim", report["caveat"].lower())
                self.assertEqual(bool(report["exceptions"]), bool(status))
            (folder / "responses.csv").unlink()
            proc = call()
            self.assertEqual((proc.returncode, proc.stdout), (2, b""))
            self.assertEqual(json.loads(proc.stderr)["result"], "INVALID_BATCH")
