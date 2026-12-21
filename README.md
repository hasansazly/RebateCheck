# RebateCheck

Check what you claimed, what suppliers credited and what reached your ledger. RebateCheck links each difference to the original records, even when the grand totals balance.

**1.0.0rc2 (release candidate)** · Local browser and command line · Python 3.11+ · No runtime packages or API key · MIT

[Accounting imports](docs/ACCOUNTING_IMPORT.md) · [User guide](docs/USAGE.md) · [Benchmark results](training/DUCKDB_RESULTS.md) · [Demo walkthrough](docs/DEMO_WALKTHROUGH.md) · [Changelog](CHANGELOG.md)

![Two line discrepancies disappear inside matching $200 totals](docs/assets/offsets.svg)

## Try it locally

Download and unzip the source archive, or clone the repository. Open a terminal in the folder containing this README. If you already downloaded a wheel, install it with `python -m pip install PATH_TO_WHEEL.whl` and run `rebatecheck web`.

    python3 -m rebatecheck web

On Windows, use `py -3 -m rebatecheck web` if `python3` is unavailable.

Choose **Run demo** to inspect a short credit, a hold and a missing posting. Open **View source records** on any finding. Choose **Discard batch** to clear the session. Use **Run one-cent demo** to compare two copies of the same period.

| Posting | Earlier | Current | Earlier minus current |
|---|---:|---:|---:|
| P1 | $75.00 | $74.99 | +$0.01 |
| P2 | $25.00 | $25.01 | −$0.01 |
| **Total** | **$100.00** | **$100.00** | **$0.00** |

RebateCheck flags both changed entries. Check the period, posting IDs and authorized adjustments before acting.

## Import accounting exports

Select **Accounting exports** to combine flat, single-sheet XLSX workbooks with UTF-8 CSV, semicolon or tab-separated files. The default mode uses strict CSV. Try these [fictional files](examples/accounting) together.

| Input | File | What to verify |
|---|---|---|
| Submitted claims | claims.xlsx | 5 lines requesting $3,300 |
| Supplier responses | responses.tsv | 5 events with $2,350 issued |
| Posted credits | postings.xlsx | 3 ledger postings totaling $2,150 |

Check the suggested columns, resolve blank selections and confirm the mapping. Choose **Largest absolute difference first** to review the $750 hold before the two $200 differences. Each finding represents a separate question. Adding them together can double-count money.

[View the sample report locally](examples/accounting/sample-review.html) or follow the [step-by-step import guide](docs/ACCOUNTING_IMPORT.md). The QuickBooks, NetSuite and SAP examples describe prepared layouts. See [public sample checks](docs/PUBLIC_SAMPLES.md) for tested field conventions and limitations. Complete customer exports remain unverified.

## Command line

From the project root, run the example that matches your files.

| Task | Command |
|---|---|
| Check strict CSV files | `python3 -m rebatecheck check rebatecheck/sample` |
| Check supplier memos and postings only | `python3 -m rebatecheck memos rebatecheck/sample` |
| Compare against an earlier copy | `python3 -m rebatecheck check ../current --against ../earlier` |
| Draft a mapping for review | `python3 -m rebatecheck suggest examples/accounting` |

Run the mixed-format sample with its reviewed mapping and separate control totals.

    python3 -m rebatecheck check examples/accounting --accounting --mapping examples/accounting/mapping.json --controls examples/controls.json --largest-first

The sample exits with **1** for review. For `check` and `memos`, exit **0** means no findings within scope and **2** means invalid input. Choose `--format html` or `--format csv` with `check` for an offline report or a worklist. JSON is the default. Keep outputs private and outside this project.

To check whether an import agrees with a separately reviewed set of findings, run

    python3 -m rebatecheck verify-import examples/accounting --mapping examples/accounting/mapping.json --controls examples/controls.json --expected examples/accounting/expected.json

For this command, **0** means agreement with the supplied expectations. The demo has three findings. **1** means disagreement and **2** means an invalid input or failed control. See [private validation](docs/ACCOUNTING_IMPORT.md#validate-an-import-privately).

## Scope and privacy

- Use one settled period of positive USD credits. Keep text IDs, supplier and branch consistent. Provide detail rows, without formulas or totals. Limits are 5 MiB per file and 25,000 rows per table. Additional [workbook limits](docs/ACCOUNTING_IMPORT.md#supported-inputs) apply.
- The app reads local files, validates inputs, compares integer cents and records file fingerprints. It never posts a ledger entry or submits a claim. Use independent counts and totals to help detect missing rows.
- Differences may reflect timing, approved changes or incomplete data. No finding proves a loss. The tool cannot calculate contractual eligibility or reconstruct transactions absent from every file.
- Use trusted files and keep private exports out of Git, screenshots and issue reports. See [security and retention](SECURITY.md).

## Evidence and reproduction

On the [independent blind CSV changed-key benchmark](training/DUCKDB_RESULTS.md), the native RebateCheck candidate beat pinned single-threaded DuckDB on all seven synthetic profiles, winning all 105 timed comparisons. Median latency was 13–46% lower on the five large profiles. Results matched an independent Decimal oracle on all 127 data pairs. The benchmark measured the native Python API below, not the browser, full reports, the financial-control path, or general database workloads. The portable wheel runs without the native accelerator and does not carry the timing claim.

To try the same key-only operation from Python:

```python
from rebatecheck.changes import changed_csv_keys
from rebatecheck.inputs import read_files

keys = changed_csv_keys(read_files("earlier"), None, read_files("current"), None)
for key in sorted(keys):
    print(key)
```

Each folder must contain `claims.csv`, `responses.csv` and `postings.csv` for the same settled period. Use the CLI or browser for source-linked reports. To check whether an installed build includes the native path, run `python -c "from rebatecheck import inputs; print(inputs._native is not None)"`. To reproduce the sealed measurements, use the original study checkout identified in the results; the historical evidence is not re-sealed for this package.

| Version | Scope | Result |
|---|---|---|
| 0.10.0 | [Strict large-file study](docs/BENCHMARK_0100.md) | Exact agreement on 21,378 changes across 127 synthetic pairs; 5/5 large-profile speed leads vs 0.9.0, 2/7 vs Polars and 2/7 vs DuckDB. See all losses and limits. |
| 0.9.0 | [Polars and DuckDB](docs/BENCHMARK_090.md) | All four paths matched 21,391 changes on 127 synthetic pairs. RebateCheck had the lowest total peak memory on all seven workloads. Both comparators were faster on the five large workloads. |
| 0.8.0 | [Import development checks](docs/BUILD_PROGRESS.md#prompt-25--release-acceptance) | 14 synthetic batches containing 1,050,000 delimited rows, plus a separate workbook with 25,000 claim rows |
| 0.7.0 | [Locked CSV comparison](docs/BENCHMARK_070.md) | 13,331 planted changes detected across 1,870 synthetic pairs with zero false alerts or misses |
| 0.7.0 | [Timing study](docs/STUDY_070.md) | 179 of 180 paired raw CSV measurements faster than three specific pandas and SQLite workflows. Only two of five engineering targets met. The report storm missed both thresholds and tiny raw preflight slowed down. |

The CSV timing study excluded file I/O, report rendering and the new accounting importer. It measured specific workflows on Linux. It does not establish commercial product superiority or real-world savings.

Use a virtual environment to install the package or run verification. The default source checkout works without compilation.

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -U pip "setuptools>=77" wheel
    python -m pip install .
    rebatecheck web

For the full source test suite, use `python3 tools/verify.py`. To exercise the optional native backend, run `python3 tools/build_native.py` with a C compiler and repeat the suite. Run `python3 tools/import_stress.py` to repeat the delimited stress checks. The optional spreadsheet generator in `tools/excel_stress.py` requires XlsxWriter. Reproduce the sealed historical checks in isolated directories with `python3 -m benchmarks.v080.history` and `python3 -m benchmarks.v0100.history`.

[Build history](docs/BUILD_PROGRESS.md) · [Earlier studies](docs/BENCHMARK_030.md) · [Contributor guide](CONTRIBUTING.md) · [License](LICENSE)
