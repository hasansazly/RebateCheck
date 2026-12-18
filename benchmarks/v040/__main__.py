"""Record one release or verify retained results; timings are not deterministic."""
import json
import sys
from . import seal, study
from benchmarks.v020.study import compare
from statistics import median

def record():
    if any(p.exists() for p in seal.EVIDENCE):
        raise RuntimeError("Never overwrite benchmark evidence")
    seed=seal.seed()
    outcome=study.evaluate(seed)
    seal.once(seal.HERE/"results.json",outcome)
    from . import timing
    observations=timing.evaluate(seed)
    seal.once(seal.HERE/"timings.json",observations)
    with (seal.HERE/"RESULTS.sha256").open("x") as f:
        for path in (seal.LOCK,seal.DRAW,seal.HERE/"results.json",seal.HERE/"timings.json"):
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
    assert timings["seed"]==seed
    assert set(timings["profiles"])==set(result["profiles"])
    for name,record in timings["profiles"].items():
        assert record["records"]==result["profiles"][name]["records"]
        assert record["changes"]==result["profiles"][name]["changes"]
        assert set(record["panels"])=={"parse","match","raw","full"}
        for panel,entry in record["panels"].items():
            expected={"candidate","previous"}
            if panel=="raw" and name not in ("mixed","wide"):
                expected.update(("python","pandas"))
            assert set(entry["samples_ns"])==set(entry["median_ns"])==expected
            assert set(entry["comparisons"])==expected-{"candidate"}
            for method,values in entry["samples_ns"].items():
                assert len(values)==15 and all(type(v) is int and v>0 for v in values)
                assert median(values)==entry["median_ns"][method]
                if method!="candidate":
                    assert compare(entry["samples_ns"]["candidate"],values)==entry["comparisons"][method]
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    if sys.argv[1:]==["--record"]:
        record()
    elif not sys.argv[1:]:
        verify()
    else:
        raise SystemExit("Use --record only after one reviewed draw; no args for replay")
