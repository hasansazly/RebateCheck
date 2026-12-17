import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from benchmarks.compare import compare, parse_predictions, read
from benchmarks.run import keys
from rebatecheck.engine import reconcile
from rebatecheck.inputs import parse
from tests.test_03_inputs import sample

BASE=Path(__file__).resolve().parents[1]/'examples/comparison'


class Comparison(unittest.TestCase):
    def setUp(self):
        self.manifest,self.truth,self.a,self.b=[
            read(BASE/(name+'.json')) for name in ('manifest','truth','current','challenger')]

    def test_reference(self):
        report=compare(self.manifest,self.truth,self.a,self.b)
        self.assertEqual(report['completed_batches'],2)
        self.assertEqual(report['current']['all']['tp'],2)
        self.assertEqual(report['current']['all']['fn'],1)
        self.assertEqual(report['current']['all']['fp'],1)
        self.assertAlmostEqual(report['current']['all']['f1'],2/3)
        self.assertEqual(report['challenger']['all']['f1'],1)
        self.assertEqual(report['challenger']['memo']['tp'],1)
        self.assertEqual(report['challenger']['claim']['tp'],2)
        self.assertEqual(report['current']['minutes_total'],40)
        self.assertEqual(report['challenger']['minutes_total'],20)
        self.assertEqual(keys(reconcile(parse(sample()))),parse_predictions(self.manifest,self.b)['example'])

    def test_incomplete_or_extra(self):
        for x in ({'example':self.a['example']},{**self.a,'rogue':{}},{}):
            with self.assertRaises(ValueError):
                compare(self.manifest,self.truth,self.a,x)

    def test_bad_key_or_time(self):
        for key in ([],['claim','M1'],['memo','M1','N','X','Y'],['memo','M1',34,'1'],
                   ['unknown','bad'],['claim','M1','NE','001','02']):
            wrong=copy.deepcopy(self.b)
            wrong['example']['findings'].append(key)
            with self.assertRaises(ValueError):
                compare(self.manifest,self.truth,self.a,wrong)
        for bad in [-1,float('inf'),True,'negative']:
            wrong=copy.deepcopy(self.b)
            wrong['clean']['minutes']=bad
            with self.assertRaises(ValueError):
                compare(self.manifest,self.truth,self.a,wrong)
        with self.assertRaises(ValueError):
            compare(self.manifest+['example'],self.truth,self.a,self.b)

    def test_cli(self):
        result=subprocess.run([sys.executable,'-m','benchmarks.compare',*[str(BASE/(n+'.json')) for n in
                               ('manifest','truth','current','challenger')]],capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['completed_batches'],2)
