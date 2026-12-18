# Accounting imports · 0.8.1

Use a copy of one closed, positive-USD period. Each file must have one row of column names, then detail rows. Keep the originals. Do not send private data to a public issue tracker. This feature works locally without a compiler, API key or third-party runtime package.

## First run with the included fictional exports

From the extracted RebateCheck folder, run `python3 -m rebatecheck web`. Under **Import format** select **Accounting exports**. Choose these three files in order.

| File | What it contains | Independent sample control |
|---|---|---|
| [claims.xlsx](../examples/accounting/claims.xlsx) | Claims with text identifiers and numeric amounts | 5 rows, $3,300.00 |
| [responses.tsv](../examples/accounting/responses.tsv) | Supplier responses with mixed-case statuses and formatted dollars | 5 rows, $2,350.00 |
| [postings.xlsx](../examples/accounting/postings.xlsx) | Posted credits with a USD currency column | 3 rows, $2,150.00 |

Attach [controls.json](../examples/controls.json) under optional totals for this example. Click **Check columns**, review every suggestion and confirm the checkbox. Select **Largest absolute difference first**, then **Compare records**. The $750 hold should appear first, followed by a $200 short credit and a $200 missing posting. The hold needs documentation. The other findings point to different stages. Do not add the three amounts or treat them as recoveries.

Use **Review CSV** for a worklist, **Offline report** for human review, and **JSON** for detailed evidence and hashes. Save the mapping for a future import with the same headers. **Discard batch** clears the session and invalidates old links. Downloads remain on your computer.

## Terminal workflow

Use Python 3.11 or newer. To reproduce the sample with its pre-reviewed mapping, run

    python3 -m rebatecheck check examples/accounting --accounting --mapping examples/accounting/mapping.json --controls examples/controls.json --largest-first --format html > ../sample-review.html

Exit 1 is expected for this demo. Exit 0 means no findings within scope. Exit 2 means invalid input. Shell redirection creates or truncates a file before the program starts, so use a fresh output path and check the exit code.

For your own data, keep a private folder outside the project. Supply exactly one file per stem, named claims, responses and postings with .csv, .tsv or .xlsx extensions. Run

    python3 -m rebatecheck suggest ../private/current > ../private/draft.json

Review the JSON and unused columns against the actual source. Suggestions use exact header aliases with case and punctuation normalization. A blank means unknown or ambiguous. Supply the exact source header for every field, including reason and memo when all values are empty. The program never invents identifiers. Passing the mapping file to the next command signifies your approval. The draft step checks headers only.

    python3 -m rebatecheck check ../private/current --accounting --mapping ../private/draft.json --controls ../private/controls.json --largest-first

Use independent totals from a separate source report. For a trusted prior copy of the same period add `--against ../private/earlier --against-mapping ../private/earlier-map.json`. Both sides use accounting mode. Use stable IDs and separate mappings. The existing strict CSV check and the two-table memos command keep their original behavior.

## Supported inputs

- UTF-8 with optional BOM. Comma or semicolon for CSV, tab for TSV. Use a single clear delimiter in the header. Remove report titles, subtotals and footer text by exporting flat detail. Verify the row count afterwards.
- XLSX with a single visible worksheet in the standard sheet1 location, headers in row 1, and plain inline or shared strings. Keep all identifiers as text. The reader takes the stored decimal characters of a numeric amount, never binary floating point. Numeric cells must use General or basic number formats 0–4 for mapped amounts. For currency-formatted cells with custom styles, export a verified values-only copy using a basic number format.
- Formulas, macros, hidden rows or columns, merged cells, external workbook links, rich text and additional sheets are unsupported. Some spreadsheets need a fresh flat export. Numeric identifiers are rejected because leading zeroes might already have been lost. Do not guess them. Spreadsheet formulas are never evaluated. Use trusted exports only.
- Up to 5 MiB per input and normalized CSV, 25,000 detail rows and 80 columns. A workbook is further limited to 96 ZIP entries, 20 MiB of expanded parts and 5 MiB of decoded values. A large sparse worksheet may exceed these limits. The XLSX path reads XML in memory.
- Positive USD amounts such as 1200, 1200.50, $1200.50 or $1,200.50. Grouped thousands require two decimal places. No signs, parentheses, scientific notation, decimal commas, rounding or currency conversion. HOLD and REJECTED require zero, a reason and an empty memo. Status case is normalized for ASCII. All other mapped text stays exact. See [business rules](USAGE.md).
- The importer checks columns named Currency, Currency Code, Currency ID, Transaction Currency, Amount Currency, DocumentCurrency, Document Currency, TXN_CURRENCY_CD or CurrencyRef.value for exact USD. Other unmapped columns are ignored. Confirm the currency independently even when no recognized header is present. Confirm signs, branch identities and period before import.
- Repeated scoped IDs stop the batch. Separate events and postings with distinct IDs may represent valid splits. Excesses, short credits, partial postings and missing postings use the original matching rules. The tool cannot establish intent or identify every duplicate with a new ID.
- Row numbers refer to the original worksheet row or starting line of the delimited record. Filenames in the report are role labels inferred from content. SHA-256 fingerprints cover the original uploaded bytes. The report shows normalized money and status, so keep the original files for comparison.

## Posting safeguards

A column labeled Posting alongside Transaction Type may be a yes/no flag. Select a separate stable posting identifier. Accounting mode rejects yes, no, true and false as posting IDs. When present, Transaction Type must indicate a vendor credit, bill credit, supplier credit, vendorcredit, credit memo or supplier credit memo. SupplierInvoiceIsCreditMemo must be X, true or 1 when present. Unsupported rows stop the entire batch. Export credit detail separately and verify the totals before retrying.

See [public sample checks](PUBLIC_SAMPLES.md) for the evidence behind these rules.

## Preparing vendor data

These three JSON templates define **prepared column names** for the examples below. They share the sample claim and supplier response headers. They are starting points for custom exports. They have only been tested on fictional, reshaped data. No default vendor layout, customer account or live connection has been verified.

| Source | How to prepare the postings table | Target posting headers |
|---|---|---|
| [QuickBooks Online vendor activity](https://quickbooks.intuit.com/learn-support/en-us/help-article/vendor-management/view-vendor-transactions/L338TnVyK_US_en_US) | Filter for relevant vendor credits before exporting. Confirm which reference denotes the supplier memo. Obtain a stable posting identifier separately if necessary. | [QuickBooks preparation mapping](../examples/templates/quickbooks.json) · Vendor ID, Branch Code, Credit Memo No, Posting ID, Posted Amount |
| [NetSuite saved search](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_N663983.html) | Choose detail fields. Check that joins have not multiplied rows and that the ID identifies a posting at the exported level. | [NetSuite preparation mapping](../examples/templates/netsuite.json) · Supplier ID, Branch ID, Memo ID, Ledger Entry ID, Posted Amount USD |
| [SAP supplier line items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/26b51d1773a04bcea7d2cc029bca45b4/86248754a0cd9d62e10000000a445394.html?locale=en-US) | Use a detail layout with a verified supplier reference and stable posting key. Check fiscal-year scope. A company code does not automatically identify a branch. | [SAP preparation mapping](../examples/templates/sap.json) · Supplier, Branch Code, Credit Memo Number, Posting Reference, Ledger Amount |

If an export lacks an authoritative branch, memo link or posting ID, obtain the missing field from the data owner. Do not fill it with a row number or use an absolute value to hide a reversal. The claims and supplier responses must come from their own authoritative sources.

## Validate an import privately

Start with a small, de-identified batch that the file owner has authorized for testing. Keep the files, mappings and answers outside the repository. Before running the checker, have a reviewer independently record the row counts and USD totals in [the controls format](../examples/controls.json). Record the expected findings using [this example](../examples/accounting/expected.json).

For each expected finding include the stage, ordered scoped key, flags, left and right amounts, signed difference and source rows. Use exact decimal strings with two digits after the point. Use the role, file type and original row number for source links. The list of findings may be in any order. Use `{"findings":[]}` for an independently confirmed clean batch. Each JSON configuration file is limited to 64 KiB. The check uses the ordinary three-file comparison without policy or earlier-batch overrides.

    python3 -m rebatecheck verify-import ../private/current --mapping ../private/reviewed.json --controls ../private/controls.json --expected ../private/expected.json

The command prints summary counts only. A match means the import agrees with the supplied answers, including multiplicity, even if the data contains discrepancies. Exit 0 means match, 1 means mismatch, and 2 means invalid data or failed controls. A wrong amount or evidence link appears as one missing and one unexpected finding. Investigate a mismatch with the ordinary local check before changing a mapping. Never use a checker-generated result as an independent answer.

## Evidence still needed

For each accounting product, inspect an authorized, redacted sample with the owner. Retain its actual headers, cell types, signs, row structure and anonymized stable links. Agree on independent counts, totals, expected findings and known clean cases before testing. Compare every finding and every omitted row. Record mismatches privately. Never commit the original customer files.

The 0.7.0 benchmark covers the earlier CSV engine. Its speed and accuracy numbers do not measure this importer. For an isolated historical replay use `python3 -m benchmarks.v080.history`. No new release draw is part of this release.
