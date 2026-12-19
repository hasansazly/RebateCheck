"""Use audit or replay on published data. A fresh run requires an empty evidence directory."""
import argparse
import gc
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch
from .engines import engine
from . import study as s


def environment():
    from rebatecheck import inputs
    variables = {k:os.environ.get(k) for k in ("POLARS_MAX_THREADS","OPENBLAS_NUM_THREADS","PYTHONHASHSEED")}
    s.check(list(variables.values()) == ["1","1","0"] and gc.isenabled(), "check environment flags")
    s.check(inputs._native is not None, "build the optional accelerator first")
    packages = {p:version(p) for p in ("polars","polars-runtime-32","duckdb","fsspec")}
    pins = (s.DATA.parent / "requirements.txt").read_text().splitlines()
    s.check(pins==[f"{k}=={v}" for k,v in packages.items()], "check benchmark versions")
    cpu = next(line.split(":",1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    return dict(cpu=cpu, platform=platform.platform(), python=platform.python_version(),
                variables=variables, packages=packages, native=s.fingerprint(Path(inputs._native.__file__)))


def save(name, obj):
    with (s.DATA/name).open("x", encoding="utf-8") as file:
        json.dump(obj,file,indent=2)
        file.write("\n")


def validate(case, methods):
    from rebatecheck import changes, inputs
    info = s.describe(case)
    with patch.object(inputs, "_native", None):
        s.check(changes.changed_csv_keys(*case[:4])==case[4], "compiler-free output")
    for name, call in methods.items():
        s.check(call(*case[:4])==case[4], name+" output")
    return info


def probes(case, info, repeats):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for side, raw in (("a",case[0]),("b",case[2])):
            for t, blob in raw.items():
                (folder/(side+t)).write_bytes(blob)
        (folder/"maps").write_text(json.dumps([case[1],case[3]]))
        for i in range(repeats):
            result = {}
            for name in s.order(i):
                cmd = [sys.executable,"-B","-m","benchmarks.v090.worker",name,tmp]
                result[name] = json.loads(subprocess.check_output(cmd,cwd=s.ROOT))
                s.check(result[name]["digest"]==info["digest"], name+" memory output")
            yield result


def measure(case, methods):
    # Validation includes one warm call per timed implementation.
    info = validate(case, methods)
    args = case[:4]
    rounds = []
    for i in range(15):
        row = {}
        for name in s.order(i):
            call = methods[name]
            start = perf_counter_ns()
            output = call(*args)
            row[name] = perf_counter_ns()-start
            s.check(output==case[4], name+" timed output")
            del output
        rounds.append(row)
    return dict(case=info, rounds=rounds, probes=list(probes(case, info, 3)))


def run(seed, methods):
    save("checks.json", [validate(case,methods) for case in s.cases(seed)])
    print("120 validation pairs passed",flush=True)
    results = {}
    files = ["candidate.json","draw.json","checks.json"]
    for name in s.PROFILES:
        print("Starting",name,flush=True)
        panel = measure(s.c.profiles(seed,name), methods)
        save(name+".json", panel)
        files.append(name+".json")
        results[name] = s.summarize(panel)
        print(name, results[name],flush=True)
    save("index.json", dict(hashes={n:s.fingerprint(s.DATA/n) for n in files}, results=results))
    s.audit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="audit",
                        choices=("audit","replay","dev","lock","draw","run","crosscheck"))
    parser.add_argument("--candidate")
    args = parser.parse_args()
    if args.action in ("audit","replay"):
        s.audit(args.action=="replay")
        print("Verified",args.action,s.fingerprint(s.DATA/"index.json"))
        return
    if args.action=="lock":
        s.DATA.mkdir(exist_ok=True)
        s.check(not any(s.DATA.iterdir()), "preserve existing evidence")
        save("candidate.json", dict(sources=s.sources(),environment=environment()))
        print(s.fingerprint(s.DATA/"candidate.json"))
        return
    if args.action=="draw":
        s.check(args.candidate==s.fingerprint(s.DATA/"candidate.json"), "review candidate digest")
        s.check(s.read("candidate.json")==dict(sources=s.sources(),environment=environment()), "lock changed")
        s.check(not (s.DATA/"draw.json").exists(), "never redraw")
        save("draw.json", dict(candidate=args.candidate,seed=secrets.token_hex(32)))
        print(s.fingerprint(s.DATA/"draw.json"))
        return
    methods = {n:engine(n) for n in s.METHODS}
    if args.action=="dev":
        print(environment())
        for case in list(s.cases("development-090"))[:12]:
            validate(case,methods)
        for p in s.PROFILES:
            case = s.c.profiles("development-090",p)
            info = validate(case,methods)
            print(p,info["changes"],flush=True)
            if p in ("tiny","wide"):
                print(list(probes(case,info,1)),flush=True)
        return
    seed = s.verify_draw()
    if args.action=="crosscheck":
        s.audit()
        for case, expected in zip(s.cases(seed),s.read("checks.json"),strict=True):
            s.check(validate(case,methods)==expected, "validation replay")
        for name in s.PROFILES:
            s.check(validate(s.c.profiles(seed,name),methods)==s.read(name+".json")["case"], name)
        print("All four implementations matched on 127 pairs")
        return
    s.check(s.read("candidate.json")["environment"]==environment(), "environment changed")
    s.check(not (s.DATA/"checks.json").exists(), "never repeat a completed panel")
    run(seed,methods)


if __name__=="__main__":
    main()
