"""Independent complete-report ordinary findings, source and export equivalence."""
import unittest,json
from unittest.mock import patch
from rebatecheck import inputs,engine,reports,changes
from benchmarks.v070 import challenge as c,oracle,history,native

class CompleteReport(unittest.TestCase):
    def check_case(self,old,pair,check_exports=True):
        a,ma,b,mb,truth=pair
        prior,prevchanges,prevengine=old
        expected=prevengine.reconcile(prior.parse(b,mb),c.APPROVALS,reference=prior.parse(a,ma))
        for backend in (inputs._native,None):
            with patch.object(inputs,"_native",backend):
                before,after=inputs.parse(a,ma),inputs.parse(b,mb)
                actual=engine.reconcile(after,c.APPROVALS,reference=before)
                self.assertEqual(json.dumps(actual),json.dumps(expected))
                self.assertEqual(changes.changed_csv_keys(a,ma,b,mb),truth)
                self.assertEqual(c.oracle(a,ma,b,mb),truth)
                oracle.check(b,mb,c.APPROVALS,actual)
                if check_exports:
                    for fmt in ("json","html","csv"):
                        self.assertEqual(reports.export(actual,fmt),reports.export(expected,fmt))

    def test_storm_ordinary_oracle(self):
        with history.modules() as old:
            for i in range(24):
                self.check_case(old,c.storm(c.DEV+str(i),96,cosmetic=i%5==0))

    def test_largest_storm(self):
        with history.modules() as old:self.check_case(old,c.profiles(c.DEV,"report_storm"),False)

    def test_comparator_sql_and_pandas(self):
        a,ma,b,mb,truth=c.profiles(c.DEV,"medium")
        self.assertEqual(native.sqlite_keys((a,b)),truth)
        # Pandas is benchmark-only and optional for a compiler-free install.
        try: import pandas
        except ImportError:return
        self.assertEqual(native.pandas_index((a,b)),truth)

    def test_report_no_mutation(self):
        a,ma,b,mb,_=c.storm(c.DEV,96)
        before,after=inputs.parse(a,ma),inputs.parse(b,mb)
        snapshots=json.dumps([vars(before),vars(after)])
        first=engine.reconcile(after,c.APPROVALS,reference=before)
        self.assertEqual(json.dumps([vars(before),vars(after)]),snapshots)
        self.assertEqual(engine.reconcile(after,c.APPROVALS,reference=before),first)
