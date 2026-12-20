"""Isolated Linux RSS probes for the development needle and balanced cases."""
from contextlib import nullcontext
import gc
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

from benchmarks.v0100.history import modules_at
from benchmarks.v090.worker import kib
from rebatecheck import inputs, changes
from .benchmark import needle, balanced


def main():
    baseline=Path(sys.argv[1]).resolve()
    if len(sys.argv)==4:
        method,label=sys.argv[2:]
        case=(needle if label=="26" else balanced)()
        a,b,ca,cb,truth=case
        ctx=modules_at(baseline) if method=="baseline" else nullcontext((inputs,changes,None))
        with ctx as (backend,mod,_):
            assert backend._native is not None
            gc.collect()
            Path("/proc/self/clear_refs").write_text("5\n")
            base=kib("VmRSS")
            seen=mod.changed_csv_keys(a,None,b,None,reference_controls=ca,controls=cb)
            peak=kib("VmHWM")
            assert seen==truth
            print(json.dumps(dict(base_kib=base,peak_kib=peak,increment_kib=max(0,peak-base))))
        return
    for label in ("26","29"):
        samples={"baseline":[],"candidate":[]}
        order=list(samples)
        for i in range(3):
            for method in (order[i%2],order[1-i%2]):
                cmd=[sys.executable,"-m","training.benchmark_memory",str(baseline),method,label]
                samples[method].append(json.loads(subprocess.check_output(cmd)))
        medians={m:{k:median(p[k] for p in s) for k in s[0]} for m,s in samples.items()}
        print(json.dumps(dict(problem=int(label),samples=samples,medians=medians)),flush=True)


if __name__=="__main__":
    main()
