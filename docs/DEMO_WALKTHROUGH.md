# RebateCheck in two minutes

This demo uses fictional data. It shows how an aggregate can balance while individual records disagree.

1. From the checkout, run `python -m rebatecheck web` (or `py -3 -m rebatecheck web` on Windows). Open the local session shown in the terminal if it does not open automatically.
2. Choose **Run demo**. Find the short credit, the held claim and the missing posting. Open **View source records** on a finding to see what you would check next.
3. Choose **Discard batch** and then **Run one-cent demo**. The earlier and current totals both read $100.00. P1 dropped one cent and P2 rose one cent; both records should be flagged.
4. To try an actual file import without using business data, follow the [mixed-format example](ACCOUNTING_IMPORT.md) using the fictional XLSX and TSV files. Confirm field mappings before reviewing findings.

The app runs locally. A finding suggests something to investigate; it does not establish a loss or modify an accounting record. See the [private validation runbook](PRIVATE_EXPORT_PILOT.md) before using real exports.
