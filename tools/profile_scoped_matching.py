"""Profile exact scoped matching on development fixtures, never on sealed data."""
import argparse
import csv
import json
import random
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmarks.v040.challenge import serialize
from benchmarks.v070.challenge import oracle
from benchmarks.v0100.history import modules_at
from rebatecheck import changes, inputs


def fixture(rows, shared_claims, use_unicode, escaped=False):
    groups = {"claims": [], "responses": [], "postings": []}
    sized_id = "é" if use_unicode else "e-"
    truth = set()
    updated = []
    for i in range(rows):
        key = ("S" + str(i % 32).zfill(2), "branch",
               sized_id + str(i // 32 if shared_claims else i).zfill(6), "01")
        sku = sized_id + '"sku"' + str(i).zfill(6) if escaped else sized_id + "sku"
        row = [*key, sku, 10001]
        groups["claims"].append(row)
        if i % 31 == 0:
            updated.append([*row[:-1], row[-1] + 1])
            truth.add(("claims", "modified", *key))
        else:
            updated.append(row)
    before = serialize(groups, random.Random("development-28/scoped-matching/old"), False, False)
    after = serialize({**groups, "claims": updated},
                      random.Random("development-28/scoped-matching/new"), False, False)
    assert oracle(*before, *after) == truth
    return before, after, truth


def profile(baseline, rows, shared_claims, use_unicode, escaped=False):
    before, after, truth = fixture(rows, shared_claims, use_unicode, escaped)
    old_inputs, old, _ = baseline
    data = before[0]["claims"]
    reader = inputs._native
    def tokenize():
        return sum(1 for _ in reader.tokenize(data, csv.field_size_limit(), inputs._tail_reader))
    assert tokenize() == rows + 1
    def indexes():
        return inputs._parse_indexes(*before, None, known={})
    def current_against_prior(prior, known):
        found = set()
        inputs._parse_indexes(*after, None, prior=prior.rows, findings=found, known=known)
        return found
    stages = ("lexical_full_claims", "reference_indexes", "validated_current_match",
              "baseline_preflight", "candidate_preflight")
    samples = {stage: [] for stage in stages}
    assert old_inputs._native is not None
    assert old.changed_csv_keys(*before, *after) == changes.changed_csv_keys(*before, *after) == truth
    with patch.object(inputs, "_native", None):
        assert changes.changed_csv_keys(*before, *after) == truth
    for i in range(15):
        for j in range(len(stages)):
            stage = stages[(j + i) % len(stages)]
            if stage == "validated_current_match":
                # The native pass marks reference entries seen. Do not reuse indexes.
                known = {}
                prior = inputs._parse_indexes(*before, None, known=known)
            start = perf_counter_ns()
            if stage == "lexical_full_claims":
                actual = tokenize()
            elif stage == "reference_indexes":
                actual = indexes()
            elif stage == "validated_current_match":
                actual = current_against_prior(prior, known)
            elif stage == "baseline_preflight":
                actual = old.changed_csv_keys(*before, *after)
            else:
                actual = changes.changed_csv_keys(*before, *after)
            elapsed_ms = (perf_counter_ns() - start) / 1e6
            if stage.endswith("preflight") or stage == "validated_current_match":
                assert actual == truth
            elif stage == "lexical_full_claims":
                assert actual == rows + 1
            samples[stage].append(elapsed_ms)
            del actual
    return {"rows_per_export": rows, "shared_claim_ids_across_scopes": shared_claims,
            "unicode": use_unicode, "escaped_skus": escaped, "claim_bytes": len(data), "changed_keys": len(truth),
            "samples_ms": samples, "medians_ms": {k: median(v) for k, v in samples.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--rows", type=int, nargs="+", default=[256, 12000])
    parser.add_argument("--escaped", action="store_true", help="Use unique SKUs with doubled quotes")
    args = parser.parse_args()
    if any(not 1 <= rows <= 25000 for rows in args.rows):
        parser.error("--rows must be between 1 and 25000")
    if inputs._native is None:
        parser.error("Build the local native extension first")
    with modules_at(args.baseline.resolve()) as baseline:
        for rows in args.rows:
            for shared in (False, True):
                for use_unicode in (False, True):
                    print(json.dumps(profile(baseline, rows, shared, use_unicode, args.escaped)), flush=True)


if __name__ == "__main__":
    main()
