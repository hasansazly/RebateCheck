# Changes

## 1.0.0rc2 · Release candidate

- Add native exact scoped CSV changed-key matching for claims, responses and postings, including quoted text and exact integer cents. Preserve the authoritative fallback, independent controls, full reports and the compiler-free build.
- On the [sealed synthetic key-only benchmark](training/DUCKDB_RESULTS.md), won all seven profiles against pinned single-threaded DuckDB. The benchmark does not measure full reports or establish real vendor compatibility.
- Document how to call the key-only Python API and verify the installed native path.

## 1.0.0rc1 · Release candidate

- Retain the verified v0.10.0 parser and the dependency-free fallback. Add adversarial regression tests and an independent [qualification study](docs/BENCHMARK_0110.md), including missed speed goals.
- Verify clean native and compiler-free source-distribution installs, CLI output and bundled demos on Linux, macOS and Windows.
- Add a [private export pilot](docs/PRIVATE_EXPORT_PILOT.md) and a [demo walkthrough](docs/DEMO_WALKTHROUGH.md). Real vendor exports have not been validated.

## 0.10.0 · Strict compact key preflight

- Store native compact payload cents and seen markers inline. Project selected fields without materializing ignored cells and validate raw money spans exactly. Retain full CSV grammar validation and the standard fallback.
- Add eight focused regression tests, both backend CI paths and the [sealed comparative study](docs/BENCHMARK_0100.md), including all missed targets.

## 0.9.0 · CSV comparison and memory study

- Added optional Polars and DuckDB comparisons, isolated memory measurements and offline verification of the [study results](docs/BENCHMARK_090.md).
- Kept the 0.8.1 application behavior and zero runtime dependencies. The full 0.8.1 source archive is preserved alongside earlier versions.

## 0.8.1 · Posting safeguards

- Reject yes/no posting identifiers and mixed transaction types in accounting mode. Recognize additional document currency labels and require a positive credit indicator when supplied.
- Document [public sample checks](docs/PUBLIC_SAMPLES.md) and their limits. No customer data or vendor connection is required.

## 0.8.0 · Accounting imports

- Added [opt-in accounting imports](docs/ACCOUNTING_IMPORT.md) for flat single-sheet XLSX, TSV and delimited UTF-8 CSV.
- Added reviewable header suggestions, original file hashes and row numbers, and optional ordering by absolute difference.
- Added local verification against independently supplied expected findings and control totals. Fixed quoted header punctuation and hidden worksheet defaults.
- Included a fictional mixed-format batch and three prepared mapping examples. Actual vendor exports still require validation.

## 0.7.0 · Complete audit reports

- Accelerated validated matching and report construction. Retained exact cents and the compiler-free path.
- Added a separate Decimal check for ordinary findings, a high-volume exception scenario and two more raw CSV comparators.
- Read [the sealed benchmark](docs/BENCHMARK_070.md) for all timing panels, including missed targets and the tiny-input slowdown. The versioned benchmark supersedes older performance references in the locked README.

## 0.6.0 · CSV processing

- Added streaming tokenization, bounded validation reuse and independent memory measurements. See [the 0.6.0 study](docs/BENCHMARK_060.md).

## 0.5.0 · Optional native strict CSV accelerator

- Optional local CPython C extension; standard CSV tokenizer and dependency-free Python fallback.
- Strict key-only raw export preflight, retaining exact validation and controls; complete reports preserve source evidence.
- Added hostile 80-column workloads, Unicode/amount differential tests and fresh paired timing study.

## 0.4.0 · Strict CSV throughput

- Schema-specialized record construction preserves exact ordered reports and diagnostics.
- New mixed-status, wide-mapped and maximum-row stress fixtures and reproducible paired benchmarks.
- Exact 0.3.0 archive remains available for isolated historical replay.

## 0.3.0 · Same-period export comparison

- Compare a second set of three exports in the browser, CLI or Python. Preserve normal claim and memo reviews and show changes with both source records.
- Use the one-cent demo to inspect two changed entries that leave every total unchanged.
- Treat an ID replacement as a removal and addition. Preserve exact cents even for large totals. Ignore file order and equivalent decimal formatting.
- Replay both historical releases and the [paired study](docs/BENCHMARK_030.md) with a total of 20 prompt suites.

## 0.2.0 · Export controls and memo review

- Compare counts and USD totals with a separate source report before accepting a batch. Available in the browser and the command line.
- Review only supplier responses and postings with `rebatecheck memos`. Inspect the original rows behind each difference.
- Reduce repeated CSV decoding, group by signed balances and build source evidence only for exceptions.
- Preserve the 0.1.0 replay, publish a separate [600-batch comparison](docs/BENCHMARK_020.md) and add 27 regression checks.

## 0.1.0 · Initial release

- Compare three USD exports locally, using a browser or the command line.
- Inspect short credits, split postings, rejected lines, holds and source references.
- Confirm reusable mappings and opt in to exact supplier-specific routine notes.
- Save HTML, JSON or CSV and rerun synthetic comparisons.
- Score external submissions separately from app tests.

## 0.6.0 — Prompt 23
- Optional streaming byte tokenizer, exact strict fallback, file-local string reuse and projected ignored columns.
- Stream current controls with exact sum beyond 64 bits; release consumed reference indexes.
- Preserve 0.5.0 archive and add independently sealed higher-margin speed, grammar and memory study.

## 0.7.0 — Prompt 24

- Build complete audit evidence without repeated row copies, accelerate singleton response matching, and optionally compare validated rows in the native extension with deterministic order.
- Add independent exact Decimal ordinary finding oracle and high-finding report stress workloads; broaden valid raw key benchmarks to indexed pandas and SQLite.
- Preserve 0.6.0 archive, raw parser, reporting contract and pure Python fallback.
