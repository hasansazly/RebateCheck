# RebateCheck 0.3.0 · When every total still balances

A $100 credit has two postings. They move from $75.00 and $25.00 to $74.99 and $25.01. Independent file totals, counts and the memo balance still agree. A reviewer who retained a trusted earlier copy can now see exactly which two postings changed. [View the example report](../examples/one-cent.html).

[Plan](STUDY_030.md) · [Generated cases](../benchmarks/v030/challenge.py) · [Raw observations](../benchmarks/v030/timings.json) · [Exact scores](../benchmarks/v030/results.json) · [Earlier study](BENCHMARK_020.md)

## What the comparison established

- **1,000 pairs, 188,000 records.** All 800 altered pairs still passed the previous version's ordinary checks with the original control counts and amounts. The new version found all 5,336 changes using a second copy. It also cleared 200 pairs with formatting changes alone. The old workflow did not receive the earlier rows and is excluded from the rankings.
- **All methods tied on accuracy.** RebateCheck, two-map Python, pandas and csv-diff each produced 5,336 correct record keys, zero misses and zero extra alerts in all three panels. Each scored 100% F1. The shared digest covers the exact sorted predictions for every batch, including clean pairs.
- **What counts as one change.** There were 2,996 modifications, 1,170 additions and 1,170 removals. The identity is scoped by supplier and branch. Replacing an ID produces two records for review. A modification of several fields under a stable ID counts once. Several record changes can correspond to one event. None establishes a dollar loss.
- **Large cases were separate.** All four methods also found the two opposite one-cent changes among 150,000 records and the 8,296 changed keys in a separate 146,876-record case. Each of the six files in the first case had 25,000 rows. The shared memo's total in cents exceeded signed 64-bit range. The full report preserved exact totals. The timing task only compares record keys.

## Speed by starting point

Medians in milliseconds. Lower is faster. Counts cover both sets of three files. Each mark describes **RebateCheck relative to that column**. W means a win, L means a loss and – means inconclusive. A win requires identical answers, a median at least 10% lower and faster results in at least 12 of 15 paired rounds. The reverse rule defines a loss. Accuracy ties are separate from timing outcomes.

### Validated rows

The clock starts after the same six files are parsed and checked. It includes grouping records by ID, converting data for each tool and identifying the exact changes.

| Case | Records | Changes | RebateCheck | Two-map Python | csv-diff | pandas |
|---|---:|---:|---:|---:|---:|---:|
| Tiny | 48 | 2 | 0.0278 | 0.0432 W | 0.1149 W | 6.64 W |
| Small | 1,504 | 10 | 0.4084 | 0.8715 W | 1.44 W | 9.35 W |
| Medium | 24,064 | 180 | 11.01 | 17.04 W | 27.49 W | 35.84 W |
| Dense | 146,876 | 8,296 | 129.26 | 176.73 W | 419.06 W | 205.60 W |
| Two edits | 150,000 | 2 | 121.05 | 175.41 W | 264.99 W | 165.07 W |

RebateCheck met the target on all five validated sizes. At 150,000 rows it used 26.7% less time than the pandas adapter and 54.3% less than the csv-diff adapter. It also used 31.0% less time than the plain Python control.

### CSV + shared checks

Each method reads all six CSVs through the same strict parser, including field rules, unique IDs and SHA-256. This includes the time to prepare the records and then compare them.

| Case | Records | Changes | RebateCheck | Two-map Python | csv-diff | pandas |
|---|---:|---:|---:|---:|---:|---:|
| Tiny | 48 | 2 | 0.4632 | 0.4546 – | 0.4950 – | 7.26 W |
| Small | 1,504 | 10 | 7.07 | 6.94 – | 7.84 – | 16.80 W |
| Medium | 24,064 | 180 | 119.04 | 122.02 – | 134.38 – | 143.05 W |
| Dense | 146,876 | 8,296 | 835.36 | 900.63 – | 1,296.44 W | 958.76 W |
| Two edits | 150,000 | 2 | 831.77 | 865.77 – | 991.22 W | 842.32 – |

On the 150,000-record case, RebateCheck was faster than csv-diff. The comparisons with two-map Python and pandas were inconclusive.

### Native CSV reads

RebateCheck checks the schema, fields and unique IDs and computes file hashes. The other workflows trust the generated schema and do less validation. All normalize money. This compares the specific workflows.

| Case | Records | Changes | RebateCheck | Two-map Python | csv-diff | pandas |
|---|---:|---:|---:|---:|---:|---:|
| Tiny | 48 | 2 | 0.4764 | 0.1621 L | 0.3159 – | 14.46 W |
| Small | 1,504 | 10 | 6.66 | 3.17 L | 4.88 L | 19.80 W |
| Medium | 24,064 | 180 | 114.05 | 59.02 L | 87.64 L | 77.90 L |
| Dense | 146,876 | 8,296 | 799.12 | 414.15 L | 733.59 – | 342.26 L |
| Two edits | 150,000 | 2 | 850.36 | 468.64 L | 643.21 L | 342.52 L |

On the 150,000-record case, RebateCheck was slower than two-map Python, csv-diff and pandas.

## Methods

The [adapters](../benchmarks/v030/timing.py) compare exactly the same table, action and scoped record identity. RebateCheck removes matches from one map of earlier rows and inspects the unmatched remainder. The Python control builds two keyed maps. The csv-diff 1.2 adapter supplies compound keys and string representations of integer cents to the real compare function. Dictdiffer 0.9.0 then compares field values. The pandas 2.2.3 adapter concatenates both tables and removes exact repeated rows on unique input identities. It uses source position to classify the remaining keys. NumPy 2.3.5 supported this run. The historical payment matcher is only a dependency of the shared version check. It has no general row-edit operation and is excluded from this study.

The generator records the expected operations at edit time. An independent Decimal-based dictionary comparison cross-checks them after CSV serialization. Shuffled rows and columns, quote changes, UTF-8 BOM, variable decimal display, reused IDs, quoted commas and Unicode occur in the test. The 12 edit types include one-cent transfers, equal-amount memo and line exchanges, item edits, new IDs and scoped supplier changes. Controls involve only formatting changes.

All timing starts with the stated in-memory input and ends with the changed key set. Each method receives a warm-up followed by 15 rounds in rotating order. Answers are checked outside the timer. The CSV panels time parsing independently so even identical paths vary between runs. Timings exclude imports, disk, ordinary claim and memo reconciliation, rendering, downloads and human work. Python 3.12.16 on a shared Linux x86-64 host, garbage collection on, PYTHONHASHSEED=0. Timing noise can change a result. The repetitions are not independent customer samples.

## Reproduce

The study was fixed at local commit f606294. The 109-file [candidate manifest](../benchmarks/v030/candidate.json) was committed at 9e0c2e9 before the [only draw](../benchmarks/v030/draw.json). SHA-256 of the manifest is `43597cb9c6c449e48252021fcbbbf9e074b36a4fde64c6f9e2ebd609b53cf5e9`. The ZIP contains the fingerprints and evidence. Commit abbreviations describe the local build history. Treat the seed as public regression data from now on.

From the unmodified source directory, Python 3.11 or newer can replay the three releases. The last command also requires the build tools in the README.

    python3 -m benchmarks.history
    python3 -m benchmarks.v030.legacy
    python3 -m benchmarks.v030
    python3 tools/verify.py

The verifier recomputes all historical and current deterministic outcomes and checks raw timing counts, medians, paired results, hashes and predictions. It does not rerun third-party software. To repeat the optional timed measurements, set up the pinned comparison environment in [the original setup](OPEN_COMPARISON.md) and replace its final command with the one below. Keep new measurements outside the source tree.

    PYTHONHASHSEED=0 PYTHONPATH=../reconcile-comparator/src python -m benchmarks.v030.timing > ../replay-030.json

## Boundaries

The developer built the workload and the product. The comparisons cover specific adapters, one machine and a synthetic distribution. The trusted reference adds information. A mistake present in both snapshots can still escape detection. Incorrect mappings or unstable IDs can produce misleading differences. A real test would need authorized exports retained at two points in the same settled period and independent reviewer labels. No commercial product, accounting system, customer, savings or cash recovery was tested.
