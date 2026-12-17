# RebateCheck

Reconcile supplier credits against claims and ledger postings before month-end close. Open any difference to see the exact CSV records behind it.

[![Tests](https://github.com/hasansazly/RebateCheck/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/hasansazly/RebateCheck/actions/workflows/test.yml) · [Downloads](https://github.com/hasansazly/RebateCheck/releases) · [User guide](docs/USAGE.md) · [Benchmarks](docs/BENCHMARK_020.md)

**Local browser and CLI** · Python 3.11+ · No runtime packages, account or API key · MIT

![Two line discrepancies disappear inside matching $200 totals](docs/assets/offsets.svg)

Try the example in the graphic with <code>python3 -m rebatecheck check examples/offsets</code>. Both lines need review, while two ledger entries correctly settle the $200 memo.

## Choose your review

| What you have | What you can check | Try it on synthetic files |
|---|---|---|
| Claims, supplier responses and ledger postings | Claim lines and memo balances | `python3 -m rebatecheck check rebatecheck/sample` |
| Responses and postings only | Issued memos against ledger postings | `python3 -m rebatecheck memos rebatecheck/sample` |
| Independent counts and dollar totals as well | Reject exports that fail those controls | `python3 -m rebatecheck check rebatecheck/sample --controls examples/controls.json` |

The controls matter when the same invoice line goes missing from every export. The remaining amounts can balance perfectly. Use counts and totals obtained separately from the source system. [See the format and limits](docs/USAGE.md#independent-export-controls).

## Try it in one minute

Unzip the repository. Open Terminal in the folder containing this README and run the following.

    python3 -m rebatecheck web

Choose **Run demo**. The supplied example has three separate review items.

| Where to look | Evidence | Next step |
|---|---|---|
| Claim 001, line 02, NE | Requested $800, issued $600 | Check the agreed price |
| Claim 001, line 03, NE | $750 on hold | Verify the requested documents |
| Memo CR02, SW | $200 issued with no posting in the file | Check whether it posted later |

**Do not add these amounts together.** A difference can reflect timing, a valid rejection or incomplete evidence. No discrepancy by itself establishes a loss or recovery.

On macOS you can also use Launch.command with Python installed. For a read-only look, open [the saved report](examples/review.html) locally. A sample is included under [rebatecheck/sample](rebatecheck/sample). No private account is required.

## Use the command line

    python3 -m rebatecheck check rebatecheck/sample
    python3 -m rebatecheck check rebatecheck/sample --format html > review.html
    python3 -m rebatecheck check rebatecheck/sample --format csv > review.csv

The sample deliberately exits with **1** for review. Exit **0** means no differences found within these checks. Exit **2** means the inputs or command are invalid. Always check the exit code. Redirect only to a new file outside your input directory.

For an installed command in a virtual environment, run the following from the source root.

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install .
    rebatecheck web

## What happens to a credit?

1. Confirm the column mapping separately for each export. The checker validates IDs, statuses and money in integer cents.
2. Match by supplier, branch, claim and line. A pair of offsetting short and excess credits can share the same grand total.
3. Group issued credits and ledger entries by supplier, branch and memo. Legitimate split postings can settle one memo.
4. Open a finding to inspect the source records. Keep a report or export the mapping for next month.

## Evidence and limits

On the largest synthetic case of 29,399 records, **0.2.0 reduced median full-report time by 46.7%** against 0.1.0, from 313.35 to 166.96 ms. Peak Python allocations fell by 48.1%. The complete reports agreed on all 600 fresh batches.

With the same approved-note policy, RebateCheck and the reference both flagged all 1,386 planted items. All grouped memo methods tied on accuracy. RebateCheck was faster than the tested pandas, csv-diff and reconcile workflows on prevalidated rows. With CSV parsing included, pandas was faster on the largest input and csv-diff was faster on the smallest.

[Full results and losses](docs/BENCHMARK_020.md) · [Study design](docs/STUDY_020.md) · [Ten codebases reviewed](docs/SOURCE_REVIEW.md) · [How to compare real outputs](docs/EXTERNAL.md)

These results cover a deterministic simulation. No commercial product, customer savings or recoverable revenue was measured.

The checker covers one completed period of positive USD credits. It does not read native ERP backups, calculate contractual eligibility, submit claims, change a ledger or reconstruct a transaction omitted from every file. It does not use a language model.

## Run every acceptance check

The app itself uses the Python standard library. Testing the installer needs modern build tools. With a virtual environment activated, run the following.

    python -m pip install -U pip "setuptools>=77" wheel
    python tools/verify.py

The [16 prompts](docs/PROMPTS.md) each have a dedicated suite. The [build record](docs/BUILD_PROGRESS.md) lists what ran. Additional real open-source tools are optional for independent comparison. The manual release workflow builds downloadable artifacts without publishing them.

[Usage](docs/USAGE.md) · [Security](SECURITY.md) · [Contribute a test](CONTRIBUTING.md) · [License](LICENSE)
