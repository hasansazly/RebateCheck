import copy
import importlib.util
import sys
import unittest
from benchmarks import protocol as p
from rebatecheck.engine import reconcile
from rebatecheck.inputs import parse
from tests.test_01_original import OLD
from tests.test_03_inputs import sample,base


def run(data):
    return reconcile(parse(p.raw_files(data)))


class Engine(unittest.TestCase):
    def test_all_legacy_decisions(self):
        sys.path.insert(0,str(OLD))
        try:
            spec=importlib.util.spec_from_file_location('old',OLD/'benchmark.py')
            suite=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(suite)
        finally:
            sys.path.pop(0)
        outcomes=list(suite.trials())
        self.assertEqual(len(outcomes),24)
        for name,answer,rows in outcomes:
            with self.subTest(case=name):
                self.assertEqual(bool(run(dict(zip(p.HEAD,rows)))['exceptions']),answer)

    def test_sample(self):
        batch=parse(sample())
        before=copy.deepcopy(batch)
        report=reconcile(batch)
        self.assertEqual(before,batch)
        self.assertEqual(list(report['totals_usd'].values()),['3300.00','2350.00','2150.00'])
        flags=report['exceptions']
        self.assertEqual([f['flags'][0] for f in flags],['issued_below_request','hold','posting_not_found'])
        self.assertEqual(flags[0]['source_records'],['claims.csv record 2','responses.csv record 2'])
        self.assertEqual(flags[0]['left_minus_right_usd'],'200.00')
        self.assertEqual(flags[2]['key'],['M1','SW','CR02'])
        self.assertEqual(report['input_sha256'],batch.hashes)

    def test_exact_opposite(self):
        data=base()
        data['responses'][0][8]='2.01'
        self.assertEqual([x['left_minus_right_usd'] for x in run(data)['exceptions']],['-0.01','0.01'])

    def test_multiple_reasons(self):
        data=base()
        data['responses'][0][4]='B'
        data['responses'][0][8]='1.11'
        data['responses'][0][9]='check terms'
        found=run(data)['exceptions']
        self.assertEqual(set(found[0]['flags']),{'sku_mismatch','supplier_note','issued_below_request'})
        self.assertEqual(found[1]['flags'],['posted_above_memo'])

    def test_order(self):
        for data,_ in p.cases('permuted',5):
            def findings(d):
                return [(x['stage'],x['key'],x['flags'],x['left_minus_right_usd']) for x in run(d)['exceptions']]
            self.assertEqual(findings(data),findings({name:rows[::-1] for name,rows in data.items()}))
