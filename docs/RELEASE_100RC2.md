# Draft GitHub prerelease: RebateCheck 1.0.0rc2

RebateCheck checks submitted claims against supplier credits and ledger postings, locally. It links findings to source records and can flag offsetting one-cent changes even when totals balance.

- The native key-only API won all seven profiles and 105 of 105 paired trials against pinned single-threaded DuckDB in the [sealed blind CSV changed-key benchmark](../training/DUCKDB_RESULTS.md). On the five large profiles, median latency was 13–46% lower. All four implementations matched an independent Decimal oracle on 127 synthetic pairs.
- This is a prerelease. The benchmark does not measure full reports, the financial-control route, vendor compatibility, or general database performance. The dependency-free portable wheel is not the benchmarked backend.
- Download the wheel for your platform (or the portable wheel), then run `python -m pip install PATH_TO_WHEEL.whl` and `rebatecheck web`. Try **Run one-cent demo** or see the [walkthrough](DEMO_WALKTHROUGH.md). The portable wheel supports Python 3.11+; native wheels have explicit Python/OS/architecture tags.
- QuickBooks, NetSuite and SAP examples are prepared layouts. Complete real vendor exports remain unverified.

## Release review

Verify source-distribution and isolated native/portable installs, installed changed-key parity, the CLI and browser demos. The CI workflow verifies packages with Python 3.12 on Windows, macOS and Linux. The source archive, portable wheel, native build for its matching platform, and SHA-256 checksums are prepared for review only. Keep the existing release and sealed evidence unchanged. Merging, tagging, GitHub Release publication, PyPI uploads and external launch posts are not part of this draft.
