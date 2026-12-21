"""Development RSS panel: isolated workers, unchanged native and DuckDB adapters."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory

from benchmarks.v090 import study
from benchmarks.v090.worker import digest

from .test_gate import claim, files


def unique_scopes():
    scopes = [f"vendor{i:05d}" for i in range(25000)]
    a = files([claim(s, "N", "01", "1.00", "SKU") for s in scopes])
    b = files([claim(s, "N", "01", "1.01" if s == scopes[-1] else "1.00", "SKU")
               for s in reversed(scopes)], recode=True)
    return a, None, b, None, {("claims", "modified", scopes[-1], "N", "01", "01")}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("--seed", required=True)
    p.add_argument("--unique-scopes", action="store_true", help="One synthetic high-cardinality stress case")
    p.add_argument("--comparison-name", choices=("RC", "parent"), default="RC")
    args = p.parse_args()
    flags = ("POLARS_MAX_THREADS", "OPENBLAS_NUM_THREADS", "PYTHONHASHSEED")
    study.check(tuple(os.getenv(k) for k in flags) == ("1", "1", "0"), "Set benchmark flags")
    current = Path(__file__).resolve().parents[1]
    methods = {"training": (current, "RebateCheck"),
               args.comparison_name: (args.baseline.resolve(), "RebateCheck"),
               "DuckDB": (current, "DuckDB")}
    order = tuple(methods)
    profiles = ("unique_scopes",) if args.unique_scopes else study.PROFILES
    for profile in profiles:
        a, ma, b, mb, truth = unique_scopes() if args.unique_scopes else study.c.profiles(args.seed, profile)
        study.check(study.c.oracle(a, ma, b, mb) == truth, "Independent Decimal oracle")
        expected = digest(truth)
        samples = {k: [] for k in methods}
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            for side, inputs in (("a", a), ("b", b)):
                for table, raw in inputs.items():
                    (folder / (side + table)).write_bytes(raw)
            (folder / "maps").write_text(json.dumps([ma, mb]), encoding="utf-8")
            for i in range(3):
                for name in order[i:] + order[:i]:
                    root, engine = methods[name]
                    cmd = [sys.executable, "-m", "benchmarks.v090.worker", engine, temp]
                    result = json.loads(subprocess.check_output(cmd, cwd=root, timeout=90))
                    study.check(result["digest"] == expected, "Worker keys differ")
                    samples[name].append(result)
        medians = {k: {metric: median(row[metric] for row in rows)
                       for metric in ("base", "peak", "increase")} for k, rows in samples.items()}
        print(json.dumps(dict(profile=profile, seed=args.seed, samples=samples, medians_kib=medians)),
              flush=True)


if __name__ == "__main__":
    main()
