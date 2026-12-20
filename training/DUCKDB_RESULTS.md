# RebateCheck vs DuckDB: independent qualification

**PASS** for the strict six-input raw CSV changed-key benchmark. The frozen RebateCheck candidate won **7 of 7** profiles against DuckDB, including **5 of 5** large profiles. The release-candidate total-peak RSS gate passed.

Runtime source: `1a4b72b01988876ba9514d7951f9c204de34ae09`. The [protocol and source lock](DUCKDB_HOLDOUT.md) were committed before the [single independent draw](../benchmarks/v090/evidence_duckdb_fused/draw.json). Audit, fixture replay and crosscheck verified the [sealed evidence](../benchmarks/v090/evidence_duckdb_fused/verdict.json). Native and compiler-free RebateCheck, DuckDB and Polars matched the independent Decimal oracle on **127 pairs** (120 accuracy and seven timed). The timed profiles had **19,140** exact changed keys, with no misses or false alerts. The 120 accuracy pairs had **2,201** exact changed keys.

## Median latency and paired outcomes

Times are milliseconds. W/L/T counts are RebateCheck's paired results versus the named engine; a clear win requires at least 12/15 wins and at least 10% lower median. Both comparators were pinned and ran single-threaded.

| Profile | RebateCheck | DuckDB | vs DuckDB W/L/T | DuckDB verdict | Polars | vs Polars W/L/T | Polars verdict |
|---|---:|---:|---:|---|---:|---:|---|
| [Tiny](../benchmarks/v090/evidence_duckdb_fused/tiny.json) | 0.201 | 7.787 | 15/0/0 | win | 5.771 | 15/0/0 | win |
| [Medium](../benchmarks/v090/evidence_duckdb_fused/medium.json) | 7.285 | 18.892 | 15/0/0 | win | 14.584 | 15/0/0 | win |
| [Dense](../benchmarks/v090/evidence_duckdb_fused/dense.json) | 43.605 | 72.557 | 15/0/0 | win | 61.612 | 15/0/0 | win |
| [Needle](../benchmarks/v090/evidence_duckdb_fused/needle.json) | 41.621 | 72.092 | 15/0/0 | win | 55.773 | 15/0/0 | win |
| [Mixed](../benchmarks/v090/evidence_duckdb_fused/mixed.json) | 44.456 | 68.313 | 15/0/0 | win | 59.384 | 15/0/0 | win |
| [Wide](../benchmarks/v090/evidence_duckdb_fused/wide.json) | 69.397 | 79.923 | 15/0/0 | win | 65.236 | 2/13/0 | unclear |
| [Report storm](../benchmarks/v090/evidence_duckdb_fused/report_storm.json) | 37.074 | 68.744 | 15/0/0 | win | 58.384 | 15/0/0 | win |

## Peak RSS

Each cell is total / incremental peak RSS in KiB, medians of three isolated workers. The unchanged RC ran separately on the same fixtures and was not inserted into the timed comparison.

| Profile | RebateCheck | DuckDB | Polars | Immutable RC |
|---|---:|---:|---:|---:|
| Tiny | 12,808 / 40 | 74,932 / 7,636 | 65,232 / 22,164 | 12,800 / 40 |
| Medium | 16,952 / 3,160 | 79,056 / 10,752 | 71,148 / 26,980 | 17,492 / 3,716 |
| Dense | 33,828 / 14,152 | 97,756 / 23,556 | 97,668 / 47,708 | 47,768 / 28,104 |
| Needle | 35,044 / 14,520 | 94,400 / 19,348 | 93,940 / 43,132 | 45,948 / 25,436 |
| Mixed | 37,488 / 16,568 | 96,672 / 21,236 | 95,776 / 44,580 | 50,804 / 29,900 |
| Wide | 61,640 / 27,828 | 119,828 / 31,496 | 108,548 / 44,452 | 73,552 / 39,752 |
| Report storm | 31,796 / 13,348 | 95,608 / 22,632 | 95,792 / 47,072 | 40,696 / 22,256 |

This is a synthetic changed-key preflight, not a full reconciliation or general database benchmark. The benchmark does not time the separately checked financial-control path or report generation, does not establish vendor compatibility, and does not alter the release or its earlier sealed results. The native path's fallback, controls, and full evidence remain covered by separate regression tests. All losses, unclear calls, ties, medians and samples are retained.
