# Development decisions

The generator and criteria were frozen before measuring either version of the app. The development run uses 80 generated batches, all labeled by the producer. A change to the synthetic mixture changes these percentages.

| Method | Correct keys | Unneeded flags | Misses | F1 | Decision |
|---|---:|---:|---:|---:|---|
| Original matcher port, no policy |187|174|0|68.25%|Retain conservative default when the analyst supplies no policy|
| Ignore all notes, evaluated in reference code |159|0|28|91.91%|Reject. This misses actionable notes|
| Explicit supplier and exact text |187|0|0|100%|Offer opt-in handling of approved routine notes|
| Same policy in reference method |187|0|0|100%|Tie. No unique algorithmic advantage shown|

Every review key in the simulated policy is defined by the included fields. A fully specified rules engine can reproduce the generator. A customer may interpret the same phrases differently. Supplier approval must precede use. The software never approves a transaction or estimates recoveries. The feature reduces unnecessary review where the rules are known. Real gains depend on coverage, mapping costs, trust and workflow time.

Reproduce the configured comparison with `python3 -m benchmarks.run`. The all-notes method is the unchanged behavior measured before adding approvals. The final score is separate from this development record.

## Development performance

The Python profiler found repeated per-character control checks and repeated field discovery inside input parsing. Retained a compiled character check that also rejects isolated Unicode surrogates, and reused table-specific field names and identifier accessors. On the same development inputs, median process times for 11 warm runs at 16, 256 and 2,048 claim lines moved from 0.819 / 11.986 / 106.403 ms to 0.438 / 5.992 / 57.148 ms on the development host. Same findings, 43 checks passed at that milestone. This was a local profiling comparison. Use the separately locked results for public claims.

## 0.2.0 development

On the generated 8,192-position development case, profiling showed a second file decode per table, over 200,000 individual text checks and repeated sum and sort work. The first cache-only trial reduced traced allocations but was slightly slower (149.8 versus 144.8 ms to parse). Combining row construction with validation and reusing up to 4,096 short validated strings reduced the subsequent development medians from 157.6 to 107.2 ms. Traced peaks fell from 23,537,478 to 15,865,868 bytes in that comparison. These are development observations against intermediate variants on the same host. Only the predeclared end-to-end measurement compares released versions.

For the matcher, validate claim uniqueness once, index just the responses, remove each matched group and report leftover responses. Split payments contribute to one signed balance per memo. A second scan collects rows only for keys with a nonzero difference. Output remains sorted by business key.
