"""Problem 27: exact dense full reconciliation, with fresh-process RSS."""
import argparse
from contextlib import nullcontext
import gc
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

from benchmarks.v0100.history import modules_at
from benchmarks.v090.worker import kib
from rebatecheck import engine, inputs
from .test_gate import claim, controls, files, response


def dense():
    key = lambda n: f"{n:05d}"
    previous = [claim(c=key(n), amount="1.00", sku="SKU") for n in range(25000)]
    current = [claim(c=key(n), amount="1.01" if n < 15000 else "1.00", sku="SKU")
               for n in (*range(23000), *range(25000, 27000))]
    responses = [response(key(n), "1.00", memo=key(n), claim_id=key(n)) for n in range(25000)]
    postings = [["A", "N", key(n), key(n), "1.00"] for n in range(25000)]
    a, b = files(previous, responses, postings), files(current, responses, postings)
    truth = {(op, "A", "N", key(n), "01")
             for op, inds in (("modified", range(15000)), ("removed", range(23000, 25000)),
                               ("added", range(25000, 27000))) for n in inds}
    return a, b, controls(a), controls(b), truth


def full(parser, core, data):
    a, b, ca, cb, _ = data
    before = parser(a, controls=ca)
    after = parser(b, controls=cb)
    return core(after, reference=before)


def verify(report, truth):
    changes = [row for row in report["exceptions"] if row["stage"] == "reference_vs_current"]
    if len(changes) != len(truth) or any(row["table"] != "claims" for row in changes):
        raise ValueError("Full report did not return the expected number of changed claims.")
    actual = set()
    for row in changes:
        op, supplier, branch, claim_id, line = row["action"], *row["key"]
        n = int(claim_id)
        sources = {
            "added": [f"Current claims.csv record {n - 1999}"],
            "removed": [f"Reference claims.csv record {n + 1}"],
            "modified": [f"Reference claims.csv record {n + 1}",
                         f"Current claims.csv record {n + 1}"],
        }
        if row["source_records"] != sources.get(op):
            raise ValueError("Full report changed the expected source record positions.")
        actual.add((op, supplier, branch, claim_id, line))
    if actual != truth:
        raise ValueError("Full report disagrees with the planted operations.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("--probe", choices=("RC", "training"))
    args = p.parse_args()
    baseline = args.baseline.resolve()
    data = dense()
    if args.probe:
        context = modules_at(baseline) if args.probe == "RC" else nullcontext((inputs, None, engine))
        with context as (backend, _, core):
            if backend._native is None:
                raise SystemExit("Build both optional accelerators before benchmarking.")
            gc.collect()
            Path("/proc/self/clear_refs").write_text("5\n")
            before = kib("VmRSS")
            report = full(backend.parse, core.reconcile, data)
            peak = kib("VmHWM")
            verify(report, data[-1])
            print(json.dumps(dict(base_kib=before, peak_kib=peak, incremental_kib=max(0, peak-before))))
        return
    labels = ("RC", "training")
    rss = {k: [] for k in labels}
    for i in range(3):
        for k in labels[::1 if i % 2 == 0 else -1]:
            cmd = [sys.executable, "-m", "training.benchmark_dense_report", str(baseline), "--probe", k]
            rss[k].append(json.loads(subprocess.check_output(cmd, timeout=90)))
    lat = {k: [] for k in labels}
    with modules_at(baseline) as (old_parser, _, old_engine):
        funcs = {"RC": (old_parser.parse, old_engine.reconcile), "training": (inputs.parse, engine.reconcile)}
        expected = full(*funcs["RC"], data)
        verify(expected, data[-1])
        for i in range(15):
            for k in labels[::1 if i % 2 == 0 else -1]:
                start = perf_counter_ns()
                report = full(*funcs[k], data)
                lat[k].append(perf_counter_ns()-start)
                if report != expected:
                    raise ValueError("Full report differs from the pinned RC.")
                del report
    counts = {op: sum(t[0] == op for t in data[-1]) for op in ("modified", "removed", "added")}
    print(json.dumps(dict(problem=27, operation="parse+full-reconcile", rows=150000,
                          changed_claims=counts, findings=len(expected["exceptions"]),
                          rss=rss, rss_median_kib={k: {m: median(r[m] for r in rows)
                              for m in rows[0]} for k, rows in rss.items()},
                          samples_ns=lat, median_ms={k:median(v)/1e6 for k,v in lat.items()})))


if __name__ == "__main__":
    main()
