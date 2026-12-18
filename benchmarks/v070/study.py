"""Release correctness: exact archived reports, native and fallback preflight, oracle."""
import hashlib
import json
from unittest.mock import patch
from rebatecheck import inputs, changes, engine, reports
import importlib
from benchmarks.protocol import score
from . import challenge as c, history, oracle
from benchmarks.v060 import grammar, control_overflow
from benchmarks.v050 import fuzz

def serial(value):
    return json.dumps(value,ensure_ascii=True,separators=(",",":"))

def digest(value):
    return hashlib.sha256(serial(value).encode()).hexdigest()

def export_digest(value):
    return hashlib.sha256(value if isinstance(value,bytes) else value.encode("utf-8")).hexdigest()

def check(old,case,*,with_controls=False,ordinary=False):
    prior,old_changes,old_engine=old
    a,ma,b,mb,truth=case
    if c.oracle(a,ma,b,mb)!=truth: raise AssertionError("Independent oracle mismatch")
    ca,cb=(c.controls(a,ma),c.controls(b,mb)) if with_controls else (None,None)
    earlier,later=prior.parse(a,ma,controls=ca),prior.parse(b,mb,controls=cb)
    if old_changes.changed_keys(earlier,later)!=truth: raise AssertionError("Archive disagrees")
    expected_report=old_engine.reconcile(later,c.APPROVALS,reference=earlier)
    expected=serial(expected_report)
    if ordinary:
        archive_reports=importlib.import_module("_rebatecheck060.reports")
        exports={fmt:export_digest(archive_reports.export(expected_report,fmt)) for fmt in ("json","html","csv")}
        ordinary_count=oracle.check(b,mb,c.APPROVALS,expected_report)
    else:
        ordinary_count=0
    native=inputs._native
    for backend in (native,None):
        with patch.object(inputs,"_native",backend):
            before,after=inputs.parse(a,ma,controls=ca),inputs.parse(b,mb,controls=cb)
            if serial(vars(before))!=serial(vars(earlier)) or serial(vars(after))!=serial(vars(later)):
                raise AssertionError("Parser evidence changed")
            found=changes.changed_keys(before,after)
            preflight=changes.changed_csv_keys(a,ma,b,mb,reference_controls=ca,controls=cb)
            if found!=truth or preflight!=truth: raise AssertionError("Incorrect changed keys")
            actual=engine.reconcile(after,c.APPROVALS,reference=before)
            if serial(actual)!=expected:
                raise AssertionError("Complete report differs")
            if ordinary:
                if oracle.check(b,mb,c.APPROVALS,actual)!=ordinary_count: raise AssertionError("Oracle count")
                for fmt,sha in exports.items():
                    if export_digest(reports.export(actual,fmt))!=sha: raise AssertionError("Report export differs: "+fmt)
    return found,sum(len(rows) for batch in (earlier,later) for rows in batch.rows.values()),digest(expected),ordinary_count

def invalid_results(old,seed):
    prior=old[0]
    valid,vm,_,_,_=__import__("benchmarks.v060.challenge",fromlist=["dialect"]).dialect(seed+"/valid",64)
    results={}
    native=inputs._native
    for name,raw,mapping,controls in c.invalid(seed):
        try:
            prior.parse(raw,mapping,controls=controls)
        except ValueError as error:
            expected=str(error)
        else:
            raise AssertionError("Archive accepted invalid fixture: "+name)
        for backend in (native,None):
            with patch.object(inputs,"_native",backend):
                for fn in (lambda:inputs.parse(raw,mapping,controls=controls),
                           lambda:changes.changed_csv_keys(raw,mapping,valid,vm,reference_controls=controls),
                           lambda:changes.changed_csv_keys(valid,vm,raw,mapping,controls=controls)):
                    try:
                        fn()
                    except ValueError as error:
                        if str(error)!=expected: raise AssertionError((name,expected,str(error)))
                    else: raise AssertionError("Invalid data accepted "+name)
        results[name]=expected
    return results

def evaluate(seed):
    expected={};predicted={};reports=[];n=0;ordinary_count=0
    with history.modules() as old:
        for i,case in enumerate(c.cases(seed)):
            found,records,report,count=check(old,case,with_controls=i>=1500,ordinary=i>=1750)
            ordinary_count+=count
            expected[i]=case[-1];predicted[i]=found
            reports.append(report);n+=records
        profiles={}
        for name in c.PROFILES:
            case=c.profiles(seed,name)
            found,records,report,count=check(old,case,with_controls=name in ("near_limit","report_storm"),ordinary=True)
            profiles[name]={"records":records,"changes":len(found),"report_sha256":report,"ordinary_findings":count,
                            "keys_sha256":digest(sorted(case[-1])),
                            "file_bytes":[{t:len(blob) for t,blob in case[i].items()} for i in (0,2)]}
        invalid=invalid_results(old,seed)
    lexical=fuzz.check(seed+"/lexical")
    syntax=grammar.check(seed+"/grammar")
    overflow=control_overflow.check()
    return {"seed":seed,"pairs":len(expected),"clean":sum(not x for x in expected.values()),
            "records":n,"independent_ordinary_findings_new_pairs":ordinary_count,"scores":score(expected,predicted),
            "prediction_sha256":digest([sorted(predicted[i]) for i in predicted]),
            "report_sha256":digest(reports),"profiles":profiles,"invalid":invalid,
            "lexical":lexical,"grammar":syntax,"overflow":overflow,"passed":expected==predicted}
