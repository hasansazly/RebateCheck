"""One preregistered holdout; unchanged v090 timed panel and separate RC RSS."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from statistics import median
from tempfile import TemporaryDirectory

from benchmarks.v090 import __main__ as runner, study as s

RC = "50f6f2a04adc726ea4ec40a79a0f749d06ec36c9"
DATA = s.ROOT / "benchmarks/v090/evidence_duckdb_fused"
RULES = ("training/DUCKDB_HOLDOUT.md", "training/duckdb_holdout.py", "MANIFEST.in",
         "training/test_gate.py", "training/probe_fused_responses.py")


def rc_environment(root):
    s.check(root is not None, "Supply --rc pointing at the built immutable RC")
    def git(*args):
        return subprocess.check_output(["git", "-C", root, *args], text=True).strip()
    s.check(git("rev-parse", "HEAD")==RC, "Wrong immutable RC")
    s.check(not git("status", "--porcelain", "--untracked-files=no"), "Modified RC")
    cmd = "from rebatecheck import inputs; assert inputs._native is not None; print(inputs._native.__file__)"
    ext = Path(subprocess.check_output([sys.executable, "-B", "-c", cmd], cwd=root, text=True).strip())
    s.check(ext.is_relative_to(root/"rebatecheck"), "RC extension loaded from a different checkout")
    return {"commit": RC, "native": s.fingerprint(ext)}


def rc_probe(root, seed):
    result = {}
    for profile in s.PROFILES:
        a, ma, b, mb, _ = case = s.c.profiles(seed, profile)
        original = s.read(profile+".json")["case"]
        s.check(s.describe(case)==original, "RC fixture does not match sealed timed case")
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            for side, raw in (("a",a),("b",b)):
                for table, blob in raw.items():
                    (p/(side+table)).write_bytes(blob)
            (p/"maps").write_text(json.dumps([ma,mb]))
            samples = []
            for _ in range(3):
                cmd = [sys.executable,"-B","-m","benchmarks.v090.worker","RebateCheck",tmp]
                samples.append(json.loads(subprocess.check_output(cmd, cwd=root, timeout=120)))
        result[profile] = samples
    return result


def review(samples):
    summary = s.audit()
    s.check(set(samples)==set(s.PROFILES), "Incomplete RC samples")
    verdict = {}
    for profile in s.PROFILES:
        probes = samples[profile]
        digest = s.read(profile+".json")["case"]["digest"]
        s.check(len(probes)==3, "Wrong RC repeat count")
        for r in probes:
            s.check(r["digest"]==digest, "RC changed-key output mismatch")
            s.check(0<r["base"]<=r["peak"] and r["increase"]==r["peak"]-r["base"],
                    "Invalid RC memory")
        rc = {k:median(v[k] for v in probes) for k in ("base","peak","increase")}
        candidate = summary[profile]["RebateCheck"]
        verdict[profile] = {"rc_kib":rc, "candidate_peak_kib":candidate["peak"],
                            "candidate_incremental_kib":candidate["increase"],
                            "candidate_vs_rc_peak":s.memory(candidate["peak"],rc["peak"]),
                            "duckdb_speed":summary[profile]["DuckDB"]["time"]}
    wins = [p for p in s.PROFILES if verdict[p]["duckdb_speed"]=="win"]
    large = [p for p in wins if p not in ("tiny","medium")]
    ok = not any(r["candidate_vs_rc_peak"]=="loss" for r in verdict.values())
    return dict(total_clear_wins=len(wins), large_clear_wins=len(large),
                rc_memory_pass=ok, qualified=len(wins)>=4 and len(large)>=2 and ok,
                profiles=verdict)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("step",choices=("dev","lock","draw","run","audit","replay","crosscheck"))
    cli.add_argument("--rc",type=Path)
    cli.add_argument("--candidate")
    args=cli.parse_args()
    root=args.rc.resolve() if args.rc else None
    s.DATA=DATA
    sources=s.sources
    def locked_sources():
        return {**sources(), **{p:s.fingerprint(s.ROOT/p) for p in RULES}}
    s.sources=locked_sources
    env=runner.environment
    def locked_env():
        return {**env(), "rc":rc_environment(root),
                "compiler":subprocess.check_output(["cc","--version"], text=True).splitlines()[0]}
    runner.environment=locked_env
    sys.argv=[sys.argv[0],args.step]+(["--candidate",args.candidate] if args.candidate else [])
    if args.step=="run":
        seed=s.verify_draw()
        s.check(s.read("candidate.json")["environment"]==locked_env(), "Frozen environment changed")
        runner.save("started.json", {"candidate":s.fingerprint(DATA/"candidate.json"),
                                     "draw":s.fingerprint(DATA/"draw.json")})
        runner.main()
        samples=rc_probe(root, seed)
        result=review(samples)
        runner.save("rc_rss.json",samples)
        runner.save("verdict.json",dict(index=s.fingerprint(DATA/"index.json"),
                                        start=s.fingerprint(DATA/"started.json"),
                                        rc=s.fingerprint(DATA/"rc_rss.json"), result=result))
        print(result)
    else:
        runner.main()
        if args.step in ("audit","replay","crosscheck"):
            v=s.read("verdict.json")
            for k,f in (("index","index.json"),("rc","rc_rss.json"),("start","started.json")):
                s.check(v[k]==s.fingerprint(DATA/f), f"Companion {k} digest")
            s.check(s.read("started.json")=={"candidate":s.fingerprint(DATA/"candidate.json"),
                                              "draw":s.fingerprint(DATA/"draw.json")}, "Start lock")
            s.check(v["result"]==review(s.read("rc_rss.json")), "Companion verdict mismatch")
            print("Verified qualification",v["result"])


if __name__=="__main__":
    main()
