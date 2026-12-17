"""Optional paired timing study. Requires the published third-party versions."""
from decimal import Decimal
import gc
import json
import os
from pathlib import Path
import platform
from statistics import median
import sys
import time
import tracemalloc

from benchmarks import external as ext, protocol as p
from rebatecheck import engine, inputs
from . import study as s


def versions():
    sources = [ext.csv_diff, ext.dictdiffer, ext.dictdiffer.utils, ext.other,
               ext.other.matcher, ext.other.models]
    hashes = {m.__name__: s.digest(Path(m.__file__)) for m in sources}
    old = json.loads((s.ROOT / "benchmarks/external-results.json").read_bytes())
    if hashes != old["source_sha256"] or ext.pd.__version__ != "2.2.3" or ext.numpy.__version__ != "2.3.5":
        raise RuntimeError("Use the pinned comparison packages and original comparator sources")
    return {"python": platform.python_version(), "platform": platform.platform(),
            "pandas": ext.pd.__version__, "numpy": ext.numpy.__version__,
            "csv_diff": "1.2", "dictdiffer": ext.dictdiffer.__version__,
            "reconcile": ext.other.__version__, "sha256": hashes}


def totals(batch):
    """Independent two-map control, also used to prepare keyed tool inputs."""
    left, right = {}, {}
    for r in batch.rows["responses"]:
        if r["status"] == "ISSUED":
            key = r["supplier"], r["branch"], r["memo"]
            left[key] = left.get(key, 0) + r["amount"]
    for r in batch.rows["postings"]:
        key = r["supplier"], r["branch"], r["memo"]
        right[key] = right.get(key, 0) + r["amount"]
    return left, right


def python_keys(batch):
    left, right = totals(batch)
    result = {k for k, v in left.items() if right.get(k) != v}
    result.update(right.keys() - left.keys())
    return result


def csv_keys(batch):
    first, second = totals(batch)
    if not first or not second:
        return first.keys() | second.keys()
    def rows(values):
        return {k: {"key": k, "cents": v} for k, v in values.items()}
    changes = ext.csv_diff.compare(rows(first), rows(second))
    return {r["key"] for op in ("added", "removed", "changed") for r in changes[op]}


def pandas_keys(batch):
    # One signed groupby. No float alignment on keys missing from one side.
    rows = [(r["supplier"], r["branch"], r["memo"], r["amount"])
            for r in batch.rows["responses"] if r["status"] == "ISSUED"]
    rows.extend((r["supplier"], r["branch"], r["memo"], -r["amount"])
                for r in batch.rows["postings"])
    if not rows:
        return set()
    frame = ext.pd.DataFrame.from_records(rows, columns=["supplier", "branch", "memo", "net"])
    net = frame.groupby(["supplier", "branch", "memo"], sort=False)["net"].sum()
    return set(net[net != 0].index)


def reconcile_keys(batch):
    left, right = totals(batch)
    # A shared dictionary gives every composite key an unambiguous string ID.
    ids = {k: str(i) for i, k in enumerate(left.keys() | right.keys())}
    keys = {v: k for k, v in ids.items()}
    other = ext.other
    lines = [other.SettlementLine(ids[k], Decimal(v).scaleb(-2), "USD", index=i)
             for i, (k, v) in enumerate(left.items())]
    entries = [other.LedgerEntry(ids[k], Decimal(v).scaleb(-2), "USD", index=i)
               for i, (k, v) in enumerate(right.items())]
    result = other.match(lines, entries, other.MatcherConfig(amount_tolerance=Decimal(0),
                                                             date_tolerance_days=0))
    return {keys[r.transaction_id] for d in result.discrepancies
            for r in (d.settlement, d.ledger) if r is not None}


def normalized(batch):
    return set(engine.memo_deltas(batch))


def from_csv(fn):
    def run(raw):
        return {("memo", *k) for k in fn(inputs.parse_memos(raw))}
    return run


VALIDATED = dict(rebatecheck=normalized, python=python_keys, csv_diff=csv_keys,
                 pandas=pandas_keys, reconcile=reconcile_keys)
CSV = dict(rebatecheck=from_csv(normalized), python=from_csv(python_keys),
           csv_diff=ext.table_diff, pandas=ext.pandas_diff, reconcile=ext.settlement)
FULL = dict(rebatecheck=s.current, previous=s.previous)


def two(raw):
    return {key: raw[key] for key in inputs.MEMO_TABLES}


def accuracy(seed, count):
    expected = {}
    predictions = {mode: {m: {} for m in s.METHODS} for mode in ("csv", "validated")}
    for i, (data, truth) in enumerate(p.cases(seed, count)):
        expected[i] = {key for key in truth if key[0] == "memo"}
        raw = two(p.raw_files(data))
        batch = inputs.parse_memos(raw)
        for name in s.METHODS:
            predictions["csv"][name][i] = CSV[name](raw)
            predictions["validated"][name][i] = {("memo", *k) for k in VALIDATED[name](batch)}
    return {mode: {m: p.score(expected, results) for m, results in preds.items()}
            for mode, preds in predictions.items()}


def measure(methods, value, expected):
    for name, method in methods.items():
        if method(value) != expected:
            raise AssertionError(f"Warm-up output differs for {name}")
    order = list(methods)
    samples = {key: [] for key in methods}
    for _ in range(s.ROUNDS):
        for name in order:
            method = methods[name]
            start = time.perf_counter_ns()
            result = method(value)
            elapsed = time.perf_counter_ns() - start
            if result != expected:
                raise AssertionError(f"Measurement output differs for {name}")
            samples[name].append(elapsed)
            del result
        order = order[1:] + order[:1]
    return {"samples_ns": samples, "median_ns": {k: median(v) for k, v in samples.items()},
            "comparisons": {k: s.compare(samples["rebatecheck"], v)
                            for k, v in samples.items() if k != "rebatecheck"}}


def peak(method, raw):
    gc.collect()
    tracemalloc.start()
    try:
        method(raw)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def panels(seed, size):
    raw = ext.combined(seed, size)
    # Reconstruct the planted memo keys after the branch prefixes used by combined().
    expected = {("memo", k[1], f"{i}-{k[2]}", k[3])
                for i, (_, truth) in enumerate(p.cases(seed, size // 16))
                for k in truth if k[0] == "memo"}
    files = two(raw)
    batch = inputs.parse_memos(files)
    reference = s.previous(raw)
    row = {"records": reference["rows"], "memo_findings": len(expected),
           "full": measure(FULL, raw, reference),
           "validated": measure(VALIDATED, batch, {k[1:] for k in expected}),
           "csv": measure(CSV, files, expected)}
    if size == s.SIZES[-1]:
        row["full_peak_bytes"] = {name: peak(fn, raw) for name, fn in FULL.items()}
    return row


def evaluate(seed, count, sizes):
    if os.environ.get("PYTHONHASHSEED") != "0" or not gc.isenabled():
        raise RuntimeError("Set PYTHONHASHSEED=0 and leave garbage collection enabled")
    return dict(seed=seed, batches=count, versions=versions(), accuracy=accuracy(seed, count),
                sizes={str(n): panels(seed, n) for n in sizes})


if __name__ == "__main__":
    if sys.argv[1:] == ["--dev"]:
        result = evaluate("development-v020", 40, s.SIZES)
    elif len(sys.argv) == 1:
        result = evaluate(s.locked_seed(), s.COUNT, s.SIZES)
    else:
        raise SystemExit("Use --dev or omit arguments for replay")
    print(json.dumps(result, indent=2))
