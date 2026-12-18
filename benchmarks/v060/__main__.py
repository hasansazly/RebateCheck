"""Record a single sealed study or reproduce correctness and audit all timing evidence."""
import json
import sys
from statistics import median
from benchmarks.v020.study import compare
from . import seal,study,challenge

def record():
    if seal.EVIDENCE[1].exists() or seal.EVIDENCE[2].exists():
        raise RuntimeError("Never overwrite completed release evidence")
    seed=seal.seed()
    from rebatecheck import inputs
    if inputs._native is None:
        raise RuntimeError("Native accelerator required for release measurement")
    from . import timing
    if timing.environment()!=json.loads((seal.HERE/"environment.json").read_bytes()):
        raise RuntimeError("Build/dependency fingerprint mismatch")
    result_path=seal.HERE/"results.json"
    if not result_path.exists():
        outcome=study.evaluate(seed)
        seal.once(result_path,outcome)
    else:
        outcome=json.loads(result_path.read_bytes())
        if outcome["seed"]!=seed or not outcome["passed"]: raise RuntimeError("Invalid prior result")
    observations=timing.evaluate(seed,record=True)
    seal.once(seal.HERE/"timings.json",observations)
    with (seal.HERE/"RESULTS.sha256").open("x") as f:
        for path in (seal.LOCK,seal.DRAW,result_path,seal.HERE/"timings.json",*sorted(seal.PARTIALS.glob("*.json"))):
            f.write(f"{seal.sha(path)}  {path.relative_to(seal.ROOT).as_posix()}\n")

def verify():
    seed=seal.seed()
    for line in (seal.HERE/"RESULTS.sha256").read_text().splitlines():
        digest,name=line.split("  ")
        if seal.sha(seal.ROOT/name)!=digest:
            raise RuntimeError("Evidence fingerprint mismatch")
    result=study.evaluate(seed)
    if result!=json.loads((seal.HERE/"results.json").read_bytes()):
        raise RuntimeError("Correctness replay differs")
    timings=json.loads((seal.HERE/"timings.json").read_bytes())
    assert timings["seed"]==seed and set(timings["profiles"])==set(challenge.PROFILES)
    assert timings["environment"]==json.loads((seal.HERE/"environment.json").read_bytes())
    for name,data in timings["profiles"].items():
        partial=json.loads((seal.PARTIALS/(name+".json")).read_bytes())
        assert partial=={"seed":seed,"environment":timings["environment"],"profile":data}
        assert data["records"]==result["profiles"][name]["records"]
        assert data["changes"]==result["profiles"][name]["changes"]
        assert set(data["panels"])=={"raw","materialized_raw","full"}
        assert len(data["previous_native_sha256"])==64
        if name in ("needle","wide","hostile"):
            mem=data["memory"]
            if mem["available"]:
                assert set(mem["samples"])=={"candidate","previous"}
                for method, rows in mem["samples"].items():
                    assert len(rows)==3
                    for row in rows:
                        assert row["available"] and row["incremental_kib"]==max(0,row["peak_kib"]-row["baseline_kib"])
                    assert mem["median_incremental_kib"][method]==median(r["incremental_kib"] for r in rows)
        for panel,entry in data["panels"].items():
            expected={"candidate","previous"}
            if panel=="raw" and name in ("tiny","medium","dense","needle"): expected.update(("python","pandas"))
            assert set(entry["samples_ns"])==set(entry["median_ns"])==expected
            assert set(entry["comparisons"])==expected-{"candidate"}
            for k,v in entry["samples_ns"].items():
                assert len(v)==15 and all(type(n) is int and n>0 for n in v)
                assert median(v)==entry["median_ns"][k]
                if k!="candidate": assert compare(entry["samples_ns"]["candidate"],v)==entry["comparisons"][k]
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    if sys.argv[1:]==["--record"]:record()
    elif not sys.argv[1:]:verify()
    else:raise SystemExit("Use --record only for sealed study, or no args for replay")
