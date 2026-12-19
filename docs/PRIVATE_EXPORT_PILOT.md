# Run a private accounting-export pilot locally

Use this runbook only with exports, controls and findings you are authorized to process. Do not paste or upload those files to GitHub, chat, CI, or an issue. The repository's mixed-format demo is fictional. Passing the demo does not verify QuickBooks, NetSuite or SAP exports.

1. Start with one settled period and one authorized scope. Keep the original claims, supplier responses and ledger postings unchanged and outside the repository. Use de-identified copies where appropriate. Apply any identifier redaction consistently across all three files so the joins still work; keep spreadsheet IDs as text.
2. Review the headers and confirm a mapping for each file. Establish sign conventions and reject mixed currencies rather than guessing. Use `suggest` only as a starting point. See [Accounting imports](ACCOUNTING_IMPORT.md) for the supported formats and field constraints.
3. Before looking at RebateCheck output, ask an authorized reviewer to obtain row counts and exact USD totals independently and hand-check expected findings against the source rows. Save the reviewed mapping, controls and expected findings beside the private copies. Use the fictional [mapping](../examples/accounting/mapping.json), [controls](../examples/controls.json) and [expected findings](../examples/accounting/expected.json) to check the file structure, not to infer values for your batch.
4. From a RebateCheck checkout or installed environment, run this locally. Substitute your private paths:

   ```text
   python -m rebatecheck verify-import "/private/batch" --mapping "/private/mapping.json" --controls "/private/controls.json" --expected "/private/expected.json"
   ```

   - **0, MATCH:** exact agreement with the supplied expectations, not proof that the expected list is complete.
   - **1, MISMATCH:** at least one finding, amount, flag or source row differs. Compare privately; do not change the independent labels merely to obtain a pass.
   - **2, INVALID_BATCH:** review the files, mapping and control totals before interpreting any results.

Record only permitted aggregate outcomes: app version and platform, input format, counts of matched/missing/unexpected findings, and whether an independent reviewer signed off. Do not share raw reports, source identifiers, paths or evidence rows. If there is no authorized data, leave the pilot marked **not verified on real exports**.

## Rehearse using fictional records

`python tools/private_validation_smoke.py` runs the example and three negative cases in a temporary folder. It checks exact matching, an incorrect source row, a one-cent discrepancy, an invalid control, aggregate-only output and unchanged inputs. It cannot open a real export.
