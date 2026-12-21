# RebateCheck 0.10.0 · large-file strict CSV comparison

Prompt 27 · December 18, 2026 · single-thread Linux synthetic study

**Exact agreement on 127 synthetic pairs, 786,294 source records and 21,378 changed keys.** Native 0.10.0, pure Python 0.10.0, archived native 0.9.0, Polars and DuckDB all matched planted labels and the independent Decimal oracle, with zero false alerts and zero missed changes. 24 pairs had no changes.

On the five large profiles, 0.10.0 recorded 5 clear speed leads over 0.9.0; 0 losses and 0 inconclusive results. Across all profiles, it recorded 2 leads over Polars and 2 over DuckDB. See the complete results and missed targets below. The compact row index stores cents as unsigned integers and the seen marker inline; the projected tokenizer validates exact money directly from raw spans and omits only unused cells after grammar and field-size checks. The standard reader fallback, UTF-8, hashing, IDs, duplicate detection, validation order, controls and full report behavior are retained.

## Median latency in milliseconds

Each timed call starts with six CSV byte strings and ends with the complete Python set of changed operation keys. All RebateCheck implementations validate and hash inputs; the two unchanged full outer join adapters assume valid input. The measurement excludes generation, file I/O, ordinary findings and report rendering. Rotating order, 15 rounds per profile, all results exact.

| Input | 0.10.0 | 0.9.0 | Polars | DuckDB |
| --- | ---: | ---: | ---: | ---: |
| tiny | 0.231 | 0.159 | 10.726 | 11.615 |
| medium | 16.316 | 22.097 | 27.455 | 30.250 |
| dense | 146.251 | 189.019 | 117.623 | 110.636 |
| needle | 146.742 | 178.617 | 109.024 | 110.773 |
| mixed | 171.154 | 222.529 | 114.112 | 129.670 |
| wide | 164.652 | 206.337 | 119.651 | 122.284 |
| report storm | 128.406 | 173.931 | 99.921 | 121.710 |

## Relative verdicts and improvement from the prior release

A win requires 12/15 paired wins and a median at least 10% lower, with the same rule in reverse. Otherwise inconclusive. Positive improvement means lower latency.

| Input | Improvement vs 0.9.0 | 0.9.0 verdict | Polars verdict | DuckDB verdict |
| --- | ---: | --- | --- | --- |
| tiny | -45.2% | loss | win | win |
| medium | +26.2% | win | win | win |
| dense | +22.6% | win | loss | loss |
| needle | +17.8% | win | loss | loss |
| mixed | +23.1% | win | loss | loss |
| wide | +20.2% | win | loss | loss |
| report storm | +26.2% | win | loss | unclear |

## Peak process memory (MiB)

Three independent fresh processes per method and profile, after loading the engine and input; reset Linux high-water counter before the first call. Median total process peak includes loaded libraries and raw input. Memory verdict uses median increase, not total peak.

| Input | 0.10.0 | 0.9.0 | Polars | DuckDB |
| --- | ---: | ---: | ---: | ---: |
| tiny | 12.512 | 12.734 | 63.664 | 73.527 |
| medium | 17.309 | 18.539 | 69.883 | 77.719 |
| dense | 46.402 | 51.727 | 95.078 | 96.254 |
| needle | 45.023 | 51.234 | 91.824 | 92.543 |
| mixed | 48.801 | 55.180 | 94.000 | 94.762 |
| wide | 71.008 | 76.383 | 105.090 | 117.273 |
| report storm | 39.871 | 45.406 | 93.840 | 93.855 |

0.10.0 had the lowest total process peak of all four measured implementations on every profile (7/7). This is not the incremental-memory verdict.

### Median increase from baseline (MiB)

| Input | 0.10.0 | 0.9.0 | Polars | DuckDB |
| --- | ---: | ---: | ---: | ---: |
| tiny | 0.039 | 0.039 | 21.312 | 7.492 |
| medium | 3.836 | 4.836 | 26.438 | 10.703 |
| dense | 27.184 | 32.285 | 45.992 | 23.480 |
| needle | 24.977 | 30.957 | 41.906 | 18.941 |
| mixed | 28.367 | 34.520 | 43.695 | 20.773 |
| wide | 37.984 | 43.133 | 42.195 | 30.703 |
| report storm | 21.844 | 27.156 | 45.949 | 22.281 |

### Incremental memory verdicts

| Input | vs 0.9.0 | vs Polars | vs DuckDB |
| --- | --- | --- | --- |
| tiny | unclear | win | win |
| medium | win | win | win |
| dense | win | win | loss |
| needle | win | win | loss |
| mixed | win | win | loss |
| wide | win | unclear | loss |
| report storm | win | win | unclear |

## Prespecified gates

Memory lead requires a 1 MiB and 10% gap in incremental RSS. Any classified loss versus 0.9.0 fails its corresponding non-regression guard.

| Gate | Measured | Met? |
| --- | --- | --- |
| Exact results | All five paths, all 127 pairs | Yes |
| Win at least 4 of 5 large profiles vs 0.9.0 | 5/5 | Yes |
| No classified latency loss vs 0.9.0 | 1 loss | No |
| At least 4 speed leads vs Polars | 2/7 | No |
| At least 4 incremental memory leads vs Polars | 6/7 | Yes |
| At least 4 speed leads vs DuckDB | 2/7 | No |
| At least 4 incremental memory leads vs DuckDB | 2/7 | No |
| No classified incremental memory loss vs 0.9.0 | 0 losses | Yes |

## Audit and limitations

Environment: INTEL(R) XEON(R) PLATINUM 8573C; Python 3.12.16; Linux-6.18.64-x86_64-with-glibc2.41; Polars 2.2.0; DuckDB 2.0.1; fsspec 2026.9.0. Native extensions built on the same host. Exactly 420 timed calls and 84 isolated memory probes. Repeat timings on a single pair are not independent datasets.

Tiny latency was 0.072 ms higher (45.2% slower), a classified regression. Both external engines were clearly faster on dense, needle, mixed and wide, and Polars on report storm. DuckDB's report-storm difference was inconclusive.

The 0.9.0 release used a different draw and host state. Only the simultaneous paired comparison in this study supports relative speed claims. RSS can vary with the process, library loading and allocator. No production data, commercial product superiority, multi-threaded, macOS, full-report timing, or vendor certification claim. Customer exports remain private.

From the root:

    python3 -m benchmarks.v0100
    python3 -m benchmarks.v0100 replay
    python3 -m benchmarks.v0100.history
    python3 tools/verify.py

All original evidence is preserved in the exact prior archive. The new [protocol](STUDY_0100.md) was written before its draw. This is a local consistency record, not external timestamp certification.

    Candidate  c0183d89f9471981827c64233e02a645c6857285a1172dc26203af44e65f89ea
    Draw       b0f6f4dbcc9c90b6259978b5201dd56b9be1320e5e02498af885dd2abbce0371
    Index      443f8cb13a1283d625e4fb6853b304316b0257f22151135f664bf7d72f655d13

