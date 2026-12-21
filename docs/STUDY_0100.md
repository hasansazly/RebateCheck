# Prompt 27 · strict large-file development and held-out study

Assumption: the 0.9.0 six-input changed-key operation is the workload; complete
audit reports and import behavior are non-regression requirements, not timed
competitor claims.

Keep all prior evidence and exact archive. Use the 0.9.0 seven profiles and
independent Decimal oracle, but never its release seed to tune. Use only
explicit development seeds before sealing. Measure the candidate against a
freshly built 0.9.0 extension and the unchanged single-thread Polars and DuckDB
adapters in the same process, same raw bytes, with rotating call order and 15
paired rounds, after independent exact validation. A speed lead requires
12/15 paired wins plus >=10% lower median. Report all seven profiles including
tiny and medium. Goal: at least four of five large profiles lead 0.9.0, no
classified regressions, and four of seven leads over each external engine.
Measure peak resident memory in independent fresh processes with the prior
Linux worker method; report total and incremental RSS. No accuracy exceptions.
Use 120 additional fresh synthetic pairs and every invalid scenario of the
existing tests. Correctness is mandatory; a missed speed or memory goal is
reported as such. No post-draw candidate changes or redraws.

Additional-memory verdict uses the established gap rule (>=1 MiB and >=10%
of the larger median); goal: four of seven clear leads against each
comparator and no clear regression against 0.9.0. Report total peak and
incremental memory separately. The timing order rotates over four methods
(0.10.0, 0.9.0, Polars, DuckDB), so after 15 rounds each occupies each
position either three or four times. Three memory probes per method are
independent fresh processes. All correctness pairs and timed calls are exact.
