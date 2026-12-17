import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import json
from benchmark import base, export, trials
import reconcile as rc


class ReconciliationTests(unittest.TestCase):
    def check(self, rows):
        with TemporaryDirectory() as td:
            export(td,rows)
            batch,_=rc.load_batch(td)
            return rc.reconcile(batch)

    def test_scenarios(self):
        for name,review,rows in trials():
            with self.subTest(name=name):
                self.assertEqual(bool(self.check(rows)['exceptions']),review)

    def test_repeated_ids_stop(self):
        for part in range(3):
            rows=base()
            rows[part].append(rows[part][0])
            with self.assertRaises(ValueError):
                self.check(rows)

    def test_malformed_amounts_stop(self):
        for token in ('','-1.00','-0','1,000','1.009','2e3','NaN','32 USD','1.',' 5'):
            rows=base()
            rows[0][0][-1]=token
            with self.assertRaises(ValueError):
                self.check(rows)

    def test_unknown_status_stops(self):
        rows=base()
        rows[1][0][6]='PENDING'
        with self.assertRaises(ValueError):
            self.check(rows)

    def test_issued_requires_memo(self):
        rows=base()
        rows[1][0][7]=''
        with self.assertRaises(ValueError):
            self.check(rows)

    def test_example(self):
        root=Path(__file__).parent
        batch,hashes=rc.load_batch(root/'example')
        result=rc.reconcile(batch)
        result['input_sha256']=hashes
        self.assertEqual(result,json.loads((root/'example_report.json').read_text()))
        self.assertEqual([f['flags'] for f in result['exceptions']],
                         [['issued_below_request'],['hold'],['posting_not_found']])

    def test_known_limit(self):
        # An item omitted from ALL exports cannot be discovered by comparing those files.
        self.assertFalse(self.check([p[:1] for p in base()])['exceptions'])


if __name__=='__main__':
    unittest.main()
