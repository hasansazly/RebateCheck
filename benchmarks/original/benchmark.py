"""Transparent synthetic checks. No competitor or live customer data involved."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import reconcile as rc


def base():
    return [
        [['S','A','100','01','LAMP','120'], ['S','A','100','02','WIRE','80']],
        [['S','A','100','01','LAMP','R1','ISSUED','M1','120',''],
         ['S','A','100','02','WIRE','R2','ISSUED','M2','80','']],
        [['S','A','M1','P1','120'], ['S','A','M2','P2','80']]
    ]


def trials():
    # A clean batch can have different file order, split credits and repeated local IDs.
    yield 'simple',False,base()
    a,b,c=base()
    yield 'reordered',False,(a,b[::-1],c[::-1])
    a,b,c=base()
    c[0][-1]='90'
    c.append(['S','A','M1','P3','30'])
    yield 'split ledger posting',False,(a,b,c)
    a,b,c=base()
    b[1][7]='M1'
    yield 'several lines one memo',False,(a,b,[['S','A','M1','P1','200']])
    a,b,c=base()
    b[0][8]='80'
    b.append(['S','A','100','01','LAMP','R3','ISSUED','M3','40',''])
    c[0][-1]='80'
    c.append(['S','A','M3','P3','40'])
    yield 'line split over memos',False,(a,b,c)
    a,b,c=base()
    for rows in (a,b,c):
        rows.extend([[r[0],'B']+r[2:] for r in rows])
    yield 'same claim different branch',False,(a,b,c)
    a,b,c=base()
    a[0][-1]='120.0'
    b[0][8]='120.00'
    yield 'decimal display',False,(a,b,c)
    a,b,c=base()
    for rows in (a,b,c):
        rows.extend([['V']+r[1:] for r in rows])
    yield 'same memo different supplier',False,(a,b,c)
    # Each positive label means a human should review the batch.
    a,b,c=base()
    b[1][8]=c[1][-1]='60'
    yield 'partial short credit',True,(a,b,c)
    a,b,c=base()
    yield 'no supplier response',True,(a,b[:1],c[:1])
    a,b,c=base()
    yield 'missing posting',True,(a,b,c[:1])
    a,b,c=base()
    b[1][6:]=['HOLD','','0','under review']
    yield 'hold',True,(a,b,c[:1])
    a,b,c=base()
    b[1][6:]=['REJECTED','','0','wrong agreement']
    yield 'reject',True,(a,b,c[:1])
    a,b,c=base()
    b[0][8]=c[0][-1]='120.01'
    yield 'one cent higher',True,(a,b,c)
    a,b,c=base()
    b[0][8]=c[0][-1]='110'
    b[1][8]=c[1][-1]='90'
    yield 'offsetting line errors',True,(a,b,c)
    a,b,c=base()
    b[0][4]='CABLE'
    yield 'wrong item',True,(a,b,c)
    a,b,c=base()
    b[1][3]='03'
    yield 'changed line id',True,(a,b,c)
    a,b,c=base()
    b[0][2]='101'
    yield 'wrong claim id',True,(a,b,c)
    a,b,c=base()
    c[0][2]='M0'
    yield 'misdirected memo',True,(a,b,c)
    a,b,c=base()
    c[0][1]='B'
    yield 'posting other branch',True,(a,b,c)
    a,b,c=base()
    c[0][-1],c[1][-1]=c[1][-1],c[0][-1]
    yield 'swapped ledger amounts',True,(a,b,c)
    a,b,c=base()
    b[0][-1]='check program reference'
    yield 'supplier note with matching totals',True,(a,b,c)
    a,b,c=base()
    b[0][3],b[1][3]='02','01'
    yield 'swapped item links',True,(a,b,c)
    a,b,c=base()
    c[0][0]='V'
    yield 'credit other supplier',True,(a,b,c)


def export(folder, rows):
    for (name,spec), rs in zip(rc.FILES.items(),rows):
        with (Path(folder)/(name+'.csv')).open('w',newline='',encoding='utf-8') as f:
            writer=csv.writer(f)
            writer.writerow(spec.split())
            writer.writerows(rs)


def header_check(batch):
    # Stronger baseline with two grouped joins, but no item or status check.
    def groups(rr,k):
        return {g:rc.total(rows) for g,rows in rc.index(rr,k).items()}
    claim=lambda r:rc.key(r)[:3]
    a,b,c=[batch[k] for k in rc.FILES]
    return (groups(a,claim)!=groups(b,claim) or
            groups([r for r in b if r['memo']],rc.memo)!=groups(c,rc.memo))


def run():
    results=[]
    with TemporaryDirectory() as td:
        for name,flag,rows in trials():
            export(td,rows)
            batch,_=rc.load_batch(td)
            totals=len({rc.total(rows) for rows in batch.values()})!=1
            results.append((name,flag,totals,header_check(batch),bool(rc.reconcile(batch)['exceptions'])))
    broken=sum(r[1] for r in results)
    print('Synthetic batches, designed with the rules. No competitor was tested.')
    for i,title in enumerate(['Grand totals','Claim and memo totals','Line and memo rules'],2):
        tp=sum(r[1] and r[i] for r in results)
        fp=sum(not r[1] and r[i] for r in results)
        print(f'{title:24} {tp}/{broken} reviews found, {fp}/{len(results)-broken} clean batches flagged')
    print('Batch,expected_review,grand_total,grouped,line_and_memo')
    for row in results:
        print(','.join(map(str,row)))
    return int(any(r[1]!=r[-1] for r in results))


if __name__=='__main__':
    raise SystemExit(run())
