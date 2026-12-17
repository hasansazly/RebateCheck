"""Optimization may change execution order, never the meaning of a report."""
import json
import unittest
from unittest.mock import patch

from benchmarks import protocol
from benchmarks.v010 import engine as previous, inputs as previous_inputs
from rebatecheck import engine, inputs
from tests.test_03_inputs import base, sample


class Equivalent(unittest.TestCase):
    def assert_equivalent(self, raw, policy=None, mapping=None):
        old = previous_inputs.parse(raw, mapping)
        new = inputs.parse(raw, mapping)
        self.assertEqual((old.rows, old.hashes, old.mapping), (new.rows, new.hashes, new.mapping))
        self.assertEqual(json.dumps(previous.reconcile(old, policy)),
                         json.dumps(engine.reconcile(new, policy)))

    def test_development_reports(self):
        for i, (data, _) in enumerate(protocol.cases("equivalence-v020", 100)):
            with self.subTest(batch=i):
                raw = protocol.raw_files(data)
                self.assert_equivalent(raw, protocol.APPROVALS)
                self.assert_equivalent(raw)

    def test_mixed_events_and_order(self):
        data = base()
        for status in ("REJECTED", "HOLD", "ISSUED"):
            data["responses"].append(["S","A","1","01","Y",status,status,
                                      "M" if status == "ISSUED" else "",
                                      "1" if status == "ISSUED" else "0","routine"])
        data["responses"].append(["S","A","1","00","Y","E2","ISSUED","M","1","routine"])
        data["claims"].append(["S","A","1","02","Y","1"])
        self.assert_equivalent(protocol.raw_files(data), {"S":["routine"]})

    def test_reordered_mapped_csv_preserves_evidence(self):
        raw = sample()
        raw["claims"] = ("\ufeff" + "\n".join(
            "extra," + ",".join(reversed(line.split(","))) for line in
            raw["claims"].decode().splitlines())).encode()
        self.assert_equivalent(raw, mapping=inputs.default_mapping(inputs.headers(raw)))

    def test_field_boundaries_and_formatting(self):
        for value in [" X","X ","\x00","X\x7f","A\u0080","\u200b","\u00a0X","X\t",
                      "বাংলা","X"*1024, "Y"*1025, '","', "A B", "01", ""]:
            data = base()
            data["claims"][0][4] = value
            raw = protocol.raw_files(data)
            try:
                previous_inputs.parse(raw)
            except ValueError as err:
                with self.assertRaises(ValueError) as actual:
                    inputs.parse(raw)
                self.assertEqual(str(err), str(actual.exception))
            else:
                self.assert_equivalent(raw)

    def test_one_read_per_table(self):
        with patch.object(inputs, "reader", wraps=inputs.reader) as reader:
            inputs.parse(sample())
        self.assertEqual(reader.call_count, 3)

    def test_no_balanced_evidence_construction(self):
        data, _ = next(protocol.cases("all-balanced", 1))
        batch = inputs.parse(protocol.raw_files(data))
        with patch.object(engine, "finding", wraps=engine.finding) as detail:
            engine.reconcile(batch, protocol.APPROVALS)
        detail.assert_not_called()

    def test_validation_cache_never_bypasses_field_rules(self):
        for table, pos in (("postings", 2), ("claims", 4), ("responses", 5)):
            data = base()
            data[table][0][pos] = ""
            with self.assertRaises(ValueError):
                inputs.parse(protocol.raw_files(data))
        data = base()
        data["claims"][0][4] = data["postings"][0][-1] = "not-money"
        with self.assertRaisesRegex(ValueError, "postings.csv"):
            inputs.parse(protocol.raw_files(data))
        data = base()
        data["claims"] = [["S","A","C",str(i),"SKU","1"] for i in range(4200)]
        data["claims"][-1][4] = " invalid"
        with self.assertRaisesRegex(ValueError, "record 4200"):
            inputs.parse(protocol.raw_files(data))
