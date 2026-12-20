"""Verify response-specific semantics and real fast-path admission."""
import argparse
import json
from unittest.mock import patch

from benchmarks.v090 import study
from rebatecheck import inputs
from training.probe_post_fused import path_audit, track, outcome
from training.test_gate import claim, controls, files, response


def checks():
    native = inputs._native
    rows = [response(f'E{i:05d}', "9999999999999.99", memo='M,"Ω"')
            for i in range(4600)]
    for i, row in enumerate(rows):
        row[0] = 'A"Ω'
        if i%9==1:
            row[6:] = ["HOLD", "", "0.00", 'Needs "receipt"']
        elif i%9==2:
            row[6:] = ["REJECTED", "", "0", "Not eligible"]
    a = files([claim()], rows)
    edited = [r[:] for r in rows]
    edited[0][8]="9999999999999.98"
    edited[1][9]='Needs "credit memo"'
    edited[2][6:]=["ISSUED",'M,"new"',"1.01",""]
    edited[3][2]="0008"
    edited[4][3]="002"
    edited[5][4]='X,"Y"'
    edited[6][7]="Other"
    edited[7][9]='Routine, "approved"'
    edited.pop(8)
    edited.append(response('E"NEW',"1.00"))
    expect = {("responses","modified",'A"Ω',"N",f"E{i:05d}") for i in range(8)}
    expect |= {("responses","removed",'A"Ω',"N","E00008"),("responses","added","A","N",'E"NEW')}
    def current(rs):
        return files([claim()],list(reversed(rs)),recode=True)
    b=current(edited)
    b["responses"]=b["responses"].replace(b'"A""\xce\xa9"',b'A"\xce\xa9')
    invalids = [
        (6,"VOID","Unsupported status"), (6,"issued","Unsupported status"),
        (7,"","Issued credit needs a memo"), (8,"0","Issued credit needs a memo"),
        (8,"1.001","Expected unsigned USD"), (9," bad","Missing or invalid reason"),
        (0,"bad\x00","Missing or invalid supplier"), (5,"","Missing or invalid event"),
    ]
    cases=[(b,{},expect,[True],[True])]
    for field,value,message in invalids:
        edit=[r[:] for r in edited]
        edit[0][field]=value
        cases.append((current(edit),{},message,[True],[False]))
    for field,value in [(7,"M"),(8,"0.01"),(9,"")]:
        edit=[r[:] for r in edited]
        edit[1][field]=value
        cases.append((current(edit),{},"Held or rejected lines",[True],[False]))
    edit=[r[:] for r in edited]
    edit[0][8:]=["bad"," bad"]
    cases += [
        (current(edit),{},"Expected unsigned USD",[True],[False]),
        (current(edited+[edited[30]]),{},"repeated identifier",[True],[False]),
        (current(edited+[edited[-1]]),{},"repeated identifier",[True],[False]),
        ({**b,"responses":b["responses"]+b'"unterminated'},{},"unexpected end of data",[True],[False]),
        (b,{"reference_controls":controls(a),"controls":controls(b)},expect,[],[]),
    ]
    for i,(b,kw,exp,left,right) in enumerate(cases):
        built,compared=[],[]
        with patch.object(native,"_posting_index",track(native._posting_index,built)), \
             patch.object(native,"_posting_compare",track(native._posting_compare,compared)):
            got=outcome(a,b,**kw)
        with patch.object(inputs,"_native",None):
            pure=outcome(a,b,**kw)
        study.check(got==pure,f"Backend mismatch {i}: {got!r} vs {pure!r}")
        study.check(got==exp if isinstance(exp,set) else exp in got, f"Unexpected {i}: {got!r}")
        study.check((built,compared)==(left,right), f"Wrong path {i}: {built}, {compared}")
    print(json.dumps(dict(exact_response_checks=len(cases))))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed")
    args=p.parse_args()
    checks()
    if args.seed:
        path_audit(args.seed)


if __name__=="__main__":
    main()
