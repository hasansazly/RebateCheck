# Contribute a reconciliation case

A useful bug report includes a five-row fictional example and the precise expected claim or memo key. Remove customer data and replace amounts and identifiers before sharing anything. Duplicate the pattern in tests/test_04_engine.py or tests/test_03_inputs.py. Prove the test fails for the expected reason, implement one focused change and run python3 tools/verify.py.

Keep the financial core deterministic and free of network calls. Keep optional benchmark libraries out of app dependencies. For an improvement, compare with the frozen results and describe any lost coverage. Preserve the historical scorecard and seed. Use a new version and untouched evaluation data before making a fresh performance claim. Never edit historical checksums as a way to make a test pass.

A change to the live engine should keep historical measurements reproducible at the tagged release. See [the current study](docs/BENCHMARK_030.md) for the difference between replaying a measurement and checking new code.

For reference changes, include both synthetic revisions and the expected table, action, supplier, branch and remaining identifiers. See [the comparison tests](tests/test_18_changes.py). Keep private exports outside the project. The study lock checks app code, tests and fixtures, so put future candidate measurements in their own version and replay this version in isolation.
