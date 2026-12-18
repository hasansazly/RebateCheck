"""Paired timings for identical tasks plus native adapters with weaker checks."""
import gc
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns
from rebatecheck import inputs,changes,engine
from benchmarks.v020.study import compare
from . import challenge as c, history, native, study

def environment():
    import pandas as pd,numpy as np
    if pd.__version__!="2.2.3" or np.__version__!="2.3.5":
        raise RuntimeError("Use pinned pandas 2.2.3 and NumPy 2.3.5")
    from pandas._libs import parsers
    return {"python":platform.python_version(),"platform":platform.platform(),
            "machine":platform.machine(),"pandas":pd.__version__,"numpy":np.__version__,
            "pandas_parser_sha256":hashlib.sha256(Path(parsers.__file__).read_bytes()).hexdigest(),
            "csv_diff": "not measured (optional pinned adapter prerequisites unavailable)",
            "gc_enabled":gc.isenabled(),"pythonhashseed":os.getenv("PYTHONHASHSEED")}

def measure(methods,expected,normalize=lambda x:x,rounds=15):
    names=list(methods)
    samples={key:[] for key in names}
    for key,fn in methods.items():
        if normalize(fn())!=expected:
            raise AssertionError("Warm-up output differs: "+key)
    for i in range(rounds):
        for key in names[i%len(names):]+names[:i%len(names)]:
            start=perf_counter_ns()
            actual=methods[key]()
            elapsed=perf_counter_ns()-start
            if normalize(actual)!=expected:
                raise AssertionError("Measured output differs: "+key)
            del actual
            samples[key].append(elapsed)
    return {"samples_ns":samples,"median_ns":{k:median(v) for k,v in samples.items()},
            "comparisons":{k:compare(samples["candidate"],v) for k,v in samples.items() if k!="candidate"}}

def evaluate(seed):
    if os.getenv("PYTHONHASHSEED")!="0" or not gc.isenabled():
        raise RuntimeError("Require PYTHONHASHSEED=0 with GC enabled")
    info=environment()
    results={}
    with history.modules() as old:
        old_inputs,old_changes,old_engine=old
        for name in c.PROFILES:
            a,ma,b,mb,truth=c.profiles(seed,name)
            def parse(parser):
                return parser.parse(a,ma),parser.parse(b,mb)
            def norm(batches):
                return [vars(x) for x in batches]
            def keys(record,mod):
                return mod.changed_keys(*record)
            def full(record,mod):
                before,after=record
                return mod.reconcile(after,{"A":["Routine"]},reference=before)
            prior=parse(old_inputs)
            current=parse(inputs)
            if norm(prior)!=norm(current) or c.oracle(a,ma,b,mb)!=truth:
                raise AssertionError("Incorrect profile")
            expected=full(prior,old_engine)
            record={"records":sum(len(rows) for batch in prior for rows in batch.rows.values()),
                    "changes":len(truth),"panels":{}}
            panels=record["panels"]
            panels["parse"]=measure({"candidate":lambda:parse(inputs),"previous":lambda:parse(old_inputs)},
                                     norm(prior),norm)
            panels["match"]=measure({"candidate":lambda:keys(current,changes),
                                      "previous":lambda:keys(prior,old_changes)},truth)
            raw_methods={"candidate":lambda:keys(parse(inputs),changes),
                         "previous":lambda:keys(parse(old_inputs),old_changes)}
            if name not in ("mixed","wide"):
                raw_methods.update(python=lambda:native.python_csv((a,b)),
                                   pandas=lambda:native.frame_keys((a,b),raw=True))
            panels["raw"]=measure(raw_methods,truth)
            panels["full"]=measure({"candidate":lambda:full(parse(inputs),engine),
                                     "previous":lambda:full(parse(old_inputs),old_engine)},expected)
            results[name]=record
            print("Measured",name,file=sys.stderr,flush=True)
    return {"seed":seed,"environment":info,"profiles":results}

if __name__=="__main__":
    from .seal import seed
    print(json.dumps(evaluate(seed()),indent=2))
