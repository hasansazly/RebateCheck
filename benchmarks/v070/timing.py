"""Same-size paired strict key preflight vs unchanged pandas raw adapter."""
import gc
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sqlite3
import sys
from rebatecheck import inputs,changes,engine
from benchmarks.v040 import native,timing as prior_timing
from . import challenge as c,history,seal,native as alternatives
from tools.build_native import build_env

def environment():
    if inputs._native is None:
        raise RuntimeError("Build native first with python tools/build_native.py")
    info=prior_timing.environment()
    info.update({"sqlite":sqlite3.sqlite_version,"previous_archive_sha256":history.SHA256,"native_sha256":hashlib.sha256(Path(inputs._native.__file__).read_bytes()).hexdigest(),
                 "compiler":subprocess.check_output([build_env().get("CC","cc").split()[0],"--version"],text=True).splitlines()[0]})
    return info

def evaluate(seed,*,record=False):
    if os.getenv("PYTHONHASHSEED")!="0" or not gc.isenabled():
        raise RuntimeError("Require PYTHONHASHSEED=0 with GC enabled")
    info=environment()
    if record and info!=json.loads((seal.HERE/"environment.json").read_bytes()):
        raise RuntimeError("Measurement environment differs from preregistered binary/dependencies")
    results={}
    with history.checkout() as prior_root:
        history.build(prior_root)
        with history.modules_at(prior_root) as old:
            old_inputs,old_changes,old_engine=old
            assert old_inputs._native is not None
            prior_sha=hashlib.sha256(Path(old_inputs._native.__file__).read_bytes()).hexdigest()
            for name in c.TIMED:
                # Exclusive per-profile checkpoint; only resume missing measurements.
                path=seal.PARTIALS/(name+".json")
                if record and path.exists():
                    result=json.loads(path.read_bytes())
                    if result["seed"]!=seed or result["environment"]!=info: raise RuntimeError("Partial differs")
                    results[name]=result["profile"]
                    continue
                a,ma,b,mb,truth=c.profiles(seed,name)
                def parse(parser):
                    return parser.parse(a,ma),parser.parse(b,mb)
                def keys(parser,mod):
                    return mod.changed_keys(*parse(parser))
                def full(parser,mod):
                    before,after=parse(parser)
                    return mod.reconcile(after,c.APPROVALS,reference=before)
                earlier,later=parse(old_inputs)
                expected=old_engine.reconcile(later,c.APPROVALS,reference=earlier)
                before,after=parse(inputs)
                if c.oracle(a,ma,b,mb)!=truth: raise AssertionError("Independent profile mismatch")
                record_data={"records":sum(len(rows) for batch in (earlier,later) for rows in batch.rows.values()),
                             "changes":len(truth),"panels":{}}
                panels=record_data["panels"]
                raw_methods={"candidate":lambda:changes.changed_csv_keys(a,ma,b,mb),
                             "previous":lambda:old_changes.changed_csv_keys(a,ma,b,mb)}
                if name in ("tiny","medium","dense","needle"):
                    raw_methods.update(python=lambda:native.python_csv((a,b)),
                                       pandas=lambda:native.frame_keys((a,b),raw=True),
                                       pandas_index=lambda:alternatives.pandas_index((a,b)),
                                       sqlite=lambda:alternatives.sqlite_keys((a,b)))
                panels["raw"]=prior_timing.measure(raw_methods,truth)
                panels["parsed"]=prior_timing.measure({"candidate":lambda:engine.reconcile(after,c.APPROVALS,reference=before),
                                                      "previous":lambda:old_engine.reconcile(later,c.APPROVALS,reference=earlier)},expected)
                panels["full"]=prior_timing.measure({"candidate":lambda:full(inputs,engine),
                                                       "previous":lambda:full(old_inputs,old_engine)},expected)
                record_data["previous_native_sha256"]=prior_sha
                results[name]=record_data
                if record:
                    seal.PARTIALS.mkdir(exist_ok=True)
                    seal.once(path,{"seed":seed,"environment":info,"profile":record_data})
                print("Measured",name,file=sys.stderr,flush=True)
    return {"seed":seed,"environment":info,"profiles":results}

if __name__=="__main__":
    print(json.dumps(evaluate(seal.seed()),indent=2))
