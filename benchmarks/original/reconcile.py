"""Three-file exception report for a single completed USD claim batch. Offline only."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from collections import defaultdict
import io
import re
import sys

FILES = {
    'claims': 'supplier branch claim line sku requested_usd',
    'responses': 'supplier branch claim line sku event status memo issued_usd reason',
    'postings': 'supplier branch memo posting posted_usd',
}
MONEY = re.compile(r'[0-9]{1,13}(?:\.[0-9]{1,2})?')


def cents(value):
    if not MONEY.fullmatch(value):
        raise ValueError('Use unsigned USD values with up to two decimals')
    left, _, right = value.partition('.')
    return int(left)*100 + int(right.ljust(2,'0'))


def usd(n):
    return ('-' if n < 0 else '') + f'{abs(n)//100}.{abs(n)%100:02d}'


def key(r):
    return (r['supplier'],r['branch'],r['claim'],r['line'])


def memo(r):
    return (r['supplier'],r['branch'],r['memo'])


def load_batch(folder):
    batch, digests = {}, {}
    for name, spec in FILES.items():
        filename = name + '.csv'
        raw = (Path(folder) / filename).read_bytes()
        digests[filename] = hashlib.sha256(raw).hexdigest()
        reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''), strict=True)
        if reader.fieldnames != spec.split():
            raise ValueError(f'Expected {name} headers in this order: {spec}')
        moneyfield = next(field for field in reader.fieldnames if field.endswith('_usd'))
        rows = []
        identifiers = set()
        for row in reader:
            src = f'{filename} record {len(rows)+1}'
            if None in row or None in row.values():
                raise ValueError(f'{src}: wrong field count')
            for field,value in row.items():
                if (value != value.strip() or any(ord(ch)<32 for ch in value)
                    or (not value and not (name=='responses' and field in ('memo','reason')))):
                    raise ValueError(f'{src}: empty or unclean {field}')
            row['amount'] = cents(row.pop(moneyfield))
            if name=='claims':
                uid = key(row)
            else:
                uid=(row['supplier'],row['branch'],row['event' if name=='responses' else 'posting'])
            if uid in identifiers:
                raise ValueError(f'{src}: repeated identifier {uid!r}. Review the source before rerunning.')
            identifiers.add(uid)
            if name=='responses':
                if row['status']=='ISSUED':
                    if not row['memo'] or row['amount']<=0:
                        raise ValueError(f'{src}: issued credits need a memo and positive amount')
                elif row['status'] in ('HOLD','REJECTED'):
                    if row['memo'] or row['amount']!=0 or not row['reason']:
                        raise ValueError(f'{src}: held/rejected rows need a reason, blank memo and zero issued')
                else:
                    raise ValueError(f'{src}: unsupported status')
            elif row['amount']<=0:
                raise ValueError(f'{src}: use positive amounts')
            row['source']=src
            rows.append(row)
        batch[name]=rows
    if not batch['claims']:
        raise ValueError('A batch must have at least one claim line')
    return batch, digests


def index(rows, fn):
    result=defaultdict(list)
    for r in rows:
        result[fn(r)].append(r)
    return result


def total(rows):
    return sum(r['amount'] for r in rows)


def reconcile(batch):
    a,b,c = (batch[k] for k in FILES)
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
            details=[{k:r[k] for k in ('sku','event','status','reason','memo','posting') if k in r}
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
            if any(r['reason'] for r in y if r['status']=='ISSUED'):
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
    return dict(result='REVIEW' if flags else 'NO_DIFFERENCE_FOUND',
                totals_usd=dict(requested=usd(total(a)),issued=usd(total(b)),posted=usd(total(c))),
                rows={name:len(batch[name]) for name in FILES}, exceptions=flags,
                caveat='Differences are review items, never confirmed recoveries. Do not total the exception amounts.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path,help='Directory with claims.csv, responses.csv and postings.csv')
    args=p.parse_args()
    try:
        batch,digests=load_batch(args.folder)
        out=reconcile(batch)
        out['input_sha256']=digests
        print(json.dumps(out,indent=2,ensure_ascii=True))
        return 1 if out['exceptions'] else 0
    except (ValueError,OSError,csv.Error) as exc:
        print(json.dumps({'result':'INVALID_BATCH','reason':str(exc)}),file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
