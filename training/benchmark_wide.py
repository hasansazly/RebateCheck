"""Problem 28: near-limit mapped CSV memory and latency on native Linux."""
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
from rebatecheck import changes, inputs
from .test_gate import HEAD, claim, encode, files


def wide():
    """One 80-column table near the byte limit, plus two valid companion files."""
    headings = [f"vendor_{name}" for name in HEAD["claims"]]
    headings += [f"extra_{i:02d}" for i in range(74)]
    mapping = {table: {name: name for name in cols} for table, cols in HEAD.items()}
    mapping["claims"] = dict(zip(HEAD["claims"], headings, strict=False))
    rows = 1050
    a = {**files(), "claims": encode("claims", [
        claim(c=f"{i:05d}", amount="10.00") + ["x" * 61] * 74 for i in range(rows)],
        headings=headings)}
    b = {**files(), "claims": encode("claims", [
        claim(c=f"{i:05d}", amount="10.01" if i < 30 else "10.00") + ["y" * 61] * 74
        for i in reversed(range(rows))], headings=headings, recode=True)}
    ca = {"claims": {"rows": rows, "usd": "10500.00"},
          "responses": {"rows": 0, "usd": "0.00"},
          "postings": {"rows": 0, "usd": "0.00"}}
    cb = {**ca, "claims": {"rows": rows, "usd": "10500.30"}}
    wanted = {("claims", "modified", "A", "N", f"{i:05d}", "01") for i in range(30)}
    if not all(0.85 * inputs.MAX_FILE < len(blob["claims"]) <= inputs.MAX_FILE for blob in (a, b)):
        raise ValueError("Wide fixture must approach, not exceed, the input limit.")
    return a, mapping, b, mapping, ca, cb, wanted


def run(fn, data):
    a, ma, b, mb, ca, cb, truth = data
    result = fn(a, ma, b, mb, reference_controls=ca, controls=cb)
    if result != truth:
        raise ValueError("Wide mapped result differs from the planted answer.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("--probe", choices=("RC", "training"))
    args = p.parse_args()
    baseline = args.baseline.resolve()
    data = wide()
    if args.probe:
        context = modules_at(baseline) if args.probe == "RC" else nullcontext((inputs, changes, None))
        with context as (backend, module, _):
            if backend._native is None:
                raise SystemExit("Build the native accelerator for the RSS panel.")
            gc.collect()
            Path("/proc/self/clear_refs").write_text("5\n")
            before = kib("VmRSS")
            run(module.changed_csv_keys, data)
            peak = kib("VmHWM")
            print(json.dumps(dict(base_kib=before, peak_kib=peak, incremental_kib=max(0, peak-before))))
        return
    labels = ("RC", "training")
    rss = {k: [] for k in labels}
    for i in range(5):
        for k in labels[::1 if i % 2 == 0 else -1]:
            cmd = [sys.executable, "-m", "training.benchmark_wide", str(baseline), "--probe", k]
            rss[k].append(json.loads(subprocess.check_output(cmd)))
    lat = {k: [] for k in labels}
    with modules_at(baseline) as (_, old, _):
        funcs = {"RC": old.changed_csv_keys, "training": changes.changed_csv_keys}
        for i in range(15):
            for k in labels[::1 if i % 2 == 0 else -1]:
                before = perf_counter_ns()
                run(funcs[k], data)
                lat[k].append(perf_counter_ns()-before)
    print(json.dumps(dict(problem=28, operation="mapped-key-preflight", exact_changes=len(data[-1]),
                          claim_bytes=[len(data[0]["claims"]), len(data[2]["claims"])],
                          rss=rss, rss_median_kib={k:{m: median(r[m] for r in rows)
                                                    for m in rows[0]} for k, rows in rss.items()},
                          samples_ns=lat, median_ms={k:median(v)/1e6 for k,v in lat.items()})))


if __name__ == "__main__":
    main()
