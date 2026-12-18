# RebateCheck 0.7.0 — Prompt 24 sealed study

## Prespecified decisions

- Parsed complete report: both dense and report storm >=15% lower median and >=12/15 paired wins: **NOT MET**.
- Raw-to-complete-report storm >=10% lower median: **NOT MET**.
- No classified full-report slowdown on seven profiles: **MET**.
- All four original pandas raw faster classifications retained: **MET**.
- No classified raw loss versus native 0.6.0: **NOT MET**.

## Accuracy

- 1,870 fresh export pairs, 579,340 source records excluding sizing profiles, 374 clean pairs.
- 13,331/13,331 planted changes, 0 false alerts, 0 misses. Precision 100.00%; recall 100.00%.
- 15,876 ordinary findings verified independently with Decimal on new pairs, plus all nine sizing profiles (below).
- 38 invalid scenarios, 6,536 lexical mutations, 21,116 grammar variants and 54 field-limit cases. Exact overflow check: 24,999,999,999,999,975,000 cents.
- Native and pure Python parser evidence, keys and full reports equal to archived 0.6.0; independent ordinary flags, signed USD, approved notes and source records on new pairs and profiles; exact JSON/CSV/HTML export hashes from independent archived exporter.

| Sizing profile | Records | Changes | Ordinary findings | Largest CSV MiB |
|---|---:|---:|---:|---:|
| tiny | 48 | 2 | 0 | 0.00 |
| medium | 24,064 | 179 | 0 | 0.30 |
| dense | 146,876 | 8,301 | 0 | 1.82 |
| needle | 150,000 | 2 | 0 | 1.92 |
| mixed | 148,364 | 207 | 1,152 | 2.05 |
| wide | 148,364 | 207 | 1,153 | 4.17 |
| hostile | 148,364 | 207 | 1,153 | 3.49 |
| near_limit | 148,364 | 207 | 1,152 | 3.43 |
| report_storm | 123,098 | 10,259 | 34,413 | 1.78 |

## Raw CSV to scoped change keys (median milliseconds; lower is better)

Same raw-byte input and exact changed-key task on all timed calls. RebateCheck performs full strict validation and hashing; independent Python/pandas/SQLite adapters assume valid generated schema, unique identities and valid money. These adapters are not full financial reconciliation engines.

| Profile | RebateCheck | 0.6.0 | Python CSV | Original pandas | Indexed pandas | SQLite |
|---|---:|---:|---:|---:|---:|---:|
| tiny | 0.342 | 0.223 | 0.171 | 15.562 | 30.454 | 1.716 |
| medium | 26.832 | 26.683 | 61.638 | 75.859 | 113.736 | 127.134 |
| dense | 249.948 | 264.874 | 471.722 | 371.987 | 521.548 | 787.328 |
| needle | 232.808 | 210.473 | 488.416 | 352.155 | 623.490 | 810.792 |
| wide | 223.048 | 234.331 | — | — | — | — |
| hostile | 267.747 | 277.812 | — | — | — | — |
| report_storm | 140.854 | 155.433 | — | — | — | — |

| Profile | Comparator | Reduction in median | Faster pairs | Slower pairs | Classification |
|---|---|---:|---:|---:|---|
| tiny | previous | -52.9% | 1/15 | 14/15 | slower |
| tiny | python | -100.2% | 0/15 | 15/15 | slower |
| tiny | pandas | +97.8% | 15/15 | 0/15 | faster |
| tiny | pandas_index | +98.9% | 15/15 | 0/15 | faster |
| tiny | sqlite | +80.1% | 15/15 | 0/15 | faster |
| medium | previous | -0.6% | 4/15 | 11/15 | inconclusive |
| medium | python | +56.5% | 14/15 | 1/15 | faster |
| medium | pandas | +64.6% | 14/15 | 1/15 | faster |
| medium | pandas_index | +76.4% | 15/15 | 0/15 | faster |
| medium | sqlite | +78.9% | 15/15 | 0/15 | faster |
| dense | previous | +5.6% | 7/15 | 8/15 | inconclusive |
| dense | python | +47.0% | 15/15 | 0/15 | faster |
| dense | pandas | +32.8% | 15/15 | 0/15 | faster |
| dense | pandas_index | +52.1% | 15/15 | 0/15 | faster |
| dense | sqlite | +68.3% | 15/15 | 0/15 | faster |
| needle | previous | -10.6% | 6/15 | 9/15 | inconclusive |
| needle | python | +52.3% | 15/15 | 0/15 | faster |
| needle | pandas | +33.9% | 15/15 | 0/15 | faster |
| needle | pandas_index | +62.7% | 15/15 | 0/15 | faster |
| needle | sqlite | +71.3% | 15/15 | 0/15 | faster |
| wide | previous | +4.8% | 11/15 | 4/15 | inconclusive |
| hostile | previous | +3.6% | 12/15 | 3/15 | inconclusive |
| report_storm | previous | +9.4% | 7/15 | 8/15 | inconclusive |

## Complete-report latency (against native 0.6.0)

| Profile | Task | 0.7.0 ms | 0.6.0 ms | Reduction | Faster pairs | Slower pairs | Classification |
|---|---|---:|---:|---:|---:|---:|---|
| tiny | parsed | 0.048 | 0.060 | +21.3% | 13/15 | 2/15 | faster |
| tiny | full | 0.267 | 0.259 | -2.8% | 7/15 | 8/15 | inconclusive |
| medium | parsed | 26.163 | 29.166 | +10.3% | 13/15 | 2/15 | faster |
| medium | full | 51.882 | 64.972 | +20.1% | 12/15 | 3/15 | faster |
| dense | parsed | 404.729 | 574.196 | +29.5% | 15/15 | 0/15 | faster |
| dense | full | 681.957 | 788.391 | +13.5% | 11/15 | 4/15 | inconclusive |
| needle | parsed | 231.270 | 306.228 | +24.5% | 12/15 | 3/15 | faster |
| needle | full | 410.917 | 500.128 | +17.8% | 14/15 | 1/15 | faster |
| wide | parsed | 267.179 | 393.129 | +32.0% | 15/15 | 0/15 | faster |
| wide | full | 584.248 | 713.514 | +18.1% | 15/15 | 0/15 | faster |
| hostile | parsed | 266.874 | 370.568 | +28.0% | 15/15 | 0/15 | faster |
| hostile | full | 611.458 | 718.389 | +14.9% | 14/15 | 1/15 | faster |
| report_storm | parsed | 1,278.583 | 1,488.664 | +14.1% | 11/15 | 4/15 | inconclusive |
| report_storm | full | 1,346.578 | 1,478.374 | +8.9% | 11/15 | 4/15 | inconclusive |

## Reproduction and limitations

- 870 timed calls; 58 warm-ups. All timed outputs checked for equality. Prior native comparisons: {'slower': 1, 'faster': 10, 'inconclusive': 10}.
- Original pandas paired wins 59/60, indexed pandas 60/60, SQLite 60/60. Individual run wins are not confidence probabilities.
- Classification frozen from prior studies: at least 12/15 paired wins and at least 10% lower median for faster; symmetrical for slower; otherwise inconclusive.
- Linux-6.18.64-x86_64-with-glibc2.41; Python 3.12.16, cc (Debian 14.2.0-19) 14.2.0; pandas 2.2.3, NumPy 2.3.5, SQLite 3.55.0; GC enabled, PYTHONHASHSEED=0.
- Native previous release built from exact archived ZIP, no edits. All samples and per-profile partials retained with source, protocol, comparator and environment digests. One fresh seed after lock; no tuning or redraw.
- Reproduce: python3 tools/build_native.py; python3 tools/verify.py; python3 -m benchmarks.v070; sha256sum -c benchmarks/v070/RESULTS.sha256. Historical replays: python3 -m benchmarks.v070.history. Optional new timing observation without overwriting results: PYTHONHASHSEED=0 python3 -m benchmarks.v070.timing (pinned pandas/NumPy).
- Timings exclude disk I/O/compilation. Parsed panel excludes parsing and measures complete in-memory report, not rendering time. No new memory probe; prior 0.6.0 RSS results preserved separately.
- Synthetic valid USD scope, Linux host only. DuckDB, Polars, Rust and commercial competitors not measured; no guarantee of universal performance, real-world accuracy or dominance. No publication, deployment or customer data.
