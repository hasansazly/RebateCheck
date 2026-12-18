# RebateCheck 0.5.0: Prompt 22 sealed benchmark

## Decision

**Preregistered target MET.**
This is a synthetic raw-byte-to-changed-identity preflight measurement, not a general CSV parser, full reconciliation, or commercial competitor claim. The native extension is optional; compiler-free correctness is still supported.

## Correctness

- Fresh paired exports: 1,500 (300 with no changes); 416,200 source records, excluding seven scale profiles.
- Planted changes: 8,163. Correct detections: 8,163. False alerts: 0. Misses: 0. Precision 100.00%, recall 100.00%.
- 31 invalid-export mutations rejected with exact archived diagnostics; 6,536 lexical variants (4,927 accepted and 1,609 rejected).
- Both native and fallback preflight and complete report paths matched the independent Decimal oracle and 0.4.0 source records/reports for every paired case and all scale profiles. The lexical suite independently checks parser verdict and keys against the archive/oracle.
- 127 automated checks passed with the accelerator. The five added tests cover adversarial cases, maximum-size mapping, invalid diagnostics, exact controls, and repeated calls.

| Scale profile | Records | Changed keys |
|---|---:|---:|
| tiny | 48 | 2 |
| medium | 24,064 | 192 |
| dense | 146,876 | 8,371 |
| needle | 150,000 | 2 |
| mixed | 148,364 | 207 |
| wide | 148,364 | 207 |
| hostile | 148,364 | 207 |

## Timing: raw bytes to changed keys

15 timed, rotating paired observations after one warm-up per method. Median milliseconds; lower is better. Same raw bytes and exact returned keys per call. RebateCheck performs strict validation, hashes and duplicate checks; unchanged Python/pandas adapters assume valid exports and perform weaker validation. Pandas is used only on the four original simple-schema profiles. No I/O, process startup or compiler time included.

| Profile | 0.5.0 preflight | 0.4.0 | Python CSV | pandas | pandas speed ratio | paired wins vs pandas | pandas outcome |
|---|---:|---:|---:|---:|---:|---:|---|
| tiny | 0.42 | 0.51 | 0.16 | 22.32 | 53.14× | 15/15 | faster |
| medium | 39.14 | 117.88 | 65.57 | 81.23 | 2.08× | 15/15 | faster |
| dense | 252.84 | 660.17 | 377.31 | 315.32 | 1.25× | 14/15 | faster |
| needle | 340.88 | 943.79 | 600.24 | 445.32 | 1.31× | 15/15 | faster |
| mixed | 309.28 | 800.74 | — | — | — | — | not tested |
| wide | 455.78 | 1,083.76 | — | — | — | — | not tested |
| hostile | 638.14 | 1,348.61 | — | — | — | — | not tested |

## Matching-contract and full-report comparison

The dedicated preflight cannot replace the full report. These two panels separately time the existing materialized parse-and-match API and complete reconciliation against archived 0.4.0.

| Profile | Task | 0.5.0 ms | 0.4.0 ms | speed ratio | paired wins | outcome |
|---|---|---:|---:|---:|---:|---|
| tiny | raw | 0.42 | 0.51 | 1.21× | 11/15 | inconclusive |
| tiny | materialized_raw | 0.20 | 0.26 | 1.32× | 13/15 | faster |
| tiny | full | 0.27 | 0.37 | 1.35× | 13/15 | faster |
| medium | raw | 39.14 | 117.88 | 3.01× | 15/15 | faster |
| medium | materialized_raw | 54.32 | 93.10 | 1.71× | 15/15 | faster |
| medium | full | 66.94 | 96.57 | 1.44× | 15/15 | faster |
| dense | raw | 252.84 | 660.17 | 2.61× | 15/15 | faster |
| dense | materialized_raw | 628.06 | 985.07 | 1.57× | 15/15 | faster |
| dense | full | 806.51 | 989.79 | 1.23× | 13/15 | faster |
| needle | raw | 340.88 | 943.79 | 2.77× | 15/15 | faster |
| needle | materialized_raw | 542.38 | 835.81 | 1.54× | 15/15 | faster |
| needle | full | 613.16 | 976.43 | 1.59× | 15/15 | faster |
| mixed | raw | 309.28 | 800.74 | 2.59× | 15/15 | faster |
| mixed | materialized_raw | 473.87 | 787.71 | 1.66× | 15/15 | faster |
| mixed | full | 794.49 | 1,256.87 | 1.58× | 15/15 | faster |
| wide | raw | 455.78 | 1,083.76 | 2.38× | 15/15 | faster |
| wide | materialized_raw | 734.88 | 1,072.46 | 1.46× | 14/15 | faster |
| wide | full | 816.02 | 1,104.31 | 1.35× | 15/15 | faster |
| hostile | raw | 638.14 | 1,348.61 | 2.11× | 15/15 | faster |
| hostile | materialized_raw | 938.87 | 1,422.52 | 1.52× | 15/15 | faster |
| hostile | full | 1,022.65 | 1,475.32 | 1.44× | 15/15 | faster |

## Native Python comparison

| Profile | Native Python ms | 0.5.0 preflight ms | paired wins | outcome |
|---|---:|---:|---:|---|
| tiny | 0.16 | 0.42 | 2/15 | slower |
| medium | 65.57 | 39.14 | 13/15 | faster |
| dense | 377.31 | 252.84 | 15/15 | faster |
| needle | 600.24 | 340.88 | 15/15 | faster |

## Reproduction and integrity

- 750 timed calls; 50 warm-ups. Every output checked outside the timed interval.
- Python 3.12.16; Linux-6.18.64-x86_64-with-glibc2.41; cc (Debian 14.2.0-19) 14.2.0; pandas 2.2.3; NumPy 2.3.5. GC enabled, PYTHONHASHSEED=0.
- A speed classification requires at least 12/15 paired wins and at least 10% lower median; do not treat inconclusive as a win.
- Exact archive, test/generator, adapter, implementation and environment were fingerprinted before draw. See benchmarks/v050/candidate.json, draw.json, protocol.sha256, adapter.sha256, environment.json, results.json, timings.json, partials/, and RESULTS.sha256. Raw data regenerate from the sealed seed. The development A/B is separate (development-050-ab.txt).
- From extracted project: python3 tools/build_native.py; python3 tools/verify.py; python3 -m benchmarks.v050 (exact correctness and timing evidence audit); python3 -m benchmarks.v050.history (historical replay); sha256sum -c benchmarks/v050/RESULTS.sha256. Python-only verification works without pandas or NumPy. For an independent timing rerun with pinned pandas/NumPy and compiled native source: PYTHONHASHSEED=0 python3 -m benchmarks.v050.timing; never overwrite retained release samples. The rerun uses the same now-known seed only for replication, never optimization.
- Limits: Linux/CPython reference host; no Mac, Windows, graphical-browser, hosted CI, external customer data, or commercial competitor result. Timing depends on hardware/software and load. No claim of beating pandas universally; no test beyond documented supported CSV contracts.
- Scope: change detection for positive USD credits in one completed period, not an ML training process. Adversarial tests exercise deterministic accounting logic without learning from confidential data.

## Clean archive QA

The source ZIP was extracted twice. A compiler-free full cumulative suite passed 127/127; separately rebuilt native source passed 14 focused regressions and package checks. Both deterministic release replays matched the recorded correctness exactly, all historical replays passed, and both offline wheel installations worked with no runtime dependencies (identical sample reports and exit status 1). See verification-pure-050.txt, verification-native-replay-050.txt, verification-history-050.txt, verification-wheel-050.txt and verification-status-050.txt. No source, generator, adapter, tests or sealed data changed after the draw; only results, reports and verification logs were added.
