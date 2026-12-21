"""Development-only wall times by side of the strict key-preflight path."""
import argparse
from collections import defaultdict
import json
from statistics import median
from time import perf_counter_ns
from types import SimpleNamespace
from unittest.mock import patch

from benchmarks.v090 import study
from rebatecheck import changes, inputs

SEED = "development-training-duckdb-phases-02"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", default=SEED)
    options = parser.parse_args()
    native = inputs._native
    if native is None:
        raise SystemExit("Build the native accelerator first.")
    for profile in ("needle", "report_storm", "wide"):
        a, ma, b, mb, truth = study.c.profiles(options.seed, profile)
        args = (a, ma, b, mb)
        study.check(study.c.oracle(*args) == truth, "Independent Decimal oracle")
        samples = defaultdict(list)

        def records(*record_args):
            side = "reference_records" if record_args[7] is None else "current_records"
            start = perf_counter_ns()
            result = native.records(*record_args)
            phase[side] += perf_counter_ns() - start
            return result

        wrapper = SimpleNamespace(tokenize=native.tokenize, records=records)
        for _ in range(15):
            phase = defaultdict(int)
            with patch.object(inputs, "_native", wrapper):
                start = perf_counter_ns()
                out = changes.changed_csv_keys(*args)
                phase["wall"] = perf_counter_ns() - start
            study.check(out == truth, "Profiled result differs")
            phase["other"] = phase["wall"] - phase["reference_records"] - phase["current_records"]
            del out
            for name in ("wall", "reference_records", "current_records", "other"):
                samples[name].append(phase[name])
        print(json.dumps(dict(profile=profile, seed=options.seed, changes=len(truth),
                              samples_ns=samples,
                              medians_ms={k: median(v) / 1e6 for k, v in samples.items()})),
              flush=True)


if __name__ == "__main__":
    main()
