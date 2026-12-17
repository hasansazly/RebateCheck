"""Optional reproducible memo comparison, separate from the app."""
from collections import defaultdict
import csv
from decimal import Decimal
import hashlib
import io
import json
import platform
from pathlib import Path
import statistics
import sys
import time

import csv_diff
import dictdiffer
import numpy
import pandas as pd
import reconcile as other
from . import protocol as p
from .run import keys
from rebatecheck import engine,inputs

HERE=Path(__file__).resolve().parent


def candidate(raw):
    result=engine.reconcile(inputs.parse(raw),p.APPROVALS)
    return {k for k in keys(result) if k[0]=="memo"}


def sides(raw):
    """Map each eligible row, deliberately preserving splits until grouped."""
    left=csv.reader(io.StringIO(raw["responses"].decode()))
    right=csv.reader(io.StringIO(raw["postings"].decode()))
    next(left)
    next(right)
    return ([(("memo",r[0],r[1],r[7]),Decimal(r[8])) for r in left if r[6]=="ISSUED"],
            [(("memo",r[0],r[1],r[2]),Decimal(r[4])) for r in right])


def grouped(rows):
    amounts=defaultdict(Decimal)
    for key,amount in rows:
        amounts[key]+=amount
    return amounts.items()


def settlement(raw,aggregate=True):
    pair=sides(raw)
    if aggregate:
        pair=tuple(grouped(side) for side in pair)
    left=[other.SettlementLine(json.dumps(k),v,"USD") for k,v in pair[0]]
    right=[other.LedgerEntry(json.dumps(k),v,"USD") for k,v in pair[1]]
    result=other.match(left,right,other.MatcherConfig(amount_tolerance=Decimal("0"),date_tolerance_days=0))
    mismatches=[*result.unmatched_settlement,*result.unmatched_ledger]
    for d in result.discrepancies:
        mismatches.extend(r for r in (d.settlement,d.ledger) if r is not None)
    return {tuple(json.loads(r.transaction_id)) for r in mismatches}


def table_diff(raw):
    a,b=({json.dumps(k):{"key":json.dumps(k),"amount":str(v)}
          for k,v in grouped(side)} for side in sides(raw))
    # csv-diff's API expects at least one row on each side.
    if not a or not b:
        return {tuple(json.loads(k)) for k in a.keys() | b.keys()}
    diff=csv_diff.compare(a,b)
    return {tuple(json.loads(row["key"])) for op in ("added","removed","changed") for row in diff[op]}


def pandas_diff(raw):
    def grouped_frame(name,money):
        frame=pd.read_csv(io.BytesIO(raw[name]),dtype=str,keep_default_na=False)
        if name=="responses":
            frame=frame[frame["status"]=="ISSUED"]
        # The frozen generator always emits two decimal places.
        cents=frame[money].str.replace(".","",regex=False).astype("int64")
        return cents.groupby([frame.supplier,frame.branch,frame.memo],sort=False).sum()
    left=grouped_frame("responses","issued_usd")
    right=grouped_frame("postings","posted_usd")
    delta=left.sub(right,fill_value=0)
    return {("memo",*idx) for idx in delta[delta!=0].index}


METHODS={"RebateCheck":candidate, "reconcile_grouped":settlement,
         "csv_diff_grouped":table_diff, "pandas_grouped":pandas_diff}


def combined(seed,lines):
    data={k:[] for k in p.HEAD}
    for i,(rows,_) in enumerate(p.cases(seed,lines//16)):
        for k in data:
            for r in rows[k]:
                r[1]=str(i)+"-"+r[1]
                data[k].append(r)
    return p.raw_files(data)


def timings(raw):
    results={m:fn(raw) for m,fn in METHODS.items()}
    if not all(s==results["RebateCheck"] for s in results.values()):
        raise RuntimeError("Unequal results on combined run")
    order=list(METHODS)
    samples={m:[] for m in order}
    for i in range(9):
        for m in order:
            start=time.perf_counter_ns()
            actual=METHODS[m](raw)
            elapsed=time.perf_counter_ns()-start
            if actual!=results[m]:
                raise RuntimeError("Inconsistent measurement")
            samples[m].append(elapsed)
        order=order[1:]+order[:1]
    return {"median_ms":{m:round(statistics.median(series)/1e6,4) for m,series in samples.items()},
            "samples_ns":samples,"memo_findings":len(results["RebateCheck"])}


def evaluate(seed,count,sizes):
    methods={**METHODS,"reconcile_raw":lambda r:settlement(r,False)}
    truth={}
    predictions={m:{} for m in methods}
    split=0
    memo_count=0
    for i,(data,expected) in enumerate(p.cases(seed,count)):
        truth[i]={k for k in expected if k[0]=="memo"}
        raw=p.raw_files(data)
        a,b=sides(raw)
        from collections import Counter
        multiplicities=[Counter(k for k,v in side) for side in (a,b)]
        identifiers=multiplicities[0].keys()|multiplicities[1].keys()
        memo_count+=len(identifiers)
        split+=sum(max(side[k] for side in multiplicities)>1 for k in identifiers)
        for m,fn in methods.items():
            predictions[m][i]=fn(raw)
    scores={m:p.score(truth,r) for m,r in predictions.items()}
    files=[csv_diff,dictdiffer,dictdiffer.utils,other,other.matcher,other.models]
    return {"seed":seed,"batches":count,"memo_count":memo_count,"split_memos":split,
            "scores":scores,"timings":{str(n):timings(combined(seed,n)) for n in sizes},
            "versions":{"python":platform.python_version(),"os":platform.system(),
                        "machine":platform.machine(),"numpy":numpy.__version__,"pandas":pd.__version__,
                        "dictdiffer":dictdiffer.__version__,"reconcile":other.__version__},
            "source_sha256":{m.__name__:hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest() for m in files}}


if __name__=="__main__":
    if sys.argv[1:]==["--dev"]:
        outcome=evaluate(p.DEV,80,[16,256])
    elif not sys.argv[1:]:
        from .freeze import verify
        manifest=verify()
        outcome=evaluate(manifest["seed"],400,[16,256,2048,8192])
    else:
        raise SystemExit("Choose --dev or omit arguments to replay the release draw.")
    print(json.dumps(outcome,indent=2))
