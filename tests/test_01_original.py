import hashlib
from pathlib import Path
import json
import subprocess
import sys
import unittest

OLD = Path(__file__).resolve().parents[1] / 'benchmarks/original'


class Historical(unittest.TestCase):
    def run_old(self, *argv):
        return subprocess.run([sys.executable, '-B', *argv], cwd=OLD,
                              capture_output=True, text=True, timeout=30)

    def test_checksum(self):
        for record in (OLD/'SHA256SUMS').read_text().splitlines():
            expected, file = record.split('  ',1)
            self.assertEqual(expected, hashlib.sha256((OLD/file).read_bytes()).hexdigest())

    def test_seven_original_tests(self):
        p = self.run_old('-m','unittest','test_reconcile')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('Ran 7 tests', p.stderr)

    def test_original_benchmark(self):
        p = self.run_old('benchmark.py')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout,(OLD/'benchmark_results.txt').read_text())
        self.assertEqual(len(p.stdout.splitlines()), 29)
        for score, line in zip((6,11,16),p.stdout.splitlines()[1:4]):
            self.assertIn(f'{score}/16 reviews found, 0/8 clean',line)

    def test_original_sample(self):
        p = self.run_old('reconcile.py','example')
        self.assertEqual(p.returncode,1,p.stderr)
        self.assertEqual(json.loads(p.stdout),json.loads((OLD/'example_report.json').read_text()))
