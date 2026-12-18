# Prompt 21 source review

Reviewed public code and docs without uploading any RebateCheck materials.

- [CPython _csv.c](https://github.com/python/cpython/blob/main/Modules/_csv.c), state machine and field-size guard: keep the standard-library C CSV tokenizer. A comma split, newline split or simplistic fast parser would mishandle escaped quotes/newlines and strict malformed inputs.
- [pandas parsers.pyx](https://github.com/pandas-dev/pandas/blob/main/pandas/_libs/parsers.pyx), string boxing and conversion: reuse converted text when possible, separate tokenization from typed conversion. Do not copy its code or use its default NA/numeric inference; "NULL", "NA" and leading zero identifiers are significant.
- [Arrow C++ CSV documentation](https://arrow.apache.org/docs/cpp/csv.html), explicit column types and bounded dictionary encoding: specialize conversion by known schema, keep exact decimal semantics and avoid type inference. No Arrow runtime dependency.
- [Polars CSV guide source](https://github.com/pola-rs/polars/blob/main/docs/source/user-guide/io/csv.md), scan/projection: select only mapped columns while keeping the tokenizer and original row-width checks for evidence. Unmapped cells can contain quotes/newlines. Do not compare Polars performance without running a comparable adapter.
- Earlier code review and pinned references remain in [SOURCE_REVIEW.md](SOURCE_REVIEW.md). Direct pinned GitHub source page retrieval was unavailable in this turn; the CPython and pandas source excerpts above and guides were accessible. No upstream code was copied.
