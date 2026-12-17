# Using RebateCheck

## First run on a Mac

1. Extract the ZIP. Open Terminal inside the RebateCheck folder that contains README.md. Check that python3 --version reports 3.11 or newer.
2. Run python3 -m rebatecheck web. If no browser opens, use the private local link printed in Terminal. Keep Terminal open during review. Use the launcher in the source folder if you prefer. The repository has no bundled Python interpreter.
3. Select Run demo. Find the two NE claim items and the SW memo. Expand source records, inspect the signed differences and save a report. Discard the batch before importing a new one.
4. Press Control-C in Terminal after use. Closing the tab alone leaves the service running. A new session gets a new local address and private key.

## Prepare one settled USD period

Use authoritative flat exports. Confirm the date range, grace period and file totals with the owner. A historical stream of status updates may represent the same credit more than once. Use the current non-overlapping events only. Do not include returns, debit amounts, negative credits, multiple currencies or spreadsheet formulas. The app cannot independently confirm that the files cover the right period. It cannot infer unsubmitted claims.

| File role | Required canonical columns | How records are identified |
|---|---|---|
| claims.csv | supplier, branch, claim, line, sku, requested_usd | One line within a supplier, branch and claim |
| responses.csv | supplier, branch, claim, line, sku, event, status, memo, issued_usd, reason | One distinct event per supplier and branch |
| postings.csv | supplier, branch, memo, posting, posted_usd | One distinct ledger entry per supplier and branch |

- Use plain UTF-8 comma-delimited files with a header, including blank memo and reason columns where appropriate. UTF-8 BOM is allowed. Limit each to 5 MiB, 25,000 data records and 80 columns. Headers are limited to 128 characters and mapped fields to 1,024. Blank lines are skipped.
- Keep leading zeroes in identifiers. Matching is exact including case. Use unsigned amounts with up to 13 integer digits and zero, one or two fractional digits. Omit thousands separators, dollar signs and spaces. Claim and posting amounts must be positive.
- ISSUED requires a positive amount and a memo. HOLD and REJECTED require zero issued, a blank memo and a reason. A hold always needs review. Other statuses stop the run.
- At least one submitted line is required. Header-only supplier or posting files represent no responses or no postings. A missing file stops the run.
- Supplier and branch scope matters. A branch must be consistent across systems. If one memo spans branches or is reused in a later period, preprocess with the data owner or keep the periods separate.

## Map columns and apply optional notes

The web app accepts arbitrary file names in the three slots. Review every mapping before comparing. Only the mapped columns are used. Save the mapping to repeat the import next month. Each canonical field in the JSON points to one original column name. Unmapped or reused required fields fail validation.

The command line expects the filenames in the table above. With no mapping, it accepts the exact column names in any order and rejects extra columns. To approve a mapping explicitly, run the following with your own files outside this project.

    python3 -m rebatecheck check ../private --mapping ../private/mapping.json --format html > ../review.html

The optional note policy contains one array of exact, pre-approved texts per supplier, for example the fictional North policy in examples/note-policy.json. Each entry suppresses only that exact ISSUED note for the named supplier. New wording, a different supplier or a different status still goes to review. Do not approve text unless the analyst understands its meaning. No policy is active by default. Use --policy with a JSON file on the command line or attach it in the optional section. Do not copy the fictional policy to production.

## Independent export controls

Use a separate source-system report for the same period to supply a count and total for each file. A control calculated from the CSV being checked cannot expose an omission in that same CSV. Counts exclude headers and blank lines. Held and rejected responses count as rows and contribute zero to issued dollars. Sum the requested, issued and posted amount columns respectively.

In the browser, open **Optional mapping, approved notes and control totals**. Attach your JSON under **Independent controls JSON**. For the command line, add `--controls <path>`. Here is the [sample control file](../examples/controls.json) for the built-in demo.

```json
{
  "claims": {"rows": 5, "usd": "3300.00"},
  "responses": {"rows": 5, "usd": "2350.00"},
  "postings": {"rows": 3, "usd": "2150.00"}
}
```

Use an integer count and a nonnegative USD string with two decimal places and no leading zeros other than the single zero before the decimal point. Use `{"rows": 0, "usd": "0.00"}` for a permitted empty export. Include exactly the selected tables and the two keys shown for each. A mismatch stops the review before any findings are produced. Verify the source report and the export period, then discard the batch and reload the corrected inputs. Never alter a control just to clear an error.

The JSON and HTML reports retain the matched values. CSV includes a controls column on each finding when supplied. A clean CSV has no data rows. Keep the JSON for complete evidence. A replacement that preserves all counts and totals, or an incorrect control source, may still go undetected.

## Only two exports available

Run `python3 -m rebatecheck memos rebatecheck/sample` for the two-file example. The command reads only responses.csv and postings.csv. It accepts the same column mapping and control formats with exactly the responses and postings sections. It emits JSON with scope `issued_vs_posted`. It excludes holds, rejections and supplier notes from memo matching, while still validating their input fields. At least one issued amount or posting must be present.

Exit 0 means the issued and posted balances agree for each supplied memo. Exit 1 means review is needed. Exit 2 indicates invalid or insufficient input. If a memo is split, every relevant source row is listed in the finding. Use the full check for original claim amounts, SKU mismatches, holds and notes.

For a local Python integration that already uses the input validator, obtain signed differences in cents for the unmatched memo keys as follows.

```python
from rebatecheck.engine import memo_deltas
from rebatecheck.inputs import MEMO_TABLES, parse_memos, read_files

batch = parse_memos(read_files("rebatecheck/sample", MEMO_TABLES))
assert memo_deltas(batch) == {("M1", "SW", "CR02"): 20000}
```

The lower-level function returns an empty mapping when there is nothing to compare. Use the command or `check_memos(batch)` to distinguish insufficient input from an actual balance.

## Read the evidence

Claim differences are requested minus issued. Memo differences are issued minus posted. Positive means the right side was lower. A negative difference means it was higher. Holds, reasons and item mismatches may require review even when a signed difference is zero. When a memo represents several items, the posting check is at the memo level. It cannot infer each line's internal allocation.

Source references use one-based CSV data record numbers excluding the header and blank lines. The hashes refer to input bytes. JSON retains input hashes, the column mapping, approved-note count and a hash of the parsed policy with sorted JSON keys. Keep the actual policy separately for repeatability. Downloadable CSV contains one data row per finding. A clean report is header-only in CSV. JSON and HTML include totals in clean reports. The live view paginates after 50 items. Exports include all findings.

For review, first verify the export is complete and a posting is not in transit. Then check the agreement and subsequent corrections. Record which items were valid rejections, timing differences, mapping errors or independently verified underpayments. Never count overlapping claim and ledger differences as separate lost dollars. A repeat event under a newly invented ID or a wrong price used in all three files can go undetected.

## Data handling

No external service receives your batch. Use the single-user application on a trusted device. Keep all original exports and output reports out of Git. The form rejects a stale view after another tab changes the active batch. Use the current batch link if a previous screen expires. Launch a new session if an old address stops working. See [local security](../SECURITY.md).
