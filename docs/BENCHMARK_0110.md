# Prompt 28: independent v0.10.0 parser qualification

This study evaluates the retained v0.10.0 parser on a separate synthetic draw. It does not measure the speed of complete audit reports or establish a win for a new parser.

Native RebateCheck, compiler-free RebateCheck, Polars 2.2.0 and DuckDB 2.0.1 matched the independent Decimal oracle and planted labels on all 127 pairs (786,294 records and 21,343 changed keys). Zero false alerts and zero misses. 24 pairs had no changes.

## Latency and paired decisions

| Profile | RebateCheck ms | Polars ms | vs Polars (W/L/T) | DuckDB ms | vs DuckDB (W/L/T) |
|---|---:|---:|---|---:|---|
| tiny | 0.233 | 6.737 | win (15/0/0) | 9.999 | win (15/0/0) |
| medium | 13.967 | 20.055 | win (15/0/0) | 24.803 | win (15/0/0) |
| dense | 107.630 | 78.284 | loss (0/15/0) | 97.845 | unclear (2/13/0) |
| needle | 105.353 | 68.200 | loss (0/15/0) | 88.517 | loss (1/14/0) |
| mixed | 114.730 | 81.779 | loss (0/15/0) | 92.704 | loss (0/15/0) |
| wide | 149.884 | 91.177 | loss (0/15/0) | 116.328 | loss (0/15/0) |
| report_storm | 108.052 | 76.281 | loss (1/14/0) | 101.815 | unclear (4/11/0) |

## Peak resident memory

Each entry is total peak / additional peak in MiB. The verdict is for additional memory.

| Profile | RebateCheck | Polars | vs Polars | DuckDB | vs DuckDB |
|---|---:|---:|---|---:|---|
| tiny | 12.52 / 0.04 | 94.17 / 32.64 | win | 88.33 / 8.04 | win |
| medium | 17.09 / 3.61 | 100.27 / 37.65 | win | 92.42 / 11.14 | win |
| dense | 46.27 / 27.04 | 125.58 / 57.32 | win | 110.09 / 23.05 | loss |
| needle | 44.89 / 24.83 | 121.73 / 52.63 | win | 107.28 / 19.41 | loss |
| mixed | 49.63 / 29.19 | 124.03 / 54.55 | win | 109.49 / 21.24 | loss |
| wide | 71.84 / 38.81 | 136.60 / 54.52 | win | 133.23 / 32.39 | loss |
| report_storm | 39.73 / 21.70 | 124.23 / 57.16 | win | 108.47 / 22.63 | unclear |

## Preregistered outcomes

- **Polars:** 2/7 clear speed leads (target four: missed); 7/7 clear incremental memory leads (target four: met). Lower total peak on 7/7 profiles.
- **DuckDB:** 2/7 clear speed leads (target four: missed); 2/7 clear incremental memory leads (target four: missed). Lower total peak on 7/7 profiles.

Linux x86-64, Intel Xeon Platinum 8573C, CPython 3.12.16; single thread with pinned runtime dependencies. 315 timed calls and 63 isolated RSS samples. Decision thresholds and full procedure: [frozen protocol](STUDY_0110.md). [Raw results and hashes](../benchmarks/v090/evidence_0110/index.json). Read or replay in an isolated checkout of the evidence commit; later source edits are intentionally rejected by the audit. No customer data or vendor-format certification.
