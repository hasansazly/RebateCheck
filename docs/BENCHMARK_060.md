# RebateCheck 0.6.0 — Prompt 23 sealed study

## Decisions (preregistered before implementation)

- Stretch (>=30% lower pandas median and >=14/15 paired wins on BOTH large workloads): **MET**.
- All four original pandas comparisons retain faster classification: **MET**.
- No classified full-report regression vs 0.5.0: **MET**.
- >=15% lower raw medians than native 0.5.0 on both large workloads: **MET**.
- Peak RSS target: **MET**.
No universal parser or commercial competitor win is claimed. Results concern the identical raw-byte-to-changed-key workload using the unchanged pinned pandas adapter, which assumes valid exports and performs weaker validation. Full-report speed is measured separately against previous RebateCheck.

## Accuracy and challenge

- 1,750 paired exports, 522,700 source records, 350 clean pairs (excluding scale profiles).
- 9,377/9,377 planted changes; 0 false alerts; 0 misses; precision 100.00%; recall 100.00%.
- 38 invalid-export scenarios; 6,527 lexical mutations; 21,116 short/random CSV grammar cases and 54 custom field-limit cases; exact prior diagnostics and independent Decimal keys.
- Tested exact aggregate 24,999,999,999,999,975,000 cents (> 2^64), including one-cent differences and incorrect independent controls.
- Native and compiler-free full reports and parsed evidence matched the archived release; all generated key-only results matched the independent oracle.

| Profile | Records | Changes | Largest input CSV (MiB) |
|---|---:|---:|---:|
| tiny | 48 | 2 | 0.00 |
| medium | 24,064 | 186 | 0.30 |
| dense | 146,876 | 8,257 | 1.82 |
| needle | 150,000 | 2 | 1.92 |
| mixed | 148,364 | 207 | 2.05 |
| wide | 148,364 | 207 | 4.17 |
| hostile | 148,364 | 207 | 3.49 |
| near_limit | 148,364 | 207 | 3.43 |

## Primary raw CSV benchmark

Median milliseconds (lower is better). Each method receives the same six raw CSV byte strings. RebateCheck validates complete UTF-8, syntax, mappings, exact money, duplicate identities, hashes and all schema constraints. Native Python/pandas adapters were unmodified. Every call returns exactly the expected set. No I/O or build time.

| Profile | 0.6.0 | Native 0.5.0 | Python CSV | pandas | Reduction vs pandas | Paired wins | Outcome vs pandas |
|---|---:|---:|---:|---:|---:|---:|---|
| tiny | 0.26 | 0.23 | 0.20 | 15.57 | 98.3% | 15/15 | faster |
| medium | 23.82 | 33.98 | 58.35 | 72.75 | 67.3% | 15/15 | faster |
| dense | 242.41 | 313.64 | 533.97 | 384.49 | 37.0% | 15/15 | faster |
| needle | 225.47 | 339.93 | 570.64 | 402.26 | 44.0% | 15/15 | faster |
| mixed | 218.68 | 308.73 | — | — | — | — | not tested |
| wide | 242.55 | 457.70 | — | — | — | — | not tested |
| hostile | 271.79 | 498.47 | — | — | — | — | not tested |
| near_limit | 235.88 | 357.73 | — | — | — | — | not tested |

## Materialized and full-report timing (same contracts vs previous native build)

| Profile | Task | 0.6.0 ms | 0.5.0 ms | Speed ratio | Paired wins | Classification |
|---|---|---:|---:|---:|---:|---|
| tiny | raw | 0.26 | 0.23 | 0.90× | 7/15 | inconclusive |
| tiny | materialized_raw | 0.16 | 0.18 | 1.13× | 12/15 | faster |
| tiny | full | 0.23 | 0.27 | 1.19× | 12/15 | faster |
| medium | raw | 23.82 | 33.98 | 1.43× | 13/15 | faster |
| medium | materialized_raw | 44.95 | 56.97 | 1.27× | 15/15 | faster |
| medium | full | 57.56 | 68.16 | 1.18× | 11/15 | inconclusive |
| dense | raw | 242.41 | 313.64 | 1.29× | 10/15 | inconclusive |
| dense | materialized_raw | 466.85 | 549.94 | 1.18× | 15/15 | faster |
| dense | full | 944.76 | 1,002.23 | 1.06× | 9/15 | inconclusive |
| needle | raw | 225.47 | 339.93 | 1.51× | 15/15 | faster |
| needle | materialized_raw | 469.40 | 510.25 | 1.09× | 10/15 | inconclusive |
| needle | full | 622.28 | 723.95 | 1.16× | 13/15 | faster |
| mixed | raw | 218.68 | 308.73 | 1.41× | 15/15 | faster |
| mixed | materialized_raw | 466.74 | 535.95 | 1.15× | 12/15 | faster |
| mixed | full | 672.61 | 715.84 | 1.06× | 9/15 | inconclusive |
| wide | raw | 242.55 | 457.70 | 1.89× | 15/15 | faster |
| wide | materialized_raw | 542.76 | 774.15 | 1.43× | 14/15 | faster |
| wide | full | 825.33 | 1,063.36 | 1.29× | 14/15 | faster |
| hostile | raw | 271.79 | 498.47 | 1.83× | 15/15 | faster |
| hostile | materialized_raw | 614.72 | 757.18 | 1.23× | 14/15 | faster |
| hostile | full | 740.20 | 975.18 | 1.32× | 15/15 | faster |
| near_limit | raw | 235.88 | 357.73 | 1.52× | 14/15 | faster |
| near_limit | materialized_raw | 467.59 | 597.32 | 1.28× | 14/15 | faster |
| near_limit | full | 710.22 | 796.30 | 1.12× | 15/15 | faster |

## Native Python CSV comparator

| Profile | Native Python ms | 0.6.0 ms | Wins/15 | Outcome |
|---|---:|---:|---:|---|
| tiny | 0.20 | 0.26 | 5 | inconclusive |
| medium | 58.35 | 23.82 | 14 | faster |
| dense | 533.97 | 242.41 | 15 | faster |
| needle | 570.64 | 225.47 | 15 | faster |

## Peak incremental resident memory

Linux fresh subprocesses, same raw payload loaded and both implementations imported before resetting VmHWM, GC enabled. Three repetitions per method; baseline VmRSS and post-task VmHWM recorded in KiB. This is incremental RSS, not total process memory or allocated objects; allocator reuse and OS noise can affect it.

| Profile | 0.6.0 median KiB | 0.5.0 median KiB | Reduction |
|---|---:|---:|---:|
| needle | 31,584 | 44,480 | 29.0% |
| wide | 40,084 | 68,908 | 41.8% |
| hostile | 39,872 | 57,700 | 30.9% |

## Reproduction and limits

- 840 timed calls, 56 warm-ups. Native-previous comparisons: {'faster': 18, 'slower': 0, 'inconclusive': 6}. Lower median and >=12/15 faster paired rounds for original speed classification; stretch threshold stricter.
- Linux-6.18.64-x86_64-with-glibc2.41, Python 3.12.16; cc (Debian 14.2.0-19) 14.2.0; pandas 2.2.3; NumPy 2.3.5. Each archived native comparator was built from the immutable 0.5.0 source; binary fingerprints retained per profile. Timing with GC enabled and PYTHONHASHSEED=0.
- Fresh seed drawn once after candidate lock. All raw samples, grammar digest, invalid diagnostics, separate memory probes, source/generator/comparators/environment fingerprints and archived versions retained in benchmarks/v060/. Development samples in docs/development-*-060.txt; not release evidence.
- Reproduce: python3 tools/build_native.py; python3 tools/verify.py; python3 -m benchmarks.v060; sha256sum -c benchmarks/v060/RESULTS.sha256. Historical replay: python3 -m benchmarks.v060.history. Optional independent timing rerun (pandas 2.2.3/NumPy 2.3.5 installed): PYTHONHASHSEED=0 python3 -m benchmarks.v060.timing. Never overwrite recorded evidence or tune against the release seed.
- Synthetic data only. Native Linux performance, optional compiler; no macOS/Windows timing, no real customer/commercial comparison. None of these tasks proves an unbeatable benchmark. Peak RSS is task/host-specific. Preserve every loss or inconclusive observation.

## Final verification

Clean archive extractions: all 131 compiler-free tests, 18 separate native focused/packaging tests, exact fresh release replays for both backends and historical replays passed. The native wheel was rebuilt offline from the sdist containing the tokenizer header, and the pure Python wheel was built offline. Installed into fresh separate environments, both generated identical sample reconciliation output with expected exit status 1. Logs: verification-pure-060.txt, verification-native-replay-060.txt, verification-wheel-060.txt, verification-history-060.txt, verification-status-060.txt. All five QA jobs exited 0. No sealed source changes after draw.
