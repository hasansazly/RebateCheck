"""Isolated Linux RSS probes. Parent serializes only synthetic test data."""
import gc
import json
import os
from pathlib import Path
import pickle
from statistics import median
import subprocess
import sys
from rebatecheck import changes, inputs
from . import history

def read_memory():
    fields={}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmRSS:","VmHWM:")):
            k,v=line.split(":",1)
            fields[k]=int(v.split()[0])
    return fields

def child(root,method):
    # Only invoked with the trusted parent's locally generated payload.
    raw=pickle.load(sys.stdin.buffer)
    with history.modules_at(root) as (old_inputs,old,_):
        if inputs._native is None or old_inputs._native is None:
            raise RuntimeError("Both native builds required")
        gc.collect()
        try:
            Path("/proc/self/clear_refs").write_text("5\n")
            baseline=read_memory()["VmRSS"]
        except (OSError,KeyError):
            print(json.dumps({"available":False}))
            return
        found=(changes if method=="candidate" else old).changed_csv_keys(*raw)
        peak=read_memory()["VmHWM"]
        print(json.dumps({"available":True,"baseline_kib":baseline,"peak_kib":peak,
                          "incremental_kib":max(0,peak-baseline),"keys":sorted(found)}))

def probe(case,root):
    a,ma,b,mb,truth=case
    payload=pickle.dumps((a,ma,b,mb),protocol=5)
    samples={k:[] for k in ("candidate","previous")}
    for i in range(3):
        for method in tuple(samples)[i%2:]+tuple(samples)[:i%2]:
            result=subprocess.run([sys.executable,"-m",__name__,"--child",str(root),method],
                input=payload,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=90)
            info=json.loads(result.stdout)
            if not info["available"]: return {"available":False}
            if {tuple(k) for k in info.pop("keys")}!=truth:
                raise AssertionError("RSS probe changed-key outcome mismatch")
            samples[method].append(info)
    return {"available":True,"samples":samples,
            "median_incremental_kib":{k:median(x["incremental_kib"] for x in v) for k,v in samples.items()}}

if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--child" and sys.argv[3] in ("candidate","previous"):
        child(Path(sys.argv[2]),sys.argv[3])
    else: raise SystemExit("Use sealed timing runner")
