"""Dependency-free scoring and replay for the 0.2.0 candidate."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from statistics import median

from benchmarks import history, protocol as p, run
from benchmarks.v010 import engine as earlier, inputs as original
from rebatecheck import engine, inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SIZES = (16, 256, 2048, 8192)
ROUNDS = 15
COUNT = 600
METHODS = ("rebatecheck", "python", "csv_diff", "pandas", "reconcile")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_protocol():
    for line in (HERE / "protocol.sha256").read_text().splitlines():
        sha, relative = line.split("  ")
        if digest(ROOT / relative) != sha:
            raise RuntimeError(f"Frozen study mismatch for {relative}")


def fingerprints():
    check_protocol()
    history.verify()
    files = [ROOT / "pyproject.toml", ROOT / "docs/STUDY_020.md", HERE / "protocol.sha256",
             ROOT / "benchmarks/external-results.json", ROOT / "benchmarks/candidate.json",
             ROOT / "examples/controls.json", ROOT / "examples/note-policy.json"]
    for folder in ("rebatecheck", "benchmarks", "benchmarks/v010", "benchmarks/v020"):
        files.extend((ROOT / folder).glob("*.py"))
    files.extend((ROOT / "rebatecheck").glob("*.css"))
    files.extend((ROOT / "rebatecheck/sample").glob("*.csv"))
    return {f.relative_to(ROOT).as_posix(): digest(f) for f in sorted(files)}


def locked_seed():
    candidate = HERE / "candidate.json"
    draw = json.loads((HERE / "draw.json").read_bytes())
    if (draw["candidate_sha256"] != digest(candidate) or
            json.loads(candidate.read_bytes()) != fingerprints()):
        raise RuntimeError("Candidate differs from the frozen 0.2.0 measurement")
    if len(bytes.fromhex(draw["seed"])) != 16:
        raise RuntimeError("Invalid release draw")
    return draw["seed"]


def compare(samples, control):
    for series in (samples, control):
        if len(series) != ROUNDS or any(type(ns) is not int or ns <= 0 for ns in series):
            raise ValueError("Expected exactly 15 positive integer nanosecond timings")
    wins = sum(x < y for x, y in zip(samples, control))
    losses = sum(x > y for x, y in zip(samples, control))
    ours, theirs = median(samples), median(control)
    outcome = "inconclusive"
    if wins >= 12 and 10 * ours <= 9 * theirs:
        outcome = "faster"
    elif losses >= 12 and 10 * theirs <= 9 * ours:
        outcome = "slower"
    return {"wins": wins, "losses": losses, "outcome": outcome}


def previous(raw):
    return earlier.reconcile(original.parse(raw), p.APPROVALS)


def current(raw):
    return engine.reconcile(inputs.parse(raw), p.APPROVALS)


def challenge(rows):
    """The untouched generating records stand in for independent control totals."""
    amounts = {"claims": 5, "responses": 8, "postings": 4}
    controls = {name: {"rows": len(data),
                       "usd": p.money(sum(int(r[amounts[name]].replace(".", "")) for r in data))}
                for name, data in rows.items()}
    def checked(source):
        return engine.reconcile(inputs.parse(p.raw_files(source), controls=controls), p.APPROVALS)

    if checked(rows)["exceptions"]:
        raise AssertionError("Expected a balanced starting batch")
    claim = rows["claims"][0][:4]
    reply = next(r for r in rows["responses"] if r[:4] == claim)
    memo = [*claim[:2], reply[7]]
    refs = {"claims": claim, "responses": claim, "postings": memo}
    omitted = {name: [r for r in data if r[:len(refs[name])] != refs[name]]
               for name, data in rows.items()}
    altered = deepcopy(rows)
    for name, ref in refs.items():
        line = next(r for r in altered[name] if r[:len(ref)] == ref)
        col = amounts[name]
        line[col] = p.money(int(line[col].replace(".", "")) + 1)
    for corrupted in (omitted, altered):
        if current(p.raw_files(corrupted))["exceptions"]:
            raise AssertionError("Challenge must still balance without controls")
        try:
            checked(corrupted)
        except ValueError as exc:
            if "control expected" not in str(exc):
                raise
        else:
            raise AssertionError("Inconsistent source totals were accepted")
    return {"accepted": 1, "omission": 1, "substitution": 1}


def evaluate(seed, count):
    stats = run.evaluate(seed, count)
    checks = Counter()
    identical = 0
    for index, (data, truth) in enumerate(p.cases(seed, count)):
        raw = p.raw_files(data)
        actual = current(raw)
        if actual != previous(raw) or run.keys(actual) != truth:
            raise AssertionError(f"Review mismatch in batch {index}")
        identical += 1
        if index % 5 == 0:
            checks.update(challenge(data))
    return {"seed": seed, **stats, "identical_reports": identical, "controls": dict(checks)}


def replay():
    computed = evaluate(locked_seed(), COUNT)
    if computed != json.loads((HERE / "results.json").read_bytes()):
        raise RuntimeError("Results differ from the stored release")
    return computed
