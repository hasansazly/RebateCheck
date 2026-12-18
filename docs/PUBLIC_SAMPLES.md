# Public sample checks · 0.8.1

The available sources cover individual transactions, fields and report layouts. None supplies a linked claims, responses and postings batch with independent answers. These are narrow compatibility checks. They do not validate a live integration. No third-party records are included in this repository.

| Public material | How it was checked | Result |
|---|---|---|
| [QuickBooks sample-company report, exercise 4-6](https://labpub.com/samples/qbo/QBO24-25_C04.pdf#page=15) | Reconstructed the eight displayed columns with a fictional vendor. Posting is a yes/no flag. No branch or stable posting identifier was supplied. | The suggestion left the posting ID blank. The incomplete import stopped. |
| [Public QuickBooks Ruby vendor credit fixture](https://github.com/ruckus/quickbooks-ruby/blob/ab325475aa66057c3ace8c85292815de0a564dc5/spec/fixtures/vendor_credit.xml) | Read the vendor reference, transaction ID and 90.00 amount separately from the XML. For this test only, assumed USD and supplied fictional branch, memo, claim and event keys. Prepared three flat tables through the example mapping. | Equal amounts reconciled. Changing the prepared posting to 89.99 produced exactly one underposting for 0.01. |
| [Oracle NetSuite vendor credit example](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_N1461991.html) | Recreated Oracle’s $10 return with fictional IDs in the prepared NetSuite layout. Independently checked a second posting of $9.99. | The $10 case reconciled. The second case reported one cent underposted. |
| [Public SAP integration response](https://github.com/latonaio/sap-api-integrations-supplier-invoice-reads/blob/ff90995ea3dd520e8f4d9f2d6039d14477534428/Outputs/supplier-invoice-header-01-sample.json) | Projected the currency, gross amount and credit indicator onto a fictional posting. Checked the EUR currency separately from the blank credit indicator. | Both conditions prevented reconciliation. An ordinary EUR invoice must never become a positive USD credit. |

The XML and JSON were read separately for this exercise. RebateCheck accepts prepared delimited tables and single-sheet XLSX. A template cannot create missing business keys, verify the source of an amount or determine that a company code represents a branch. No transaction was sent to a vendor.

Run the offline regression cases with `python3 -m unittest -v tests.test_25_imports.VendorSafeguards`. For a company-specific evaluation use [independent controls and reviewed findings](ACCOUNTING_IMPORT.md#validate-an-import-privately).
