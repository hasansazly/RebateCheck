"""Protocol and offline verification. No optional packages imported here."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from statistics import median
from benchmarks.v070 import challenge as c
from benchmarks.v040.challenge import mixed
from .worker import digest

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "benchmarks/v090/evidence"
METHODS = ("RebateCheck", "Polars", "DuckDB")
PROFILES = ("tiny", "medium", "dense", "needle", "mixed", "wide", "report_storm")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def sources():
    files = ["docs/STUDY_090.md", "docs/PROMPTS.md", "benchmarks/v090/requirements.txt",
             "tests/test_26_engines.py", "tools/verify.py", "tools/build_native.py",
             "setup.py", "pyproject.toml"]
    for folder in ("rebatecheck", "benchmarks"):
        files.extend(p.relative_to(ROOT).as_posix() for p in (ROOT / folder).rglob("*")
                     if p.suffix in {".py", ".c", ".h", ".zip"} and "__pycache__" not in p.parts)
    return {name:fingerprint(ROOT / name) for name in sorted(files)}


def cases(seed):
    for i in range(60):
        yield mixed(f"{seed}/small/{i}", 48, cosmetic=i%5==0, wide=i%2==0)
        yield c.storm(f"{seed}/stress/{i}", 96, cosmetic=i%5==0)


def describe(case):
    a, ma, b, mb, expected = case
    check(c.oracle(a,ma,b,mb) == expected, "planted labels disagree with Decimal oracle")
    blobs = [raw[t] for raw in (a,b) for t in sorted(raw)]
    rows = sum(sum(1 for row in csv.reader(io.StringIO(x.decode("utf-8-sig"),newline="")) if row)-1
               for x in blobs)
    return dict(records=rows, changes=len(expected), digest=digest(expected),
                inputs=[sha256(x).hexdigest() for x in blobs],
                size_bytes=sum(map(len,blobs)))


def order(i):
    j = i % len(METHODS)
    return METHODS[j:] + METHODS[:j]


def paired(a,b):
    check(len(a) == len(b) == 15, "missing rounds")
    wins = sum(x<y for x,y in zip(a,b))
    losses = sum(x>y for x,y in zip(a,b))
    result = "unclear"
    if wins >= 12 and 10*median(a) <= 9*median(b):
        result = "win"
    if losses >= 12 and 10*median(b) <= 9*median(a):
        result = "loss"
    return dict(time=result, wins=wins, losses=losses, ties=15-wins-losses)


def memory(a,b):
    gap = abs(a-b)
    if gap < 1024 or 10*gap < max(a,b):
        return "unclear"
    return "win" if a < b else "loss"


def summarize(panel):
    rounds, probes = panel["rounds"], panel["probes"]
    for group,n in ((rounds,15),(probes,3)):
        check(len(group)==n and all(tuple(r)==order(i) for i,r in enumerate(group)), "order")
    times, summary = {}, {}
    for m in METHODS:
        times[m] = [r[m] for r in rounds]
        check(all(isinstance(t,int) and t>0 for t in times[m]), "invalid time")
        rss = [r[m] for r in probes]
        for r in rss:
            check(r["digest"]==panel["case"]["digest"], "incorrect memory result")
            check(0 < r["base"] <= r["peak"] and r["increase"]==r["peak"]-r["base"], "RSS")
        summary[m] = {"ns":median(times[m]),
                      **{k:median(r[k] for r in rss) for k in ("base","peak","increase")}}
    for m in METHODS[1:]:
        summary[m].update(paired(times[METHODS[0]], times[m]),
                          memory=memory(summary[METHODS[0]]["increase"], summary[m]["increase"]))
    return summary


def read(name):
    return json.loads((DATA / name).read_text())


def verify_draw():
    candidate = read("candidate.json")
    check(candidate["sources"]==sources(), "candidate source has changed")
    draw = read("draw.json")
    check(draw["candidate"]==fingerprint(DATA / "candidate.json"), "candidate digest")
    check(len(bytes.fromhex(draw["seed"]))==32, "draw length")
    return draw["seed"]


def audit(regenerate=False):
    seed = verify_draw()
    index = read("index.json")
    files = ["candidate.json","draw.json","checks.json",*[p+".json" for p in PROFILES]]
    check(index["hashes"]=={f:fingerprint(DATA / f) for f in files}, "evidence digests")
    checks = read("checks.json")
    check(len(checks)==120 and sum(not r["changes"] for r in checks)==24, "accuracy panel")
    if regenerate:
        check(checks==[describe(case) for case in cases(seed)], "accuracy replay")
    for p in PROFILES:
        panel = read(p+".json")
        check(index["results"][p] == summarize(panel), p)
        if regenerate:
            check(describe(c.profiles(seed,p))==panel["case"], "profile replay")
    return index["results"]
