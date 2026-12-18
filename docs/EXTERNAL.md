# Testing a real alternative

## What counts as evidence

Use actual authorized software or the team's current workbook to produce an independent report. Do not call an imitation of a product a vendor result. Record versions, license conditions, agreement scope, late-credit grace period, exclusions and thresholds before the test. Use only data you are permitted to process. Keep it outside Git.

1. With an analyst, map the three files using one closed month. Freeze those choices. Choose at least two subsequent closes at each participating company and reserve a separate supplier for transfer testing.
2. Give each method the same records, an equivalent approved note policy and the same cutoff. Never expose adjudicated labels to either tool. Include time spent setting up, normalizing, handling failures and reviewing results. Have a second analyst resolve disagreements. Review clears too. Missing follow-up or unresolved cases preclude a complete accuracy claim.
3. A customer-controlled folder holds a JSON manifest containing every batch ID. Truth and each method output are separate JSON objects keyed by that ID. See examples/comparison. Use a findings list for each batch, even when empty. A claim key is an array of five strings beginning with claim, followed by supplier, branch, claim ID and line ID. Memo keys contain memo, supplier, branch and credit memo ID. Use strings for leading zeroes. A predicted key absent from truth counts as a false positive. Missing or extra batch IDs, duplicate keys, unsupported key shapes and incomplete timing fail validation.
4. For RebateCheck, convert each JSON report with benchmarks.run.keys. A missing or invalid input is a coverage failure. Never mark that batch clean. Keep a separate record of unresolved items and exclusions. Discuss coverage before describing quality. If comparing time, enter analyst minutes for every batch and both methods.
5. Run the following example from the project root. The files use synthetic outcomes and times for testing the scorer. They provide no evidence about analyst performance or a named product.

    python3 -m benchmarks.compare examples/comparison/manifest.json examples/comparison/truth.json examples/comparison/current.json examples/comparison/challenger.json

A suggested pilot target is at least 95% precision, no lower recall, no missed material items at the controller's agreed threshold, and half the analyst minutes per 1,000 lines. The included scorer handles key counts and paired time. Verify materiality and row-normalized time independently with the buyer. Report raw counts per customer, label zero-positive subsets and publish only permitted aggregates. Count credited dollars only once and only after confirmation. RebateCheck does not determine entitlement.

## Evaluating changed records

The scorer above accepts ordinary claim and memo keys only. For a comparison of changes, give both tools the same independently preserved earlier and current exports. Retain every table, action and scoped business key separately. Require an exact key match, including whether a row was added, removed or modified. Record any unstable identifiers or unmapped columns. A second reviewer should classify the reason for a change separately from whether the two versions differ. Treat unmatched evidence as unresolved. A detected edit does not establish that it should be reversed.
