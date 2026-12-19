import hashlib
import unittest
from unittest.mock import patch

from benchmarks.v090 import study as s
from benchmarks.v040.challenge import mixed
from rebatecheck import changes, inputs


class Engines(unittest.TestCase):
    def test_previous_archive(self):
        archive = s.ROOT / "benchmarks/archive/RebateCheck-0.8.1.zip"
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),
                         "19fdf470a07f834f92b3790fee67b4e9aaacb8d997bbe5af6c76ddfff589f268")

    def test_mapped_and_cosmetic(self):
        for clean in (True, False):
            case = mixed("dev-26", 48, cosmetic=clean, wide=True)
            self.assertEqual(bool(case[4]), not clean)
            self.assertEqual(s.describe(case)["changes"], len(case[4]))
            with patch.object(inputs, "_native", None):
                self.assertEqual(changes.changed_csv_keys(*case[:4]), case[4])

    def test_order(self):
        orders = [s.order(i) for i in range(15)]
        for name in s.METHODS:
            for pos in range(3):
                self.assertEqual(sum(row[pos] == name for row in orders), 5)

    def test_latency_rule(self):
        reference = [100] * 15
        for x, result in (([90]*12 + [150]*3, "win"), ([90]*11 + [100]*4, "unclear"),
                          ([91]*15, "unclear"), ([120]*15, "loss")):
            self.assertEqual(s.paired(x, reference)["time"], result)
        self.assertEqual(s.paired(reference, reference)["ties"], 15)

    def test_memory_rule(self):
        for a,b,r in [(0,1023,"unclear"), (9000,10000,"unclear"),
                      (9216,10240,"win"), (10240,9216,"loss"), (0,0,"unclear")]:
            self.assertEqual(s.memory(a,b),r)

    def test_evidence(self):
        from benchmarks.v0100 import history
        self.assertIn("Verified audit", history.run("-m", "benchmarks.v090"))

    def test_corrupted_output_rejected(self):
        case = list(mixed("dev-corrupt", 48))
        case[4] = set()
        with self.assertRaisesRegex(ValueError, "Decimal oracle"):
            s.describe(case)

    def test_incomplete_measurement_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing rounds"):
            s.paired([1]*14, [2]*15)
        with self.assertRaisesRegex(ValueError, "order"):
            s.summarize({"rounds": [], "probes": []})
