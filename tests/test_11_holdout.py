import hashlib
import json
import unittest
from benchmarks import history


class ReleaseDraw(unittest.TestCase):
    def test_identity(self):
        info=history.verify()
        self.assertEqual(len(bytes.fromhex(info["seed"])),16)
        self.assertGreaterEqual(len(info["files"]),12)
        self.assertEqual(info["files"]["benchmarks/protocol.py"],
                         '6fb63acb09dc6472196549743e8abcdce62fb3e01795662d640716d98e7c4d01')
        self.assertEqual(info["files"]["docs/PROTOCOL.md"],
                         'e99addae2fd2d096700bf84ac25cf585ced71a5bf8e43c631f93c0434edbf35e')

    def test_replay(self):
        locked=history.verify()
        result=history.replay()
        self.assertEqual(result['seed'],locked['seed'])
        self.assertEqual(result['batches'],400)
        self.assertEqual(result['clean'],80)
        self.assertTrue(result['passed'])
        self.assertEqual(result['scores']['candidate']['fn'],0)
        self.assertGreaterEqual(result['scores']['candidate']['f1'],result['scores']['configured']['f1'])
        for method,score in result['scores'].items():
            for k in ['tp','fp','fn']:
                self.assertEqual(score[k],sum(ph[method][k] for ph in result['phases'].values()))

    def test_external_record(self):
        record=json.loads((history.ROOT/'benchmarks/external-results.json').read_text())
        result=json.loads((history.ROOT/'benchmarks/results.json').read_text())
        self.assertEqual(record["seed"],result["seed"])
        self.assertEqual(record["batches"],400)
        self.assertEqual(record["scores"]["RebateCheck"],result["phases"]["memo"]["candidate"])
        self.assertEqual(set(record["scores"]),{"RebateCheck","pandas_grouped","reconcile_raw",
                                                "reconcile_grouped","csv_diff_grouped"})
        self.assertEqual(list(record['timings']),['16','256','2048','8192'])
        for n,timing in record['timings'].items():
            for name,samples in timing['samples_ns'].items():
                self.assertEqual(len(samples),9)
                self.assertEqual(round(sorted(samples)[4]/1e6,4),timing['median_ms'][name])

    def test_record_integrity(self):
        for line in (history.ROOT/'benchmarks/RESULTS.sha256').read_text().splitlines():
            sha,name=line.split('  ',1)
            self.assertEqual(hashlib.sha256((history.ROOT/name).read_bytes()).hexdigest(),sha)
