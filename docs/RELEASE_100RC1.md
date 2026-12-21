# Draft GitHub release: RebateCheck 1.0.0rc1

**Status:** Release candidate. Publish as a prerelease only after the repository owner approves. No tag, default-branch merge, GitHub release, PyPI upload or external post is part of this draft.

RebateCheck is an open-source, local tool for checking claims, supplier credits and ledger postings. It links discrepancies to source records and can flag offsetting one-cent changes that leave the totals unchanged. There are no runtime packages or API keys.

## What's in this candidate

- Exact cents and strict scoped identity, with the same verified v0.10.0 parser and the compiler-free fallback.
- A [two-minute walkthrough](DEMO_WALKTHROUGH.md), a [private export pilot](PRIVATE_EXPORT_PILOT.md), and an [independently replayed benchmark](BENCHMARK_0110.md).
- The benchmark matched 21,343 planted changes across 127 synthetic pairs without misses or false alerts. Total peak memory was lower on all seven profiles; speed led both alternatives on two. These were synthetic key-preflight workloads, not a claim of overall engine superiority.
- The [cross-platform checklist](RELEASE_READINESS.md) records the packaging and verification gates. Prepared vendor layouts are not verified on real exports.

## Build and review

On a clean checkout of the candidate commit, use CPython 3.12 and install build-only requirements:

```text
python -m pip install "setuptools>=77" wheel build
python tools/verify.py
python tools/package_smoke.py --outdir dist
```

The packaging command places the source distribution, cross-platform pure-Python wheel, and the verified runner-specific native wheel in `dist`. It verifies both wheels in fresh installations before saving them. The review-only GitHub Actions workflow also archives the exact source commit and produces `SHA256SUMS`. It does not publish a release. Keep all benchmark evidence and earlier archives unchanged.
