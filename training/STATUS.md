# Training checkpoint

Baseline: RebateCheck 1.0.0rc1, `50f6f2a04adc726ea4ec40a79a0f749d06ec36c9`. Training branch only. No edits to the RC or prior sealed studies.

- **01–23:** Checked on the native and compiler-free RC. The 23 numbered executable cases all pass; these are regression guards, not 23 bug fixes. The extra reuse-specific case covers faulty controls, malformed input precedence, and a different mapping.
- **24:** Source-distribution, portable/native install, CLI and server demos pass locally. Original exact RC hosted sign-off for Windows/macOS/Linux is run 50471690231. Do not transfer that platform sign-off to this new training commit.
- **26 (one-needle key preflight):** Experimental native path reuses an already validated index only for exact-equal bytes with the default mapping. The current controls still undergo separate verification; no prior findings are reused. 61.637 ms RC, 46.684 ms candidate (24.3% lower; 15/15 paired wins). Median total RSS 41,080 vs 40,732 KiB, and incremental RSS 4,764 vs 4,728 KiB.
- **29 (balanced ledger, key preflight only):** 146.764 ms RC, 141.004 ms candidate (3.9% lower; 10/15 paired wins). Missed the 20% target. Deliberately different byte encodings prevent table reuse in this fixture. Median total RSS was 68,956 vs 68,864 KiB. The full-report timing panel is still open.
- **25, 27, 28, and 30:** Not yet measured. 30 must stay blind until the implementation, oracle, environment and criteria are frozen. No external engine comparison was run in this checkpoint. All results here are measured on development fixtures, not release or competitor claims.

## Reproduce

Use CPython 3.12/Linux and build the optional extension separately in the baseline and candidate checkouts. In a clean checkout, run `python3 -m unittest -v training.test_gate` before and after building native; run the cumulative suite on each path. On Linux with `POLARS_MAX_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0`, use `python3 -m training.benchmark BASELINE_DIR` and `python3 -m training.benchmark_memory BASELINE_DIR`. Both compare exact outcomes before interpreting timing. Raw run samples: [latency](evidence/dev-26-29-latency.jsonl), [memory](evidence/dev-26-29-rss.jsonl).

Next: measure 25 (cold startup), 27 (dense full reports) and 28 (wide mapped exports). Measure full evidence separately for 29. Select a candidate on development fixtures, then run one fresh locked holdout for 30. Preserve the balanced-ledger, scoped identity and invalid-input gates.

The experimental candidate passed all 24 training checks and all 184 cumulative checks independently on the native and compiler-free Linux builds.
