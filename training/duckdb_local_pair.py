"""Balanced candidate/parent diagnostic, separate from the DuckDB panel."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from benchmarks.v0100.history import modules_at
from benchmarks.v090 import study
from rebatecheck import changes, inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("--seed", required=True)
    args = parser.parse_args()
    flags = ("POLARS_MAX_THREADS", "OPENBLAS_NUM_THREADS", "PYTHONHASHSEED")
    study.check(tuple(os.getenv(k) for k in flags) == ("1", "1", "0"), "Set benchmark flags")
    with modules_at(args.parent.resolve()) as (old_inputs, old, _):
        study.check(inputs._native is not None and old_inputs._native is not None, "Build both accelerators")
        calls = (changes.changed_csv_keys, old.changed_csv_keys)
        for profile in study.PROFILES:
            a, ma, b, mb, truth = study.c.profiles(args.seed, profile)
            params = a, ma, b, mb
            study.check(study.c.oracle(*params) == truth, "Independent Decimal oracle")
            for call in calls:
                study.check(call(*params) == truth, "Warmup differs")
            samples = [[], []]
            for i in range(15):
                for j in (i % 2, 1 - i % 2):
                    start = perf_counter_ns()
                    result = calls[j](*params)
                    samples[j].append(perf_counter_ns()-start)
                    study.check(result == truth, "Paired timing keys differ")
                    del result
            print(json.dumps(dict(profile=profile, seed=args.seed, order=["training", "parent"],
                                  samples_ns=samples, medians_ms=[median(s)/1e6 for s in samples],
                                  versus_parent=study.paired(*samples))), flush=True)


if __name__ == "__main__":
    main()
