"""Compare claims to supplier responses, then issued memos to the ledger."""
from collections import defaultdict

import json
import hashlib

from .inputs import FIELDS, clean


def usd(n):
    return ('-' if n < 0 else '') + f'{abs(n)//100}.{abs(n)%100:02d}'


def key(r):
    return (r['supplier'],r['branch'],r['claim'],r['line'])


def memo(r):
    return (r['supplier'],r['branch'],r['memo'])


def index(rows, fn):
    result=defaultdict(list)
    for r in rows:
        result[fn(r)].append(r)
    return result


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


def reconcile(batch,policy=None):
    policy = {} if policy is None else policy
    rules = policy_rules(policy)
    policy_id = hashlib.sha256(json.dumps(policy,sort_keys=True).encode()).hexdigest()
    suppressed = 0
    a,b,c = (batch.rows[k] for k in FIELDS)
    requested = index(a,key)
    replies = index(b,key)
    issued = index((r for r in b if r['status']=='ISSUED'),memo)
    posted = index(c,memo)
    flags=[]
    def flag(stage, ref, reasons, left, right):
        flags.append(dict(stage=stage, key=list(ref), flags=reasons,
            left_usd=usd(total(left)), right_usd=usd(total(right)),
            left_minus_right_usd=usd(total(left)-total(right)),
            source_records=[r['source'] for r in left+right],
            details=[dict({k:v for k,v in r.items() if k!='amount'}, usd=usd(r['amount']))
                     for r in left+right]))
    for k in sorted(set(requested)|set(replies)):
        x,y=requested[k],replies[k]
        reasons=[]
        if not x:
            reasons.append('no_request')
        elif not y:
            reasons.append('no_response')
        else:
            if any(r['sku']!=x[0]['sku'] for r in y):
                reasons.append('sku_mismatch')
            reasons.extend(sorted({r['status'].lower() for r in y if r['status']!='ISSUED'}))
            notes = [r['reason'] for r in y if r['status']=='ISSUED' and r['reason']]
            routine = rules.get(k[0], ())
            suppressed += sum(n in routine for n in notes)
            if any(n not in routine for n in notes):
                reasons.append('supplier_note')
            if total(x)!=total(y) and not all(r['status']!='ISSUED' for r in y):
                reasons.append('issued_below_request' if total(x)>total(y) else 'issued_above_request')
        if reasons:
            flag('request_vs_issued',k,reasons,x,y)
    for k in sorted(set(issued)|set(posted)):
        x,y=issued[k],posted[k]
        if not x or not y or total(x)!=total(y):
            reason = ('no_supplier_memo' if not x else 'posting_not_found' if not y else
                      'posted_below_memo' if total(x)>total(y) else 'posted_above_memo')
            flag('issued_vs_posted',k,[reason],x,y)
    return dict(**({"controls": batch.controls} if batch.controls is not None else {}),
                result='REVIEW' if flags else 'NO_DIFFERENCE_FOUND',
                totals_usd=dict(requested=usd(total(a)),issued=usd(total(b)),posted=usd(total(c))),
                rows={name:len(batch.rows[name]) for name in FIELDS}, exceptions=flags,
                input_sha256=batch.hashes, mapping=batch.mapping,
                policy_sha256=policy_id,approved_note_events=suppressed,
                caveat='Differences are review items, never confirmed recoveries. Do not total the exception amounts.')
