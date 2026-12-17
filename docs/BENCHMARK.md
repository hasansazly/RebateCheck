# RebateCheck 0.1.0 · benchmark report

**Result.** All 933 planted review items were flagged across 400 generated batches. A reference method with equivalent supplier approvals produced the same result. This dataset tests arithmetic, matching, splits and exact note policies. The same developer designed the generator and application. It does not represent observed accuracy on any distributor.

## What was tested

The original project used 24 illustrative batches. They remain a regression suite. The separate development study used 80 generated batches. For this release, source and scoring rules were fingerprinted before generating a single random seed. All 400 new batches were processed. Eighty were clean. They contained 23,005 source records across the three files, including 6,400 submitted or simulated claim positions before deletions. A review item is one unique claim line or one unique credit memo that requires follow-up. Multiple reasons on the same key count once.

| Full task on 400 batches | Correct alerts | False alarms | Missed | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Flag all issued notes | 933 | 864 | 0 | 51.92% | 100% | 68.35% |
| Ignore all issued notes | 769 | 0 | 164 | 100% | 82.42% | 90.36% |
| Same approved-note policy in reference code | 933 | 0 | 0 | 100% | 100% | 100% |
| **RebateCheck with the approved-note policy** | **933** | **0** | **0** | **100%** | **100%** | **100%** |

The test policy explicitly marks one recurring phrase as routine for one fictional supplier. That information is also encoded in the label rule. The 864 avoided false alarms are conditional on this policy. With no approvals the app conservatively flags every issued note. The high score is expected on a deterministic simulation. It tells us the implementation matches the rulebook.

## Actual open-source comparison on memo matching

Of 6,276 distinct memo keys, 3,402 involved multiple rows on at least one side. Exactly 203 needed review. These are a subset of the 933 above. The other 730 are claim-line issues. All comparison methods received the same memo amounts and identifiers.

| Program or adapter | Correct alerts | False alarms | Missed | F1 |
|---|---:|---:|---:|---:|
| opensyndicate/reconcile 0.1.0 · raw transaction rows | 203 | 3,341 | 0 | 10.84% |
| opensyndicate/reconcile 0.1.0 · grouped by memo | 203 | 0 | 0 | 100% |
| csv-diff 1.2 · grouped by memo | 203 | 0 | 0 | 100% |
| pandas 2.2.3 · grouped by memo | 203 | 0 | 0 | 100% |
| **RebateCheck · built-in grouping** | **203** | **0** | **0** | **100%** |

**The comparison is a tie after equivalent preparation.** Payment transactions with a repeated ID can genuinely be duplicates. Split credit postings need a different interpretation. The raw transaction run demonstrates the cost of choosing the wrong unit of comparison for this scenario. It is not a ranking of accounting products. The grouped workflows are the appropriate accuracy controls.

## Median warm processing time, milliseconds

| Claim lines | RebateCheck | reconcile with grouping | csv-diff with grouping | pandas with grouping |
|---:|---:|---:|---:|---:|
| 16 | 0.8154 | 0.6173 | 0.2576 | 9.3864 |
| 256 | 8.8870 | 8.3801 | 3.4715 | 12.2034 |
| 2,048 | 91.8955 | 79.8123 | 37.2292 | 29.4983 |
| 8,192 | 333.2000 | 295.6535 | 132.6844 | 56.6576 |

On these specific 16- and 256-line inputs, RebateCheck completed faster than this pandas implementation. At 8,192 lines pandas took about one sixth as long. The grouped csv-diff and reconcile implementations were faster than RebateCheck at every measured size. No general speed advantage was demonstrated. A timing difference of a few milliseconds may have little commercial value. The next meaningful test is total analyst time per close.

These runs used Python 3.12.16, Linux x86-64 and NumPy 2.3.5. Nine timed repetitions followed a warm-up with rotating method order. RebateCheck also read and validated the claims file and produced evidence in memory. The other tools received just the two exports needed for the memo task. File I/O, application startup and report serialization were excluded. See the [methodology and source versions](OPEN_COMPARISON.md). Timings depend on the machine.

## Reproduce and audit

For the current source checkout, run `python3 -m benchmarks.history` to reconstruct and verify this historical measurement. The commands below describe the [0.1.0 tag](https://github.com/hasansazly/RebateCheck/tree/v0.1.0). See [the new comparison](BENCHMARK_020.md) for 0.2.0.

Run these commands in the project root. The first needs no additional packages. The second prints the development comparison. The third checks the complete project after installing the build prerequisites.

    python3 -m benchmarks.freeze
    python3 -m benchmarks.run
    python3 tools/verify.py

[Candidate fingerprints](../benchmarks/candidate.json) · [Draw](../benchmarks/draw.json) · [Phase counts](../benchmarks/results.json) · [Raw timing samples](../benchmarks/external-results.json) · [Protocol](PROTOCOL.md) · [Development log](EXPERIMENTS.md)

The built-in replay verifies candidate identity and the 400-batch scores. The acceptance suite also verifies the stored optional comparison records and timing calculations. Running the external tools again requires [additional dependencies](OPEN_COMPARISON.md). A changed app must be evaluated as a new candidate. Preserve this baseline and record a fresh independent dataset before claiming an improvement. A public seed is now suitable for regression only.

**Not measured.** No Band, Speedy Labs or other commercial rebate product was benchmarked. No customer data, analyst time, recoverable dollars or real-world ROI were measured. The [external study guide](EXTERNAL.md) describes paired testing with customer-controlled evidence.
