# Build record

Re-run each command in [the step manual](PROMPTS.md). Counts below refer to stage checks, including integration suites that themselves run other tests. Each completed step was rerun with all earlier suites. Source and this record travel together.

- **01 · original** — 4 passed. Frozen benchmarks/original and its checksums. Verified the 7 original tests, sample and the 6/11/16 detections across 24 cases.
- **02 · protocol** — 5 passed. Before candidate development, added balanced errors to the generator and froze benchmarks/protocol.py and docs/PROTOCOL.md with SHA-256. Batch counts are 80 and 400.
- **03 · inputs** — 7 passed. rebatecheck/inputs.py handles integer cents, scoped IDs and approved column maps. Repaired a test fixture conversion. Invalid headers, encoding, status, precision and identities rejected.
- **04 · engine** — 5 passed. Reused the original matching rules in rebatecheck/engine.py and recorded provenance. Replayed original cases and captured development results before optimization.
- **05 · policy** — 5 passed. Added optional supplier-specific approvals. Default flagged 174 unnecessary review keys in development. Ignoring notes missed 28. Exact approvals matched the configured reference. See EXPERIMENTS.md.
- **06 · cli** — 4 passed. CLI, offline HTML, CSV and JSON exports in rebatecheck/reports.py and examples/. Tested exits 0/1/2 and source safety.
- **07 · web** — 6 passed. Local app in rebatecheck/web.py. Verified real HTTP upload, mapping, policy, sample, resets and four downloads with a programmatic client.
- **08 · privacy** — 5 passed. Loopback, cookie and form validation, strict request sizes, download scoping and reset tested. Adjusted the referrer policy for same-origin form submissions. Browser preview could not reach this workspace.
- **09 · comparison** — 4 passed. benchmarks/compare.py checks manifest coverage, key validity and analyst timing. Replayed two hand-worked fictional submissions, including a missing-batch failure.
- **10 · package** — 3 passed. pyproject.toml and Launch.command packaged the local app. Installed a new wheel in an isolated environment, ran the sample and verified the workflow definitions. Added two more input and pagination checks. Actual browser and hosted runners remain unverified.
- **11 · holdout** — 4 passed. Sealed one 400-batch draw and replayed its counts. Ran pinned external comparisons on 6,276 memo keys. Results and all timing sizes are in BENCHMARK.md.
- **12 · release** — 6 passed. Verified documentation, the graphic against its actual input files, privacy checks, original archive and protected seed. All 58 checks passed locally. The optional browser job and hosted CI require a compatible runner.


## Verification ledger · December 16, 2026

The saved step 11 checkpoint lacked the release suite, so its step 12 command initially reported a missing test module. The recovered packaging files restore the sample, project instructions and release tests. The application, frozen protocol, seed, labels, comparator source and result files remain byte-for-byte unchanged.

The first isolated wheel build warned that the sample folder could be mistaken for a Python package. The package test reproduced the warning before the fix. The packaging configuration now uses the explicit list of resources. Step 10 also checks the bytes of all three sample files and the stylesheet inside the wheel. CSV files retain their original line endings so that the example report and input hashes remain reproducible.

Run the commands from the repository root with the [build prerequisites](../README.md) installed. Each link opens the assertions and fixtures behind the count. The counts cover automated software behavior. They do not measure how a different coding agent would interpret these prompts.

| Step | Reproduce | Passed | Evidence |
|---|---|---:|---|
| 01 | `python3 -m unittest -v tests.test_01_original` | 4 | [Test source](../tests/test_01_original.py) |
| 02 | `python3 -m unittest -v tests.test_02_protocol` | 5 | [Test source](../tests/test_02_protocol.py) |
| 03 | `python3 -m unittest -v tests.test_03_inputs` | 7 | [Test source](../tests/test_03_inputs.py) |
| 04 | `python3 -m unittest -v tests.test_04_engine` | 5 | [Test source](../tests/test_04_engine.py) |
| 05 | `python3 -m unittest -v tests.test_05_policy` | 5 | [Test source](../tests/test_05_policy.py) |
| 06 | `python3 -m unittest -v tests.test_06_cli` | 4 | [Test source](../tests/test_06_cli.py) |
| 07 | `python3 -m unittest -v tests.test_07_web` | 6 | [Test source](../tests/test_07_web.py) |
| 08 | `python3 -m unittest -v tests.test_08_privacy` | 5 | [Test source](../tests/test_08_privacy.py) |
| 09 | `python3 -m unittest -v tests.test_09_comparison` | 4 | [Test source](../tests/test_09_comparison.py) |
| 10 | `python3 -m unittest -v tests.test_10_package` | 3 | [Test source](../tests/test_10_package.py) |
| 11 | `python3 -m unittest -v tests.test_11_holdout` | 4 | [Test source](../tests/test_11_holdout.py) |
| 12 | `python3 -m unittest -v tests.test_12_release` | 6 | [Test source](../tests/test_12_release.py) |

## Release checks

- The [sequential verifier](../tools/verify.py) runs all 12 suites in order. The consolidated run uses `python3 -m unittest discover -v`. Both test 58 top-level cases. Historical checks are nested within step 01 and do not inflate the total.
- The [original scenarios](../benchmarks/original/benchmark_results.txt) and the [sealed 400-batch replay](../benchmarks/results.json) reproduce their saved results. The [recorded external comparison](../benchmarks/external-results.json) includes the ungrouped and grouped alternatives. The release verifier checks its integrity and median calculations. It does not rerun third-party software.
- Local QA uses Linux and Python 3.12. The package test builds a wheel without downloading dependencies, installs it into an empty virtual environment and exercises the installed entry point. The HTTP suites use a local server, synthetic forms, uploads, reset and downloads. The macOS launch experience, graphical browser checks and hosted GitHub Actions remain unverified.
- No engineering steps are pending for this release candidate. A commercial comparison would require actual paired outputs and independent labels. See [the external study procedure](EXTERNAL.md). No commercial or production performance is inferred.

## Version 0.2.0 · development ledger

The first 12 steps above describe 0.1.0. Its published GitHub release subsequently passed the six hosted environments and Chromium. For this upgrade, the original 19-file manifest, source, protocol and evidence remain independently replayable. The study plan is in [STUDY_020.md](STUDY_020.md).

- **13 · controls** — The baseline passed 58 checks. Seven new checks first failed because controls were unsupported. Independent amounts and counts now gate HTML, JSON, CSV and browser reviews. All seven passed, 65 cumulative. The header-only and large-total tests cover zero rows and sums beyond the per-row limit.
- **14 · memo review** — Six new tests initially found an unavailable command and API. All six now pass, 71 cumulative. Two validated exports can be checked separately. The suite includes a one-cent gap across 9,300 large split amounts, repeated memo IDs across branches and exact source references.
- **15 · equivalence** — The reader-count regression test observed six readers for three files. All seven checks now pass, 78 cumulative. Compared 100 development batches both with and without approvals against 0.1.0, including JSON ordering, plus hand-crafted edge cases. One reader per file is used during parsing. The browser still reads headers separately for interactive mapping.
- **16 · release study** — Seven checks passed, 85 cumulative. The development comparison exercised the four sizes on a distinct seed. After review, the candidate and study were locked in commit 63a4b18. The one new draw reproduced 600 reports and 1,386 review items. The previous release remains unchanged. See [results](BENCHMARK_020.md) for raw timings, ties and losses.

| Step | Command | Checks |
|---|---|---:|
| 13 | `python3 -m unittest -v tests.test_13_controls` | 7 |
| 14 | `python3 -m unittest -v tests.test_14_memos` | 6 |
| 15 | `python3 -m unittest -v tests.test_15_equivalence` | 7 |
| 16 | `python3 -m unittest -v tests.test_16_study` | 7 |

Run `python3 tools/verify.py` for all 16 steps. The historical 0.1.0 manifest is checked against exact archived app files in an isolated temporary tree using `python3 -m benchmarks.history`. The original freeze module intentionally rejects modified applications. The 0.2.0 replay is `python3 -m benchmarks.v020`. Hosted jobs are tracked in [GitHub Actions](https://github.com/hasansazly/RebateCheck/actions/workflows/test.yml).
