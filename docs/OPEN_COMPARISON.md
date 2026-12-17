# Additional open-source comparison design

This independent extension uses the identical frozen release draw as the internal study. It does not alter the generator. It is limited to credit memos versus ledger postings. The task asks which supplier, branch and memo combinations need review, not how well a vendor manages entire agreements. It uses no sales history, private documents or language model. It is a constructed stress test, not a representative sample of actual distributors.

## Methods chosen before the release draw

- RebateCheck runs its full three-input validation and comparison. Score the memo decisions only.
- [opensyndicate/reconcile](https://github.com/opensyndicate/reconcile/tree/68d6756feb2db57aebbf5fa7bbca014ff4521852) is an MIT-licensed payment reconciliation project. Invoke its real deterministic Python match function with exact USD amounts, zero tolerance, no fees, no dates and transaction IDs encoding the composite memo key. Report the union of its discrepancy and unmatched keys. Its native units are individual transactions. Run it twice, first on the original payment rows, then with both sides summed by memo before matching. A difference in the first arm measures the cost of treating a split credit like individual payments. The grouped arm is the relevant like-for-like control.
- [csv-diff 1.2](https://github.com/simonw/csv-diff/tree/1.2) compares two keyed tables. Its adapter sums both sides first and passes a dictionary to its compare function. This avoids silent overwrites when there is more than one posting for a memo. Use Dictdiffer 0.9.0.
- [pandas 2.2.3](https://github.com/pandas-dev/pandas/tree/v2.2.3) uses two CSV reads, groupby sums and a matching outer index. It has the same composite key and exact integer cents within the bounded study range. The script records performance of this particular implementation, not the fastest possible pandas code.

## Targets and reporting

Use the first locked random 400-batch draw. Compare per-key F1 for all approaches. Require 100% coverage of the 400 batches. Do not drop clean or difficult cases. Equal F1 is a tie. Report false alarms, missed keys and any coverage failure. Report a specific advantage only where observed and state the results after grouping alongside raw matching. All outputs are checked against generated memo truth.

For context, measure end-to-end median processing time for 16, 256, 2,048 and 8,192 claim lines in one file set. The first size represents one generated batch. Larger sets re-key branches to avoid collisions. Use the same in-memory CSV bytes. The two-file methods may skip claims. RebateCheck validates all three files and builds its evidence objects. Preparation inside each method is timed. Exclude startup, imports, file I/O, user interfaces, serialization, generation and scoring. Run a warm-up for each and nine timed repetitions with rotating method order. Time only the like-for-like grouped competitors. Require identical findings for every repetition of a valid timing comparison. Report every size, including slower ones. Do not generalize host-specific timings. Development runs use a different seed and never determine which sizes appear.

## Reproduce the optional comparison

The main app and internal tests are standard library only. This script additionally requires the three projects above. Use a separate environment with Python 3.12 and install the pinned versions. The payment matcher is used directly from the pinned source tree with no optional agent. From the repository root on macOS or Linux run the following.

    python3 -m venv .venv
    . .venv/bin/activate
    python -m pip install pandas==2.2.3 numpy==2.3.5 csv-diff==1.2 dictdiffer==0.9.0
    git clone https://github.com/opensyndicate/reconcile.git ../reconcile-comparator
    git -C ../reconcile-comparator checkout --detach 68d6756feb2db57aebbf5fa7bbca014ff4521852
    PYTHONPATH=../reconcile-comparator/src python -m benchmarks.external

The recorded run used tagged csv-diff and Dictdiffer source from GitHub. The original sources are not bundled. Their file fingerprints are recorded in the result. No third-party accounts, commercial services or customer data are required. The development flag uses a separate seed. Never reroll the release seed to improve results.
