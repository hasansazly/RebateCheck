# Working on RebateCheck

Read the applicable requirement and the matching acceptance test before changing source. State one assumption and the smallest observable outcome. Reproduce a failure, change only the affected layer, then rerun the specific test and the rest of the relevant suite. Keep customer files out of Git. Use only fictional data in fixtures.

- Financial matching uses integer cents. Never merge across suppliers or branches. Never turn an invalid batch into a clean report.
- Keep the original 24-case baseline, the sealed study and the independent comparison data intact. Do not edit targets, answers or published hashes to make a result pass.
- For a new candidate use a separate release version. Keep the existing evidence and disclose ties or regressions. Development fixtures can guide changes. The previous release seed is public and cannot serve as a fresh evaluation.
- The app must remain local with no runtime dependencies. External benchmarking dependencies are opt-in. Never post accounting entries or submit claims.
- Run python3 tools/verify.py for the matching release. Read docs/PROMPTS.md for the step contract and docs/BUILD_PROGRESS.md for release evidence.
