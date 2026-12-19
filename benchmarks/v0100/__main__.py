"""One new locked draw; separate offline audit and deterministic oracle replay."""
import argparse
import gc
import json
import secrets
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

from benchmarks.v090 import __main__ as prior_runner
from benchmarks.v090.engines import engine
from . import study as s, history


def save(name,obj):
    with (s.DATA/name).open("x",encoding="utf-8") as file:
        json.dump(obj,file,indent=2)
        file.write("\n")


def validate(case,methods):
    from rebatecheck import changes, inputs
    info=s.describe(case)
    with patch.object(inputs,"_native",None):
        s.check(changes.changed_csv_keys(*case[:4])==case[4], "compiler-free output")
    for name, fn in methods.items():
        s.check(fn(*case[:4])==case[4], name+" output")
    return info


def measure(case,methods,old_root):
    info=validate(case,methods)
    rounds=[]
    for i in range(15):
        row={}
        for name in s.order(i):
            call=methods[name]
            start=perf_counter_ns()
            output=call(*case[:4])
            row[name]=perf_counter_ns()-start
            s.check(output==case[4], name+" timed output")
            del output
        rounds.append(row)
    probes=[]
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        for side,raw in (("a",case[0]),("b",case[2])):
            for table,blob in raw.items():
                (folder/(side+table)).write_bytes(blob)
        (folder/"maps").write_text(json.dumps([case[1],case[3]]))
        for i in range(3):
            row={}
            for name in s.order(i):
                method, root=("RebateCheck",old_root) if name=="0.9.0" else (name,s.ROOT)
                cmd=[sys.executable,"-B","-m","benchmarks.v090.worker",method,tmp]
                row[name]=json.loads(subprocess.check_output(cmd,cwd=root))
                s.check(row[name]["digest"]==info["digest"], name+" memory output")
            probes.append(row)
    return dict(case=info,rounds=rounds,probes=probes)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",nargs="?",default="audit",choices=("run","audit","replay"))
    args=p.parse_args()
    if args.action!="run":
        s.audit(args.action=="replay")
        print("Verified",args.action,s.fingerprint(s.DATA/"index.json"))
        return
    s.DATA.mkdir(exist_ok=True)
    s.check(not any(s.DATA.iterdir()), "preserve existing evidence; never redraw")
    env=prior_runner.environment()
    with history.checkout() as old_root:
        history.build(old_root)
        with history.modules_at(old_root) as (old_inputs,old_changes,_):
            s.check(old_inputs._native is not None, "prior extension absent")
            methods={"RebateCheck":engine("RebateCheck"),"0.9.0":old_changes.changed_csv_keys,
                     "Polars":engine("Polars"),"DuckDB":engine("DuckDB")}
            save("candidate.json",dict(sources=s.sources(),environment=env,
                    prior_native=s.fingerprint(Path(old_inputs._native.__file__))))
            candidate=s.fingerprint(s.DATA/"candidate.json")
            print("Locked",candidate,flush=True)
            seed=secrets.token_hex(32)
            save("draw.json",dict(candidate=candidate,seed=seed))
            print("Drew once",s.fingerprint(s.DATA/"draw.json"),flush=True)
            save("checks.json",[validate(case,methods) for case in s.cases(seed)])
            print("120 validation pairs exact",flush=True)
            results={}
            for name in s.PROFILES:
                panel=measure(s.previous.c.profiles(seed,name),methods,old_root)
                save(name+".json",panel)
                results[name]=s.summarize(panel)
                print(name,results[name],flush=True)
    files=["candidate.json","draw.json","checks.json",*[p+".json" for p in s.PROFILES]]
    save("index.json",dict(hashes={f:s.fingerprint(s.DATA/f) for f in files},results=results))
    s.audit()
    print("Verified",s.fingerprint(s.DATA/"index.json"),flush=True)


if __name__=="__main__":
    main()
