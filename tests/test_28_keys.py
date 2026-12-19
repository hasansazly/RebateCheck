"""Development-only tokenizer allocation and exactness acceptance checks."""
import csv
import io
import unittest
from unittest.mock import patch

from benchmarks.v060 import challenge as dialect
from benchmarks.v070 import challenge as report
from rebatecheck import changes, inputs


class Keys(unittest.TestCase):
    def test_bounded_reader_capacity(self):
        # The compiler-free implementation has no tokenizer allocation.
        self.assertEqual(list(inputs._tail_reader(b"a,b\r\n", 0)), [["a", "b"]])
        if inputs._native is not None:
            for n, capacity in ((0, 16), (64, 16), (1024, 16), (1025, 32),
                                (4096, 64), (131072, 2048), (200000, 2048)):
                reader = inputs._native.tokenize(b"x" * n, csv.field_size_limit(),
                                                  inputs._tail_reader)
                self.assertEqual(reader.cache_capacity, capacity)
                self.assertLessEqual(reader.cache_capacity, 2048)

    def test_cache_collision_and_eviction(self):
        # Identical first and last eight bytes and length force cache
        # equality checks, including when escaped fields occupy another slot.
        rows = [["prefix00" + str(i).zfill(4) + "suffix00",
                 'prefix00"' + str(i).zfill(4) + '"suffix00', "é"]
                for i in range(32)]
        rows += rows[::-1]
        out = io.StringIO(newline="")
        csv.writer(out, quoting=csv.QUOTE_ALL).writerows(rows)
        raw = out.getvalue().encode("utf-8")
        actual = list(inputs._tail_reader(raw, 0))
        self.assertEqual(actual, rows)
        if inputs._native is not None:
            self.assertEqual(list(inputs._native.tokenize(raw, csv.field_size_limit(),
                                                          inputs._tail_reader)), rows)

    def test_development_dialects_and_controls(self):
        for i in range(12):
            a, ma, b, mb, truth = dialect.dialect("development-28/keys/" + str(i), 96,
                                                  cosmetic=i % 3 == 0)
            self.assertEqual(report.oracle(a, ma, b, mb), truth)
            kw = {"reference_controls": dialect.controls(a, ma),
                  "controls": dialect.controls(b, mb)}
            self.assertEqual(changes.changed_csv_keys(a, ma, b, mb, **kw), truth)
            with patch.object(inputs, "_native", None):
                self.assertEqual(changes.changed_csv_keys(a, ma, b, mb, **kw), truth)
