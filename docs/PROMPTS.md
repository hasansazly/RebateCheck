# RebateCheck · build and verification prompts

## How to run the prompts

One task owns one step. Use the common instructions below and the numbered prompt together. A coding agent implements the changes. The named test independently checks the result. Passing a test verifies the resulting software behavior. It cannot prove that another model would implement the same prompt correctly on a fresh repository.

Start with a local Python 3.11+ environment and the source archive. The historical prototype is kept under benchmarks/original. The app will run without an API key. The first deliverable is a GitHub-ready, single-user local app with a Mac launcher and CLI. It accepts three approved, positive USD CSV exports from a settled period. There is no live ERP connection, automatic journal entry or online account.

## Common instructions for each run

1. Read this document, the relevant tests and docs/BUILD_PROGRESS.md. Honor later user changes. If there is no progress file, create it. Confirm the archived source matches the latest checkpoint. Check for a build already in progress.
2. Start at the first incomplete step. Write down the expected behavior, assumptions and a concrete failure example. Ask about missing business semantics that could change a financial decision. Prefer a visible review item if the record is ambiguous.
3. Run the current test before changing code. For new behavior add the test first. Change only the code necessary for this requirement. Keep the financial core deterministic and use synthetic fixtures. Do not repair a failed score by modifying labels, thresholds or evidence.
4. Run the step command and all previously completed tests. For a failure record the expected and actual result, reproduce it minimally, fix the cause, and rerun. Never skip a failing assertion or turn an error into a clean case. A test must run at least one assertion. A prompt is complete only when its evidence exists.
5. Save source, tests, command output summary and the next unfinished action after every step. Resume from that archive after an interruption. A progress note without source is insufficient. Work through remaining prompts in order while capacity allows. Do not buy credits, publish externally or upload customer records.
6. For optimization, keep a fixed development scorecard and an experiment log. Change one rule at a time. Keep useful changes and discard regressions. Stop at a verified target, equivalent rule performance or a data limitation. A tied method is a tie. A new commercial comparison requires a real vendor run and independent labels.

## The requested decision

The earlier prototype compared grand totals, claim totals and line checks on 24 hand-built batches. This project also compares two explicit spreadsheet-style line-and-memo rules and a rule with equivalent configuration. A higher score than a limited method is a narrow claim. No result on generated cases alone proves that Band, Speedy Labs or a particular analyst would lose.

## Copy one prompt with the common instructions

### Prompt 01 · Capture the original behavior

**Start when** — Original demo available.

1. Begin with the existing Python prototype. Preserve its original baseline for comparison. Read the source, sample and tests before editing.
2. Keep the original checker, test module, scenario generator, sample files and reference output in benchmarks/original. Do not edit the copied algorithms. Verify the snapshot with a checksum list. Mark each unchanged file as a historical reference.
3. Run the seven existing tests in isolation. Reproduce the full 24-case result and the example’s exit code 1. Record results for the two aggregates and the original line check.
4. Exact reproduction gives 6, 11 and 16 detections out of 16 review batches respectively, with no alerts on eight clean batches. A difference stops the build.

**Run the acceptance check**

    python3 -m unittest -v tests.test_01_original

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 02 · Define what winning means before improving the code

**Start when** — Prompt 01 verified.

1. Read the original business keys. Write benchmarks/protocol.py and docs/PROTOCOL.md without importing the proposed checker. Freeze the generator, scoring and comparator implementation by digest before optimizing.
2. Generate mixed synthetic batches with branch-local IDs, splits, credit status changes, offsets, wrong products, routine notes, suspicious notes and incorrect ledger amounts. Label expected claim lines and credit memos directly from planted changes. Keep an explicit clean set. Generate inputs with deterministic seeds.
3. Give two independent line-and-memo spreadsheet rules identical rows. Both account for quantity in dollars, missing IDs, SKU differences and status. Compare flagging all issued notes and ignoring issued notes. Also test a spreadsheet with the same approved-note policy as the candidate. Report ties.
4. Score exact flagged keys by precision, recall and F1. Fail on wrong coverage. Freeze the development seed. Reserve a fresh private random seed until the release candidate is fixed. Verify manual examples, reproducibility, empty and invalid predictions, and digest integrity.

**Run the acceptance check**

    python3 -m unittest -v tests.test_02_protocol

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 03 · Validate and map three inputs

**Start when** — Prompt 02 verified.

1. Implement rebatecheck/inputs.py. Use claims, supplier responses and posted credits from the same completed USD period. Read raw CSV bytes, retaining the SHA-256 of each source. Keep all IDs as strings.
2. Validate headers before building dictionaries, map canonical fields to explicit source columns, and reject ambiguous assignments. Allow a UTF-8 byte order mark, reordered headers and explicitly ignored extra columns. Export and reuse mappings. Reject malformed field counts, duplicate IDs, unsupported currency formats, invalid amounts, unknown statuses and missing evidence. Enforce documented size limits.
3. Use integer cents and strict credit status rules. Invalid batches must fail before analysis. Return actionable errors with a file and record number when applicable. Input bytes must remain unchanged.
4. Prove valid mappings reproduce the standard fixture. Write negative tests for ambiguity, malformed input, line collisions, UTF-8, amount boundaries, duplicate events and bad statuses. Confirm leading zeroes and branch scope survive.

**Run the acceptance check**

    python3 -m unittest -v tests.test_03_inputs

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 04 · Build the read-only matcher

**Start when** — Prompt 03 verified.

1. Use the validated objects in rebatecheck/engine.py. Join requests and responses on supplier, branch, claim and line. Compare issued credits and postings on supplier, branch and memo.
2. Allow many split responses per claim and many postings per memo. Check both directions, wrong SKU, partial or excess amounts, missing responses, rejected or held lines, supplier explanations and missing credits. Keep item and ledger exceptions separate. Sort results deterministically.
3. Preserve exact source references, counts, totals, signed differences and reason codes. Do not sum exceptions into a recovery figure. Do not mutate the input. Reconcile all original cases plus mixed examples. Record a development score before changing note behavior.
4. Verify the exact flagged keys and reason codes for hand-worked examples. Match the original 24 decisions with default rules. A shuffled input must retain the same business findings. A zero net change must not hide offsetting lines.

**Run the acceptance check**

    python3 -m unittest -v tests.test_04_engine

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 05 · Reduce avoidable alerts and retain review items

**Start when** — Prompt 04 verified.

1. Implement the smallest change justified by a development failure. Analysts may explicitly approve an exact routine note for a particular supplier. The default is no approvals. Use a local policy file. Record its digest in the output.
2. Apply the policy only to the note reason on an issued event. Never suppress a dollar, identity, missing posting, rejection or hold discrepancy. Never learn from release labels. Compare the default, a deliberately permissive strategy and exact approvals on the development split. Keep a change only if it simplifies the rule or improves the predefined result safely.
3. Test other suppliers, near matches, extra words, mixed credit events and simultaneous real discrepancies. Save an experiment log describing changes and reversions. Keep the frozen benchmark code unchanged.
4. Require at least 95% precision, no recall loss versus the conservative comparator, and higher F1 than both fixed note strategies on development. If parity with equally configured rules occurs, disclose it. Do not weaken a threshold to pass.

**Run the acceptance check**

    python3 -m unittest -v tests.test_05_policy

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 06 · Deliver the command line and exports

**Start when** — Prompt 05 verified.

1. Wire the exact same matcher into python3 -m rebatecheck check. Add documented options for JSON, a flat review CSV, an offline HTML report, custom mapping and optional approved notes.
2. Write the report to standard output, diagnostics to standard error. Use exit 0 for no differences, 1 for review and 2 for invalid input. Include provenance and caveats. Neutralize formula-like text in spreadsheet exports and escape arbitrary source strings in HTML.
3. Exercise the entry point in a real subprocess on clean, review and invalid folders. Parse all output formats and verify the same counts, keys and signed cents. Check that input files are never overwritten.
4. Each format must open without the application running. Errors produce no partial report. Machine output must be parseable and preserve IDs and evidence. Include a mapping file and a synthetic sample in the project.

**Run the acceptance check**

    python3 -m unittest -v tests.test_06_cli

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 07 · Make the app usable without a terminal

**Start when** — Prompt 06 verified.

1. Build a local browser workflow in rebatecheck/web.py and its presentation files. Make the primary screen explain the three files, local processing and the demo. Use readable labels, keyboard-friendly controls and accessible, responsive layouts.
2. Provide a path from sample or three uploaded files through explicit field mapping to a human-readable list of flags. Support reusable mappings and optional analyst-approved notes. Show the supplier, branch, original rows, cause, amounts and recommended review action. Include a clear state for zero flags.
3. Provide downloads of the reviewed data, an offline report and the mapping. Include a clear button to discard the current batch. Run a real loopback server and simulate the forms, retaining state through a single review session.
4. Test the end-to-end demo, real multipart parsing, nonstandard headers, an invalid mapping, clean results, non-ASCII content and round-trip downloads. Report browser testing separately from HTTP tests.

**Run the acceptance check**

    python3 -m unittest -v tests.test_07_web

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 08 · Protect private review sessions

**Start when** — Prompt 07 verified.

1. Review local file handling and server lifecycle. Keep all user inputs in memory, bind only to loopback, validate the local host, origin and session, and disable caching. Do not log uploads, use remote scripts, send telemetry, or call external services.
2. Reject oversized or malformed requests and stale forms without presenting a successful match. Keep prior reports inaccessible after a failed new upload or a reset. Do not save private data to the project or the benchmark.
3. Use a local test server with synthetic inputs to verify rejected requests and reset behavior. Confirm valid forms still produce the correct report. Document that this is a single-user local app.
4. An invalid session or input cannot be interpreted as a clean result. Only a deliberate export creates a persistent copy of a report. Verify the reference app works offline.

**Run the acceptance check**

    python3 -m unittest -v tests.test_08_privacy

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 09 · Prepare an honest external comparison

**Start when** — Prompt 08 verified.

1. Write a reusable scoring tool that accepts customer-adjudicated truth and keyed predictions from two named methods. Use the same business-key format as the internal evaluation. A separate manifest must account for every batch including clean ones.
2. Validate duplicate and unknown IDs, missing batches, malformed keys and unsupported predictions. Compute results independently for claims and memos, overall F1, false negatives and false positives, workload coverage and paired review time if supplied.
3. Include minimal synthetic examples and a study plan. Keep case truth separate from the input to any tool. Never claim the simulated spreadsheet is Excel or an actual vendor. Do not insert invented vendor results.
4. Run a paired example with a hand-computed score and a negative example that silently skips a file. A missing result is never a win. Explain how a reviewer can use a hidden subsequent period.

**Run the acceptance check**

    python3 -m unittest -v tests.test_09_comparison

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 10 · Package for a first GitHub release

**Start when** — Prompt 09 verified.

1. Create an installable dependency-free Python package, a Mac launcher, a concise README, example inputs and exports, an open-source license, contribution guidance, version and changelog. Clearly state what the checker cannot establish.
2. Include GitHub Actions for tests and package validation on Ubuntu and macOS, plus a manual build workflow for release artifacts. Do not publish to any account. Avoid including customer data, credentials or machine-specific paths.
3. Build a wheel locally and install it in a fresh virtual environment with no network access for installation. Run its installed command against the demo from outside the checkout. Verify the app can access packaged samples and assets. Inspect workflows and packaging.
4. Test the startup commands and sample outputs. State which systems actually ran. Fix installation issues before sealing the candidate. Do not claim hosted CI ran based on a local success.

**Run the acceptance check**

    python3 -m unittest -v tests.test_10_package

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 11 · Lock the candidate and score once

**Start when** — Prompt 10 verified.

1. Verify the protocol hash. Record a digest of the candidate, policy and all evaluation components. Draw a new random seed only after the digest is written. Use a larger set of fresh synthetic batches. Save the seed and output for reproducibility.
2. Run the frozen comparison once for the decision. Report sample size, clean cases, exact counts, phase-specific quality, precision, recall, F1, coverage, false alerts and missed cases. Include the equally configured comparator. Clearly label synthetic results.
3. Run the same locked data again only to verify determinism. A failed holdout is evidence. Log failures, return to development and use a new predeclared version with a fresh test set for any new claim. Do not try seeds until one passes.
4. Verify hashes, scores, coverage and reproducibility. Report whether the preregistered targets were met. Preserve negative and tied results. No commercial superiority claim without real comparative data.

**Run the acceptance check**

    python3 -m unittest -v tests.test_11_holdout

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 12 · Verify and deliver the entire repository

**Start when** — Prompt 11 verified.

1. Compile an evidence log for each numbered prompt. Check every command, prompt reference, documented limitation and packaged file. Run all tests together, the historical benchmark, and the sealed evaluation replay.
2. Create a clean release ZIP without caches, private metadata, local environments or external data. Extract it into a fresh directory, install the wheel and exercise the CLI, HTTP upload, report downloads, invalid inputs, reset and benchmark there. Generate a checksum.
3. Save the repository and prompt manual. Record what was measured, any untested platforms and any genuine blockers. Stop redundant automatic builds when the verified work is delivered. Preserve failed results for future review.
4. All software checks must pass in a fresh extraction. Distinguish completion of engineering work, a passed internal target, and an unrun external comparison. Only evidence supports a benchmark claim.

**Run the acceptance check**

    python3 -m unittest -v tests.test_12_release

**Save before proceeding** — Record the changed files, test count, observed result, failure or next step in docs/BUILD_PROGRESS.md. Preserve the working source and continue only once this check passes.

### Prompt 13 · Check independent export totals

**Start when** — Prompt 12 verified.

1. Verify the 0.1.0 checksums. Replay the original candidate in isolation before changing live code. Preserve earlier evidence and fix the new study design.
2. Reproduce a balanced omission and a same-count substitution. Add independent per-file counts and USD controls to the web and CLI flows. A mismatch stops before reconciliation.
3. Check strict money, row counts, missing tables, duplicate fields, empty submissions, reset and limits. Keep the optional inputs local and separate from the files they certify.
4. Preserve the old report without controls. When supplied, show the matched checks in the summary and exports. Verify clean and invalid inputs through actual HTTP and CLI calls.

**Run the acceptance check**

    python3 -m unittest -v tests.test_13_controls

**Save before proceeding** — Keep evidence in docs/BUILD_PROGRESS.md. Preserve all earlier releases.

### Prompt 14 · Reconcile two exports when claims are unavailable

**Start when** — Prompt 13 verified.

1. Use the same strict validators for the supplier response and posting files. Keep the existing three-file command strict. Reject entirely empty comparisons.
2. Add a JSON memo command. Accept independent counts and sums and explicit column mappings. State the narrower scope even when all memos agree.
3. Aggregate integer cents by supplier, branch and memo. Collect original source details only for unmatched keys. Exercise split postings and a one-cent discrepancy above a 64-bit aggregate.
4. Compare full and memo-only results. Recheck missing sides, hold exclusion, duplicate IDs, provenance, ordering and CLI exits.

**Run the acceptance check**

    python3 -m unittest -v tests.test_14_memos

**Save before proceeding** — Keep evidence in docs/BUILD_PROGRESS.md. Preserve all earlier releases.

### Prompt 15 · Reduce repeated work without changing evidence

**Start when** — Prompt 14 verified.

1. Profile the existing implementation on development data. Measure parsing and matching separately. Never use a sealed seed for optimization.
2. Validate each table with one CSV reader, retain strict controls and scope any shared strings to one import. Preserve custom mappings and exact identifiers.
3. Use one claim per validated key. Preserve every split response, approval count, reason code and source position. Order findings deterministically without sorting matched keys.
4. Differentially compare new and previous reports, including mixed statuses, orphan events, Unicode, reversed columns and invalid fields. Keep regression tests for duplicate parsing and bounded caching.

**Run the acceptance check**

    python3 -m unittest -v tests.test_15_equivalence

**Save before proceeding** — Keep evidence in docs/BUILD_PROGRESS.md. Preserve all earlier releases.

### Prompt 16 · Measure the new release once and publish all outcomes

**Start when** — Prompt 15 verified.

1. Review the published comparison plan and the source of each pinned comparator. Run the complete timing harness on development data. Validate output keys before accepting elapsed times.
2. Verify all frozen protocol hashes. Commit a new hash manifest covering the application, adapters, generator, reference implementations and scoring. Review the digest before a single release draw.
3. Run 600 batches and all 15 rounds at every declared size. Report the 120 matched controls, 240 corrupted sets and all timing outcomes, including losses, ties and inconclusive comparisons. Never tune against the release draw.
4. Recompute deterministic results in a clean checkout. Verify stored sample counts and medians, packaging, source provenance and the published methods. Record untested conditions.

**Run the acceptance check**

    python3 -m unittest -v tests.test_16_study

**Save before proceeding** — Keep evidence in docs/BUILD_PROGRESS.md. Preserve all earlier releases.

### Prompt 17 · Find changes that evade matched totals

**Start when** — Prompt 16 verified.

1. Reproduce a one-cent transfer within a split posting that clears ordinary matching and independent controls. Assume a second trusted file set for the same period and stable event IDs.
2. Define planted answers independently of product code. Cover offsetting edits, same-price swaps, replaced identities, Unicode and reused IDs. Test controls that differ in presentation only.
3. Require agreement with a second oracle, maximum-size pairs and exact historical replay. Preserve all prior evidence and isolate historical version imports.
4. Freeze the study, data generator and scoring by SHA-256 before implementing any proposed solution.

**Run the acceptance check**

    python3 -m unittest -v tests.test_17_challenge

**Save before proceeding** — Update docs/BUILD_PROGRESS.md with evidence and the next step. Retain the earlier releases.

### Prompt 18 · Expose hidden edits with a trusted earlier copy

**Start when** — Prompt 17 verified.

1. Use two fully validated snapshots of the same settled period. Match stable supplier and branch identities, compare exact cents and report added, removed and modified records in stable order.
2. Keep all ordinary reconciliation findings. Include source records, old and new values, changed fields, both file fingerprints and mappings. A different ID is a removal plus an addition.
3. Support check --against and a separate --against-mapping. Never silently use an incomplete reference or return success on an invalid comparison.
4. Check current and prior schemas, exact source references, approval rules and clean reordered exports. Re-run the prior releases from their locked source.

**Run the acceptance check**

    python3 -m unittest -v tests.test_18_changes

**Save before proceeding** — Update docs/BUILD_PROGRESS.md with evidence and the next step. Retain the earlier releases.

### Prompt 19 · Review matched totals and changed rows side by side

**Start when** — Prompt 18 verified.

1. Let a reviewer optionally select all three earlier files and confirm both mappings independently. Reject partial, empty or malformed references. Retain reset, size and privacy protections.
2. Include before and after values, typed identities, fields and source fingerprints in JSON, HTML and CSV. Keep single-period exports byte-compatible. Escape untrusted text.
3. Add a local demonstration of a one-cent transfer between split postings. Check the CLI and HTTP flows, mapping corrections, empty selections, reset and expired downloads.
4. Exercise browser layouts and download the evidence. Never send files to a third party. Verify the cumulative suite.

**Run the acceptance check**

    python3 -m unittest -v tests.test_19_reference

**Save before proceeding** — Update docs/BUILD_PROGRESS.md with evidence and the next step. Retain the earlier releases.

### Prompt 20 · Run and audit the paired accuracy and performance study

**Start when** — Prompt 19 verified.

1. Test the three panels and all input sizes with development data. Keep the 0.2.0 comparison rule. Check the independent oracle, full reports, every comparator and exact keys.
2. Verify historical SHA-256 fingerprints, then lock the candidate, measurement code and study. Review the digest, save that milestone and draw only one fresh release seed. Never retune using it.
3. Run every planned pair and timing round. Record exact results, medians, losses, ties and inconclusive comparisons with their limitations. Compare only workflows solving the same task.
4. Replay old and new results and run all tests in a clean checkout and the actual ZIP. Document assumptions, untested steps and how to reproduce the scores.

**Run the acceptance check**

    python3 -m unittest -v tests.test_20_paired

**Save before proceeding** — Update docs/BUILD_PROGRESS.md with evidence and the next step. Retain the earlier releases.

## Handoff record

Use one entry per stage. Include the stage number, test command, observed test count, unresolved caveats, evidence path and next action. If everything is complete, run the release checks from the archive before declaring success. On a later run, preserve completed work and resume only an unfinished or newly requested task.

### Prompt 21 · Accelerate raw CSV without weakening checks

**Start when** — Prompt 20 verified.

1. Verify the untouched 0.3.0 checksum and all 115 checks. Isolate its sealed replay, then freeze the 0.4.0 study and synthetic stress generator before optimization.
2. Profile parsing separately from matching. Add boundary and differential tests for maximum-size, high-cardinality, mixed-status, mapped, Unicode and intentionally malformed exports. Preserve every exact diagnostic and complete report.
3. Make the smallest measured change to the hot path. Compare on development data, retain or revert each experiment, and run every prior suite. Require exact results and the unchanged timing decision rule.
4. Lock source, evidence inputs and comparator fingerprints before drawing one fresh seed. Report all outcomes, verify the final ZIP and installation, and keep all work private.

**Run the acceptance check**

    python3 -m unittest -v tests.test_21_csv

**Save before proceeding** — Record raw observations, checks, provenance, limits, and next action in docs/BUILD_PROGRESS.md. Retain the earlier archive.

### Prompt 22 · Beat the raw CSV pandas comparator using strict local acceleration

**Start when** — Prompt 21 verified.

1. Reproduce 0.4.0, archive it exactly and preregister the adversarial workloads and decision rule.
2. Research existing parsing designs; retain standard tokenizer and exact validation, compare the optional native and Python fallback paths against the archived result, including invalid diagnoses and full reports.
3. Use development-only paired timings, lexical fuzzing and focused experiments. Optimize compact validated key preflight without removing any input checks. Build and verify both native and compiler-free paths.
4. Seal source and comparator environment, draw once, run the preregistered study, report all wins/losses and verify extracted archive and installation.

**Run the acceptance check**

    python3 -m unittest -v tests.test_22_native

**Save before proceeding** — Retain complete previous releases, logs, candidate and single-draw evidence. No post-draw code edits.

### Prompt 23 · Increase raw CSV margins and reduce peak memory

**Start when** — Prompt 22 verified.

1. Recover and verify exact 0.5.0, then freeze new correctness, speed and memory targets before changing implementation.
2. Research CSV state machines and bounded field reuse. Add strict streaming tokenization and differential grammar tests, retaining Python CSV fallback for unusual syntax and all validation.
3. Use development seeds only to measure changes; test complete reports, mappings, field limits and exact aggregate controls. Preserve old artifacts.
4. Seal candidate and environment, draw once, retain all timed rounds and isolated memory probes, report every comparison and verify clean packages.

**Run the acceptance check**

    python3 -m unittest -v tests.test_23_streaming

**Save before proceeding** — Record results, previous archives, checkpoints and next action in docs/BUILD_PROGRESS.md. Do not redraw or optimize against release samples.

### Prompt 24 · Accelerate complete audit reports and widen comparator coverage

**Start when** — Prompt 23 verified.

1. Verify the exact 0.6.0 archive and freeze new tests, stress cases, independent ordinary Decimal oracle, and comparator contract before optimization.
2. Profile parsed reconciliation and complete raw-to-report latency. Optimize only scoped matching and evidence construction, preserving the exact report and compiler-free implementation.
3. Measure development-only workloads, then run all previous and new checks. Independently compare to native Python, two pandas algorithms, and SQLite on the identical valid raw inputs.
4. Lock candidate and environment, draw once, record all prespecified panels and exact correctness evidence; verify archive, prior studies and offline install.

**Run the acceptance check**

    python3 -m unittest -v tests.test_24_report

**Save before proceeding** — Preserve each checkpoint, record all wins/losses and limits, and update the progress ledger.

### Prompt 25 · Import accounting exports for review

**Start when** — Prompt 24 verified.

1. Retain the final 0.7.0 ZIP and use isolated historical verification. Add tests first. Keep the default CSV and report contract unchanged.
2. Support opt-in flat CSV, TSV, semicolon and single-sheet XLSX imports. Use conservative suggestions and explicit human confirmation. Preserve source identifiers, exact cents, original file hashes, evidence and independent controls. Reject ambiguous or unsupported inputs.
3. Test the CLI, HTTP uploads, previous exports, downloadable reports and optional ordering by absolute difference. Include fictional templates for preparing vendor exports. No assumptions about live vendor schemas or actual recoveries.
4. Verify clean installs and both backends. Separate synthetic tests from validation with actual accounting exports. Record gaps without declaring vendor certification.

**Run the acceptance check**

    python3 -m unittest -v tests.test_25_imports

**Save before proceeding** — Keep accounting files private and identify any outstanding real-file validation. The public repository contains fictional fixtures only.

### Prompt 26 · Compare CSV latency and peak memory

**Start when** — Prompt 25 verified.

1. Preserve 0.8.1, specify the common workload and decision rules and write the acceptance tests.
2. Implement optional Polars and DuckDB full joins with exact money and scoped text identities. Retain the local dependency-free application.
3. Check development inputs, lock candidate and environment, draw one new seed and compare exact keys against independent answers before timing. Measure memory in fresh processes.
4. Publish every comparison and limitation, verify evidence, run the full regression suite and check installation with and without native code.

**Run the acceptance check**

    python3 -m unittest -v tests.test_26_engines

**Save before proceeding** — Retain the lock, draw, raw measurements and prior studies. Separate key preflight from complete reports.

### Prompt 27 · Optimize large-file processing for Polars and DuckDB comparison

**Start when** — Prompt 26 verified.

1. Archive 0.9.0 exactly, preserve its evidence through isolated replay, and preregister large-input correctness and performance gates.
2. Profile development CSVs and refine native compact processing without bypassing validation, exact cents, or scoped identity.
3. Compare strict native and pure paths against the independent oracle, old release, malformed cases, and both unchanged competitor adapters.
4. Seal one candidate, draw once, retain raw latency and memory evidence, report all missed targets, and verify clean builds.

**Run the acceptance check**

    python3 -m unittest -v tests.test_27_large

**Save before proceeding** — Preserve all results, including losses, and separate development measurements from release evidence.

### Prompt 28 · Reduce startup overhead and profile exact scoped matching

**Start when** — Prompt 27 verified.

1. Preserve the verified 0.10.0 snapshot and its sealed evidence; create a separate development candidate and reproduce a specific inefficiency with new development fixtures.
2. Reduce native startup allocation and profile string decoding, canonical field extraction, and exact scoped-key matching. Retain strict validation and collision-checked equality.
3. Compare both backends with the independent oracle, controls, malformed records, unchanged engines and 0.10.0 on separate development inputs before selecting any release candidate.
4. Freeze the candidate and environment before a single fresh draw; report every speed and memory result, preserve the evidence, and verify isolated builds.

**Run the acceptance check**

    python3 -m unittest -v tests.test_28_keys

**Save before proceeding** — Preserve 0.10.0 byte-for-byte; no tuning on the prior draw, no unsupported competitive or real-data claim.
