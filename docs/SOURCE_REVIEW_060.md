# Prompt 23 research
- [Rust csv-core reader](https://docs.rs/csv-core/latest/csv_core/struct.Reader.html): low-level incremental record parser uses a state machine, separating byte traversal from materialization. Our implementation retains CPython semantics and uses bounded file-local reuse instead of copying Rust code.
- [Rust CSV byte scanner discussion](https://github.com/BurntSushi/rust-csv/discussions/398): short-field workloads may not benefit from repeated memchr calls. Measure scalar scanning vs existing tokenizer rather than assume SIMD wins.
- [DuckDB CSV scanner](https://duckdb.org/2024/12/05/csv-files-dethroning-parquet-or-not): state-machine parsing, buffer management, casting and parallelism as distinct concerns. For local small capped files, avoid threading or type inference; optimize field allocation and exact validation.
- [CPython strict reader](https://github.com/python/cpython/blob/main/Modules/_csv.c): authoritative dialect behavior and field limit/error handling; preserve standard fallback, including unusual syntax and malformed rows.

No third-party code copied; no runtime dependencies or external data used.
