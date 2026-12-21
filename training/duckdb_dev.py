"""Compare the training branch, immutable RC, and pinned DuckDB on development data."""
import argparse
import gc
from importlib.metadata import version
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from unittest.mock import patch

from benchmarks.v0100.history import modules_at
from benchmarks.v090 import study
from benchmarks.v090.engines import engine
from rebatecheck import changes, inputs

SEED = "development-training-duckdb-gap-01"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--seed", default=SEED, help="Development dataset only")
    parser.add_argument("--comparison-name", choices=("RC", "parent"), default="RC")
    parser.add_argument("--unique-scopes", action="store_true",
                        help="Stress case outside the seven official profiles")
    args = parser.parse_args()
    study.check(inputs._native is not None and gc.isenabled(), "Build native; enable GC")
    flags = ("POLARS_MAX_THREADS", "OPENBLAS_NUM_THREADS", "PYTHONHASHSEED")
    study.check(tuple(os.getenv(k) for k in flags) == ("1","1","0"), "Set all benchmark flags")
    expected = next(x.split("==")[1] for x in
        (study.DATA.parent/"requirements.txt").read_text().splitlines() if x.startswith("duckdb=="))
    study.check(version("duckdb") == expected, "Use the existing pinned DuckDB")
    duckdb = engine("DuckDB")
    with modules_at(args.baseline.resolve()) as (old_inputs, baseline, _):
        study.check(old_inputs._native is not None, "Build baseline native")
        methods = {"training": changes.changed_csv_keys, args.comparison_name: baseline.changed_csv_keys,
                   "DuckDB": duckdb}
        order = list(methods)
        if args.unique_scopes:
            from .duckdb_memory import unique_scopes
        for profile in (("unique_scopes",) if args.unique_scopes else study.PROFILES):
            a,ma,b,mb,truth = unique_scopes() if args.unique_scopes else study.c.profiles(args.seed,profile)
            args4 = a,ma,b,mb
            study.check(study.c.oracle(*args4) == truth, "Independent oracle")
            with patch.object(inputs,"_native",None):
                study.check(changes.changed_csv_keys(*args4) == truth, "Python fallback")
            for name,call in methods.items():
                study.check(call(*args4)==truth, f"{name} preflight result")
            samples = {k: [] for k in methods}
            for i in range(15):
                for k in order[i%3:] + order[:i%3]:
                    start=perf_counter_ns()
                    out=methods[k](*args4)
                    samples[k].append(perf_counter_ns()-start)
                    study.check(out==truth,f"{k} timing result")
                    del out
            stats=study.paired(samples["training"],samples["DuckDB"])
            medians={k:median(v)/1e6 for k,v in samples.items()}
            print(json.dumps(dict(profile=profile, seed=args.seed, duckdb_version=expected,
                                  exact_changes=len(truth), samples_ns=samples, medians_ms=medians,
                                  required_reduction_pct=max(0,100*(1-0.9*medians["DuckDB"]/medians["training"])),
                                  versus_duckdb=stats)),flush=True)


if __name__ == "__main__":
    main()
