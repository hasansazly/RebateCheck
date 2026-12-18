"""Differential release acceptance contract."""
import unittest
from unittest.mock import patch
from benchmarks.v060 import challenge as c, grammar, history
from rebatecheck import inputs,changes,engine

def check(test,old,pair,with_controls):
    a,ma,b,mb,truth=pair
    ca,cb=(c.controls(a,ma),c.controls(b,mb)) if with_controls else (None,None)
    prior,old_changes,old_engine=old
    expected_a=prior.parse(a,ma,controls=ca)
    expected_b=prior.parse(b,mb,controls=cb)
    expected=old_engine.reconcile(expected_b,{"A":["Routine"]},reference=expected_a)
    for backend in (inputs._native,None):
        with patch.object(inputs,"_native",backend):
            x=inputs.parse(a,ma,controls=ca)
            y=inputs.parse(b,mb,controls=cb)
            test.assertEqual(vars(x),vars(expected_a))
            test.assertEqual(vars(y),vars(expected_b))
            test.assertEqual(engine.reconcile(y,{"A":["Routine"]},reference=x),expected)
            test.assertEqual(changes.changed_csv_keys(a,ma,b,mb,reference_controls=ca,controls=cb),truth)
            test.assertEqual(c.oracle(a,ma,b,mb),truth)

class Streaming(unittest.TestCase):
    def test_tokenizer_grammar(self):
        r=grammar.check(c.DEV)
        self.assertGreater(r["cases"],20000)

    def test_dialect_and_controls(self):
        with history.modules() as old:
            for i in range(20):
                check(self,old,c.dialect(c.DEV+str(i),72,cosmetic=i%5==0),i%2==0)

    def test_near_limit(self):
        with history.modules() as old:
            check(self,old,c.profiles(c.DEV,"near_limit"),True)

    def test_invalid_diagnostic_order(self):
        a,ma,_,_,_=c.dialect(c.DEV,64)
        with history.modules() as (old,_,__):
            for name,raw,mapping,controls in c.invalid(c.DEV):
                with self.subTest(name=name):
                    with self.assertRaises(ValueError) as ref: old.parse(raw,mapping,controls=controls)
                    with self.assertRaises(ValueError) as actual: inputs.parse(raw,mapping,controls=controls)
                    self.assertEqual(str(actual.exception),str(ref.exception))
                    with self.assertRaises(ValueError) as actual:
                        changes.changed_csv_keys(a,ma,raw,mapping,controls=controls)
                    self.assertEqual(str(actual.exception),str(ref.exception))
