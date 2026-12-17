"""Frozen, self-contained comparison methods. No imports from the app."""
from collections import defaultdict
import csv
from decimal import Decimal
import io
import random

DEV = "December-2026-development"
APPROVALS = {"North": ["processed in full"]}
MODES = ("all_notes", "ignore_notes", "configured")
HEAD = {"claims": "supplier branch claim line sku requested_usd",
        "responses": "supplier branch claim line sku event status memo issued_usd reason",
        "postings": "supplier branch memo posting posted_usd"}


def money(cents):
    return f"{cents//100}.{cents%100:02d}"


def split(value, rng):
    if value > 2 and rng.randrange(3) == 0:
        cut = rng.randrange(1, value)
        return [cut, value-cut]
    return [value]


def cases(seed, count):
    rng = random.Random(seed)
    for i in range(count):
        data = {k: [] for k in HEAD}
        truth = set()
        faults = {} if i % 5 == 0 else dict(zip(
            rng.sample(range(16), rng.randint(1,5)),
            rng.sample(["wrong sku", "note", "same words", "short", "over", "hold",
                        "rejected", "no response", "no posting", "wrong posting",
                        "unrequested", "orphan posting"], 5)))
        if i%10==3:
            faults = {0:"short", 1:"offset"}
        for j in range(16):
            supplier = "North" if j < 8 else "South"
            branch = "E" if j % 8 < 4 else "W"
            line = f"{j%4+1:02d}"
            claim = f"C{rng.randrange(1,3)}"
            if i%10==3 and j<2:
                claim = "OFFSET"
            path = [supplier,branch,claim,line]
            sku = f"SKU-{rng.randrange(100,500)}"
            amount = rng.randrange(100,500001)
            memo = "CM-" + line
            ledger = [supplier,branch,memo]
            fault = faults.get(j)
            if fault == "same words" and supplier == "North":
                fault = "note"
            if fault in {"wrong posting","no posting","orphan posting"}:
                truth.add(("memo", *ledger))
            elif fault:
                truth.add(("claim", *path))
            if fault != "unrequested":
                data["claims"].append(path + [sku,money(amount)])
            if fault == "no response":
                continue
            if fault in ("hold","rejected"):
                data["responses"].append(path+[sku,"R"+line,fault.upper(),"","0.00","verify"])
                continue
            issued = amount + {"short":-1,"over":17,"offset":1}.get(fault,0)
            note = ""
            if supplier == "North" and rng.randrange(3) == 0 and not fault:
                note = "processed in full"
            if fault == "note":
                note = rng.choice(["check account", "processed in full?", "awaiting correction"])
            if fault == "same words":
                note = "processed in full"
            item = sku if fault != "wrong sku" else sku+"Y"
            for x,val in enumerate(split(issued,rng)):
                data["responses"].append(path+[item,f"R{line}{x}","ISSUED",memo,money(val),note])
            if fault != "no posting":
                for x,val in enumerate(split(issued + int(fault=="wrong posting"),rng)):
                    data["postings"].append(ledger+[f"P{line}{x}",money(val)])
            if fault == "orphan posting":
                truth.remove(("memo",*ledger))
                truth.add(("memo",supplier,branch,"EXT"+line))
                data["postings"].append([supplier,branch,"EXT"+line,"X"+line,"23.00"])
        for rows in data.values():
            rng.shuffle(rows)
        yield data, truth


def raw_files(data):
    raw = {}
    for name, spec in HEAD.items():
        out = io.StringIO(newline="")
        w = csv.writer(out)
        w.writerow(spec.split())
        w.writerows(data[name])
        raw[name] = out.getvalue().encode()
    return raw


def reference(data, mode):
    """Direct equivalent of grouped SUMIFS plus mismatch/status checks."""
    if mode not in MODES:
        raise ValueError("unknown method")
    requests = {tuple(r[:4]): (r[4],Decimal(r[5])) for r in data["claims"]}
    payments = defaultdict(Decimal)
    memos = defaultdict(Decimal)
    ledger = defaultdict(Decimal)
    flags = set()
    for row in data["responses"]:
        k = tuple(row[:4])
        value = Decimal(row[8])
        payments[k] += value
        if row[6] == "ISSUED":
            memos[(row[0],row[1],row[7])] += value
        needs_review = row[9] and (mode == "all_notes" or
                       (mode=="configured" and row[9] not in APPROVALS.get(k[0],[])))
        if (k not in requests or requests[k][0] != row[4] or
                row[6] != "ISSUED" or needs_review):
            flags.add(("claim",*k))
    for k, (_,value) in requests.items():
        if payments.get(k) != value:
            flags.add(("claim",*k))
    for row in data["postings"]:
        ledger[tuple(row[:3])] += Decimal(row[4])
    for k in memos.keys() | ledger.keys():
        if ledger.get(k) != memos.get(k):
            flags.add(("memo",*k))
    return flags


def score(expected, predicted):
    if (not expected or expected.keys()!=predicted.keys() or
            not all(isinstance(v,set) for d in (expected,predicted) for v in d.values())):
        raise ValueError("Require predictions for exactly the same batches")
    tp = sum(len(expected[k] & predicted[k]) for k in expected)
    fp = sum(len(predicted[k] - expected[k]) for k in expected)
    fn = sum(len(expected[k] - predicted[k]) for k in expected)
    return dict(tp=tp, fp=fp, fn=fn, precision=tp/(tp+fp) if tp+fp else 1,
                recall=tp/(tp+fn) if tp+fn else 1, f1=2*tp/(2*tp+fp+fn) if tp+fp+fn else 1)


def passed(scores):
    x = scores["candidate"]
    return (x["precision"]>=.95 and x["recall"]>=scores["all_notes"]["recall"]
            and x["fn"]==0 and x["f1"]>max(scores[m]["f1"] for m in MODES[:2])
            and x["f1"]>=scores["configured"]["f1"])
