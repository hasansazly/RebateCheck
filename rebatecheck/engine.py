"""Compare claims to supplier responses, then issued memos to the ledger."""
from collections import defaultdict
import hashlib
import json
from operator import itemgetter

from .changes import changed_fields, differences
from .inputs import FIELDS, clean

key = itemgetter("supplier", "branch", "claim", "line")
memo = itemgetter("supplier", "branch", "memo")


def usd(n):
    digits = str(abs(n)).zfill(3)
    return ("-" if n < 0 else "") + digits[:-2] + "." + digits[-2:]


def total(rows):
    return sum(r['amount'] for r in rows)


def policy_rules(policy):
    if not isinstance(policy, dict):
        raise ValueError("Expected a supplier-to-notes object")
    rules = {}
    for supplier, notes in policy.items():
        if (not isinstance(supplier,str) or not supplier or not clean(supplier)
                or not isinstance(notes,list)
                or any(not isinstance(n,str) or not n or not clean(n) for n in notes)
                or len(set(notes)) != len(notes)):
            raise ValueError("Each supplier needs a list of unique, exact, nonempty notes")
        rules[supplier] = set(notes)
    return rules


def finding(stage, ref, reasons, left, right, *, reference=False):
    # Copy each evidence row exactly once; keep its original field order.
    left_sum = right_sum = 0
    sources, details = [], []
    for position, side in enumerate((left, right)):
        subtotal = 0
        for row in side:
            detail = row.copy()
            amount = detail.pop("amount")
            subtotal += amount
            if reference:
                detail["source"] = ("Reference " if position == 0 else "Current ") + row["source"]
            sources.append(detail["source"])
            detail["usd"] = usd(amount)
            details.append(detail)
        if position == 0:
            left_sum = subtotal
        else:
            right_sum = subtotal
    return {"stage": stage, "key": list(ref), "flags": reasons,
            "left_usd": usd(left_sum), "right_usd": usd(right_sum),
            "left_minus_right_usd": usd(left_sum - right_sum),
            "source_records": sources, "details": details}


def memo_deltas(batch):
    """Signed cents per unmatched memo in a validated Batch. Never round totals."""
    balances = {}
    for row in batch.rows["responses"]:
        if row["status"] == "ISSUED":
            ref = memo(row)
            balances[ref] = balances.get(ref, 0) + row["amount"]
    for row in batch.rows["postings"]:
        ref = memo(row)
        balances[ref] = balances.get(ref, 0) - row["amount"]
    return {ref: net for ref, net in balances.items() if net}


def memo_findings(batch):
    # Keep evidence lists only for the keys that need them.
    deltas = memo_deltas(batch)
    if not deltas:
        return
    issued, posted = defaultdict(list), defaultdict(list)
    for row in batch.rows["responses"]:
        if row["status"] == "ISSUED" and (ref := memo(row)) in deltas:
            issued[ref].append(row)
    for row in batch.rows["postings"]:
        ref = memo(row)
        if ref in deltas:
            posted[ref].append(row)
    for ref in sorted(deltas):
        left, right = issued[ref], posted[ref]
        reason = ("no_supplier_memo" if not left else "posting_not_found" if not right else
                  "posted_below_memo" if deltas[ref] > 0 else "posted_above_memo")
        yield finding("issued_vs_posted", ref, [reason], left, right)


def check_memos(batch):
    """Two-file report. A balanced memo says nothing about the original claim."""
    issued = total(batch.rows["responses"])
    posted = total(batch.rows["postings"])
    if not (issued or posted):
        raise ValueError("No issued credits or postings to compare")
    findings = list(memo_findings(batch))
    report = dict(scope="issued_vs_posted",
                  result="REVIEW" if findings else "NO_MEMO_DIFFERENCE_FOUND",
                  totals_usd={"issued": usd(issued), "posted": usd(posted)},
                  rows={t: len(batch.rows[t]) for t in ("responses", "postings")},
                  exceptions=findings, input_sha256=batch.hashes, mapping=batch.mapping,
                  caveat="Only issued memos and postings were compared. Claims, holds, "
                         "rejections and supplier notes have not been reviewed.")
    if batch.controls is not None:
        report["controls"] = batch.controls
    return report


def claim_findings(claims, responses, rules):
    # One request per key is guaranteed by input validation. Only responses split.
    replies = {}
    for row in responses:
        ref = key(row)
        previous = replies.get(ref)
        if previous is None:
            replies[ref] = row
        elif isinstance(previous, list):
            previous.append(row)
        else:
            replies[ref] = [previous, row]
    findings = []
    suppressed = 0
    for claim in claims:
        ref = key(claim)
        events = replies.pop(ref, None)
        if events is None:
            findings.append(finding("request_vs_issued", ref, ["no_response"], [claim], []))
            continue
        if not isinstance(events, list):
            row = events
            reasons = ["sku_mismatch"] if row["sku"] != claim["sku"] else []
            if row["status"] != "ISSUED":
                reasons.append(row["status"].lower())
            else:
                if row["reason"]:
                    if row["reason"] in rules.get(ref[0], ()):
                        suppressed += 1
                    else:
                        reasons.append("supplier_note")
                if row["amount"] and row["amount"] != claim["amount"]:
                    reasons.append("issued_below_request" if row["amount"] < claim["amount"] else "issued_above_request")
            if reasons:
                findings.append(finding("request_vs_issued", ref, reasons, [claim], [row]))
            continue
        issued = 0
        statuses = set()
        wrong_sku = review_note = False
        for row in events:
            if row["sku"] != claim["sku"]:
                wrong_sku = True
            if row["status"] != "ISSUED":
                statuses.add(row["status"].lower())
                continue
            issued += row["amount"]
            if row["reason"]:
                if row["reason"] in rules.get(ref[0], ()):
                    suppressed += 1
                else:
                    review_note = True
        reasons = ["sku_mismatch"] if wrong_sku else []
        reasons.extend(sorted(statuses))
        if review_note:
            reasons.append("supplier_note")
        if issued and issued != claim["amount"]:
            reasons.append("issued_below_request" if issued < claim["amount"] else "issued_above_request")
        if reasons:
            findings.append(finding("request_vs_issued", ref, reasons, [claim], events))
    for ref, events in replies.items():
        findings.append(finding("request_vs_issued", ref, ["no_request"], [], events if isinstance(events, list) else [events]))
    findings.sort(key=itemgetter("key"))
    return findings, suppressed


def reference_findings(reference, current):
    items = []
    for table, action, identity, prior, row in differences(reference, current):
        item = finding("reference_vs_current", identity, ["record_" + action],
                       [] if prior is None else [prior], [] if row is None else [row], reference=True)
        item.update(table=table, action=action, changed_fields=changed_fields(table, prior, row))
        items.append(item)
    return sorted(items, key=itemgetter("table", "key"))


def reconcile(batch, policy=None, *, reference=None):
    policy = {} if policy is None else policy
    rules = policy_rules(policy)
    policy_id = hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest()
    claims, responses, postings = (batch.rows[k] for k in FIELDS)
    flags, suppressed = claim_findings(claims, responses, rules)
    flags.extend(memo_findings(batch))
    if reference is not None:
        changes = reference_findings(reference, batch)
        flags.extend(changes)
    report = dict(result="REVIEW" if flags else "NO_DIFFERENCE_FOUND",
                  totals_usd=dict(requested=usd(total(claims)), issued=usd(total(responses)),
                                  posted=usd(total(postings))),
                  rows={name: len(batch.rows[name]) for name in FIELDS}, exceptions=flags,
                  input_sha256=batch.hashes, mapping=batch.mapping,
                  policy_sha256=policy_id, approved_note_events=suppressed,
                  caveat="Differences are review items, never confirmed recoveries. Do not total the exception amounts.")
    if batch.controls is not None:
        report["controls"] = batch.controls
    if reference is not None:
        report["reference"] = dict(input_sha256=reference.hashes, mapping=reference.mapping,
                                   rows={t: len(reference.rows[t]) for t in FIELDS},
                                   changes=len(changes))
        report["caveat"] += (" Record changes compare an earlier copy with this export."
                             " Verify the period, stable IDs and any approved corrections.")
    return report
