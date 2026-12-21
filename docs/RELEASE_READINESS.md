# RebateCheck release readiness

This checklist continues the roadmap after the numbered benchmark prompts. It does not change the Prompt 28 lock or historical data. Audit the benchmark in its own checkpoint, `3e77cbc3176cffe9f9406c5ba8ee2e29f131092c`.

## Cross-platform installation

- Run `python tools/verify.py`, build the optional native extension with `python tools/build_native.py`, and rerun the suite.
- On CPython 3.12 for each Linux, macOS and Windows runner, install the build-only prerequisites with `python -m pip install "setuptools>=77" wheel build` and run `python tools/package_smoke.py`. It builds a source distribution, produces native and compiler-free wheels, installs each into a fresh environment without network access, and verifies that both installed demos agree. The CLI sample exits 1 because it has three findings.
- Run the existing browser smoke job for file upload, delegated mapping, downloadable evidence and reset. This is distinct from the installed package's server-side demo.
- Record the exact commit, runners, Python versions and successes or failures. Do not mark an unexecuted runner as passed.

## Private accounting-export validation

- Keep accounting exports outside the repository. Run local read-only validation with independently supplied counts, totals, expected findings and source rows. See [Accounting imports](ACCOUNTING_IMPORT.md).
- Record fictional fixtures separately from independently reviewed real samples. A prepared QuickBooks, NetSuite or SAP layout is not verified vendor coverage. Do not contact testers or seek samples externally as part of this checklist.

## GitHub-ready launch

- Confirm install instructions, demo screenshots or a reproducible walkthrough, source evidence links, packaging contents, changelog, security policy and benchmark limitations.
- Supply a clean release candidate, reproducible build commands, artifact hashes and a draft release description with what was actually verified. No automatic publication, merges to main, or external launch posts from this checklist.
