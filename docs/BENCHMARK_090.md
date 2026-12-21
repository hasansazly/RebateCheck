# RebateCheck 0.9.0 · CSV comparison with Polars and DuckDB

Prompt 26 · December 17, 2026 · Single-threaded Linux study

**RebateCheck had the lowest total peak memory on all seven inputs. Polars and DuckDB were faster on all five large inputs.** On dense data RebateCheck used 51.95 MiB at peak and took 295.69 ms. Polars used 124.34 MiB and took 137.12 ms. DuckDB used 109.91 MiB and took 181.11 ms.

Only one of four engineering goals was met. RebateCheck needed less additional memory than Polars on every input. DuckDB needed less additional memory on the five large inputs. Both speed goals were missed. The next useful experiment is to profile the validated CSV path on large inputs while preserving exact output and the current memory advantage.

## Correctness

All four paths returned the exact expected sets on **127 synthetic pairs** covering **786,294 source records** across both snapshots. They detected **21,391 of 21,391 changed keys** with zero false alerts and zero misses. Each pair counts once. Warmups, timed rounds, memory runs and replays do not inflate the totals.

The first 120 pairs contained 2,201 changed keys and 24 clean pairs. The seven performance inputs added 19,190 changed keys. A changed identity can produce a removal and an addition. The counts describe record changes. They do not estimate recoverable dollars.

The planted answers had to match a separate Python CSV reader using exact Decimal amounts. Native RebateCheck, compiler-free RebateCheck, Polars and DuckDB then had to match the table, action and scoped identifiers exactly. Cases include reordered fields, quoted newlines, leading zeros, Unicode, one-cent changes and identifiers reused across suppliers or branches.

## Median time in milliseconds

Lower is faster. Each call starts with six CSV byte strings and ends with a Python set of changed keys. The native RebateCheck path includes strict validation and hashing. Polars and DuckDB assume valid input, read IDs as text and amounts as DECIMAL(18,2), then use full outer joins. DuckDB uses an in-memory fsspec filesystem. All three include output conversion.

| Input | RebateCheck | Polars | DuckDB |
| --- | ---: | ---: | ---: |
| Tiny | 0.29 | 13.70 | 15.14 |
| Medium | 30.08 | 31.11 | 42.01 |
| Dense | 295.69 | 137.12 | 181.11 |
| Needle | 230.91 | 96.63 | 124.94 |
| Mixed | 252.03 | 116.25 | 137.27 |
| Wide | 267.37 | 149.12 | 186.50 |
| Report storm | 134.06 | 91.65 | 98.72 |

Each workload used one warmup per engine, then 15 paired rounds in rotating order. The lead rule required at least 12 wins and a median at least 10% lower. It applied in both directions. All verdicts use unrounded values and RebateCheck's perspective.

| Compared with | Leads | Losses | Inconclusive | Goal of 4 leads |
| --- | ---: | ---: | ---: | ---: |
| Polars | 1 | 5 | 1 | Missed |
| DuckDB | 2 | 5 | 0 | Missed |

### Paired rounds

The last two columns show RebateCheck wins / losses / ties. The rounds reuse one pair per workload. They measure repeatability on this machine.

| Input | Source records | Changed keys | vs Polars | vs DuckDB |
| --- | ---: | ---: | ---: | ---: |
| Tiny | 48 | 2 | 15 / 0 / 0 | 15 / 0 / 0 |
| Medium | 24,064 | 187 | 9 / 6 / 0 | 14 / 1 / 0 |
| Dense | 146,876 | 8,327 | 0 / 15 / 0 | 0 / 15 / 0 |
| Needle | 150,000 | 2 | 0 / 15 / 0 | 1 / 14 / 0 |
| Mixed | 148,364 | 207 | 1 / 14 / 0 | 1 / 14 / 0 |
| Wide | 148,364 | 207 | 0 / 15 / 0 | 1 / 14 / 0 |
| Report storm | 123,098 | 10,258 | 1 / 14 / 0 | 1 / 14 / 0 |

## Memory in MiB

### Total peak process memory

Lower is better. This includes the Python process, imported libraries, the raw inputs and processing. RebateCheck had the lowest median process peak on **7 of 7** workloads.

| Input | RebateCheck | Polars | DuckDB |
| --- | ---: | ---: | ---: |
| Tiny | 13.04 | 92.84 | 87.33 |
| Medium | 18.52 | 99.03 | 91.45 |
| Dense | 51.95 | 124.34 | 109.91 |
| Needle | 51.46 | 121.61 | 106.24 |
| Mixed | 53.41 | 123.15 | 108.54 |
| Wide | 75.61 | 135.45 | 131.08 |
| Report storm | 45.79 | 122.82 | 107.55 |

### Increase from the loaded baseline

Each entry is the median of three individual peak-minus-baseline differences. This was the prespecified memory metric. It answers how much additional resident memory a process needed after loading its engine and raw inputs.

| Input | RebateCheck | Polars | DuckDB |
| --- | ---: | ---: | ---: |
| Tiny | 0.04 | 32.64 | 8.16 |
| Medium | 4.52 | 37.73 | 11.30 |
| Dense | 32.21 | 57.39 | 24.00 |
| Needle | 30.89 | 53.82 | 19.50 |
| Mixed | 32.45 | 54.98 | 21.42 |
| Wide | 42.06 | 54.69 | 31.36 |
| Report storm | 27.25 | 57.08 | 22.84 |

A clear lead required a gap of at least 1 MiB and at least 10% of the larger median increase. The same rule applied to a loss.

| Compared with | Leads | Losses | Inconclusive | Goal of 4 leads |
| --- | ---: | ---: | ---: | ---: |
| Polars | 7 | 0 | 0 | Met |
| DuckDB | 2 | 5 | 0 | Missed |

### Baseline before the first call

| Input | RebateCheck | Polars | DuckDB |
| --- | ---: | ---: | ---: |
| Tiny | 12.99 | 60.21 | 79.16 |
| Medium | 14.00 | 61.30 | 80.15 |
| Dense | 19.74 | 66.95 | 85.91 |
| Needle | 20.57 | 67.78 | 86.74 |
| Mixed | 20.95 | 68.16 | 87.12 |
| Wide | 33.54 | 80.75 | 99.72 |
| Report storm | 18.54 | 65.74 | 84.71 |

All 63 probes ran in fresh processes, one engine per process. Each reset the Linux high-water counter after loading inputs, read VmRSS before the first call and read VmHWM with the result still live. Each result digest had to match the expected set. First-call initialization counts toward memory. Timing uses warmed engines. Kernel accounting, shared libraries and allocator behavior can affect RSS. The median of differences can differ from the difference of medians.

## Decisions by workload

| Input | Time vs Polars | Time vs DuckDB | Increase vs Polars | Increase vs DuckDB |
| --- | ---: | ---: | ---: | ---: |
| Tiny | win | win | win | win |
| Medium | unclear | win | win | win |
| Dense | loss | loss | win | loss |
| Needle | loss | loss | win | loss |
| Mixed | loss | loss | win | loss |
| Wide | loss | loss | win | loss |
| Report storm | loss | loss | win | loss |

## Scope and reproduction

These are valid synthetic USD files for a single settled period. The study excludes disk access, workbook import, report generation and vendor-specific behavior. It cannot establish performance for other implementations, multithreaded jobs, a Mac or customer data. Report storm names the input shape. Only key comparison was timed.

The recorded host used Linux x86-64, Intel Xeon Platinum 8573C, Python 3.12.16, Polars 2.2.0, DuckDB 2.0.1 and fsspec 2026.9.0. The optional packages are benchmark-only. The application still runs with the Python standard library.

From the project root, verify the hashes and recompute the decisions, then regenerate the 127 input pairs and independent answers without collecting new timings.

    python3 -m benchmarks.v090
    python3 -m benchmarks.v090 replay

To recheck the four implementations on Linux, use a Python 3.12 environment with setuptools, wheel and a C compiler. The following commands leave the recorded measurements intact.

    python3 -m pip install -r benchmarks/v090/requirements.txt
    python3 tools/build_native.py
    export POLARS_MAX_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
    python3 -m benchmarks.v090 crosscheck

The project includes the prospective protocol in `docs/STUDY_090.md`. The source manifest, environment, single draw, all 315 timings in ns, 63 memory probes in KiB and summaries are in `benchmarks/v090/evidence/`. SHA-256 fingerprints follow.

    Candidate  8168c64c521510a8976a033e00a7e5ad38f171c6ffe417d98a4c831278d8f9dd
    Draw       b355985fbab36add89a7030e74b2cfdcf713ff34aafb29f67ba45ec10d42cba0
    Index      d0c8e71ec14f98bfcf4fb1c5c3f1d5c2f672f6da90e5608becf0170a10097bd3

The fingerprints allow consistency checks against the supplied snapshot. They are local records without external timestamp certification.
