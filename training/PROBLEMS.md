# RebateCheck: 30 problems to solve

**Do 30, not 100.** Problems 01–18 gate accuracy and safe rejection. Problems 19–24 gate the user-facing evidence and install workflow. Problems 25–30 test speed, memory, and whether the gains survive a blind run. A performance win never excuses a correctness failure.

Baseline: RebateCheck 1.0.0rc1, commit `50f6f2a04adc726ea4ec40a79a0f749d06ec36c9`. Train in a separate checkout or branch. Use fictional, single-period USD data only. The existing release candidate, sealed studies, and schedule are out of scope. This pack is an exercise specification: 01 includes generated CSVs and an answer key; 02–30 give exact fixture designs and acceptance criteria, not completed fixes.

## How to work through the pack

For each problem: (1) create a focused fixture, (2) write an assertion from its specified expected result, (3) run the baseline, (4) fix only a reproduced defect or keep a passing check as a regression guard, and (5) run the focused and cumulative tests on both backends. Use integer cents or an independent Decimal implementation for expected amounts; don't use RebateCheck output as truth. Record **baseline passes**, **fixed**, **unresolved**, or **not yet run**. Don't force a code change when the baseline is already correct.

For valid snapshot tests, compare operation, role, exact scoped key, and applicable earlier/current source record. For invalid tests, assert no partial result is emitted. For tests involving imports, record whether the strict scan, opt-in import, or both were exercised. An app finding identifies a discrepancy for review; it does not establish a genuine loss.

## Wave 1 · Exact money and identity

### 01 · The Ledger That Balances
**Fixture:** Unzip the included Challenge 01 bundle. Start with its 36-record smoke case, then the 150,000-record panel. Every table's earlier/current count and sum are identical. The full-case controls exceed the unsigned 64-bit cent limit.  
**Pass:** Exactly 14 changed scoped keys and exact earlier/current source locations on both backends. All untouched rows remain untouched. The two backends passed this valid case in the original challenge; that fact does not cover the remaining 29 problems.

### 02 · Four identical visible IDs, four records
**Fixture:** Under (supplier, branch) scopes A/N, A/S, B/N and B/S, place claim `0007`, line `01`, on each side at $10.00. Change B/S to $10.01 only. Use the same visible event and posting IDs within each distinct scope in the unchanged companion tables.  
**Pass:** One modified claim, B/S only. No duplicates across scopes and no unrelated changes.

### 03 · Leading zero identity
**Fixture:** Within one scope, use claims `7`, `07`, and `007` (all line `01`). Remove only `07` and add `0007` with identical payload.  
**Pass:** One removal and one addition, not one modification. `7` and `007` stay clean.

### 04 · Unicode that looks the same
**Fixture:** Use composed `é` and decomposed `e + U+0301` as separate claim IDs in the same scope. Change only the decomposed record's amount by one cent.  
**Pass:** Exactly one modification to the decomposed key under the current exact-text policy. No automatic Unicode merging, transliteration, or case folding.

### 05 · Decimal lexemes without financial change
**Fixture:** Compare otherwise identical records where money changes from `00010.0` to `10.00`, and from `3` to `3.00`. Keep the same independent $13.00 control in both snapshots.  
**Pass:** No changed keys. Separately change one value to `10.001`; it is rejected, never rounded.

### 06 · Late one-cent discrepancy near the row cap
**Fixture:** Put one real one-cent change in the last current claim of an exactly 25,000-row table. Plant a same-table offsetting one-cent change in the first current record. Give both sides the same row counts and money control.  
**Pass:** Exactly two modified claim keys and precise source locations at opposite ends of the file.

### 07 · The branch transfer that is not a modification
**Fixture:** Move claim `0007/01` from A/N to A/S, keeping the amount and SKU. Keep an unrelated same-visible-ID record in B/N.  
**Pass:** One removal in A/N and one addition in A/S; neither a modification nor an alert on B/N.

### 08 · Partial credit across two events
**Fixture:** One $100.00 submitted claim. Earlier events issue $60.00 and $40.00 under distinct event IDs. Current issues $60.00 and $39.99 with the same IDs. Posting inputs are identical across snapshots.  
**Pass:** The key preflight returns one modified response event. In a separate current reconciliation, the short-credit discrepancy is one cent and points to the supporting claim/response records. Do not count the key change and reconciliation finding as two financial losses.

### 09 · A hold and an issuance switch places
**Fixture:** Two $25.00 claims. Replace the first claim's valid `HOLD` event with an issued $25.00 and move the second's issued $25.00 to a valid hold, with reason. Keep event IDs stable.  
**Pass:** Both responses are modified; total issued credit is unchanged; no claim keys change. The hold remains reviewable, never silently counted as issued.

### 10 · Posting scope and memo identity
**Fixture:** Put posting `P-1` with memo `M-7` in both A/N and A/S. Change only the A/N posting’s memo to `M-8` without changing posting ID or amount.  
**Pass:** A single modified posting key in A/N; the moved memo is a payload change, and scope A/S stays clean.

## Wave 2 · Import, rejection, and privacy

### 11 · Duplicate at the end
**Fixture:** Duplicate one existing claim's exact scoped identity at the end of a valid file. Use the same count and total as those in the malformed file so the financial control cannot be the reason it fails.  
**Pass:** Explicit invalid/duplicate result and no partial comparison; both backends reject it. A separate variant with that key under a different branch stays valid.

### 12 · Missing and repeated columns
**Fixture:** Run two independent copies of a valid fixture: remove `requested_usd` from one; replace a different header with a second `requested_usd` in the other.  
**Pass:** Both copies are rejected before returning a result, regardless of whether all row values are parseable.

### 13 · Reordered, quoted, BOM-marked CSV
**Fixture:** Round-trip a valid snapshot through reversed headers, independently shuffled rows, UTF-8 BOM, CRLF, and quoted SKU `Valve, "blue"`. Do not add or remove fields.  
**Pass:** No changed keys. Record positions may change because physical order changed. Original file fingerprints must still correspond to the actual bytes.

### 14 · Truncated quote at end of input
**Fixture:** After 100 valid rows write an incomplete quoted final field. Separately use a complete quoted field with a doubled embedded quote as a positive control.  
**Pass:** The truncated copy fails with no partial diff. The complete copy stays valid and preserves the quoted text.

### 15 · Invalid UTF-8 cannot become a replacement character
**Fixture:** Replace a character in the final eligible text cell with an invalid UTF-8 byte. Count and cash values remain unchanged.  
**Pass:** Reject the malformed file. No replacement-character key, no substituted field, and no successful result.

### 16 · Wrong controls with valid inputs
**Fixture:** On a fixed valid batch, test a correct control, a one-cent-wrong control, and a one-row-wrong control in separate requests.  
**Pass:** Only the correct control succeeds. The private `verify-import` command returns its generic invalid-batch response for bad controls without echoing filenames, identifiers, or samples.

### 17 · Unsupported money forms
**Fixture:** Independently substitute `-1.00`, `1e2`, `1.001`, and a currency-decorated amount into the strict CSV money field. Use `1.00` as the positive control.  
**Pass:** Unsupported forms are rejected under the strict contract; no guesses about signs or decimal meaning. The positive control succeeds.

### 18 · Accounting mapping must not guess
**Fixture:** Use an opt-in import containing a yes/no `Posting` flag and omit the actual posting ID. In a separate fixture provide a reviewed unique posting ID, consistent USD currency, and the same valid amounts. Also test a copy with a non-USD row.  
**Pass:** The ambiguous layout does not produce a successful match, the reviewed USD fixture works, and the mixed-currency copy is rejected. Record this as a synthetic mapping exercise, not vendor certification.

## Wave 3 · Evidence, workflow, and release checks

### 19 · Reorder the sources, preserve the evidence
**Fixture:** Take the same three small valid files in two orders and insert permitted empty lines in a copy. Hand-label the source under RebateCheck’s documented logical record convention.  
**Pass:** Same financial outcomes and scoped keys. Every report reference points to the correct record in its own input; a file fingerprint is for the exact file actually read.

### 20 · Exact private verification, wrong evidence
**Fixture:** Reuse the included fictional pilot's expected findings and controls. Change only one source record in the independent expected list. Then run a valid copy.  
**Pass:** Wrong evidence gives a nonzero mismatch with aggregate counts only; the valid copy agrees. Neither modifies any input or emits the patched record identifier.

### 21 · Compare three report formats
**Fixture:** Export the same three-finding fictional report to JSON, CSV and HTML. Include a valid description with a comma, an ampersand and a quote.  
**Pass:** All three preserve the intended finding count and amounts. Check decoded CSV cells and parsed HTML text, not raw markup equality. Structured format preserves IDs and reference records; document any expected difference in formatting.

### 22 · Demo, then discard
**Fixture:** Open a local browser session. Run the standard demo, open evidence, download an ordinary sample report, then discard. Start a new session without importing.  
**Pass:** Three expected demo findings, evidence references visible, and no stale findings available in the discarded/new session. Startup and browser steps require no account or external service.

### 23 · CLI result codes are useful
**Fixture:** Run `check` on three batches: clean, valid with review findings, and invalid. Run the independent verifier on a valid matching and a valid mismatching batch.  
**Pass:** For `check`, exit 0/1/2 respectively. For the verifier, match exits 0 and mismatch exits 1. Preserve the difference between review required and an invalid batch.

### 24 · Validate the installed package, not the checkout
**Fixture:** Build a portable wheel and a runner-specific native wheel from one clean source archive. Install each into a separate environment; start from outside the repository.  
**Pass:** Both show the planned version, report the expected backend, and produce the same CLI demo results. Match at least Windows, macOS, and Linux portable-install coverage; record the actual native runners. No runtime packages or build-tree imports.

## Wave 4 · Performance without losing accuracy

The targets below are stretch goals, not measured results. Benchmark equivalent work only. Keep native and compiler-free results separate. Use the same inputs, threads, environment and measurement boundary, alternating order across at least 15 paired repetitions; use fresh processes for memory. Measure complete reports separately from raw changed-key scans.

### 25 · Tiny batches: startup is the workload
**Fixture:** Compare two snapshots with 12 rows per table and one planted cent change. Measure fresh CLI process startup + result separately from repeated in-process preflight.  
**Pass:** Exact output every time; aim for at least 15% lower median fresh-process latency versus the pinned RC. Do not substitute a tokenizer-only measurement.

### 26 · One needle in a full batch
**Fixture:** Six 25,000-row inputs. Plant one cent change in the final current response; balance is allowed to differ, so give current and earlier separate independent controls. Measure raw-key preflight only.  
**Pass:** One scoped modification, no extras, with at least 15% lower median latency as the stretch goal. Include validation and control verification in the timed operation.

### 27 · Dense change storm
**Fixture:** Of 25,000 earlier and 25,000 current claims, retain 23,000 keys, modify exactly 15,000 of those retained, remove 2,000 old keys and add 2,000 new keys; leave other tables unchanged. Use independent cents and covers for all affected records.  
**Pass:** Exactly 19,000 changed keys with all operation counts correct. Aim for 15% lower incremental peak RSS during full evidence generation without more than 5% extra median latency.

### 28 · Wide export with irrelevant columns
**Fixture:** Use 80 columns including required fields, with deterministic irrelevant text; stay below the supported file-byte ceiling. Repeat with headers reordered and mapped explicitly. Seed 30 changes in required fields and additional differences exclusively in unmapped fields.  
**Pass:** Exactly the 30 required-field changes; unmapped changes don't create key findings. Preserve required grammar and width checks. Aim to lower median near-cap memory use by 15% without slowing the mapped workload materially.

### 29 · Beat the original balanced ledger end to end
**Fixture:** Use Challenge 01, including controls, first on a known development configuration. Cover both key-only and full evidence paths; record which operation is timed.  
**Pass:** Both paths retain all specified results. For the key-only path, aim for 20% lower median latency and no more than 5% higher peak memory versus the RC. Record the full-evidence timing separately; a fast key-only path is not proof of a faster report.

### 30 · Blind benchmark championship
**Fixture:** Freeze the candidate, oracle, comparators, environment, timers and decision criteria before drawing fresh data. Include seven distinct profiles: tiny, medium, dense, needle, mixed, wide and report-storm. Vary change classes as well as row order and money. Reuse unchanged Polars and DuckDB adapters only for equivalent key-preflight inputs.  
**Pass:** Zero misses, zero false alerts, and exact controls and scoped keys on every valid case. Compare speed and memory on every profile. Keep the project's prior clear-speed standard of at least 12/15 paired wins and at least 10% lower median; the stretch target is four clear speed wins against each engine. Report every loss and tie, CPU and memory context, and where the comparison does not apply. No redraw or post-holdout tuning.

## When to stop

Stop adding problems once these distinct cases are covered and no critical correctness, privacy, or install failure remains. If a speed goal is missed, record the miss rather than manufacturing a win. For the next batch, add an exercise only when it covers a genuinely new failure mode.
