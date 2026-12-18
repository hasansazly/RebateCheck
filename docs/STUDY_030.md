# Can two balanced exports disagree?

Study plan for 0.3.0. Set before the product change. The narrow task is to identify added, removed and modified business records in two exports of the **same** settled period. A trusted earlier copy is required. A difference deserves review. It does not establish an accounting error, loss or intent.

## Threats to correct reconciliation

A missing or substituted identity can leave counts and dollar totals unchanged. Even an exact per-claim and per-memo check can miss a one-cent transfer within a split posting, an equal-value memo swap or a coordinated item edit. Conversely, different ordering, quoting and amount formatting can make the file hashes change even when the underlying data agree.

Keep scope exact. Compare claims by supplier, branch, claim and line. Compare events and postings by supplier, branch and their respective IDs. Compare all mapped fields except record position. Normalize USD to integer cents and preserve identifiers as exact text. A new identity means one removal and one addition. No fuzzy or inferred reassignment. A record with three changes counts once. Ordinary claim and memo reviews must remain visible even when both copies are identical. A malformed or partial comparison must stop before a report is issued.

## Data and scoring

- Use the unchanged 0.2.0 app as a diagnostic. Give it the counts and amounts from the earlier files. Check that both revisions reconcile under ordinary rules. That app lacks the second record set. This demonstration is excluded from rankings.
- Generate **1,000** pairs, 200 with formatting changes only. Each revision has 32 supplier events and postings, with some split responses. Rotate through all 12 planted changes, mixing one to four per altered pair. Include scope collisions, quoted commas, IDs with leading zeros, Unicode, empty notes, shuffled columns, rows, different BOMs and decimal display. See the [generator](../benchmarks/v030/challenge.py).
- At edit time emit (table, action, scoped ID) labels. Cross-check with an independent dictionary comparison using Decimal. Retain all batches. Require exact equality of both oracles, all predicted sets, no duplicate alerts, no missed or extra keys and no false alarms on cosmetic changes. Compute precision, recall and F1 with the frozen original scorer. Equal scores tie. Invalid data and expansions into field-level evidence have separate tests.
- Additionally test all five sizing profiles on the same seed. Tiny, small, medium and dense use 8, 256, 4,096 and 25,000 supplier event positions per revision. The dense case plants a change in every group of eight. The needle case has exactly 25,000 rows in each of six files, one shared memo, totals beyond signed 64-bit cents, and a random pair of opposite one-cent posting changes. All sizes must return exact answers. Report these separately from the 1,000-pair scores.

## Comparisons

Use identical input pairs for each method. Output the set of exact table, operation and identity keys. Do not time report presentation, claim reconciliation, generation, file I/O or the oracle. Include every adapter conversion after the stated start line. Keep the optional tools and versions from [the earlier setup](OPEN_COMPARISON.md), verifying source fingerprints.

1. **Validated records.** Start with identical parsed records. Time the production comparison logic, an independent two-map Python solution, csv-diff 1.2 with Dictdiffer 0.9.0 on keyed rows, and pandas 2.2.3 using exact tabular comparisons. Exclude record numbers from values. Never form IDs by joining text with a delimiter.
2. **CSV input.** Start with the same six in-memory CSV byte strings. RebateCheck performs strict parsing including uniqueness, field validation and SHA-256. Also measure the two-map, csv-diff and pandas workflows with native reads assuming the generator's valid data. Include decimal normalization. Disclose the different validation work. This is a demanding performance comparison against tools that can skip validation.
3. **CSV with identical validation.** Each method starts with the six byte strings, runs the same production validators and then its validated comparison. This distinguishes parsing costs from matching costs. No timing is a commercial product test.

The earlier payment matcher is for settlements. It has no equivalent operation for SKU, status or arbitrary row changes, so it is out of scope. Do not represent a limited totals check as a commercial product. Test only on synthetic data.

## Decision rule

Freeze the plan, generator and scorer. Use the development seed for engineering. Before a single 128-bit release draw, hash the complete app, adapters, protocol, scoring, archived implementations and measurement code. Record the candidate digest separately. Retain the draw and all outcomes. No tuning on this draw. Reproduce deterministic scores in a fresh checkout.

Use the 0.2.0 timing rule with one warm-up and 15 measured rounds, rotating method order, garbage collection enabled, PYTHONHASHSEED=0, the monotonic high-resolution clock and output validation outside the timer. Declare a speed win only with exact answers, at least 10% lower median latency and at least 12 of 15 faster paired runs. Apply the same rule for losses. Other differences are inconclusive. Aim to win on validated records at the maximum size. Report all sizes and panels even if the target fails. Publish raw times with host and dependency versions. Treat timings as single-host observations.
