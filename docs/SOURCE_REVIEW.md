# Code review behind 0.2.0

The review covered ten relevant modules. These projects address grouping, data quality and accounting workflows. The comparison measures only the three tools with runnable adapters. All product code uses the Python standard library. The implementations below informed design decisions. No vendor source is bundled.

| Code reviewed | Decision in RebateCheck |
|---|---|
| [DuckDB v1.4.1](https://github.com/duckdb/duckdb/blob/v1.4.1/src/execution/aggregate_hashtable.cpp#L565-L581) | Find the group once, then update an aggregate. Each eligible event changes one signed memo balance. The app retains no database connection. |
| [Polars py-1.33.1](https://github.com/pola-rs/polars/blob/py-1.33.1/crates/polars-core/src/frame/group_by/hashing.rs#L75-L110) | Grouping and ordering are separate concerns. Only the exceptions are sorted. The result still has stable business-key order. |
| [pandas v2.2.3](https://github.com/pandas-dev/pandas/blob/v2.2.3/pandas/_libs/groupby.pyx#L666-L742) | A group can have separate counts and totals. Preserve source row counts, aggregate cents without floating point, and compare with a signed groupby on bounded test data. |
| [Frictionless v5.18.1](https://github.com/frictionlessdata/frictionless-py/blob/v5.18.1/frictionless/checks/baseline.py#L58-L104) | Separate header, record and end-of-input checks. Verify actual row counts against supplied controls, including an explicit count of zero. |
| [Beancount 3.1.0](https://github.com/beancount/beancount/blob/3.1.0/beancount/ops/balance.py#L133-L167) | Compare an independently asserted amount against the accumulated balance. Use an exact cent comparison for this product. |
| [CPython v3.12.8](https://github.com/python/cpython/blob/v3.12.8/Lib/csv.py#L111-L129) | Build named rows from CSV fields. Check column counts first and project mapped columns in the same pass through the file. |
| [dbt-utils 1.3.0](https://github.com/dbt-labs/dbt-utils/blob/1.3.0/macros/generic_tests/unique_combination_of_columns.sql#L23-L33) | Validate uniqueness of a combination of columns. Preserve the existing per-supplier and per-branch identities in the new two-export path. |
| [ERPNext v15.80.0](https://github.com/frappe/erpnext/blob/v15.80.0/erpnext/accounts/doctype/payment_reconciliation/payment_reconciliation.py#L241-L271) | Keep party and document scope when examining payments. The app uses the supplier, branch and memo and never allocates or writes money. |
| [csv-diff 1.2](https://github.com/simonw/csv-diff/blob/1.2/csv_diff/__init__.py#L55-L102) | Detect missing keys in either direction and changed values. Group split rows before keyed comparison. Treat an empty side explicitly. |
| [opensyndicate/reconcile 68d6756f](https://github.com/opensyndicate/reconcile/blob/68d6756feb2db57aebbf5fa7bbca014ff4521852/src/reconcile/matcher.py#L228-L279) | Repeated transaction IDs and valid split postings mean different things. Enforce event IDs before grouping by memo and use exact matching in the adapter. |

## Trace the changes

- [Input validation](../rebatecheck/inputs.py) checks evidence before a report exists. A bounded dictionary is local to a single parse. It retains only previously validated nonempty text. Money, status requirements, duplicate identities and optional fields are checked separately.
- [Matching](../rebatecheck/engine.py) reuses the same signed memo differences in both workflows. A second pass collects source records only for unmatched keys. A balanced claim can still require attention for a hold, rejected event, item difference or unapproved note.
- [Controls](../tests/test_13_controls.py), [memo cases](../tests/test_14_memos.py) and [equivalence tests](../tests/test_15_equivalence.py) capture the expected behavior. [Experiment notes](EXPERIMENTS.md) include a slower intermediate variant.
- [Timing adapters](../benchmarks/v020/timing.py) and the [measurement plan](STUDY_020.md) separate application improvements from memo-only comparisons. An empty-side issue in [csv-diff #52](https://github.com/simonw/csv-diff/issues/52) is an example of why empty cases need explicit handling. The benchmark never counts an adapter failure as a RebateCheck win.
