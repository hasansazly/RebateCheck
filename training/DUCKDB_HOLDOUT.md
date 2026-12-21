# RebateCheck vs DuckDB: holdout preparation (no draw)

Scope: strict six-input raw CSV changed-key preflight. This is not full evidence/report generation, general database performance, or a real-vendor export test. Keep main, the release candidate and prior sealed studies unchanged.

- Admit a candidate only after fresh development panels satisfy the existing speed gate, exactness and memory checks. Commit candidate source and reviewed test changes on the training branch before drawing. Verify the compiler-free install, native install, cumulative and focused tests and independent Decimal oracle.
- Reuse the unchanged v090 adapters, generator, oracle, seven profile names, timed call boundary, and rotation of 15 paired rounds (RebateCheck, Polars, DuckDB). Use three isolated workers per method/profile for Linux total and incremental RSS. Pin the listed dependencies, single-thread settings, Python, machine/compiler and native binary fingerprint. The unchanged, prior v090/0110 evidence is out of scope.
- Before any draw, freeze the code, environment, rules, exact immutable RC checkout/binary for RSS, and a new empty evidence directory distinct from all sealed studies. The candidate-only archive and candidate digest must identify the measured source and native binary. Pre-register the RC RSS companion before the draw: same seven fixtures, same three isolated fresh processes, full digest check, no RC call inserted between the unchanged timed methods. Use the established memory classification (a material total-peak regression requires at least 1 MiB and 10% of the larger median). Reject any material total-peak regression relative to the RC. Report all incremental RSS too.
- Required speed verdict: at least 4 of 7 clear wins against DuckDB, including at least 2 of 5 large profiles. Clear means at least 12 of 15 paired wins and at least 10% lower median. Preserve losses, unclear cases, ties and Polars results; Polars is informational, not the requested gate.
- Draw exactly once for the frozen candidate using the independent v090 draw flow, run the unchanged panel, audit checksums, replay fixture identities, and crosscheck exact labels. Validate all timed profiles and 120 validation pairs against the Decimal oracle on native/compiler-free RebateCheck and both comparators. Preserve raw results even if the goal is unmet. Never tune on the holdout, repeat an unfavorable panel, or relabel results. A materially different candidate requires a distinct preregistered study with independent seeding and intact prior evidence.

This file prepares the protocol. It does not assert that a candidate has been frozen, that an independent draw exists, or that any holdout result has been obtained.

Use the untouched candidate runtime from training commit `1a4b72b01988876ba9514d7951f9c204de34ae09`. The new runner does not change the timed comparison. From the training checkout, set `POLARS_MAX_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0` and run:

1. `python -m training.duckdb_holdout dev --rc /path/to/built-rc`
2. `python -m training.duckdb_holdout lock --rc /path/to/built-rc`
3. Save the exact candidate manifest durably and verify its reported digest. Only then run `python -m training.duckdb_holdout draw --rc /path/to/built-rc --candidate DIGEST`. Save the draw durably before timing.
4. `python -m training.duckdb_holdout run --rc /path/to/built-rc` once, then `audit`, `replay`, and `crosscheck` without arguments other than their action.
5. Retain the timed panels, the locked files, and the separate `rc_rss.json` plus `verdict.json`. The latter seals the runner index, start receipt and RC memory companion. The absence of a completed verdict is not permission to choose another seed or rerun timed samples.

Evidence path: `benchmarks/v090/evidence_duckdb_fused/`. No prior study directory is modified.
