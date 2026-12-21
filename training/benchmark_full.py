"""Problem 29: full balanced-ledger reconciliation and exact source evidence."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

from benchmarks.v0100.history import modules_at
from rebatecheck import engine, inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        path = Path(temp) / "balanced"
        subprocess.run([sys.executable, "-m", "training.balanced_fixture", str(path),
                        "--seed", "training-full-29"], check=True, capture_output=True)
        a, b = (inputs.read_files(path / x) for x in ("earlier", "current"))

        def load(name):
            return json.loads((path / name).read_text(encoding="utf-8"))

        ca, cb = (load(side + "-controls.json") for side in ("earlier", "current"))
        planted = load("answer-key.json")["changes"]
        truth = {(t, op, tuple(k), old, new) for t, op, k, old, new in planted}

    def full(parser, reconcile):
        return reconcile(parser(b, controls=cb), reference=parser(a, controls=ca))

    def evidence(parse, core):
        def location(record):
            return int(record["source"].split()[-1]) + 1 if record else None
        earlier, current = parse(a, controls=ca), parse(b, controls=cb)
        return {(t, op, k, location(before), location(after))
                for t, op, k, before, after in core.differences(earlier, current)}

    with ExitStack() as stack:
        old_inputs, _, old_engine = stack.enter_context(modules_at(args.baseline.resolve()))
        if os.getenv("REBATECHECK_PURE_PYTHON") == "1":
            for module in (inputs, old_inputs):
                stack.enter_context(patch.object(module, "_native", None))
        methods = {"rc": (old_inputs.parse, old_engine.reconcile),
                   "training": (inputs.parse, engine.reconcile)}
        if (old_inputs._native is None) != (inputs._native is None):
            raise SystemExit("Use the same backend in both checkouts.")
        if evidence(old_inputs.parse, old_engine) != truth or evidence(inputs.parse, engine) != truth:
            raise ValueError("Full source evidence differs from the planted answer key.")
        expected = full(*methods["rc"])
        if expected["reference"]["changes"] != len(truth):
            raise ValueError("Full reconciliation returned a different change count.")
        samples = {k: [] for k in methods}
        for i in range(15):
            order = ("rc", "training") if i % 2 == 0 else ("training", "rc")
            for name in order:
                start = perf_counter_ns()
                result = full(*methods[name])
                samples[name].append(perf_counter_ns() - start)
                if result != expected:
                    raise ValueError("Full report differs from the pinned RC.")
                del result
        print(json.dumps(dict(problem=29, operation="parse+full-reconcile",
                              backend="native" if inputs._native is not None else "compiler-free",
                              rows=150000, exact_changes=len(truth),
                              findings=len(expected["exceptions"]), samples_ns=samples,
                              medians_ms={k: median(v) / 1e6 for k, v in samples.items()},
                              training_wins=sum(t < r for t, r in zip(samples["training"], samples["rc"])))))


if __name__ == "__main__":
    main()
