"""Diagnostic only: compare identical source/binary pairs without an engine between calls."""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from benchmarks.v0100.history import modules_at
from benchmarks.v090 import study
from rebatecheck import changes, inputs

SEED = "development-identical-control07"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("identical_checkout", type=Path)
    args = p.parse_args()
    other = args.identical_checkout.resolve()
    here = Path(__file__).resolve().parents[1]
    for rel in ("rebatecheck/changes.py", "rebatecheck/inputs.py", "rebatecheck/_native.c",
                "rebatecheck/_tokenizer.h"):
        study.check((other / rel).read_bytes() == (here / rel).read_bytes(), "Source differs")
    study.check(inputs._native is not None, "Build the native extension")
    binary = Path(inputs._native.__file__)
    study.check((other / "rebatecheck" / binary.name).read_bytes() == binary.read_bytes(),
                "Use byte-identical native binaries")
    with modules_at(other) as (_, alias, _):
        funcs = (changes.changed_csv_keys, alias.changed_csv_keys)
        for profile in ("tiny", "medium"):
            a, ma, b, mb, truth = study.c.profiles(SEED, profile)
            params = a, ma, b, mb
            study.check(study.c.oracle(*params) == truth, "Independent Decimal oracle")
            samples = [[], []]
            for call in funcs:
                study.check(call(*params) == truth, "Warmup returned different keys")
            for i in range(15):
                for j in (i % 2, 1 - i % 2):
                    start = perf_counter_ns()
                    seen = funcs[j](*params)
                    samples[j].append(perf_counter_ns()-start)
                    study.check(seen == truth, "A/A diagnostic result differs")
                    del seen
            print(json.dumps(dict(profile=profile, seed=SEED, samples_ns=samples,
                                  median_ms=[median(xs)/1e6 for xs in samples],
                                  order=["direct", "aliased"], classified=study.paired(*samples))))


if __name__ == "__main__":
    main()
