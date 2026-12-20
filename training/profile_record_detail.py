"""Inspect reference/current row stages using the Linux-only detail patch."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import sys

from benchmarks.v090 import study
from rebatecheck import changes, inputs

SEED = "development-training-duckdb-detail09"

FIELDS = ("tokenize", "rules", "scope_and_identity", "insert_or_lookup",
          "compare_and_emit", "row_cleanup")


def summarize(path):
    samples = defaultdict(list)
    current = {}
    for line in path.read_text().splitlines():
        words = line.split()
        if words[0] == "case":
            profile, index = words[1:]
            current = {}
        elif words[0] == "detail":
            side, table, rows, count, *ns = words[1:]
            key = (profile, index, side)
            if key not in current:
                current[key] = [0] * 8
                samples[profile, side].append(current[key])
            group = current[key]
            group[0] += int(count)
            for i, value in enumerate(ns, 1):
                group[i] += int(value)
    for (profile, side), rows in samples.items():
        combined = {name: median(r[j]/r[0] for r in rows) for j, name in enumerate(FIELDS, 1)}
        print(json.dumps(dict(profile=profile, side=side, sampled_ns_per_row=combined,
                              finalize_ms=median(r[-1]/1e6 for r in rows))))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--summarize", type=Path)
    args = p.parse_args()
    if args.summarize:
        summarize(args.summarize)
        return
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
