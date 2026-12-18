# RebateCheck 0.2.0 performance and accuracy

**A full report took 166.96 ms versus 313.35 ms in 0.1.0** at the largest size, with the same output. That is 46.7% less time on this machine. With independent counts and totals, the new controls rejected every simulated incomplete or substituted export set. The equally configured reference tied on detection.

[Plan set before optimization](STUDY_020.md) · [Source review](SOURCE_REVIEW.md) · [Previous study](BENCHMARK.md) · [Every timing sample](../benchmarks/v020/timings.json) · [All scores](../benchmarks/v020/results.json)

## Accuracy

One fresh draw contained **600 synthetic batches** with 34,392 records, including 120 clean batches. The generator defines the expected answer at the point where it plants an error. Each unique claim line or memo counts once even if it has several reasons. There were 1,068 claim and 318 memo issues. The full reports matched the previous implementation on all 600 batches without optional controls.

| Full comparison | Correct alerts | Extra alerts | Missed | F1 |
|---|---:|---:|---:|---:|
| Flag every issued note | 1,386 | 1,328 | 0 | 67.61% |
| Ignore issued notes | 1,157 | 0 | 229 | 90.99% |
| Reference with the same approval | 1,386 | 0 | 0 | 100% |
| RebateCheck with the approval | 1,386 | 0 | 0 | 100% |

The [approval](../examples/note-policy.json) explicitly identifies a routine phrase for one fictional supplier. The generator uses that assumption in its labels. Default behavior flags issued notes. Matching the configured reference is evidence of rule fidelity. It does not establish a real-world accuracy rate.

### Can a balanced file set still be incomplete?

For each of the 120 clean batches, the test retained the original counts and amounts separately. It then removed a claim and all related responses and postings. A second variant increased a matched claim, issued amount and posting by one cent each. All 240 altered sets still balanced on their own.

**The independent checks accepted 120/120 unchanged sets and rejected 240/240 altered sets.** These tests give the checker additional information. A change that preserves every independently supplied count and total could still pass. The controls do not establish the identity of an omitted transaction.

## Full workflow from three CSVs through source evidence

Median milliseconds, with validation, SHA-256, exact matching and construction of the report in memory. No export rendering is timed. The size is the number of simulated claim positions before deletions. The records column counts actual rows in the three files.

| Positions | Records | 0.1.0 | 0.2.0 | Less time | Faster rounds |
|---:|---:|---:|---:|---:|---:|
| 16 | 58 | 0.484 | 0.315 | 34.8% | 12/15 |
| 256 | 928 | 6.379 | 4.329 | 32.1% | 15/15 |
| 2,048 | 7,362 | 56.199 | 32.120 | 42.8% | 15/15 |
| 8,192 | 29,399 | 313.353 | 166.957 | 46.7% | 15/15 |

The 20% target at the largest size was met. At that size the separate Python allocation measurement fell from 30,510,879 bytes to 15,847,842 bytes, a 48.1% reduction. These are tracemalloc peaks for this workflow. They exclude interpreter and native process memory.

## Shared memo task

Every method identified exactly **318/318** planted memo issues with zero false alerts across all 600 batches, in both panels. These are a subset of the full review keys. The goal here is to identify mismatched supplier, branch and memo combinations after grouping splits. The checks produce sets of keys. Timings exclude claim checks and evidence rendering. Compare methods within each table.

Each cell gives median milliseconds. A letter records the comparison of RebateCheck with the column method. **W** means RebateCheck took at least 10% less time and was faster in at least 12 of the 15 paired rounds. **L** means the other method met the same rule. **–** indicates an inconclusive difference. The 16-position timing case was clean. The other cases had 6, 58 and 263 memo findings.

### Starting with two CSV files in memory

| Positions | RebateCheck | Two-map Python | csv-diff | pandas | reconcile |
|---:|---:|---:|---:|---:|---:|
| 16 | 0.2769 | 0.2349 – | 0.1853 L | 6.5472 W | 0.4340 W |
| 256 | 2.5996 | 2.4894 – | 2.8029 – | 7.8389 W | 5.6750 W |
| 2,048 | 22.0595 | 26.4204 – | 26.2571 W | 22.3980 – | 74.2926 W |
| 8,192 | 103.4977 | 87.8594 – | 98.3887 – | 51.2600 L | 278.5407 W |

RebateCheck took less time than the tested reconcile workflow at all four sizes. The pandas workflow was faster on the largest files, taking 51.26 ms against 103.50 ms. The csv-diff workflow was faster on the smallest input. At 2,048 positions RebateCheck beat csv-diff. The other differences with csv-diff were inconclusive. No comparison against the two-map Python control met the threshold on raw CSV.

RebateCheck and the Python control both validate the input. The three external workflows use the previously published [grouped adapters](../benchmarks/external.py) and trust the generated schema. The csv-diff and reconcile adapters include CSV parsing, Decimal grouping and JSON ID encoding. The pandas adapter reads strings, sums bounded integer cents and aligns grouped indexes. This panel compares those specific workflows.

### Starting with identical validated rows

| Positions | RebateCheck | Two-map Python | csv-diff | pandas | reconcile |
|---:|---:|---:|---:|---:|---:|
| 16 | 0.0127 | 0.0138 – | 0.0256 W | 1.2210 W | 0.1839 W |
| 256 | 0.1529 | 0.1687 – | 0.3057 W | 1.7633 W | 2.7446 W |
| 2,048 | 1.1862 | 1.5147 W | 2.6828 W | 4.5383 W | 20.6187 W |
| 8,192 | 6.4709 | 7.8796 W | 12.2862 W | 15.6683 W | 119.8518 W |

On these rows, RebateCheck met the speed rule against all three external adapters at every size. At the largest size it took 6.47 ms, versus 12.29 ms with csv-diff, 15.67 ms with pandas and 119.85 ms with reconcile. The plain Python control was much closer at 7.88 ms. Compared with that control the two smallest sizes were inconclusive.

Each method starts with the same validated records and counts its own conversions. RebateCheck updates a single signed balance per key. The Python control uses two maps. The csv-diff adapter groups both sides first, uses tuple IDs and calls compare. The pandas adapter performs a single signed groupby. The reconcile adapter groups splits before calling match, with unique mapped IDs and zero tolerance. Some tools build richer intermediate objects. The measured differences include adapter work, so they cannot establish a general speed ranking.

## Reproduction and limits

The [plan commit](https://github.com/hasansazly/RebateCheck/commit/4240825eb2ce208ea89800c9487f3d2e3e59c469) preceded optimization. The [35-file lock commit](https://github.com/hasansazly/RebateCheck/commit/63a4b186e259ec1a931407ed7735ad0adbe3bae9) preceded the [one draw](../benchmarks/v020/draw.json). The [manifest](../benchmarks/v020/candidate.json) covers all app modules, historical comparators and scoring code. Once published, this seed is suitable only for regression checks.

From the repository root, run the first two commands with Python 3.11+ and no extra dependencies. The third command also requires the build tools listed in the README. It checks raw samples and medians against the stored evidence.

    python3 -m benchmarks.history
    python3 -m benchmarks.v030.legacy
    python3 tools/verify.py

For a fresh **0.2.0 timing replay**, first use [the exact historical source](https://github.com/hasansazly/RebateCheck/tree/24b239183792e8c94ab0799040d3a208a845a11e). Follow the dependency installation and pinned checkout in [the external setup](OPEN_COMPARISON.md). Run the command below in that environment in place of the 0.1.0 command. The harness checks package sources against the earlier fingerprints before measuring. Keep new timings separate.

    PYTHONHASHSEED=0 PYTHONPATH=../reconcile-comparator/src python -m benchmarks.v020.timing > ../timing-replay.json

This run used Linux x86-64 and CPython 3.12.16. External methods used pandas 2.2.3, NumPy 2.3.5, csv-diff 1.2, Dictdiffer 0.9.0 and opensyndicate/reconcile 0.1.0 at the pinned commit. All methods received one warm-up and 15 timed rounds in rotating order with garbage collection enabled. Results were checked outside the timer. File access, process startup, serialization, presentation and analyst effort were excluded. Shared hosts can introduce noise. Timing rounds on the same data do not constitute independent business samples.

The developer controlled the generator, implementation and evaluation. No commercial product, production data, actual time saved or recovered funds were measured. An independent evaluation needs paired outputs and adjudicated labels from an authorized, unseen period. See [the study guide](EXTERNAL.md).
