# Prompt 24 technical research
- [SQLite SELECT](https://sqlite.org/lang_select.html): set comparisons and join semantics; use in-memory INTEGER amounts and scoped keys, not float coercion. A separately implemented SQL adapter is a valid baseline for the same changed-key task.
- [pandas merge/align](https://pandas.pydata.org/docs/user_guide/merging.html): use explicit identity indexing and alignment as an alternative to concat/drop duplicates; keep old adapter unchanged. Original pinned dependencies remain in the study.
- [DuckDB CSV](https://duckdb.org/docs/2.0/data/csv/overview): explicit string schemas and casting matter, especially leading-zero IDs and exact cents. DuckDB/Polars/Rust are not installed locally, so there are no measured results for them.
- [CPython C dictionary API](https://docs.python.org/3/c-api/dict.html): compare validated row values and retain actual evidence only for changes. Keep portable Python fallback and exact output ordering. Profile first; avoid replacing established accounting semantics with a competing engine.
No third-party code copied. Benchmark adapters only, no application runtime dependencies.
