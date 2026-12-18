"""Independent Decimal adjudicator of ordinary claim and memo findings."""
from collections import defaultdict
from decimal import Decimal
import csv,io

from .challenge import HEAD,AMOUNT

def expected(raw,mapping,policy):
    groups={}
    for table,blob in raw.items():
        selection=mapping[table] if mapping else {f:f for f in HEAD[table]}
        rows=[]
        for i,record in enumerate(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"),newline="")),1):
            row={f:record[selection[f]] for f in HEAD[table]}
            row["money"]=Decimal(row[HEAD[table][AMOUNT[table]]])
            row["source"]=f"{table}.csv record {i}"
            rows.append(row)
        groups[table]=rows
    def partition(rows,fields):
        result=defaultdict(list)
        for row in rows: result[tuple(row[f] for f in fields)].append(row)
        return result
    def amount(rows):return sum((r["money"] for r in rows),Decimal(0))
    def sig(stage,key,flags,left,right):
        a,b=amount(left),amount(right)
        return [stage,list(key),flags,format(a,".2f"),format(b,".2f"),format(a-b,".2f"),[r["source"] for r in left+right]]
    identity=("supplier","branch","claim","line")
    requests=partition(groups["claims"],identity)
    events=partition(groups["responses"],identity)
    signatures=[];approved=0
    for k in sorted(requests.keys()|events.keys()):
        left,right=requests.get(k,[]),events.get(k,[])
        if not left: flags=["no_request"]
        elif not right: flags=["no_response"]
        else:
            assert len(left)==1
            issued=[e for e in right if e["status"]=="ISSUED"]
            unapproved=[e for e in issued if e["reason"] and e["reason"] not in policy.get(k[0],())]
            approved+=sum(bool(e["reason"]) and e["reason"] in policy.get(k[0],()) for e in issued)
            tests=[("sku_mismatch",any(e["sku"]!=left[0]["sku"] for e in right)),
                   ("hold",any(e["status"]=="HOLD" for e in right)),
                   ("rejected",any(e["status"]=="REJECTED" for e in right)),
                   ("supplier_note",bool(unapproved)),
                   ("issued_below_request",bool(issued) and amount(issued)<amount(left)),
                   ("issued_above_request",bool(issued) and amount(issued)>amount(left))]
            flags=[name for name,failed in tests if failed]
        if flags: signatures.append(sig("request_vs_issued",k,flags,left,right))
    fields=("supplier","branch","memo")
    invoices=partition([r for r in groups["responses"] if r["status"]=="ISSUED"],fields)
    postings=partition(groups["postings"],fields)
    for k in sorted(invoices.keys()|postings.keys()):
        left,right=invoices.get(k,[]),postings.get(k,[])
        if amount(left)==amount(right):continue
        flag="no_supplier_memo" if not left else "posting_not_found" if not right else "posted_below_memo" if amount(left)>amount(right) else "posted_above_memo"
        signatures.append(sig("issued_vs_posted",k,[flag],left,right))
    return signatures,approved

def observed(report):
    fields=("stage","key","flags","left_usd","right_usd","left_minus_right_usd","source_records")
    return [[x[f] for f in fields] for x in report["exceptions"] if x["stage"]!="reference_vs_current"],report["approved_note_events"]

def check(raw,mapping,policy,report):
    a,b=expected(raw,mapping,policy),observed(report)
    if a!=b:
        if a[1]!=b[1]: raise AssertionError(("approved notes",a[1],b[1]))
        for i,(x,y) in enumerate(zip(a[0],b[0])):
            if x!=y:raise AssertionError(("ordinary finding",i,x,y))
        raise AssertionError(("ordinary finding count",len(a[0]),len(b[0])))
    return len(a[0])
