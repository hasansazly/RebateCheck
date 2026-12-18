"""Reproducible correctness decisions, including invalid CSV verdicts."""
import hashlib
import json
from rebatecheck import inputs, changes, engine
from benchmarks.protocol import score
from . import challenge as c, history

def serial(obj):
    return json.dumps(obj,ensure_ascii=True,separators=(",",":"))

def digest(obj):
    return hashlib.sha256(serial(obj).encode()).hexdigest()

def check(old,case):
    prior,past_changes,past_engine=old
    a,ma,b,mb,truth=case
    if c.oracle(a,ma,b,mb)!=truth:
        raise AssertionError("Oracle/plant disagreement")
    before,after=inputs.parse(a,ma),inputs.parse(b,mb)
    earlier,later=prior.parse(a,ma),prior.parse(b,mb)
    for live,archive in ((before,earlier),(after,later)):
        if serial(vars(live))!=serial(vars(archive)):
            raise AssertionError("Parser evidence changed")
    found=changes.changed_keys(before,after)
    if found != truth or past_changes.changed_keys(earlier,later)!=truth:
        raise AssertionError("Incorrect record changes")
    policy={"A":["Routine"]}
    report=engine.reconcile(after,policy,reference=before)
    if serial(report)!=serial(past_engine.reconcile(later,policy,reference=earlier)):
        raise AssertionError("Report changed")
    return found,sum(len(rows) for batch in (before,after) for rows in batch.rows.values()),digest(report)

def invalid_results(old,seed):
    results={}
    for name,raw,mapping,controls in c.invalid(seed):
        messages=[]
        for parser in (old[0],inputs):
            try:
                parser.parse(raw,mapping,controls=controls)
            except ValueError as error:
                messages.append(str(error))
            else:
                raise AssertionError("Accepted invalid case "+name)
        if messages[0]!=messages[1]:
            raise AssertionError("Changed diagnostic "+name)
        results[name]=messages[1]
    return results

def evaluate(seed):
    expected,predictions={},{}
    n=0
    reports=[]
    group_scores={}
    with history.modules() as old:
        for i,case in enumerate(c.cases(seed)):
            expected[i]=case[-1]
            found,count,report=check(old,case)
            n+=count
            predictions[i]=found
            reports.append(report)
        for label,indices in (("original",range(c.COUNT)),("mixed",range(c.COUNT,c.COUNT+c.MIXED_COUNT))):
            group_scores[label]=score({i:expected[i] for i in indices},{i:predictions[i] for i in indices})
        profiles={}
        for name in c.PROFILES:
            case=c.profiles(seed,name)
            found,count,report=check(old,case)
            profiles[name]={"records":count,"changes":len(found),"report_sha256":report,
                            "keys_sha256":digest(sorted(found)),
                            "file_bytes":[{t:len(blob) for t,blob in case[i].items()} for i in (0,2)]}
        invalid=invalid_results(old,seed)
    return {"seed":seed,"pairs":len(expected),"clean":sum(not x for x in expected.values()),
            "records":n,"scores":score(expected,predictions),"groups":group_scores,
            "prediction_sha256":digest([sorted(predictions[i]) for i in predictions]),
            "report_sha256":digest(reports),"profiles":profiles,
            "invalid":invalid,"passed":expected==predictions}

