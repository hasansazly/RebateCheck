# Changes

## 0.2.0 · Export controls and memo review

- Compare counts and USD totals with a separate source report before accepting a batch. Available in the browser and the command line.
- Review only supplier responses and postings with `rebatecheck memos`. Inspect the original rows behind each difference.
- Reduce repeated CSV decoding, group by signed balances and build source evidence only for exceptions.
- Preserve the 0.1.0 replay, publish a separate [600-batch comparison](docs/BENCHMARK_020.md) and add 27 regression checks.

## 0.1.0 · Initial release

- Compare three USD exports locally, using a browser or the command line.
- Inspect short credits, split postings, rejected lines, holds and source references.
- Confirm reusable mappings and opt in to exact supplier-specific routine notes.
- Save HTML, JSON or CSV and rerun synthetic comparisons.
- Score external submissions separately from app tests.
