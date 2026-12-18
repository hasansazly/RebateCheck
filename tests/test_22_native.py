"""Development differential cases: both backends must behave exactly like 0.4."""
import csv
import io
import json
import random
import unittest
from unittest.mock import patch
from benchmarks.v050 import challenge as c, history
from rebatecheck import inputs, changes, engine

def check_pair(test, old, pair):
    a,ma,b,mb,truth=pair
    test.assertEqual(c.oracle(a,ma,b,mb),truth)
    prior,old_changes,old_engine=old
    before,after=prior.parse(a,ma),prior.parse(b,mb)
    expected=json.dumps(old_engine.reconcile(after,{"A":["Routine"]},reference=before))
    for fallback in (False,True):
        with patch.object(inputs,"_native",None if fallback else inputs._native):
            x,y=inputs.parse(a,ma),inputs.parse(b,mb)
            test.assertEqual(json.dumps(vars(x)),json.dumps(vars(before)))
            test.assertEqual(json.dumps(vars(y)),json.dumps(vars(after)))
            test.assertEqual(changes.changed_keys(x,y),truth)
            test.assertEqual(changes.changed_csv_keys(a,ma,b,mb),truth)
            test.assertEqual(json.dumps(engine.reconcile(y,{"A":["Routine"]},reference=x)),expected)

class NativeStress(unittest.TestCase):
    def test_adversarial_pairs(self):
        with history.modules() as old:
            for i in range(20):
                check_pair(self,old,c.adversarial(c.DEV+str(i),96,cosmetic=i%5==0,wide=i%2==0))

    def test_maximum_hostile(self):
        with history.modules() as old:
            check_pair(self,old,c.profiles(c.DEV,"hostile"))

    def test_invalid_exact_diagnostics(self):
        with history.modules() as (old,_,__):
            valid,vm,_,_,_=c.adversarial(c.DEV,64)
            for name,raw,mapping,controls in c.invalid(c.DEV):
                with self.subTest(name=name):
                    with self.assertRaises(ValueError) as ref:
                        old.parse(raw,mapping,controls=controls)
                    for fallback in (False,True):
                        with patch.object(inputs,"_native",None if fallback else inputs._native):
                            for function in (lambda:inputs.parse(raw,mapping,controls=controls),
                                             lambda:changes.changed_csv_keys(raw,mapping,valid,vm,reference_controls=controls)):
                                with self.assertRaises(ValueError) as actual:
                                    function()
                                self.assertEqual(str(ref.exception),str(actual.exception))

    def test_control_totals_and_amount_precision(self):
        a,ma,b,mb,truth=c.adversarial(c.DEV,96)
        from decimal import Decimal
        def control(raw,mapping):
            result={}
            for t,blob in raw.items():
                field=mapping[t][c.HEAD[t][c.AMOUNT[t]]]
                records=list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"),newline="")))
                result[t]={"rows":len(records),"usd":format(sum(Decimal(row[field]) for row in records),".2f")}
            return result
        ca,cb=control(a,ma),control(b,mb)
        self.assertEqual(changes.changed_csv_keys(a,ma,b,mb,reference_controls=ca,controls=cb),truth)
        bad={t:dict(x) for t,x in ca.items()}
        bad["claims"]["rows"]-=1
        with self.assertRaisesRegex(ValueError,"row control"):
            changes.changed_csv_keys(a,ma,b,mb,reference_controls=bad,controls=cb)

    def test_no_global_or_input_cache(self):
        a,ma,b,mb,truth=c.adversarial(c.DEV,64)
        self.assertEqual(changes.changed_csv_keys(a,ma,b,mb),truth)
        self.assertEqual(changes.changed_csv_keys(a,ma,a,ma),set())
        self.assertEqual(changes.changed_csv_keys(a,ma,b,mb),truth)
        self.assertEqual(changes.changed_csv_keys(b,mb,a,ma),{(t,{"added":"removed","removed":"added"}.get(op,op),*k) for t,op,*k in truth})
