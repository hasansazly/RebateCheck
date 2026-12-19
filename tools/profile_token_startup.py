"""Prompt 28 development-only tokenizer constructor/first-row microprobe."""
import argparse
import csv
import gc
import json
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmarks.v0100 import history
from rebatecheck import inputs

def measure(factories, blob, consume):
    limit = csv.field_size_limit()
    callbacks = [make.tokenize for make in factories]
    ops = [(lambda f=f: next(f(blob, limit, inputs._tail_reader))) if consume
           else (lambda f=f: f(blob, limit, inputs._tail_reader)) for f in callbacks]
    assert all(next(f(blob, limit, inputs._tail_reader)) == ["scope","identifier"] for f in callbacks)
    samples = [[], []]
    repeats = 10000
    for i in range(21):
        for j in (i % 2, 1 - i % 2):
            op = ops[j]
            start = perf_counter_ns()
            for _ in range(repeats):
                op()
            samples[j].append((perf_counter_ns()-start)/repeats)
    return {"bytes": len(blob), "operation": "open/read first row/close" if consume else "open/close",
            "baseline_ns": samples[0], "adaptive_ns": samples[1],
            "medians_ns": list(map(median, samples)), "repetitions_per_sample": repeats}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="isolated v0.10.0 checkout with native build")
    args = parser.parse_args()
    with history.modules_at(args.baseline.resolve()) as (old, _, _):
        if old._native is None or inputs._native is None:
            parser.error("Build both native extensions before running this probe")
        was_enabled = gc.isenabled()
        gc.disable()
        try:
            for rows in (1, 55, 500, 3000, 10000):
                blob = b"scope,identifier\r\n" + b"branch-01,claim-001\r\n" * rows
                for consume in (False, True):
                    print(json.dumps(measure([old._native, inputs._native], blob, consume)), flush=True)
        finally:
            if was_enabled:
                gc.enable()


if __name__ == "__main__":
    main()
