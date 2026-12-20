"""Paired development timings for problems 26 and 29, not release evidence."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from benchmarks.v0100.history import modules_at
from rebatecheck import inputs, changes
from .test_gate import claim, files, controls


def needle():
    groups = (
        [claim(c=f"{n:05}",amount="1.00",sku="SKU") for n in range(25000)],
        [["A","N",f"{n:05}","01","SKU",f"{n:05}","ISSUED",f"{n:05}","1.00",""]
         for n in range(25000)],
        [["A","N",f"{n:05}",f"{n:05}","1.00"] for n in range(25000)],
    )
    earlier=files(*groups)
    responses=groups[1][:]
    responses[-1]=responses[-1][:]
    responses[-1][8]="1.01"
    current=files(groups[0],responses,groups[2])
    return earlier,current,controls(earlier),controls(current),{("responses","modified","A","N","24999")}


def balanced():
    with TemporaryDirectory() as temp:
        path=Path(temp)/"case"
        subprocess.run([sys.executable,"-m","training.balanced_fixture",str(path),
                        "--seed","training-perf-29"],capture_output=True,check=True)
        a,b=(inputs.read_files(path/x) for x in ("earlier","current"))
        load=lambda x:json.loads((path/x).read_text(encoding="utf-8"))
        truth={(t,op,*k) for t,op,k,_,_ in load("answer-key.json")["changes"]}
        return a,b,load("earlier-controls.json"),load("current-controls.json"),truth


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline",type=Path)
    args=p.parse_args()
    with modules_at(args.baseline.resolve()) as (base_inputs, baseline, _):
        assert inputs._native is not None and base_inputs._native is not None
        for label, generate in ((26,needle),(29,balanced)):
            a,b,ca,cb,truth=generate()
            funcs=(baseline.changed_csv_keys, changes.changed_csv_keys)
            call=lambda fn:fn(a,None,b,None,reference_controls=ca,controls=cb)
            for fn in funcs:
                assert call(fn)==truth
            samples=[[],[]]
            for i in range(15):
                for j in (i%2,1-i%2):
                    start=perf_counter_ns()
                    actual=call(funcs[j])
                    samples[j].append((perf_counter_ns()-start)/1e6)
                    assert actual==truth
            medians=[median(s) for s in samples]
            print(json.dumps(dict(problem=label, baseline_ms=samples[0], candidate_ms=samples[1],
                                  medians_ms=medians, lower_median_pct=100*(1-medians[1]/medians[0]),
                                  paired_wins=sum(b<a for a,b in zip(*samples)),
                                  expected_changed_keys=len(truth))),flush=True)


if __name__=="__main__":
    main()
