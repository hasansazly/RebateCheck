"""Problem 25: fresh CLI process latency, separately from in-process preflight."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from benchmarks.v0100.history import modules_at
from rebatecheck import inputs, changes
from .test_gate import claim, controls, files, response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    args = parser.parse_args()
    baseline = args.baseline.resolve()
    candidate = Path(__file__).resolve().parents[1]
    ids = [f"{i:04d}" for i in range(12)]

    def data(current):
        return files(
            [claim(c=k, amount="1.01" if current and k == ids[-1] else "1.00", sku="SKU") for k in ids],
            [response(k, "1.00", memo=k, claim_id=k) for k in ids],
            [["A", "N", k, k, "1.00"] for k in ids],
        )

    a, b = data(False), data(True)
    ca, cb = controls(a), controls(b)
    truth = {("claims", "modified", "A", "N", ids[-1], "01")}
    with TemporaryDirectory() as temp:
        root = Path(temp)
        for side, tables in (("earlier", a), ("current", b)):
            (root / side).mkdir()
            for table, raw in tables.items():
                (root / side / (table + ".csv")).write_bytes(raw)
        ctl = root / "controls.json"
        ctl.write_text(json.dumps(cb), encoding="utf-8")
        command = [sys.executable, "-B", "-m", "rebatecheck", "check", str(root / "current"),
                   "--against", str(root / "earlier"), "--controls", str(ctl)]

        def cli(cwd):
            result = subprocess.run(command, cwd=cwd, capture_output=True, timeout=15)
            return result

        methods = {"RC": baseline, "training": candidate}
        expected = json.loads(cli(baseline).stdout)
        panels = {"fresh_cli_ns": {k: [] for k in methods},
                  "in_process_key_ns": {k: [] for k in methods}}
        for i in range(15):
            order = tuple(methods)[::1 if i % 2 == 0 else -1]
            for name in order:
                start = perf_counter_ns()
                result = cli(methods[name])
                panels["fresh_cli_ns"][name].append(perf_counter_ns() - start)
                if result.returncode != 1 or result.stderr:
                    raise RuntimeError("CLI did not return the expected review status.")
                report = json.loads(result.stdout)
                seen = {(f["table"], f["action"], *f["key"]) for f in report["exceptions"]
                        if f["stage"] == "reference_vs_current"}
                if seen != truth or report != expected:
                    raise RuntimeError("CLI report or changed-key result differs.")

        with modules_at(baseline) as (old_inputs, old_changes, _):
            if old_inputs._native is None or inputs._native is None:
                raise RuntimeError("Build both optional accelerators before running.")
            call = {"RC": old_changes.changed_csv_keys, "training": changes.changed_csv_keys}
            for i in range(15):
                for name in tuple(methods)[::1 if i % 2 == 0 else -1]:
                    start = perf_counter_ns()
                    seen = call[name](a, None, b, None, reference_controls=ca, controls=cb)
                    panels["in_process_key_ns"][name].append(perf_counter_ns() - start)
                    if seen != truth:
                        raise RuntimeError("Preflight changed-key result differs.")
        medians = {panel: {k: median(v) / 1e6 for k, v in samples.items()}
                   for panel, samples in panels.items()}
        print(json.dumps(dict(problem=25, rows_per_table=12, exact_changes=1,
                              samples=panels, medians_ms=medians)))


if __name__ == "__main__":
    main()
