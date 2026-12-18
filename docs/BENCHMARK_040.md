# RebateCheck 0.4.0 — tougher CSV evidence and measured throughput

**Private Prompt 21 release study · December 17, 2026**. The project remains a read-only local Python application with no runtime dependencies. This is deterministic testing and optimization, not training an AI model.

## Correctness: fresh release draw

- **1,200 synthetic same-period pairs / 245,200 records**, including 240 cosmetic-only pairs. 6,426 of 6,426 planted record changes were identified; 0 misses, 0 extra changed-key alerts. Precision, recall and F1 were all 1.0.
- Original generator: 5,306 correct changes on 1,000 fresh pairs; new mixed-status generator: 1,120 correct changes on 200 fresh pairs. The trusted earlier export is required.
- Every validated object and full report was checked against the exact archived 0.3.0 release, including field ordering, source numbers, mappings, hashes, ordinary claim and memo findings and approved notes. The archived release and candidate tied in correctness. 20 invalid-input scenarios were rejected with the same diagnostic; the separate suite additionally checks the 25,001-row boundary and thousands of money lexemes.
- The worst original needle held two opposite cent changes in 150,000 records with matching totals. The new wide profile contains 148,364 records and a largest CSV of 4,375,512 bytes, with mapped-out quoted multiline cells, Unicode, varied formatting, mixed statuses, and 207 planted changes. The complete report agrees exactly with 0.3.0. Dense profile: 8,337 changes among 146,876 records.

## Held-out performance

One warm-up followed by 15 paired timed rounds per method/profile, with rotating order and exact answers checked outside the timer. 840 measured calls, 56 warm-ups; all completed. W/L denote the **candidate's** win/loss relative to that column, using the unchanged 10% median and 12/15 rule. – means inconclusive; — means not in scope. Lower milliseconds are better.

- Parse-only vs archived 0.3.0: {'inconclusive': 2, 'faster': 4}.
- Across the 24 same-contract comparisons: {'inconclusive': 17, 'faster': 7}.
- Against native Python/pandas on the four original raw-CSV profiles: {'slower': 7, 'faster': 1}. These methods assume valid generated data and do less validation. They do not provide the complete accounting report or strict evidence. Results do not establish commercial superiority.
- Preregistered performance target: **MET**. Largest original parses and at least one new large parse require a win; no classified raw/full-report regression is permitted. Core parse requirement met; classified raw/full regression absent.

### Strict CSV parsing only

| Profile | Records | Changes | 0.4.0 ms | 0.3.0 ms | Native Python ms | pandas ms |
|---|---:|---:|---:|---:|---:|---:|
| tiny | 48 | 2 | 0.261 | 0.336 (–) | — | — |
| medium | 24064 | 162 | 74.991 | 86.349 (W) | — | — |
| dense | 146876 | 8337 | 542.960 | 637.681 (W) | — | — |
| needle | 150000 | 2 | 599.973 | 682.512 (W) | — | — |
| mixed | 148364 | 207 | 637.316 | 725.810 (W) | — | — |
| wide | 148364 | 207 | 836.117 | 908.312 (–) | — | — |

### Already validated record comparison

| Profile | Records | Changes | 0.4.0 ms | 0.3.0 ms | Native Python ms | pandas ms |
|---|---:|---:|---:|---:|---:|---:|
| tiny | 48 | 2 | 0.010 | 0.010 (–) | — | — |
| medium | 24064 | 162 | 8.647 | 8.940 (–) | — | — |
| dense | 146876 | 8337 | 122.395 | 125.154 (–) | — | — |
| needle | 150000 | 2 | 134.514 | 131.573 (–) | — | — |
| mixed | 148364 | 207 | 134.495 | 141.382 (–) | — | — |
| wide | 148364 | 207 | 146.728 | 153.485 (–) | — | — |

### Raw CSV to changed keys

| Profile | Records | Changes | 0.4.0 ms | 0.3.0 ms | Native Python ms | pandas ms |
|---|---:|---:|---:|---:|---:|---:|
| tiny | 48 | 2 | 0.360 | 0.346 (–) | 0.190 (L) | 13.409 (W) |
| medium | 24064 | 162 | 89.465 | 98.521 (–) | 48.791 (L) | 67.380 (L) |
| dense | 146876 | 8337 | 698.681 | 802.637 (W) | 415.378 (L) | 356.184 (L) |
| needle | 150000 | 2 | 737.063 | 802.720 (–) | 472.543 (L) | 334.633 (L) |
| mixed | 148364 | 207 | 825.796 | 903.129 (–) | — | — |
| wide | 148364 | 207 | 1,326.891 | 1,293.204 (–) | — | — |

### Raw CSV to complete review report

| Profile | Records | Changes | 0.4.0 ms | 0.3.0 ms | Native Python ms | pandas ms |
|---|---:|---:|---:|---:|---:|---:|
| tiny | 48 | 2 | 0.385 | 0.472 (–) | — | — |
| medium | 24064 | 162 | 97.746 | 111.896 (W) | — | — |
| dense | 146876 | 8337 | 1,138.331 | 1,246.998 (–) | — | — |
| needle | 150000 | 2 | 758.845 | 857.680 (W) | — | — |
| mixed | 148364 | 207 | 1,026.051 | 1,105.812 (–) | — | — |
| wide | 148364 | 207 | 1,115.391 | 1,175.380 (–) | — | — |

## Integrity, reproduction and limitations

- [Preregistered study](STUDY_040.md), [frozen protocol](../benchmarks/v040/protocol.sha256), [generator](../benchmarks/v040/challenge.py), [adapter](../benchmarks/v040/native.py), [release results](../benchmarks/v040/results.json), [individual timing samples](../benchmarks/v040/timings.json), [candidate manifest](../benchmarks/v040/candidate.json), [single draw](../benchmarks/v040/draw.json), [checksums](../benchmarks/v040/RESULTS.sha256).
- The 133-file candidate was sealed before drawing. Its SHA-256 is ca47062e5b98b007b6e34096bd62d1e5cf026eddd2cb17706a49e3e5635af0bf. Study seed: 145435c926da82b96ba8d076bbfddf18. Do not use it for optimization or redraw this release. The original v0.3.0 exact source ZIP is in benchmarks/archive; its SHA-256 is a0afcb6cb63a08c85bb1842a1f06c94130ae027843dd64859a8e12ee6f6f26a5.
- Host: Linux-6.18.64-x86_64-with-glibc2.41, Python 3.12.16, pandas 2.2.3, NumPy 2.3.5. Pinned csv-diff and its optional prerequisites were absent; no new csv-diff measurement or claim. Timings exclude disk I/O, imports, rendering and human review, and are host-specific. Native comparator timing only is tested on the four original profiles. No actual commercial vendor or customer data was tested.
- [Progress ledger](BUILD_PROGRESS.md) and [source review](SOURCE_REVIEW_040.md) document the rejected LRU experiment, detected and corrected mapped-column bug, focused production change and verification.
- Graphical Chromium smoke was attempted; the system wrapper's executable was missing. HTTP tests and installed-package check are separate. Mac and hosted CI are not verified for this version. The locked README's historical “20 prompts” label is stale; the working manual and verifier contain 21.

Run from source root:

    python3 tools/verify.py
    python3 -m unittest discover -v
    python3 -m benchmarks.v040.history
    python3 -m benchmarks.v040

The last command replays deterministic correctness and validates the stored timing sample statistics and artifact hashes. To rerun timing on the same locked seed (not a new evaluation), use a separate environment with pandas 2.2.3 and NumPy 2.3.5:

    PYTHONHASHSEED=0 python3 -m benchmarks.v040.timing > ../replay-040.json

Do not overwrite sealed evidence. The old studies remain independently reproducible via the archived checkout; the live tree intentionally does not satisfy the earlier manifest. Only report what the benchmarks establish.
