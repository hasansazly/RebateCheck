"""Frozen Prompt 27 study and auditable statistics."""
from hashlib import sha256
import json
from statistics import median
from pathlib import Path

from benchmarks.v090 import study as previous
from . import history

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "benchmarks/v0100/evidence"
METHODS = ("RebateCheck", "0.9.0", "Polars", "DuckDB")
PROFILES = previous.PROFILES
check, fingerprint, describe, cases = previous.check, previous.fingerprint, previous.describe, previous.cases
paired, memory = previous.paired, previous.memory


def sources():
    files = previous.sources()
    for name in ("docs/STUDY_0100.md", "tests/test_27_large.py"):
        files[name] = fingerprint(ROOT / name)
    return files


def order(round_number):
    n = round_number % len(METHODS)
    return METHODS[n:] + METHODS[:n]


def summarize(panel):
    rounds, probes = panel["rounds"], panel["probes"]
    for rows, n in ((rounds, 15), (probes, 3)):
        check(len(rows)==n and all(tuple(row)==order(i) for i,row in enumerate(rows)), "round count/order")
    times = {}
    result = {}
    for name in METHODS:
        times[name] = [row[name] for row in rounds]
        check(all(type(t) is int and t>0 for t in times[name]), "invalid measured duration")
        rss = [row[name] for row in probes]
        for row in rss:
            check(row["digest"]==panel["case"]["digest"], "incorrect memory result")
            check(0 < row["base"] <= row["peak"] and row["increase"]==row["peak"]-row["base"], "RSS")
        result[name] = {"ns":median(times[name]), **{k:median(row[k] for row in rss)
                                                  for k in ("base","peak","increase")}}
    for name in METHODS[1:]:
        result[name].update(paired(times[METHODS[0]],times[name]),
            memory=memory(result[METHODS[0]]["increase"],result[name]["increase"]))
    return result


def read(name):
    return json.loads((DATA/name).read_text())


def audit(regenerate=False):
    candidate=read("candidate.json")
    check(candidate["sources"]==sources(), "candidate sources changed")
    draw=read("draw.json")
    check(draw["candidate"]==fingerprint(DATA/"candidate.json"), "candidate digest")
    seed=draw["seed"]
    check(len(bytes.fromhex(seed))==32, "invalid draw")
    index=read("index.json")
    files=["candidate.json","draw.json","checks.json",*[p+".json" for p in PROFILES]]
    check(index["hashes"]=={f:fingerprint(DATA/f) for f in files}, "evidence hashes")
    checks=read("checks.json")
    check(len(checks)==120 and sum(not r["changes"] for r in checks)==24, "validation panel")
    if regenerate:
        check(checks==[describe(case) for case in cases(seed)], "correctness replay")
    for p in PROFILES:
        panel=read(p+".json")
        check(index["results"][p]==summarize(panel), "measurement audit: "+p)
        if regenerate:
            check(describe(previous.c.profiles(seed,p))==panel["case"], "profile replay: "+p)
    return index["results"]
