"""Exact behavior and hard input boundaries, not timing assertions."""
import csv
import io
import json
import random
import unittest
from benchmarks.v040 import challenge as c, history
from rebatecheck import changes, engine, inputs

def batch_bytes(batch):
    return json.dumps(vars(batch),ensure_ascii=True,separators=(",",":"))

def exact_pair(test, old, case, *, report=True):
    old_inputs,old_changes,old_engine=old
    a,ma,b,mb,truth=case
    test.assertEqual(c.oracle(a,ma,b,mb),truth)
    before,after=inputs.parse(a,ma),inputs.parse(b,mb)
    earlier,later=old_inputs.parse(a,ma),old_inputs.parse(b,mb)
    for current,prior in ((before,earlier),(after,later)):
        test.assertEqual(batch_bytes(current),batch_bytes(prior))
    test.assertEqual(changes.changed_keys(before,after),truth)
    if report:
        policy={'A':['Routine']}
        test.assertEqual(json.dumps(engine.reconcile(after,policy,reference=before)),
                         json.dumps(old_engine.reconcile(later,policy,reference=earlier)))

class CsvStress(unittest.TestCase):
    def test_mixed_and_mapped(self):
        with history.modules() as old:
            for i in range(30):
                with self.subTest(i=i):
                    exact_pair(self,old,c.mixed(c.DEV+str(i),48,cosmetic=i%5==0,wide=i%2==0))
    def test_wide_maximum(self):
        with history.modules() as old:
            exact_pair(self,old,c.profiles(c.DEV,"wide"))
    def test_mixed_maximum(self):
        with history.modules() as old:
            exact_pair(self,old,c.profiles(c.DEV,"mixed"))
    def test_bad_exports(self):
        with history.modules() as (prior,_,__):
            for name,raw,mapping,controls in c.invalid(c.DEV):
                with self.subTest(name=name):
                    with self.assertRaises(ValueError) as old:
                        prior.parse(raw,mapping,controls=controls)
                    with self.assertRaises(ValueError) as new:
                        inputs.parse(raw,mapping,controls=controls)
                    self.assertEqual(str(old.exception),str(new.exception))
    def test_late_row_limit(self):
        with history.modules() as (prior,_,__):
            data=c.rows_for(c.DEV,25000)
            raw,_=c.serialize(data,random.Random(c.DEV),False,False)
            rows=list(csv.reader(io.StringIO(raw["claims"].decode(),newline="")))
            out=io.StringIO(newline="")
            csv.writer(out).writerows(rows+[rows[-1]])
            raw["claims"]=out.getvalue().encode()
            for parser in (inputs,prior):
                with self.assertRaisesRegex(ValueError,"record 25001.*More than 25,000"):
                    parser.parse(raw)
    def test_money_lexemes(self):
        with history.modules() as (old,_,__):
            rng=random.Random(c.DEV)
            values=["","0","00","0.00","99.1","001.01","9999999999999.99","١.٢","１",".1","1.","1e2","-1","+1"," 1","1\n","1.000"]
            values.extend(c.money(rng.randrange(10**15),bool(i%2)) for i in range(2000))
            values.extend("".join(rng.choices("0123456789.+-e \u0661",k=rng.randrange(20))) for _ in range(2000))
            for value in values:
                try:
                    expected=old.cents(value)
                except ValueError:
                    with self.assertRaises(ValueError):
                        inputs.cents(value)
                else:
                    self.assertEqual(inputs.cents(value),expected)
    def test_control_and_memo_path(self):
        with history.modules() as (old,_,old_engine):
            raw,mapping,_,_,_=c.mixed(c.DEV,48,wide=True)
            del raw["claims"],mapping["claims"]
            control={}
            for t,values in raw.items():
                records=list(csv.DictReader(io.StringIO(values.decode(),newline="")))
                from decimal import Decimal
                amount=mapping[t][c.HEAD[t][c.AMOUNT[t]]]
                control[t]={"rows":len(records),"usd":format(sum(Decimal(r[amount]) for r in records),".2f")}
            self.assertEqual(batch_bytes(inputs.parse_memos(raw,mapping,controls=control)),
                             batch_bytes(old.parse_memos(raw,mapping,controls=control)))
            self.assertEqual(json.dumps(engine.check_memos(inputs.parse_memos(raw,mapping))),
                             json.dumps(old_engine.check_memos(old.parse_memos(raw,mapping))))
