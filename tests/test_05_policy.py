import unittest
from benchmarks.protocol import raw_files,DEV,APPROVALS
from benchmarks.run import evaluate
from rebatecheck.engine import reconcile
from rebatecheck.inputs import parse,config
from tests.test_03_inputs import base


class Policy(unittest.TestCase):
    def apply(self,rows,policy):
        return reconcile(parse(raw_files(rows)),policy)

    def test_exact_and_scoped(self):
        data=base()
        data['responses'][0][-1]='approved'
        for approval,want in [({},1),({'S':['approved']},0),({'T':['approved']},1),
                              ({'S':['Approved']},1),({'S':['approved today']},1)]:
            rep=self.apply(data,approval)
            self.assertEqual(len(rep['exceptions']),want)
            self.assertEqual(len(rep['policy_sha256']),64)

    def test_only_suppress_note(self):
        data=base()
        data['responses'][0][-2:]=['1.50','okay']
        result=self.apply(data,{'S':['okay']})
        self.assertEqual([f['flags'] for f in result['exceptions']],
                         [['issued_below_request'],['posted_above_memo']])
        data['responses'].append(['S','A','1','01','X','E2','HOLD','','0','okay'])
        self.assertIn('hold',self.apply(data,{'S':['okay']})['exceptions'][0]['flags'])

    def test_mixed(self):
        data=base()
        data['responses'][0][-2:]=['1','approved']
        data['responses'].append(['S','A','1','01','X','E2','ISSUED','M','1','approved?'])
        self.assertEqual(self.apply(data,{'S':['approved']})['exceptions'][0]['flags'],['supplier_note'])

    def test_bad_policies(self):
        for config_data in [{'S':'ok'},{'S':['']},{'S':[None]},{'S':[1]}, {'S':['ok','ok']}]:
            with self.assertRaises(ValueError):
                self.apply(base(),config_data)
        with self.assertRaises(ValueError):
            config(b'{"X": [], "X": ["ok"]}')

    def test_development(self):
        report=evaluate(DEV,80)
        self.assertTrue(report['passed'])
        self.assertEqual(report['scores']['candidate'],report['scores']['configured'])
        self.assertEqual(report['scores']['candidate']['fn'],0)
