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

    def test_quote_unescape_across_scratch_boundary(self):
        # Length is the encoded CSV token, excluding its outer quotes.
        rows = [['é"' + 'x' * (size - 4), '00' + str(i)]
                for i, size in enumerate((255, 256, 257, 781))]
        rows.extend(rows[::-1])
        stream = io.StringIO(newline='')
        csv.writer(stream, quoting=csv.QUOTE_ALL).writerows(rows)
        raw = stream.getvalue().encode('utf-8')
        self.assertEqual(list(inputs._tail_reader(raw, 0)), rows)
        if inputs._native is not None:
            native = inputs._native.tokenize
            self.assertEqual(list(native(raw, csv.field_size_limit(), inputs._tail_reader)), rows)
            malformed = raw.replace(b'\xc3\xa9', b'\xff\xff', 1)
            with self.assertRaises(UnicodeDecodeError):
                list(native(malformed, csv.field_size_limit(), inputs._tail_reader))

    def test_projected_then_delegated_row_error_parity(self):
        hdr = b"supplier,branch,claim,line,sku,requested_usd\r\n"
        first = b'A,B,001,01,"Caf\xc3\xa9",12.34\r\n'
        second = b'A,C,001,01,SKU,12.34\r\n'
        raw = {"claims": hdr + first + second,
               "responses": b"supplier,branch,claim,line,sku,event,status,memo,issued_usd,reason\r\n",
               "postings": b"supplier,branch,memo,posting,posted_usd\r\n"}
        new = {**raw, "claims": hdr + first + b"\r\n" + second.replace(b"12.34", b"12.35")}
        self.assertEqual(changes.changed_csv_keys(raw, None, new, None),
                         {("claims", "modified", "A", "C", "001", "01")})
        for tail in (b"A,C,001\r\n", b'A,C,001,01,"unclosed,12.34\r\n',
                     first, b"A,C,001,01,SKU,12.345\r\n"):
            malformed = {**raw, "claims": hdr + first + tail}
            with patch.object(inputs, "_native", None):
                with self.assertRaises(ValueError) as pure:
                    changes.changed_csv_keys(raw, None, malformed, None)
            with self.assertRaises(ValueError) as actual:
                changes.changed_csv_keys(raw, None, malformed, None)
            self.assertEqual(str(actual.exception), str(pure.exception))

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
