"""Release correctness: exact archived reports, native and fallback preflight, oracle."""
import hashlib
import json
from unittest.mock import patch
from rebatecheck import inputs, changes, engine
from benchmarks.protocol import score
from . import challenge as c, history, fuzz

def serial(value):
    return json.dumps(value,ensure_ascii=True,separators=(",",":"))

def digest(value):
    return hashlib.sha256(serial(value).encode()).hexdigest()

def check(old,case):
    prior,old_changes,old_engine=old
    a,ma,b,mb,truth=case
    if c.oracle(a,ma,b,mb)!=truth: raise AssertionError("Independent oracle mismatch")
    earlier,later=prior.parse(a,ma),prior.parse(b,mb)
    if old_changes.changed_keys(earlier,later)!=truth: raise AssertionError("Archive disagrees")
    expected=serial(old_engine.reconcile(later,{"A":["Routine"]},reference=earlier))
    native=inputs._native
    for backend in (native,None):
        with patch.object(inputs,"_native",backend):
            before,after=inputs.parse(a,ma),inputs.parse(b,mb)
            if serial(vars(before))!=serial(vars(earlier)) or serial(vars(after))!=serial(vars(later)):
                raise AssertionError("Parser evidence changed")
            found=changes.changed_keys(before,after)
            preflight=changes.changed_csv_keys(a,ma,b,mb)
            if found!=truth or preflight!=truth: raise AssertionError("Incorrect changed keys")
            if serial(engine.reconcile(after,{"A":["Routine"]},reference=before))!=expected:
                raise AssertionError("Complete report differs")
    return found,sum(len(rows) for batch in (earlier,later) for rows in batch.rows.values()),digest(expected)

def invalid_results(old,seed):
    prior=old[0]
    valid,vm,_,_,_=c.adversarial(seed+"/valid",64)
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
    expected={};predicted={};reports=[];n=0
    with history.modules() as old:
        for i,case in enumerate(c.cases(seed)):
            found,records,report=check(old,case)
            expected[i]=case[-1];predicted[i]=found
            reports.append(report);n+=records
        profiles={}
        for name in c.PROFILES:
            case=c.profiles(seed,name)
            found,records,report=check(old,case)
            profiles[name]={"records":records,"changes":len(found),"report_sha256":report,
                            "keys_sha256":digest(sorted(case[-1])),
                            "file_bytes":[{t:len(blob) for t,blob in case[i].items()} for i in (0,2)]}
        invalid=invalid_results(old,seed)
    lexical=fuzz.check(seed+"/lexical")
    return {"seed":seed,"pairs":len(expected),"clean":sum(not x for x in expected.values()),
            "records":n,"scores":score(expected,predicted),
            "prediction_sha256":digest([sorted(predicted[i]) for i in predicted]),
            "report_sha256":digest(reports),"profiles":profiles,"invalid":invalid,
            "lexical":lexical,"passed":expected==predicted}
