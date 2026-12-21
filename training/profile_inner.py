"""Run with the Linux-only sampled instrumentation patch to inspect the current rows."""
import sys

from benchmarks.v090 import study
from rebatecheck import changes, inputs

SEED = "development-training-duckdb-inner03"

def main():
    if inputs._native is None:
        raise SystemExit("Build the native accelerator first.")
    for profile in ("needle", "report_storm", "wide"):
        a, ma, b, mb, truth = study.c.profiles(SEED, profile)
        args = (a, ma, b, mb)
        study.check(study.c.oracle(*args) == truth, "Independent Decimal oracle")
        for index in range(5):
            print(f"case {profile} {index}", file=sys.stderr, flush=True)
            study.check(changes.changed_csv_keys(*args) == truth, "Profiled result differs")

if __name__ == "__main__":
    main()
