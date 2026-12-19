"""Paired development-only timings; never use the sealed study seed.

Pass a directory containing the original v0.10.0 rebatecheck package with
the native extension already built. Run from the candidate checkout.
"""
import argparse
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmarks.v0100 import history
from benchmarks.v070 import challenge
from rebatecheck import changes, inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--profiles", nargs="+", default=["tiny", "medium", "dense", "needle", "mixed", "wide", "report_storm"])
    args = parser.parse_args()
    assert inputs._native is not None, "Build candidate C extension first"
    with history.modules_at(args.baseline.resolve()) as (old_inputs, old, _):
        assert old_inputs._native is not None, "Build baseline C extension first"
        for profile in args.profiles:
            a, ma, b, mb, truth = challenge.profiles("development-28/cache", profile)
            assert challenge.oracle(a, ma, b, mb) == truth
            funcs = [old.changed_csv_keys, changes.changed_csv_keys]
            for fn in funcs:
                assert fn(a, ma, b, mb) == truth
            times = [[], []]
            reps = 50 if profile == "tiny" else 1
            for i in range(12):
                for j in (i % 2, 1 - i % 2):
                    start = perf_counter_ns()
                    for _ in range(reps):
                        actual = funcs[j](a, ma, b, mb)
                        assert actual == truth
                    times[j].append((perf_counter_ns() - start) / (reps * 1e6))
            medians = list(map(median, times))
            print(json.dumps({"profile": profile, "repetitions_per_sample": reps,
                              "baseline_ms": times[0], "candidate_ms": times[1],
                              "medians_ms": medians, "lower_latency_pct":
                              (medians[0] - medians[1]) / medians[0] * 100,
                              "exact_changed_keys": len(truth)}), flush=True)


if __name__ == "__main__":
    main()
